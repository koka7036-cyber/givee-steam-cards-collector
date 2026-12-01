import asyncio
import time
from unittest.mock import AsyncMock, patch

import pytest
from playwright.async_api import Error as PlaywrightError

from givee_collector.captcha_browser import CaptchaPageResult
from givee_collector.givee_verification import GiveeBrowserVerifier
from givee_collector.task_parser import GiveeTask


SUCCESS = GiveeBrowserVerifier.TASK_SUCCESS_SELECTOR
UNVERIFIED = GiveeBrowserVerifier.UNVERIFIED_CONTROL_SELECTOR
CHECKING = GiveeBrowserVerifier.CHECKING_SELECTOR
AUTH = GiveeBrowserVerifier.AUTH_CONTROL_SELECTOR
VISIBLE_CONTROLS = f"{GiveeBrowserVerifier.TASK_BUTTON_SELECTOR}:visible"
WISHLIST = "Wishlist this game on Steam store"
EMAIL = "Verify your email"


def test_verification_uses_observed_givee_task_selector() -> None:
    assert (
        GiveeBrowserVerifier.TASK_BUTTON_SELECTOR
        == ".event-action-buttons .glyphicon-refresh"
    )


def test_verification_uses_observed_task_row_selector() -> None:
    assert GiveeBrowserVerifier.TASK_ROW_SELECTOR == ".event-actions tr"


def test_verification_uses_observed_checking_selector() -> None:
    assert (
        GiveeBrowserVerifier.CHECKING_SELECTOR
        == ".event-action-checking .glyphicon-refresh"
    )


def test_verification_result_status_contract_is_explicit() -> None:
    allowed: set[str] = {
        "SUCCESS",
        "FAILED",
        "SKIPPED",
        "NEEDS_USER_ACTION",
    }
    assert allowed == {
        "SUCCESS",
        "FAILED",
        "SKIPPED",
        "NEEDS_USER_ACTION",
    }


def test_auth_detection_requires_an_actual_auth_url() -> None:
    class FakePage:
        url = "https://givee.club/en/event/1508"

    verifier = GiveeBrowserVerifier(FakePage())
    assert asyncio.run(verifier._login_required()) is False

    FakePage.url = "https://givee.club/en/account/auth?event=1508"
    assert asyncio.run(verifier._login_required()) is True


class FakeRow:
    """One Givee task row whose visible state follows a scripted timeline.

    The timeline advances each time the verifier reads the checking marker;
    the first entry is the state before any click and the last one persists.
    States: ``idle`` (check control only), ``checking``, ``verified``
    (verified marker only), ``both`` (verified marker next to a check
    control) and ``empty`` (neither).
    """

    def __init__(
        self,
        timeline: tuple[str, ...] = ("idle",),
        *,
        controls: int = 1,
        auth: bool = False,
        click_error: Exception | None = None,
        poll_error: Exception | None = None,
        read_error: Exception | None = None,
    ) -> None:
        self.state = timeline[0]
        self.timeline = list(timeline)
        self.controls = controls
        self.auth = auth
        self.click_error = click_error
        self.poll_error = poll_error
        self.read_error = read_error
        self.clicks = 0

    def locator(self, selector: str):
        if selector == "*":
            return FakeRowMarkers(self)
        assert selector == VISIBLE_CONTROLS
        return FakeControls(self)

    def shows(self, selector: str) -> bool:
        if self.read_error is not None:
            raise self.read_error
        if self.clicks and self.poll_error is not None:
            raise self.poll_error
        if selector == CHECKING:
            if self.timeline:
                self.state = self.timeline.pop(0)
            return self.state == "checking"
        if selector == SUCCESS:
            return self.state in {"verified", "both"}
        if selector == UNVERIFIED:
            return self.state in {"idle", "checking", "both"}
        assert selector == AUTH
        return self.auth


class FakeRowMarkers:
    def __init__(self, row: FakeRow) -> None:
        self.row = row

    async def evaluate_all(self, script: str, selector: str) -> bool:
        assert "element.matches(selector)" in script
        return self.row.shows(selector)


