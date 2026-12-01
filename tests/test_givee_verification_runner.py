import asyncio
import inspect
import json
import sqlite3
import sys
from pathlib import Path

import pytest
from playwright.async_api import Error as PlaywrightError

from givee_collector import givee_verification_runner as runner
from givee_collector.givee_event_cycle import GiveeTaskCycleResult
from givee_collector.givee_verification import GiveeVerificationResult
from givee_collector.givee_verification_runner import (
    _cycle_needs_user_action,
    _event_cycle_outcome,
    _givee_result_for_task,
    _is_givee_check_request,
    _redact_trace_url,
    _redact_trace_value,
    _require_steam_store_sign_in,
    capture_givee_verification_exchange,
    event_id_from_url,
    main,
    record_givee_history,
    run_verification,
    run_wishlist_cycle,
    validate_reward_claim_mode,
    validate_event_url,
    wait_for_manual_auth,
    wait_for_steam_auth,
    wait_for_steam_store_login,
)
from givee_collector.steam_wishlist_cycle import SteamWishlistCycleResult
from givee_collector.steam_wishlist_handler import TaskExecutionResult
from givee_collector.task_parser import GiveeTaskParser
from givee_collector.verification_history import VerificationHistory, history_account_key


@pytest.mark.parametrize(
    "url",
    [
        "https://givee.club/en/event/1508",
        "https://givee.club/ru/event/1513",
    ],
)
def test_validate_event_url_accepts_givee_event(url: str) -> None:
    assert validate_event_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "http://givee.club/en/event/1508",
        "https://example.com/en/event/1508",
        "https://givee.club/en/account/auth",
        "https://givee.club/",
    ],
)
def test_validate_event_url_rejects_non_event_targets(url: str) -> None:
    with pytest.raises(ValueError):
        validate_event_url(url)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://givee.club/en/event/1508", "1508"),
        ("https://givee.club/ru/event/1515", "1515"),
        ("https://givee.club/en/account/auth", None),
        ("https://givee.club/en", None),
    ],
)
def test_event_id_from_url(url: str, expected: str | None) -> None:
    assert event_id_from_url(url) == expected


def test_redirected_event_id_can_be_detected_before_analysis() -> None:
    target = "https://givee.club/en/event/1362"
    observed = "https://givee.club/ru/event/1515"

    assert event_id_from_url(target) == "1362"
    assert event_id_from_url(observed) == "1515"
    assert event_id_from_url(observed) != event_id_from_url(target)


def test_profile_dir_is_path_only_and_not_secret_material() -> None:
    profile = Path("/tmp/givee-account-1")
    assert profile.name == "givee-account-1"


def test_runner_module_imports_without_starting_browser() -> None:
    assert inspect.iscoroutinefunction(run_verification)


def test_manual_auth_wait_is_a_coroutine() -> None:
    assert inspect.iscoroutinefunction(wait_for_manual_auth)


def test_wishlist_cycle_runner_imports_without_starting_browser() -> None:
    assert inspect.iscoroutinefunction(run_wishlist_cycle)


def test_wishlist_cycle_rejects_zero_occurrence() -> None:
    with pytest.raises(ValueError):
        asyncio.run(
            run_wishlist_cycle(
                event_url="https://givee.club/en/event/1508",
                profile_dir=Path("/tmp/givee-account-1"),
                wishlist_occurrence=0,
            )
        )


def test_wishlist_cycle_rejects_runtime_account_bound_to_other_profile(tmp_path) -> None:
    """A Vault identity must be checked before the browser context opens."""
    from givee_collector.runtime_account import RuntimeAccount

    account = RuntimeAccount(
        steam_id64="76561198656404719",
        account_name="echo_base_009",
        object_id="safe-object-id",
        profile_dir=tmp_path / "profiles" / "echo_base_009",
    )

    with pytest.raises(ValueError, match="runtime account profile does not match"):
        asyncio.run(
            run_wishlist_cycle(
                event_url="https://givee.club/en/event/1514",
                profile_dir=tmp_path / "profiles" / "another-account",
                runtime_account=account,
            )
        )


