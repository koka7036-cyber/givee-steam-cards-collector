from givee_collector.verification_contract import (
    GiveeRewardFormObservation,
    make_event_checker_observation,
)


def test_event_checker_contract_keeps_observed_current_frontend_shape() -> None:
    observation = make_event_checker_observation("/ru/event/2018")

    assert observation.method == "POST"
    assert observation.form_action == "/ru/event/2018"
    assert observation.form_url() == "https://givee.club/ru/event/2018"
    assert observation.checker_attribute == "data-checker"
    assert observation.checker_value == "true"
    assert observation.csrf_field == "_token"
    assert observation.csrf_present is True
    assert observation.submits_task_datasets is True
    assert "JSON.stringify" in observation.task_data_encoding
    assert "action.dataset" in observation.task_data_encoding


def test_event_checker_contract_rejects_empty_form_action() -> None:
    try:
        make_event_checker_observation(" ")
    except ValueError as exc:
        assert str(exc) == "form_action must not be empty"
    else:
        raise AssertionError("empty form_action must be rejected")


def test_reward_form_contract_keeps_observed_facts() -> None:
    observation = GiveeRewardFormObservation(event_id="1508")

    assert observation.method == "POST"
    assert observation.actions_field == "actions"
    assert observation.has_actions_field is True
    assert observation.captcha_present is True
