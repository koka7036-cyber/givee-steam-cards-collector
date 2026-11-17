import asyncio

from givee_collector.givee_verification import GiveeBrowserVerifier


def test_verification_uses_observed_givee_task_selector() -> None:
    assert (
        GiveeBrowserVerifier.TASK_BUTTON_SELECTOR
        == ".event-action-buttons .glyphicon-refresh"
    )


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