def test_reward_claim_requires_wishlist_cycle_mode() -> None:
    with pytest.raises(ValueError, match="--wishlist-cycle-event-url"):
        validate_reward_claim_mode(
            claim_reward=True,
            wishlist_cycle_event_url=None,
        )

    validate_reward_claim_mode(
        claim_reward=True,
        wishlist_cycle_event_url="https://givee.club/en/event/1514",
    )


def test_runtime_precondition_returns_needs_user_action_result() -> None:
    result = _cycle_needs_user_action("Steam requires authentication")

    assert result.status == "NEEDS_USER_ACTION"
    assert result.task_id == "runtime"
    assert result.reason == "Steam requires authentication"


class _FakePage:
    def __init__(self, url: str) -> None:
        self.url = url


def test_steam_auth_wait_accepts_login_exit() -> None:
    page = _FakePage("https://store.steampowered.com/login/")

    async def change_url() -> None:
        await asyncio.sleep(0.002)
        page.url = "https://store.steampowered.com/app/2792610/"

    async def run() -> bool:
        changer = asyncio.create_task(change_url())
        result = await wait_for_steam_auth(page, timeout_ms=50, poll_ms=1)
        await changer
        return result

    assert asyncio.run(run()) is True


STEAM_APP_URL = "https://store.steampowered.com/app/5080410/"
STEAM_SIGN_IN_PROMPT = '#queueActionsCtn a[href*="/login"]'


class _FakeStoreLocator:
    def __init__(self, page: "_FakeStorePage", selector: str) -> None:
        self._page = page
        self._selector = selector

    async def count(self) -> int:
        if self._page.navigation_errors > 0:
            self._page.navigation_errors -= 1
            raise PlaywrightError("Execution context was destroyed")
        return 1 if self._selector in self._page.elements else 0


class _FakeStorePage:
    def __init__(
        self,
        url: str,
        elements: set[str],
        *,
        navigation_errors: int = 0,
    ) -> None:
        self.url = url
        self.elements = set(elements)
        self.navigation_errors = navigation_errors

    def locator(self, selector: str) -> _FakeStoreLocator:
        return _FakeStoreLocator(self, selector)


def test_steam_store_login_wait_accepts_signed_in_store_page() -> None:
    # Regression for event #1515: an anonymous app page never visits /login.
    page = _FakeStorePage(STEAM_APP_URL, {STEAM_SIGN_IN_PROMPT})

    async def user_signs_in() -> None:
        await asyncio.sleep(0.002)
        page.url = "https://store.steampowered.com/login/?redir=app%2F5080410"
        page.elements = set()
        await asyncio.sleep(0.002)
        page.url = STEAM_APP_URL
        page.elements = {"#account_pulldown"}

    async def run() -> bool:
        sign_in = asyncio.create_task(user_signs_in())
        result = await wait_for_steam_store_login(page, timeout_ms=1_000, poll_ms=1)
        await sign_in
        return result

    assert asyncio.run(run()) is True


def test_steam_store_login_wait_times_out_on_anonymous_store_page() -> None:
    page = _FakeStorePage(STEAM_APP_URL, {STEAM_SIGN_IN_PROMPT})

    assert asyncio.run(
        wait_for_steam_store_login(page, timeout_ms=20, poll_ms=1)
    ) is False


def test_steam_store_login_wait_survives_navigation_between_login_steps() -> None:
    page = _FakeStorePage(
        STEAM_APP_URL,
        {"#account_pulldown"},
        navigation_errors=3,
    )

    assert asyncio.run(
        wait_for_steam_store_login(page, timeout_ms=1_000, poll_ms=1)
    ) is True


@pytest.mark.parametrize(
    ("wait_for_login", "headless"),
    [(False, False), (True, True)],
)
def test_anonymous_steam_store_stops_without_interactive_wait(
    wait_for_login: bool,
    headless: bool,
) -> None:
    page = _FakeStorePage(STEAM_APP_URL, {STEAM_SIGN_IN_PROMPT})

    result = asyncio.run(
        _require_steam_store_sign_in(
            page,
            wait_for_login=wait_for_login,
            headless=headless,
            timeout_ms=1_000,
        )
    )

    assert result is not None
    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason.startswith("Steam Store is not signed in")


