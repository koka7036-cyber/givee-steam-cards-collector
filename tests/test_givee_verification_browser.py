"""Offline Chromium checks for row-scoped Givee verification.

The page and the check endpoint are served by ``page.route``; no request
leaves the browser. The DOM is synthetic: it mirrors the observed Givee row
cells and the third-party success marker, not a captured Givee page.
"""

import asyncio
import json
from pathlib import Path

import pytest
from playwright.async_api import async_playwright

from givee_collector.givee_verification import GiveeBrowserVerifier
from givee_collector.task_parser import GiveeTask


EVENT_URL = "https://givee.test/en/event/1515"
CHECK_URL = "https://givee.test/en/event/check"

PAGE_TEMPLATE = """<!doctype html>
<html><head>
<style>.glyphicon { display: inline-block; width: 14px; height: 14px; }</style>
</head><body>
<div class="event-actions"><table><tbody>
<tr>
  <td class="event-action-icon"><i class="fa fa-envelope"></i></td>
  <td class="event-action-label"><a href="#">Verify your email</a></td>
  <td class="event-action-buttons">
    <button type="button" class="btn btn-xs btn-success" data-type="user.email">
      <i class="glyphicon glyphicon-ok"></i></button>
  </td>
</tr>
<tr data-result-holder>
  <td class="event-action-icon"><i class="fa fa-steam"></i></td>
  <td class="event-action-label">
    <a href="https://store.steampowered.com/app/1/?snr=private-query">Wishlist this game on Steam store</a>
  </td>
  <td class="event-action-buttons">
    <button type="button" class="btn btn-xs btn-default" data-type="steam.game.wishlist">
      <i class="glyphicon glyphicon-refresh"></i></button>
  </td>
</tr>
</tbody></table></div>
<button id="submitEventActions" class="btn btn-success btn-sm" type="button">Get cdkey</button>
<script>
window.clicks = {};
const checkingTarget = __CHECKING_TARGET__;
document.querySelectorAll('.event-action-buttons button').forEach(button => {
  button.addEventListener('click', () => {
    const type = button.dataset.type;
    window.clicks[type] = (window.clicks[type] || 0) + 1;
    const row = button.closest('tr');
    const target = checkingTarget === 'button' ? button : button.closest(checkingTarget);
    target.classList.add('event-action-checking');
    const finish = success => setTimeout(() => {
      target.classList.remove('event-action-checking');
      if (success) {
        button.classList.replace('btn-default', 'btn-success');
        row.setAttribute('data-result', 'opaque-result-value');
      }
    }, 300);
    fetch('/en/event/check', {method: 'POST', body: 'type=' + type})
      .then(response => response.json())
      .then(data => finish(data.success === true))
      .catch(() => finish(false));
  });
});
</script>
</body></html>"""

EMAIL_TASK = GiveeTask(
    task_id="1515:1",
    type="GIVEE_EMAIL",
    target="givee_account",
    parameters=(),
    required=True,
    status="DISCOVERED",
    source_description="Verify your email",
)
WISHLIST_TASK = GiveeTask(
    task_id="1515:3",
    type="STEAM_WISHLIST",
    target="steam_game",
    parameters=(),
    required=True,
    status="DISCOVERED",
    source_description="Wishlist this game on Steam store",
)
TASKS = (EMAIL_TASK, WISHLIST_TASK)


async def _with_givee_page(scenario, *, check_succeeds: bool, checking_target: str = "tr"):
    check_requests: list[str] = []
    html = PAGE_TEMPLATE.replace("__CHECKING_TARGET__", json.dumps(checking_target))

    async def serve_event(route) -> None:
        await route.fulfill(body=html, content_type="text/html")

    async def serve_check(route) -> None:
        check_requests.append(route.request.post_data or "")
        if check_succeeds:
            await route.fulfill(json={"success": True})
        else:
            await route.abort("internetdisconnected")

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
            await page.route(CHECK_URL, serve_check)
            await page.goto(EVENT_URL)
            verifier = GiveeBrowserVerifier(page, timeout_ms=3_000, poll_ms=20)
            return await scenario(page, verifier), check_requests
        finally:
            await browser.close()


@pytest.mark.parametrize("checking_target", ["button", "td", "tr", "table"])
def test_network_failure_is_detected_for_any_checking_class_placement(
    checking_target: str,
) -> None:
    async def scenario(page, verifier):
        result = await verifier.verify_task(WISHLIST_TASK, TASKS)
        return result, await page.evaluate("window.clicks")

    (result, clicks), requests = asyncio.run(
        _with_givee_page(
            scenario,
            check_succeeds=False,
            checking_target=checking_target,
        )
    )

    # Missing the checking state would end as result_not_shown after timeout.
    assert result.status == "FAILED"
    assert result.reason == "not_verified_after_check"
    assert clicks == {"steam.game.wishlist": 1}
    assert requests == ["type=steam.game.wishlist"]


def test_successful_row_check_is_not_sent_again_on_rerun() -> None:
    async def scenario(page, verifier):
        first = await verifier.verify_task(WISHLIST_TASK, TASKS)
        second = await verifier.verify_task(WISHLIST_TASK, TASKS)
        return first, second, await page.evaluate("window.clicks")

    (first, second, clicks), requests = asyncio.run(
        _with_givee_page(scenario, check_succeeds=True)
    )

    assert (first.status, first.reason) == ("SUCCESS", "verified_after_check")
    assert (second.status, second.reason) == ("SUCCESS", "already_verified")
    assert clicks == {"steam.game.wishlist": 1}
    assert len(requests) == 1


def test_row_diagnostic_reports_markers_without_text_links_or_results() -> None:
    async def scenario(page, verifier):
        before = await verifier.describe_task_row(WISHLIST_TASK, TASKS)
        await verifier.verify_task(WISHLIST_TASK, TASKS)
        after = await verifier.describe_task_row(WISHLIST_TASK, TASKS)
        return before, after

    (before, after), _ = asyncio.run(_with_givee_page(scenario, check_succeeds=True))

    assert before == (
        "url=givee.test/en/event/1515; row=1/1; "
        "controls=[button.btn.btn-xs.btn-default[data-type=steam.game.wishlist]]; "
        "checking=absent; verified_marker=absent; auth_control=absent; "
        "data_result=absent"
    )
    assert "verified_marker=visible" in after
    assert "data_result=present" in after
    for leaked in ("Wishlist this game", "steampowered", "private-query", "opaque-result"):
        assert leaked not in before + after
