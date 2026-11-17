from givee_collector.verification_contract import (
    make_frontend_asset_observation,
    make_verification_endpoint_observation,
)


def test_verification_endpoint_observation_preserves_only_live_observations() -> None:
    observation = make_verification_endpoint_observation()

    assert observation.method == "POST"
    assert observation.check_path == "/ru/event/check"
    assert observation.action_submit_path == "/ru/event/submit/event_action"
    assert observation.claim_reward_path == "/ru/event/claim_reward"
    assert observation.request_body == "UNKNOWN"
    assert observation.response_schema == "UNKNOWN"
    assert observation.claim_captcha_present is True
    assert observation.transport_contract_is_complete is False


def test_frontend_asset_observation_records_current_browser_resources() -> None:
    observation = make_frontend_asset_observation()

    assert observation.has_loaded_checker_assets is True
    assert "/assets/js/pages/checker.js" in observation.loaded_assets
    assert observation.direct_fetch_status == "checker.js direct fetch returned 404"