def test_anonymous_steam_store_reports_unfinished_sign_in() -> None:
    page = _FakeStorePage(STEAM_APP_URL, {STEAM_SIGN_IN_PROMPT})

    result = asyncio.run(
        _require_steam_store_sign_in(
            page,
            wait_for_login=True,
            headless=False,
            timeout_ms=0,
        )
    )

    assert result is not None
    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "Steam Store sign-in did not complete within 0 ms."


def test_signed_in_steam_store_continues_without_waiting() -> None:
    page = _FakeStorePage(STEAM_APP_URL, {"#account_pulldown"})

    result = asyncio.run(
        _require_steam_store_sign_in(
            page,
            wait_for_login=False,
            headless=True,
            timeout_ms=0,
        )
    )

    assert result is None


def test_trace_redacts_sensitive_form_fields() -> None:
    value = "action_id=1510&csrf_token=abc123&steam_id=7656119&session_id=secret"
    redacted = _redact_trace_value(value)

    assert "csrf_token=%5BREDACTED%5D" in redacted
    assert "session_id=%5BREDACTED%5D" in redacted
    assert "steam_id=7656119" in redacted
    assert "abc123" not in redacted
    assert "secret" not in redacted


def test_trace_redacts_sensitive_url_query_fields() -> None:
    url = "https://givee.club/action/check/1?csrf_token=abc123&action_id=1510"

    redacted = _redact_trace_url(url)

    assert "csrf_token=%5BREDACTED%5D" in redacted
    assert "action_id=1510" in redacted
    assert "abc123" not in redacted


def test_trace_redaction_preserves_non_form_response_body() -> None:
    value = "{\"success\":true,\"message\":\"verified\"}"
    assert _redact_trace_value(value) == value


def test_trace_redacts_givee_result_values() -> None:
    value = "{\"success\":true,\"result\":\"opaque-result-value\"}"

    redacted = _redact_trace_value(value)

    assert "opaque-result-value" not in redacted
    assert '"result": "[REDACTED]"' in redacted
    assert '"success": true' in redacted


def test_trace_redacts_markup_inside_json() -> None:
    value = '{"html":"<meta name=\\"csrf-token\\" content=\\"SECRET-META\\">","ok":1}'

    redacted = _redact_trace_value(value)

    assert "SECRET-META" not in redacted
    assert '"ok": 1' in redacted


@pytest.mark.parametrize(
    "value",
    [
        "------B\r\nContent-Disposition: form-data; name=\"_token\"\r\n\r\n"
        "SECRET-CSRF\r\n------B--\r\n",
        "<html><head><meta name=\"csrf-token\" content=\"SECRET-CSRF\"></head></html>",
        "SECRET-CSRF",
    ],
    ids=["multipart", "html", "text"],
)
def test_trace_replaces_unparsed_bodies_with_their_size(value: str) -> None:
    assert _redact_trace_value(value) == f"[REDACTED: {len(value.encode())} bytes]"


class _FakeTracePage:
    def __init__(self) -> None:
        self.handlers: dict[str, object] = {}

    def on(self, event: str, handler) -> None:
        self.handlers[event] = handler


class _FakeTraceRequest:
    method = "POST"
    url = "https://givee.club/ru/event/check?_token=SECRET-QUERY"
    post_data = (
        "------B\r\nContent-Disposition: form-data; name=\"_token\"\r\n\r\n"
        "SECRET-CSRF\r\n------B--\r\n"
    )


class _FakeTraceResponse:
    status = 200

    def __init__(self, request: _FakeTraceRequest, body: str | None) -> None:
        self.request = request
        self._body = body

    async def text(self) -> str:
        if self._body is None:
            raise RuntimeError("body is gone")
        return self._body


@pytest.mark.parametrize(
    "response_body",
    ["<meta name=\"csrf-token\" content=\"SECRET-META\">", None],
    ids=["html", "unavailable"],
)
def test_trace_capture_writes_no_secret_from_check_exchange(
    tmp_path: Path,
    response_body: str | None,
) -> None:
    page = _FakeTracePage()
    trace_path = tmp_path / "trace.json"
    expected_body = (
        "[UNAVAILABLE]"
        if response_body is None
        else f"[REDACTED: {len(response_body.encode())} bytes]"
    )

    async def scenario() -> None:
        await capture_givee_verification_exchange(page, trace_path)
        request = _FakeTraceRequest()
        page.handlers["request"](request)
        await page.handlers["response"](_FakeTraceResponse(request, response_body))

    asyncio.run(scenario())

    text = trace_path.read_text(encoding="utf-8")
    trace = json.loads(text)
    assert "SECRET" not in text
    assert trace["request"]["url"].startswith("https://givee.club/ru/event/check?_token=")
    assert trace["request"]["body"].startswith("[REDACTED: ")
    assert trace["response"] == {"status": 200, "body": expected_body}


