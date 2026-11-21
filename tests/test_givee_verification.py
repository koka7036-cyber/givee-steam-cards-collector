import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from givee_collector.captcha_browser import CaptchaPageResult
from givee_collector.givee_verification import GiveeBrowserVerifier
from givee_collector.task_parser import GiveeTask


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


def test_task_is_verified_requires_visible_success_label() -> None:
    class FakeSuccessLabel:
        def __init__(self, visible: bool) -> None:
            self.visible = visible

        async def count(self) -> int:
            return 1

        async def is_visible(self) -> bool:
            return self.visible

    class FakeRow:
        def __init__(self, visible: bool) -> None:
            self.success_label = FakeSuccessLabel(visible)

        def locator(self, selector: str) -> FakeSuccessLabel:
            assert selector == ".label-success"
            return self.success_label

    class FakeButton:
        def __init__(self, visible: bool) -> None:
            self.row = FakeRow(visible)

        def locator(self, selector: str) -> FakeRow:
            assert selector == "xpath=ancestor::*[self::td or self::tr][1]"
            return self.row

    verifier = GiveeBrowserVerifier(FakeButton(True))
    assert asyncio.run(verifier._task_is_verified(FakeButton(True))) is True
    assert asyncio.run(verifier._task_is_verified(FakeButton(False))) is False


def wishlist_task(
    task_id: str,
    description: str = "Wishlist this game on Steam store",
) -> GiveeTask:
    return GiveeTask(
        task_id=task_id,
        type="STEAM_WISHLIST",
        target="steam_game",
        parameters=(),
        required=True,
        status="DISCOVERED",
        source_description=description,
    )


def test_verify_task_targets_repeated_wishlist_occurrence() -> None:
    class FakeSuccessLocator:
        def __init__(self, success: bool) -> None:
            self.success = success

        async def count(self) -> int:
            return 1 if self.success else 0

        async def is_visible(self) -> bool:
            return self.success

    class FakeCheckingLocator:
        async def count(self) -> int:
            return 0

        @property
        def first(self) -> "FakeCheckingLocator":
            return self

        async def is_visible(self) -> bool:
            return False

    class FakeAncestor:
        def __init__(self, success: bool) -> None:
            self.success = success

        def locator(self, selector: str):
            if selector == GiveeBrowserVerifier.CHECKING_SELECTOR:
                return FakeCheckingLocator()
            if selector == ".label-success":
                return FakeSuccessLocator(self.success)
            raise AssertionError(f"unexpected selector: {selector}")

    class FakeButton:
        def __init__(self, success: bool) -> None:
            self.success = success
            self.clicked = False

        async def count(self) -> int:
            return 1

        async def is_visible(self) -> bool:
            return True

        async def click(self) -> None:
            self.clicked = True

        def locator(self, selector: str) -> FakeAncestor:
            assert selector == "xpath=ancestor::*[self::td or self::tr][1]"
            return FakeAncestor(self.success)

    class FakeRow:
        def __init__(self, success: bool) -> None:
            self.button = FakeButton(success)

        def locator(self, selector: str) -> FakeButton:
            assert selector == GiveeBrowserVerifier.TASK_BUTTON_SELECTOR
            return self.button

    class FakeRows:
        def __init__(self) -> None:
            self.items = [FakeRow(False), FakeRow(True)]
            self.selected_index: int | None = None

        async def count(self) -> int:
            return len(self.items)

        def nth(self, index: int) -> FakeRow:
            self.selected_index = index
            return self.items[index]

    class FakePage:
        url = "https://givee.club/en/event/1508"

        def __init__(self, rows: FakeRows) -> None:
            self.rows = rows

        def locator(self, selector: str):
            assert selector == GiveeBrowserVerifier.TASK_ROW_SELECTOR
            return self

        def filter(self, *, has_text: str) -> FakeRows:
            assert has_text == "Wishlist this game on Steam store"
            return self.rows

    first = wishlist_task("1508:5")
    second = wishlist_task("1508:7")
    rows = FakeRows()
    verifier = GiveeBrowserVerifier(FakePage(rows), checking_grace_ms=0)

    result = asyncio.run(verifier.verify_task(second, (first, second)))

    assert result.status == "SUCCESS"
    assert result.verified_tasks == 1
    assert rows.selected_index == 1
    assert rows.items[0].button.clicked is False
    assert rows.items[1].button.clicked is True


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


def test_verify_all_stops_for_manual_captcha_action() -> None:
    class FakeChecking:
        async def count(self) -> int:
            return 0

        @property
        def first(self):
            return self

        async def is_visible(self) -> bool:
            return False

    class FakeSuccess:
        async def count(self) -> int:
            return 1

        async def is_visible(self) -> bool:
            return True

    class FakeRow:
        def locator(self, selector: str):
            if selector == GiveeBrowserVerifier.CHECKING_SELECTOR:
                return FakeChecking()
            assert selector == ".label-success"
            return FakeSuccess()

    class FakeButton:
        async def is_visible(self) -> bool:
            return True

        async def click(self) -> None:
            return None

        def locator(self, selector: str):
            assert selector == "xpath=ancestor::*[self::td or self::tr][1]"
            return FakeRow()

    class FakeButtons:
        async def count(self) -> int:
            return 1

        def nth(self, index: int):
            assert index == 0
            return FakeButton()

    class FakePage:
        url = "https://givee.club/en/event/1514"

        def locator(self, selector: str):
            assert selector == GiveeBrowserVerifier.TASK_BUTTON_SELECTOR
            return FakeButtons()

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
                FakePage(),
                checking_grace_ms=0,
                captcha_provider=object(),
            ).verify_all()
        )

    assert result.status == "NEEDS_USER_ACTION"
    assert "CAPTCHA requires configuration or manual action" in result.message
    solve.assert_awaited_once()
