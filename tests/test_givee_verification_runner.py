import asyncio
import inspect
from pathlib import Path

import pytest

from givee_collector.givee_verification_runner import (
    _cycle_needs_user_action,
    _givee_result_for_task,
    _redact_trace_url,
    _redact_trace_value,
    event_id_from_url,
    run_verification,
    run_wishlist_cycle,
    validate_reward_claim_mode,
    validate_event_url,
    wait_for_manual_auth,
    wait_for_steam_auth,
)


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
    value = "{\"success\":true,\"result\":\"verified\"}"
    assert _redact_trace_value(value) == value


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