class FakeControls:
    def __init__(self, row: FakeRow) -> None:
        self.row = row

    async def count(self) -> int:
        return self.row.controls

    @property
    def first(self) -> "FakeControls":
        return self

    async def click(self) -> None:
        self.row.clicks += 1
        if self.row.click_error is not None:
            raise self.row.click_error


class FakeRows:
    def __init__(self, rows: list[FakeRow]) -> None:
        self.rows = rows
        self.selected: list[int] = []

    async def count(self) -> int:
        return len(self.rows)

    def nth(self, index: int) -> FakeRow:
        self.selected.append(index)
        return self.rows[index]


class FakeTable(FakeRows):
    def __init__(self, rows: list[tuple[str, FakeRow]]) -> None:
        super().__init__([row for _, row in rows])
        self.described_rows = rows
        self.filtered: FakeRows | None = None

    def filter(self, *, has_text: str) -> FakeRows:
        self.filtered = FakeRows(
            [
                row
                for description, row in self.described_rows
                if has_text.lower() in description.lower()
            ]
        )
        return self.filtered


class FakePage:
    def __init__(
        self,
        rows: list[tuple[str, FakeRow]],
        url: str = "https://givee.club/en/event/1515",
    ) -> None:
        self.url = url
        self.table = FakeTable(rows)

    def locator(self, selector: str) -> FakeTable:
        assert selector == GiveeBrowserVerifier.TASK_ROW_SELECTOR
        return self.table


def givee_task(
    task_id: str,
    description: str = WISHLIST,
    task_type: str = "STEAM_WISHLIST",
) -> GiveeTask:
    return GiveeTask(
        task_id=task_id,
        type=task_type,
        target="steam_game",
        parameters=(),
        required=True,
        status="DISCOVERED",
        source_description=description,
    )


def wishlist_task(task_id: str, description: str = WISHLIST) -> GiveeTask:
    return givee_task(task_id, description)


def make_verifier(page, **options) -> GiveeBrowserVerifier:
    options.setdefault("checking_grace_ms", 0)
    options.setdefault("poll_ms", 1)
    options.setdefault("settle_ms", 0)
    return GiveeBrowserVerifier(page, **options)


def verify_single(row: FakeRow, **options):
    task = wishlist_task("1515:3")
    verifier = make_verifier(FakePage([(WISHLIST, row)]), **options)
    return asyncio.run(verifier.verify_task(task, (task,)))


def test_verify_task_succeeds_when_givee_marks_the_row_verified() -> None:
    row = FakeRow(("idle", "checking", "checking", "verified"))

    result = verify_single(row)

    assert result.status == "SUCCESS"
    assert result.verified_tasks == 1
    assert result.reason == "verified_after_check"
    assert row.clicks == 1


def test_verify_task_fails_when_check_ends_without_verified_state() -> None:
    row = FakeRow(("idle", "checking", "idle"))

    result = verify_single(row)

    assert result.status == "FAILED"
    assert result.reason == "not_verified_after_check"
    assert "did not show a verified state for task 1515:3" in result.message
    assert row.clicks == 1


def test_verify_task_waits_for_marker_shown_after_checking_ends() -> None:
    row = FakeRow(("idle", "checking", "idle", "idle", "verified"))

    result = verify_single(row, settle_ms=10_000)

    assert result.status == "SUCCESS"
    assert result.reason == "verified_after_check"
    assert row.clicks == 1


def test_verify_task_fails_only_after_the_settle_window() -> None:
    row = FakeRow(("idle", "checking", "idle"))

    started = time.monotonic()
    result = verify_single(row, settle_ms=80, poll_ms=5)

    assert result.reason == "not_verified_after_check"
    assert time.monotonic() - started >= 0.08
    assert row.clicks == 1


@pytest.mark.parametrize(
    ("timeline", "reason"),
    [
        (("idle", "checking", "empty"), "result_unrecognized"),
        (("idle", "checking", "both"), "verification_state_ambiguous"),
    ],
)
def test_verify_task_does_not_guess_an_unclear_row_after_check(
    timeline: tuple[str, ...],
    reason: str,
) -> None:
    row = FakeRow(timeline)

    result = verify_single(row)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == reason
    assert row.clicks == 1


