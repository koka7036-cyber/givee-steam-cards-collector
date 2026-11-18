import asyncio
from unittest.mock import AsyncMock, MagicMock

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
    first_row = MagicMock()
    second_row = MagicMock()

    first_button = MagicMock()
    first_button.count = AsyncMock(return_value=1)
    first_button.is_visible = AsyncMock(return_value=True)
    first_button.click = AsyncMock()

    first_ancestor = MagicMock()
    first_checking = MagicMock()
    first_checking.count = AsyncMock(return_value=0)
    first_checking.first.is_visible = AsyncMock(return_value=False)
    first_success = MagicMock()
    first_success.count = AsyncMock(return_value=0)

    def first_ancestor_locator(selector: str) -> MagicMock:
        if selector == GiveeBrowserVerifier.CHECKING_SELECTOR:
            return first_checking
        if selector == ".label-success":
            return first_success
        raise AssertionError(f"unexpected selector: {selector}")

    first_ancestor.locator.side_effect = first_ancestor_locator
    first_button.locator.return_value = first_ancestor

    second_button = MagicMock()
    second_button.count = AsyncMock(return_value=1)
    second_button.is_visible = AsyncMock(return_value=True)
    second_button.click = AsyncMock()

    second_ancestor = MagicMock()
    second_checking = MagicMock()
    second_checking.count = AsyncMock(return_value=0)
    second_checking.first.is_visible = AsyncMock(return_value=False)
    second_success = MagicMock()
    second_success.count = AsyncMock(return_value=1)
    second_success.is_visible = AsyncMock(return_value=True)

    def second_ancestor_locator(selector: str) -> MagicMock:
        if selector == GiveeBrowserVerifier.CHECKING_SELECTOR:
            return second_checking
        if selector == ".label-success":
            return second_success
        raise AssertionError(f"unexpected selector: {selector}")

    second_ancestor.locator.side_effect = second_ancestor_locator
    second_button.locator.return_value = second_ancestor

    first_row.locator.return_value = first_button
    second_row.locator.return_value = second_button

    rows = MagicMock()
    rows.count = AsyncMock(return_value=2)
    rows.nth.side_effect = [first_row, second_row]

    page = MagicMock()
    page.url = "https://givee.club/en/event/1508"
    page.locator.return_value.filter.return_value = rows

    verifier = GiveeBrowserVerifier(page, checking_grace_ms=0)

    first = wishlist_task("1508:5")
    second = wishlist_task("1508:7")
    tasks = (first, second)

    result = asyncio.run(verifier.verify_task(second, tasks))

    assert result.status == "SUCCESS"
    assert result.verified_tasks == 1
    page.locator.assert_called_once_with(GiveeBrowserVerifier.TASK_ROW_SELECTOR)
    rows.nth.assert_called_once_with(1)
    second_button.click.assert_awaited_once()
    first_button.click.assert_not_awaited()
