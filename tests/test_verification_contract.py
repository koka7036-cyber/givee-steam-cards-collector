from givee_collector.verification_contract import (
    GiveeRewardFormObservation,
    make_verification_observation,
)


def test_verification_contract_keeps_observed_frontend_exchange_shape() -> None:
    observation = make_verification_observation("abc123")

    assert observation.method == "POST"
    assert observation.check_path == "/action/check/abc123"
    assert observation.check_url() == "https://givee.club/action/check/abc123"
    assert observation.request_data_source == "action"
    assert observation.request_data_type == "form/object"
    assert observation.response_data_type == "json"
    assert observation.pending_status == "pending"
    assert observation.success_field == "success"
    assert observation.result_field == "result"
    assert observation.result_attribute == "data-result"


def test_verification_contract_rejects_empty_action_id() -> None:
    try:
        make_verification_observation(" ")
    except ValueError as exc:
        assert str(exc) == "action_id must not be empty"
    else:
        raise AssertionError("empty action_id must be rejected")


def test_reward_form_contract_keeps_observed_facts() -> None:
    observation = GiveeRewardFormObservation(event_id="1508")

    assert observation.method == "POST"
    assert observation.path == "/en/event/enter/1508"
    assert observation.actions_field == "actions"
    assert observation.has_actions_field is True
    assert observation.captcha_present is True