@pytest.mark.parametrize(
    ("controls", "reason"),
    [
        (0, "verification_control_missing"),
        (2, "verification_control_ambiguous"),
    ],
)
def test_verify_task_needs_user_action_without_single_check_control(
    controls: int,
    reason: str,
) -> None:
    row = FakeRow(controls=controls)

    result = verify_single(row)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == reason
    assert row.clicks == 0


@pytest.mark.parametrize(
    ("timeline", "reason"),
    [
        (("idle",), "result_not_shown"),
        (("idle", "checking"), "checking_timeout"),
    ],
)
def test_verify_task_does_not_repeat_check_when_result_is_unknown(
    timeline: tuple[str, ...],
    reason: str,
) -> None:
    row = FakeRow(timeline)

    result = verify_single(row, timeout_ms=30, poll_ms=5)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == reason
    assert "not repeated" in result.message
    assert row.clicks == 1


@pytest.mark.parametrize(
    ("row", "click_sent"),
    [
        (
            FakeRow(click_error=PlaywrightError("net::ERR_INTERNET_DISCONNECTED")),
            "unknown",
        ),
        (
            FakeRow(poll_error=PlaywrightError("Target page has been closed")),
            "yes",
        ),
    ],
)
def test_verify_task_hands_unknown_outcome_after_click_to_user(
    row: FakeRow,
    click_sent: str,
) -> None:
    result = verify_single(row)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "browser_error:Error"
    assert f"check click sent: {click_sent}" in result.message
    assert "not repeated" in result.message
    assert "ERR_INTERNET_DISCONNECTED" not in result.message
    assert row.clicks == 1


def test_verify_task_fails_on_browser_error_before_any_click() -> None:
    row = FakeRow(read_error=PlaywrightError("net::ERR_INTERNET_DISCONNECTED"))

    result = verify_single(row)

    assert result.status == "FAILED"
    assert result.reason == "browser_error:Error"
    assert "check click sent: no" in result.message
    assert "ERR_INTERNET_DISCONNECTED" not in result.message
    assert row.clicks == 0


def test_verify_task_does_not_click_an_already_verified_row() -> None:
    row = FakeRow(("verified",))

    result = verify_single(row)

    assert result.status == "SUCCESS"
    assert result.reason == "already_verified"
    assert row.clicks == 0


def test_verified_marker_next_to_check_control_is_not_success() -> None:
    row = FakeRow(("both",))

    result = verify_single(row)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "verification_state_ambiguous"
    assert row.clicks == 0


def test_repeated_verification_of_a_verified_row_sends_one_check() -> None:
    task = wishlist_task("1515:3")
    row = FakeRow(("idle", "checking", "verified"))
    verifier = make_verifier(FakePage([(WISHLIST, row)]))

    first = asyncio.run(verifier.verify_task(task, (task,)))
    second = asyncio.run(verifier.verify_task(task, (task,)))

    assert (first.reason, second.reason) == ("verified_after_check", "already_verified")
    assert row.clicks == 1


def test_verify_task_waits_for_running_check_instead_of_clicking() -> None:
    row = FakeRow(("checking", "checking", "verified"))

    result = verify_single(row)

    assert result.status == "SUCCESS"
    assert row.clicks == 0


def test_neighbor_verified_row_does_not_verify_current_task() -> None:
    email_row = FakeRow(("verified",))
    wishlist_row = FakeRow(("idle", "checking", "idle"))
    email = givee_task("1515:1", EMAIL, "GIVEE_EMAIL")
    wishlist = wishlist_task("1515:3")
    verifier = make_verifier(FakePage([(EMAIL, email_row), (WISHLIST, wishlist_row)]))

    result = asyncio.run(verifier.verify_task(wishlist, (email, wishlist)))

    assert result.status == "FAILED"
    assert result.reason == "not_verified_after_check"
    assert email_row.clicks == 0
    assert wishlist_row.clicks == 1


def test_verify_task_needs_login_for_anonymous_auth_control() -> None:
    row = FakeRow(auth=True)

    result = verify_single(row)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "givee_login_required"
    assert row.clicks == 0


