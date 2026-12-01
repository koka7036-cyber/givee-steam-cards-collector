import asyncio
import sqlite3

import pytest

from givee_collector.captcha import CaptchaResult
from givee_collector.givee_reward import GiveeRewardSubmitter


FORM_HCAPTCHA = "#event-form .h-captcha[data-sitekey]"
FORM_ACTIONS = "#event-form input[name='actions']"
SIGN_IN_RECAPTCHA_V3 = (
    "script[src*='recaptcha/api.js?render='], "
    "script[src*='recaptcha/enterprise.js?render=']"
)


class _FakeLocator:
    def __init__(self, *, count: int = 0, attribute: str | None = None) -> None:
        self._count = count
        self._attribute = attribute
        self.value: str | None = None
        self.clicked = False

    @property
    def first(self):
        return self

    async def count(self) -> int:
        return self._count

    async def get_attribute(self, name: str) -> str | None:
        return self._attribute

    async def evaluate(self, expression: str, value: str) -> None:
        self.value = value

    async def evaluate_all(self, expression: str) -> list[str]:
        return []

    async def click(self) -> None:
        self.clicked = True


class _FakeResponse:
    status = 200


class _FakeNavigation:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    @property
    def value(self):
        async def response():
            return _FakeResponse()

        return response()


class _FakePage:
    url = "https://givee.test/en/event/1508"
    token_placed = True

    def __init__(self, **overrides: _FakeLocator) -> None:
        self.selectors = {
            "#event-form": _FakeLocator(count=1),
            FORM_HCAPTCHA: _FakeLocator(count=1, attribute="synthetic-form-key"),
            FORM_ACTIONS: _FakeLocator(count=1),
            "#submitEventActions": _FakeLocator(count=1),
        }
        self.selectors.update(overrides)

    def locator(self, selector: str) -> _FakeLocator:
        return self.selectors.get(selector, _FakeLocator())

    async def evaluate(self, script, argument) -> bool:
        # The token script reports whether its container form was on the page.
        return self.token_placed

    def expect_navigation(self, **kwargs):
        return _FakeNavigation()


class _RecordingProvider:
    name = "test"

    def __init__(self, result: CaptchaResult | None = None) -> None:
        self.requests = []
        self._result = result or CaptchaResult(
            status="SUCCESS",
            token="synthetic-token",
            provider=self.name,
        )

    def solve(self, request):
        self.requests.append(request)
        return self._result


def _submit(page: _FakePage, provider: _RecordingProvider, **kwargs):
    return asyncio.run(
        GiveeRewardSubmitter(page, provider).submit(
            event_id="1508", action_results=["result-1", "result-2"], **kwargs
        )
    )


def test_reward_submitter_requires_event_form() -> None:
    provider = _RecordingProvider()

    result = _submit(_FakePage(**{"#event-form": _FakeLocator()}), provider)

    assert (result.status, result.submitted) == ("NEEDS_USER_ACTION", False)
    assert "reward form was not found" in result.message
    assert provider.requests == []


@pytest.mark.parametrize(
    "captcha_outside_the_form",
    [
        # The account sign-in reCAPTCHA v3 is not the reward form's challenge.
        {SIGN_IN_RECAPTCHA_V3: _FakeLocator(
            count=1,
            attribute="https://www.google.com/recaptcha/api.js?render=synthetic-login-key",
        )},
        {".g-recaptcha[data-sitekey]": _FakeLocator(count=1, attribute="synthetic-login-key")},
        {".h-captcha[data-sitekey]": _FakeLocator(count=1, attribute="synthetic-other-key")},
    ],
)
def test_captcha_outside_the_reward_form_is_never_solved(
    captcha_outside_the_form: dict[str, _FakeLocator],
) -> None:
    page = _FakePage(**{FORM_HCAPTCHA: _FakeLocator()}, **captcha_outside_the_form)
    provider = _RecordingProvider()

    result = _submit(page, provider)

    assert (result.status, result.submitted) == ("NEEDS_USER_ACTION", False)
    assert provider.requests == []
    assert page.selectors["#submitEventActions"].clicked is False


def test_ambiguous_reward_form_hcaptcha_is_not_solved() -> None:
    page = _FakePage(**{FORM_HCAPTCHA: _FakeLocator(count=2, attribute="synthetic-form-key")})
    provider = _RecordingProvider()

    result = _submit(page, provider)

    assert (result.status, result.submitted) == ("NEEDS_USER_ACTION", False)
    assert provider.requests == []


def test_missing_captcha_api_key_needs_user_action() -> None:
    provider = _RecordingProvider(
        CaptchaResult(
            status="NOT_CONFIGURED",
            token=None,
            provider="test",
            error_code="captcha_api_key_missing",
        )
    )
    page = _FakePage()

    result = _submit(page, provider)

    # Previously FAILED: the helper reports a missing key as NEEDS_USER_ACTION.
    assert (result.status, result.submitted) == ("NEEDS_USER_ACTION", False)
    assert "CAPTCHA_API_KEY missing" in result.message
    assert page.selectors["#submitEventActions"].clicked is False


def test_reward_form_is_submitted_after_the_hook_and_not_reported_as_success() -> None:
    page = _FakePage()
    provider = _RecordingProvider()
    state_at_hook = []

    def before_submit() -> None:
        state_at_hook.append(
            (
                page.selectors[FORM_ACTIONS].value,
                page.selectors["#submitEventActions"].clicked,
            )
        )

    result = _submit(page, provider, before_submit=before_submit)

    assert [(item.challenge_type, item.site_key) for item in provider.requests] == [
        ("hcaptcha", "synthetic-form-key")
    ]
    assert state_at_hook == [('["result-1", "result-2"]', False)]
    assert page.selectors["#submitEventActions"].clicked is True
    assert (result.status, result.submitted, result.response_status) == (
        "NEEDS_USER_ACTION",
        True,
        200,
    )
    assert "not confirmed" in result.message


def test_failing_hook_keeps_the_reward_form_unsent() -> None:
    page = _FakePage()

    def history_locked() -> None:
        raise sqlite3.OperationalError("database is locked")

    with pytest.raises(sqlite3.OperationalError):
        _submit(page, _RecordingProvider(), before_submit=history_locked)

    assert page.selectors["#submitEventActions"].clicked is False


def test_reward_form_gone_after_the_captcha_solve_is_not_submitted() -> None:
    # The form may be re-rendered while the provider works (up to minutes).
    page = _FakePage()
    page.token_placed = False
    provider = _RecordingProvider()

    result = _submit(page, provider)

    assert len(provider.requests) == 1
    assert (result.status, result.submitted) == ("NEEDS_USER_ACTION", False)
    assert "no longer on the page" in result.message
    assert page.selectors["#submitEventActions"].clicked is False