def test_trace_redacts_sensitive_json_fields() -> None:
    value = "{\"success\":true,\"result\":\"verified\",\"session_token\":\"secret\"}"
    redacted = _redact_trace_value(value)

    assert "secret" not in redacted
    assert '"session_token": "[REDACTED]"' in redacted


def test_givee_result_is_mapped_by_task_instance_order() -> None:
    from givee_collector.givee_verification import GiveeVerificationResult
    from givee_collector.task_parser import GiveeTaskParser

    tasks = GiveeTaskParser().parse(
        (
            "Confirm account email",
            "Have 1+ profile level on Steam",
            "Wishlist this game on Steam store",
        ),
        event_id="1514",
    )
    results = (
        GiveeVerificationResult("SUCCESS", 1, "email ok"),
        GiveeVerificationResult("SUCCESS", 1, "level ok"),
        GiveeVerificationResult("SUCCESS", 1, "wishlist ok"),
    )

    result = _givee_result_for_task(tasks[2], tasks, results)

    assert result is results[2]


@pytest.mark.parametrize(
    ("method", "url", "expected"),
    [
        ("POST", "https://givee.club/ru/event/check", True),
        ("GET", "https://givee.club/en/event/check?task=3", True),
        ("POST", "https://givee.club/action/check/42", True),
        ("GET", "https://givee.club/action/check/42", False),
        ("GET", "https://givee.club/en/event/1515", False),
        ("GET", "https://givee.club/assets/js/pages/checker.js", False),
        ("POST", "https://givee.club/ru/event/submit/event_action", False),
    ],
)
def test_trace_captures_observed_event_check_route(
    method: str,
    url: str,
    expected: bool,
) -> None:
    assert _is_givee_check_request(method, url) is expected


def test_givee_history_records_results_against_task_instances(tmp_path: Path) -> None:
    tasks = GiveeTaskParser().parse(
        (
            "Confirm account email",
            "Have 1+ profile level on Steam",
            "Wishlist this game on Steam store",
        ),
        event_id="1515",
    )
    history = VerificationHistory(tmp_path / "history.sqlite3")

    record_givee_history(
        history,
        account_key="profile:test",
        event_id="1515",
        tasks=tasks,
        givee_results=(
            GiveeVerificationResult("SUCCESS", 1, "email ok", "already_verified"),
            GiveeVerificationResult(
                "FAILED", 0, "level not verified", "not_verified_after_check"
            ),
        ),
    )

    def statuses(task_id: str) -> list[str]:
        return [
            attempt.status
            for attempt in history.attempts_for_task(
                account_key="profile:test",
                event_id="1515",
                task_id=task_id,
            )
        ]

    assert statuses("1515:1") == ["SUCCESS"]
    assert statuses("1515:2") == ["FAILED"]
    assert statuses("1515:3") == []


def test_givee_history_error_is_reported_without_hiding_the_cycle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    tasks = GiveeTaskParser().parse(
        ("Confirm account email", "Wishlist this game on Steam store"),
        event_id="1515",
    )
    history = VerificationHistory(tmp_path / "history.sqlite3")
    record = VerificationHistory.record

    def record_then_fail(self, **kwargs):
        if kwargs["task"].task_id == "1515:2":
            raise sqlite3.OperationalError("database is locked")
        return record(self, **kwargs)

    monkeypatch.setattr(VerificationHistory, "record", record_then_fail)

    record_givee_history(
        history,
        account_key="profile:test",
        event_id="1515",
        tasks=tasks,
        givee_results=(
            GiveeVerificationResult("SUCCESS", 1, "email ok", "already_verified"),
            GiveeVerificationResult("SUCCESS", 1, "wishlist ok", "verified_after_check"),
        ),
    )

    assert capsys.readouterr().out == (
        "Verification history was not fully saved: "
        "OperationalError: database is locked.\n"
    )
    stored = history.attempts_for_task(
        account_key="profile:test", event_id="1515", task_id="1515:1"
    )
    assert [attempt.status for attempt in stored] == ["SUCCESS"]