def test_verify_task_targets_repeated_wishlist_occurrence() -> None:
    first_row = FakeRow(("idle", "checking", "idle"))
    second_row = FakeRow(("idle", "checking", "verified"))
    page = FakePage([(WISHLIST, first_row), (WISHLIST, second_row)])
    first = wishlist_task("1508:5")
    second = wishlist_task("1508:7")
    verifier = make_verifier(page)

    result = asyncio.run(verifier.verify_task(second, (first, second)))

    assert result.status == "SUCCESS"
    assert result.verified_tasks == 1
    assert page.table.filtered is not None
    assert set(page.table.filtered.selected) == {1}
    assert first_row.clicks == 0
    assert second_row.clicks == 1


def test_longer_description_containing_the_task_text_is_not_its_row() -> None:
    longer_row = FakeRow(("verified",))
    own_row = FakeRow(("idle", "checking", "idle"))
    longer = wishlist_task("1515:2", "Wishlist Portal 2 on Steam")
    own = wishlist_task("1515:3", "Wishlist Portal")
    page = FakePage(
        [("Wishlist Portal 2 on Steam", longer_row), ("Wishlist Portal", own_row)]
    )

    result = asyncio.run(make_verifier(page).verify_task(own, (longer, own)))

    assert result.status == "FAILED"
    assert result.reason == "not_verified_after_check"
    assert page.table.filtered is not None
    assert set(page.table.filtered.selected) == {1}
    assert longer_row.clicks == 0
    assert own_row.clicks == 1


def test_collect_action_results_reads_only_nonempty_data_result_values() -> None:
    class FakeResultsLocator:
        async def evaluate_all(self, script: str) -> list[str]:
            assert "data-result" in script
            return ["result-a", "result-b"]

    class FakePage:
        def locator(self, selector: str) -> FakeResultsLocator:
            assert selector == "[data-result]"
            return FakeResultsLocator()

    verifier = GiveeBrowserVerifier(FakePage())
    assert asyncio.run(verifier.collect_action_results()) == [
        "result-a",
        "result-b",
    ]


def test_verify_all_counts_only_rows_checked_in_this_run() -> None:
    page = FakePage(
        [
            (EMAIL, FakeRow(("verified",))),
            ("Steam level", FakeRow(controls=0)),
            (WISHLIST, FakeRow(("idle", "checking", "verified"))),
            ("Follow curator", FakeRow(("idle", "checking", "idle"))),
        ]
    )
    verifier = make_verifier(page)

    result = asyncio.run(verifier.verify_all())

    assert result.status == "FAILED"
    assert result.verified_tasks == 1
    assert result.reason == "not_verified_after_check"
    assert "task 4" in result.message


def test_verify_all_skips_when_no_row_needs_a_check() -> None:
    page = FakePage([(EMAIL, FakeRow(("verified",))), (WISHLIST, FakeRow(controls=0))])

    result = asyncio.run(GiveeBrowserVerifier(page).verify_all())

    assert result.status == "SKIPPED"
    assert result.verified_tasks == 0


def test_verify_all_stops_for_manual_captcha_action() -> None:
    row = FakeRow(("idle", "verified"))
    captcha_result = CaptchaPageResult(
        status="NEEDS_USER_ACTION",
        challenge_type="hcaptcha",
        message="provider is not configured",
    )
    with patch(
        "givee_collector.givee_verification.solve_page_captcha",
        new=AsyncMock(return_value=captcha_result),
    ) as solve:
        result = asyncio.run(
            GiveeBrowserVerifier(
                FakePage([(WISHLIST, row)], url="https://givee.club/en/event/1514"),
                checking_grace_ms=0,
                captcha_provider=object(),
            ).verify_all()
        )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "captcha_requires_user_action"
    assert "CAPTCHA requires configuration or manual action" in result.message
    assert row.clicks == 1
    solve.assert_awaited_once()


def test_unsolved_captcha_after_click_is_handed_to_user() -> None:
    row = FakeRow(("idle", "verified"))
    captcha_result = CaptchaPageResult(
        status="FAILED",
        challenge_type="hcaptcha",
        message="CAPTCHA provider did not return a usable token: ERROR_CAPTCHA_UNSOLVABLE.",
    )
    with patch(
        "givee_collector.givee_verification.solve_page_captcha",
        new=AsyncMock(return_value=captcha_result),
    ):
        result = verify_single(row, captcha_provider=object())

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "captcha_failed"
    assert "not repeated" in result.message
    assert row.clicks == 1
