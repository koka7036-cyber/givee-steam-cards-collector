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

    async def count(self) -> int:
        return self._count

    async def is_visible(self) -> bool:
        return self._visible

    async def get_attribute(self, name: str) -> str | None:
        return self._attribute

    async def fill(self, value: str) -> None:
        self.value = value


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
        if selector == "#h-captcha[data-sitekey]":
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
    assert "hCaptcha widget was not found" in result.message