def test_history_db_requires_wishlist_cycle_mode(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    history_db = tmp_path / "history.sqlite3"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "givee-verify",
            "--event-url",
            "https://givee.club/en/event/1515",
            "--profile-dir",
            str(tmp_path / "profile"),
            "--history-db",
            str(history_db),
        ],
    )

    with pytest.raises(SystemExit) as exc_info:
        main()

    assert exc_info.value.code == 2
    assert "--history-db requires --wishlist-cycle-event-url" in capsys.readouterr().err
    assert not history_db.exists()


def _givee(status: str, reason: str) -> GiveeVerificationResult:
    return GiveeVerificationResult(status, int(status == "SUCCESS"), "Givee row text", reason)


@pytest.mark.parametrize(
    ("cycle_result", "expected"),
    [
        (
            GiveeTaskCycleResult(
                "NEEDS_USER_ACTION", (), (), "required_task_not_supported:1515:2:STEAM_GROUP"
            ),
            ("eligibility", "required_task_not_supported:1515:2:STEAM_GROUP"),
        ),
        (
            GiveeTaskCycleResult(
                "NEEDS_USER_ACTION",
                (),
                (),
                "wishlist_target_unresolved:1515:3:target_link_unrecognized",
            ),
            (
                "eligibility",
                "wishlist_target_unresolved:1515:3:target_link_unrecognized",
            ),
        ),
        (
            GiveeTaskCycleResult(
                "NEEDS_USER_ACTION",
                (TaskExecutionResult("1515:3", "NEEDS_USER_ACTION", "wishlist_control_not_available"),),
                (_givee("SUCCESS", "already_verified"),),
                "steam_stage:wishlist_control_not_available",
            ),
            ("tasks", "steam:wishlist_control_not_available"),
        ),
        (
            GiveeTaskCycleResult(
                "FAILED",
                (TaskExecutionResult("1515:3", "SUCCESS", "added_to_wishlist"),),
                (_givee("SUCCESS", "already_verified"), _givee("FAILED", "not_verified_after_check")),
                "givee_stage:Givee row text",
            ),
            ("tasks", "givee:not_verified_after_check"),
        ),
        (
            GiveeTaskCycleResult(
                "SUCCESS",
                (TaskExecutionResult("1515:3", "SUCCESS", "added_to_wishlist"),),
                (_givee("SUCCESS", "already_verified"), _givee("SUCCESS", "verified_after_check")),
                "all_supported_required_tasks_completed",
            ),
            ("complete", "all_supported_required_tasks_completed"),
        ),
    ],
)
def test_event_cycle_outcome_maps_to_history_stage_and_machine_code(
    cycle_result: GiveeTaskCycleResult,
    expected: tuple[str, str],
) -> None:
    assert _event_cycle_outcome(cycle_result) == expected


def _run_cycle_with_browser_part(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    browser_part,
):
    monkeypatch.setattr(runner, "_run_wishlist_cycle_in_browser", browser_part)
    profile_dir = tmp_path / "profile"
    history_db = tmp_path / "history.sqlite3"
    result = asyncio.run(
        run_wishlist_cycle(
            event_url="https://givee.club/en/event/1515",
            profile_dir=profile_dir,
            history_db=history_db,
        )
    )
    stored = VerificationHistory(history_db).cycle_attempts_for_event(
        account_key=history_account_key(profile_dir=profile_dir, runtime_account=None),
        event_id="1515",
    )
    return result, [(item.status, item.stage, item.reason) for item in stored]


async def _stopped_by_steam_store_sign_in(**kwargs) -> SteamWishlistCycleResult:
    return _cycle_needs_user_action("Steam Store is not signed in.", "steam_store_login_required")


async def _all_tasks_verified(**kwargs) -> SteamWishlistCycleResult:
    kwargs["progress"].stage = "complete"
    kwargs["progress"].reason = "all_supported_required_tasks_completed"
    return SteamWishlistCycleResult(
        task_id="1515:3",
        status="SUCCESS",
        steam_result=TaskExecutionResult("1515:3", "SUCCESS", "added_to_wishlist"),
        givee_result=_givee("SUCCESS", "verified_after_check"),
        reason="all_supported_required_tasks_completed",
    )


