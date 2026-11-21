import asyncio

from givee_collector.captcha import CaptchaResult
from givee_collector.givee_reward import GiveeRewardSubmitter


class _FakeLocator:
    def __init__(
        self,
        *,
        count: int = 0,
        visible: bool = False,
        attribute: str | None = None,
    ) -> None:
        self._count = count
        self._visible = visible
        self._attribute = attribute

    @property
    def first(self):
        return self

    async def count(self) -> int:
        return self._count

    async def is_visible(self) -> bool:
        return self._visible

    async def get_attribute(self, name: str) -> str | None:
        return self._attribute

    async def fill(self, value: str) -> None:
        self.value = value

    async def evaluate(self, expression: str, value: str) -> None:
        self.value = value

    async def click(self) -> None:
        self.clicked = True


class _FakePage:
    url = "https://givee.club/en/event/1508"

    def __init__(self, *, form_count: int = 0, captcha_count: int = 0) -> None:
        self.form = _FakeLocator(count=form_count)
        self.captcha = _FakeLocator(
            count=captcha_count,
            attribute="synthetic-site-key",
        )

    def locator(self, selector: str) -> _FakeLocator:
        if selector == "#event-form":
            return self.form
        if selector == ".h-captcha[data-sitekey]":
            return self.captcha
        return _FakeLocator()


class _FakeProvider:
    name = "test"

    def solve(self, request):
        return CaptchaResult(
            status="SUCCESS",
            token="synthetic-token",
            provider=self.name,
        )


def test_reward_submitter_requires_event_form() -> None:
    result = asyncio.run(
        GiveeRewardSubmitter(
            _FakePage(form_count=0),
            _FakeProvider(),
        ).submit(event_id="1508", action_results=["result"])
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.event_id == "1508"
    assert "reward form was not found" in result.message


def test_reward_submitter_requires_hcaptcha_widget() -> None:
    result = asyncio.run(
        GiveeRewardSubmitter(
            _FakePage(form_count=1, captcha_count=0),
            _FakeProvider(),
        ).submit(event_id="1508", action_results=["result"])
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert "CAPTCHA was not solved" in result.message


class _FakeResponse:
    status = 200


class _FakeNavigation:
    def __init__(self) -> None:
        self._response = _FakeResponse()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    @property
    def value(self):
        async def response():
            return self._response

        return response()


class _SubmittingPage(_FakePage):
    def __init__(self) -> None:
        super().__init__(form_count=1, captcha_count=1)
        self.actions = _FakeLocator(count=1)
        self.submit = _FakeLocator(count=1, visible=True)
        self.evaluated = []

    def locator(self, selector: str) -> _FakeLocator:
        if selector == "input[name='actions']":
            return self.actions
        if selector == "#submitEventActions":
            return self.submit
        if selector == ".alert-success, .alert.alert-success":
            return _FakeLocator(count=1, visible=True)
        return super().locator(selector)

    async def evaluate(self, script, token):
        self.evaluated.append(token)

    def expect_navigation(self, **kwargs):
        return _FakeNavigation()


def test_reward_submitter_populates_actions_before_submit() -> None:
    page = _SubmittingPage()

    result = asyncio.run(
        GiveeRewardSubmitter(
            page,
            _FakeProvider(),
        ).submit(event_id="1508", action_results=["result-1", "result-2"])
    )

    assert result.status == "SUCCESS"
    assert page.actions.value == '["result-1", "result-2"]'
    assert page.evaluated == ["synthetic-token"]
