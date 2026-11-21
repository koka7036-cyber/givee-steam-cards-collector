import asyncio

from givee_collector.captcha import CaptchaResult
from givee_collector.captcha_browser import solve_page_captcha


class _FakeLocator:
    def __init__(self, *, count=0, attrs=None):
        self._count = count
        self._attrs = attrs or {}

    @property
    def first(self):
        return self

    async def count(self):
        return self._count

    async def get_attribute(self, name):
        return self._attrs.get(name)


class _FakePage:
    url = "https://example.invalid/login"

    def __init__(self, selectors):
        self._selectors = selectors

    def locator(self, selector):
        return self._selectors.get(selector, _FakeLocator())

    async def evaluate(self, script, token):
        self.injected_token = token


class _FakeProvider:
    name = "test"

    def solve(self, request):
        return CaptchaResult(
            status="SUCCESS",
            token="synthetic-token",
            provider=self.name,
        )


class _UnconfiguredProvider:
    name = "test"

    def solve(self, request):
        return CaptchaResult(
            status="NOT_CONFIGURED",
            token=None,
            provider=self.name,
            error_code="captcha_api_key_missing",
        )


def test_page_captcha_skips_when_no_supported_widget_is_present():
    page = _FakePage({})
    result = asyncio.run(solve_page_captcha(page, _FakeProvider()))
    assert result.status == "SKIPPED"
    assert result.challenge_type is None


def test_page_captcha_detects_hcaptcha():
    page = _FakePage(
        {
            ".h-captcha[data-sitekey]": _FakeLocator(
                count=1,
                attrs={"data-sitekey": "synthetic-hcaptcha-key"},
            )
        }
    )
    result = asyncio.run(solve_page_captcha(page, _FakeProvider()))
    assert result.status == "SUCCESS"
    assert result.challenge_type == "hcaptcha"


def test_page_captcha_detects_recaptcha_v2():
    page = _FakePage(
        {
            ".h-captcha[data-sitekey]": _FakeLocator(),
            ".g-recaptcha[data-sitekey]": _FakeLocator(
                count=1,
                attrs={"data-sitekey": "synthetic-recaptcha-key"},
            )
        }
    )
    result = asyncio.run(solve_page_captcha(page, _FakeProvider()))
    assert result.status == "SUCCESS"
    assert result.challenge_type == "recaptcha-v2"


def test_page_captcha_reports_missing_runtime_key_without_provider_details():
    page = _FakePage(
        {
            ".h-captcha[data-sitekey]": _FakeLocator(
                count=1,
                attrs={"data-sitekey": "synthetic-hcaptcha-key"},
            )
        }
    )

    result = asyncio.run(solve_page_captcha(page, _UnconfiguredProvider()))

    assert result.status == "NEEDS_USER_ACTION"
    assert result.message == "CAPTCHA_API_KEY missing"
