"""Offline Chromium checks for the Givee reward form submission.

The event page and the form endpoint are served by ``page.route``; no request
leaves the browser. The DOM is synthetic: it follows the publicly observed
``#event-form`` structure (hidden ``actions`` field and hCaptcha widget inside
the form, ``#submitEventActions`` calling ``form.submit()``), not a captured
authenticated Givee page. The hCaptcha library is not loaded, so the widget
is not rendered.
"""

import asyncio
from pathlib import Path
from urllib.parse import parse_qs

import pytest
from playwright.async_api import async_playwright

from givee_collector.captcha import CaptchaResult
from givee_collector.givee_reward import GiveeRewardSubmitter


EVENT_URL = "https://givee.test/en/event/1515"
ENTER_URL = "https://givee.test/en/event/enter/1515"
FORM_HCAPTCHA = '<div class="h-captcha" id="h-captcha" data-sitekey="synthetic-form-key"></div>'

EVENT_PAGE = """<!doctype html>
<html><body>
<form id="login-form">
  <button class="g-recaptcha" data-sitekey="synthetic-login-key" type="button">Log in</button>
</form>
<form class="form-horizontal" id="event-form" action="/en/event/enter/1515" method="post">
  <input type="hidden" name="actions" value="">
  __FORM_CAPTCHA__
  <button id="submitEventActions" class="btn btn-success btn-sm" type="button">Get cdkey</button>
</form>
<script>
document.getElementById('submitEventActions').addEventListener('click', () => {
  document.getElementById('event-form').submit();
});
</script>
</body></html>"""

# Bootstrap success alert with key-like text: neither proves delivery nor may
# reach the result message.
RESULT_PAGE = (
    '<!doctype html><html><body><div class="alert alert-success">'
    "Synthetic key AAAAA-BBBBB-CCCCC</div></body></html>"
)


class _RecordingProvider:
    name = "test"

    def __init__(self) -> None:
        self.requests = []

    def solve(self, request):
        self.requests.append(request)
        return CaptchaResult(status="SUCCESS", token="synthetic-token", provider=self.name)


async def _submit_reward(form_captcha: str):
    provider = _RecordingProvider()
    posts: list[dict[str, list[str]]] = []

    async def serve_event(route) -> None:
        html = EVENT_PAGE.replace("__FORM_CAPTCHA__", form_captcha)
        await route.fulfill(body=html, content_type="text/html")

    async def serve_enter(route) -> None:
        posts.append(parse_qs(route.request.post_data or ""))
        await route.fulfill(body=RESULT_PAGE, content_type="text/html")

    async with async_playwright() as playwright:
        if not Path(playwright.chromium.executable_path).exists():
            pytest.skip(
                "Playwright Chromium is not installed: "
                "python -m playwright install chromium"
            )
        browser = await playwright.chromium.launch()
        try:
            page = await browser.new_page()
            await page.route(EVENT_URL, serve_event)
            await page.route(ENTER_URL, serve_enter)
            await page.goto(EVENT_URL)
            result = await GiveeRewardSubmitter(page, provider, timeout_ms=5_000).submit(
                event_id="1515",
                action_results=["result-1", "result-2"],
            )
            return result, provider.requests, posts
        finally:
            await browser.close()


def test_form_hcaptcha_token_is_posted_with_the_form_and_success_stays_unconfirmed() -> None:
    result, requests, posts = asyncio.run(_submit_reward(FORM_HCAPTCHA))

    assert [(item.challenge_type, item.site_key, item.page_url) for item in requests] == [
        ("hcaptcha", "synthetic-form-key", EVENT_URL)
    ]
    assert len(posts) == 1
    assert posts[0]["actions"] == ['["result-1", "result-2"]']
    assert posts[0]["h-captcha-response"] == ["synthetic-token"]
    # A visible .alert-success is not proof that the reward was delivered.
    assert (result.status, result.submitted, result.response_status) == (
        "NEEDS_USER_ACTION",
        True,
        200,
    )
    assert "alert-success" in result.message
    assert "AAAAA" not in result.message


def test_form_without_its_hcaptcha_is_not_sent_with_the_sign_in_captcha() -> None:
    result, requests, posts = asyncio.run(_submit_reward(""))

    assert requests == []
    assert posts == []
    assert (result.status, result.submitted) == ("NEEDS_USER_ACTION", False)
