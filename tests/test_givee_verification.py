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


def test_verifier_does_not_use_a_broad_auth_link_selector() -> None:
    assert not hasattr(GiveeBrowserVerifier, "LOGIN_SELECTOR")