@pytest.mark.parametrize(
    ("browser_part", "expected"),
    [
        (
            _stopped_by_steam_store_sign_in,
            ("NEEDS_USER_ACTION", "precondition", "steam_store_login_required"),
        ),
        (
            _all_tasks_verified,
            ("SUCCESS", "complete", "all_supported_required_tasks_completed"),
        ),
    ],
)
def test_cycle_outcome_is_recorded_with_its_stage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    browser_part,
    expected: tuple[str, str, str],
) -> None:
    result, stored = _run_cycle_with_browser_part(tmp_path, monkeypatch, browser_part)

    assert result.status == expected[0]
    assert stored == [expected]


@pytest.mark.parametrize(
    ("reached_stage", "expected"),
    [
        ("precondition", ("FAILED", "precondition", "unexpected_error:Error")),
        (
            "tasks",
            ("NEEDS_USER_ACTION", "tasks", "unexpected_error_after_action:Error"),
        ),
    ],
)
def test_unexpected_error_ends_the_cycle_by_the_stage_it_reached(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    reached_stage: str,
    expected: tuple[str, str, str],
) -> None:
    async def fail(**kwargs) -> SteamWishlistCycleResult:
        kwargs["progress"].stage = reached_stage
        raise PlaywrightError("Target closed at https://givee.club/en/event/1515?token=SECRET")

    result, stored = _run_cycle_with_browser_part(tmp_path, monkeypatch, fail)

    assert (result.status, result.steam_result.reason) == (expected[0], expected[2])
    assert stored == [expected]
    assert "SECRET" not in result.reason


def _stored_cycles(tmp_path: Path) -> list[tuple[str, str, str]]:
    stored = VerificationHistory(tmp_path / "history.sqlite3").cycle_attempts_for_event(
        account_key=history_account_key(
            profile_dir=tmp_path / "profile", runtime_account=None
        ),
        event_id="1515",
    )
    return [(item.status, item.stage, item.reason) for item in stored]


def test_intent_row_survives_a_process_stopped_after_an_action(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Regression (architecture 8, step 1): a run stopped between an action and
    # its outcome row left no history, so auto selection could pick it again.
    async def stopped_after_first_action(**kwargs) -> SteamWishlistCycleResult:
        kwargs["progress"].enter_action_stage("tasks")
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        _run_cycle_with_browser_part(tmp_path, monkeypatch, stopped_after_first_action)

    assert _stored_cycles(tmp_path) == [
        ("NEEDS_USER_ACTION", "tasks", "intent:tasks_started")
    ]
    assert VerificationHistory(tmp_path / "history.sqlite3").processed_event_ids(
        account_key=history_account_key(
            profile_dir=tmp_path / "profile", runtime_account=None
        )
    ) == {"1515"}


def test_completed_run_appends_its_outcome_after_the_intent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def acted_then_verified(**kwargs) -> SteamWishlistCycleResult:
        kwargs["progress"].enter_action_stage("tasks")
        return await _all_tasks_verified(**kwargs)

    result, stored = _run_cycle_with_browser_part(
        tmp_path, monkeypatch, acted_then_verified
    )

    assert result.status == "SUCCESS"
    assert stored == [
        ("NEEDS_USER_ACTION", "tasks", "intent:tasks_started"),
        ("SUCCESS", "complete", "all_supported_required_tasks_completed"),
    ]


def test_no_action_is_taken_when_the_intent_cannot_be_saved(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    actions: list[str] = []

    async def act(**kwargs) -> SteamWishlistCycleResult:
        kwargs["progress"].enter_action_stage("tasks")
        actions.append("wishlist_click")
        return await _all_tasks_verified(**kwargs)

    def history_locked(self, **kwargs) -> None:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(VerificationHistory, "record_cycle_intent", history_locked)

    result, stored = _run_cycle_with_browser_part(tmp_path, monkeypatch, act)

    assert actions == []
    assert (result.status, result.steam_result.reason) == (
        "FAILED",
        "unexpected_error:OperationalError",
    )
    assert stored == [("FAILED", "precondition", "unexpected_error:OperationalError")]
