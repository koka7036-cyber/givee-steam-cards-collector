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
<style>
.glyphicon { display: inline-block; width: 14px; height: 14px; }
.invisible { visibility: hidden; }
</style>
</head><body>
<h1><a href="https://store.steampowered.com/app/5080410/">Reward game</a></h1>
<div class="event-actions"><table><tbody>
<tr>
  <td class="event-action-icon"><i class="fa fa-envelope"></i></td>
  <td class="event-action-label"><a href="#">Verify your email</a></td>
  <td class="event-action-buttons">
    <button type="button" class="btn btn-xs btn-success" data-type="user.email">
      <i class="glyphicon glyphicon-ok"></i></button>
  </td>
</tr>
__EXTRA_ROWS__
<tr data-result-holder>
  <td class="event-action-icon"><i class="fa fa-steam"></i></td>
  <td class="event-action-label">
    <a href="https://store.steampowered.com/app/1/?snr=private-query">Wishlist this game on Steam store</a>
  </td>
  <td class="event-action-buttons">
    __EXTRA_BUTTONS__
    <button type="button" class="btn btn-xs btn-default" data-type="steam.game.wishlist">
      <i class="glyphicon glyphicon-refresh"></i></button>
  </td>
</tr>
</tbody></table></div>
<button id="submitEventActions" class="btn btn-success btn-sm" type="button">Get cdkey</button>
<script>
window.clicks = {};
const checkingTarget = __CHECKING_TARGET__;
const restyleDelayMs = __RESTYLE_DELAY_MS__;
document.querySelectorAll('.event-action-buttons button').forEach(button => {
  button.addEventListener('click', () => {
    const type = button.dataset.type;
    window.clicks[type] = (window.clicks[type] || 0) + 1;
    const row = button.closest('tr');
    const target = checkingTarget === 'button' ? button : button.closest(checkingTarget);
    target.classList.add('event-action-checking');
    const restyle = () => {
      button.classList.replace('btn-default', 'btn-success');
      row.setAttribute('data-result', 'opaque-result-value');
    };
    const finish = success => setTimeout(() => {
      target.classList.remove('event-action-checking');
      if (success && restyleDelayMs > 0) setTimeout(restyle, restyleDelayMs);
      else if (success) restyle();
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


async def _with_givee_page(
    scenario,
    *,
    check_succeeds: bool,
    checking_target: str = "tr",
    extra_rows: str = "",
    extra_buttons: str = "",
    restyle_delay_ms: int = 0,
    settle_ms: int = 300,
):
    check_requests: list[str] = []
    html = (
        PAGE_TEMPLATE.replace("__CHECKING_TARGET__", json.dumps(checking_target))
        .replace("__RESTYLE_DELAY_MS__", str(restyle_delay_ms))
        .replace("__EXTRA_ROWS__", extra_rows)
        .replace("__EXTRA_BUTTONS__", extra_buttons)
    )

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
            verifier = GiveeBrowserVerifier(
                page, timeout_ms=3_000, poll_ms=20, settle_ms=settle_ms
            )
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
        "label_links=[steam_app]; "
        "checking=absent; verified_marker=absent; unverified_control=visible; "
        "auth_control=absent; data_result=absent"
    )
    assert "verified_marker=visible" in after
    assert "unverified_control=absent" in after
    assert "data_result=present" in after
    for leaked in ("Wishlist this game", "steampowered", "private-query", "opaque-result"):
        assert leaked not in before + after


def _verify_wishlist(tasks=TASKS):
    async def scenario(page, verifier):
        result = await verifier.verify_task(WISHLIST_TASK, tasks)
        return result, await page.evaluate("window.clicks")

    return scenario


def test_hidden_success_marker_is_not_taken_as_verified() -> None:
    (result, clicks), requests = asyncio.run(
        _with_givee_page(
            _verify_wishlist(),
            check_succeeds=False,
            extra_buttons=(
                '<a class="btn btn-xs btn-success invisible" href="#">'
                '<i class="glyphicon glyphicon-ok"></i></a>'
            ),
        )
    )

    assert (result.status, result.reason) == ("FAILED", "not_verified_after_check")
    assert clicks == {"steam.game.wishlist": 1}
    assert len(requests) == 1


def test_success_styled_link_next_to_check_control_is_ambiguous() -> None:
    (result, clicks), requests = asyncio.run(
        _with_givee_page(
            _verify_wishlist(),
            check_succeeds=True,
            extra_buttons=(
                '<a class="btn btn-xs btn-success" '
                'href="https://store.steampowered.com/app/1/">Open</a>'
            ),
        )
    )

    assert (result.status, result.reason) == (
        "NEEDS_USER_ACTION",
        "verification_state_ambiguous",
    )
    assert clicks == {}
    assert requests == []


def test_marker_restyled_after_checking_ends_is_verified() -> None:
    (result, clicks), requests = asyncio.run(
        _with_givee_page(
            _verify_wishlist(),
            check_succeeds=True,
            restyle_delay_ms=400,
            settle_ms=1_500,
        )
    )

    assert (result.status, result.reason) == ("SUCCESS", "verified_after_check")
    assert clicks == {"steam.game.wishlist": 1}
    assert len(requests) == 1


def test_verified_row_containing_the_task_text_is_not_the_task_row() -> None:
    longer = GiveeTask(
        task_id="1515:2",
        type="STEAM_WISHLIST",
        target="steam_game",
        parameters=(),
        required=True,
        status="DISCOVERED",
        source_description="Also wishlist this game on Steam store and follow the developer",
    )
    extra_row = """<tr>
  <td class="event-action-icon"><i class="fa fa-steam"></i></td>
  <td class="event-action-label"><a href="#">Also wishlist this game on Steam store and follow the developer</a></td>
  <td class="event-action-buttons">
    <button type="button" class="btn btn-xs btn-success" data-type="steam.game.bundle">
      <i class="glyphicon glyphicon-ok"></i></button>
  </td>
</tr>"""

    (result, clicks), requests = asyncio.run(
        _with_givee_page(
            _verify_wishlist((EMAIL_TASK, longer, WISHLIST_TASK)),
            check_succeeds=False,
            extra_rows=extra_row,
        )
    )

    assert (result.status, result.reason) == ("FAILED", "not_verified_after_check")
    assert clicks == {"steam.game.wishlist": 1}
    assert len(requests) == 1


def _wishlist_row(label_html: str) -> str:
    return f"""<tr>
  <td class="event-action-icon"><i class="fa fa-steam"></i></td>
  <td class="event-action-label">{label_html}</td>
  <td class="event-action-buttons">
    <button type="button" class="btn btn-xs btn-default" data-type="steam.game.wishlist">
      <i class="glyphicon glyphicon-refresh"></i></button>
  </td>
</tr>"""


def _read_targets(*tasks_to_read: GiveeTask, tasks: tuple[GiveeTask, ...]):
    async def scenario(page, verifier):
        targets = [await verifier.steam_app_target(task, tasks) for task in tasks_to_read]
        diagnostics = [
            await verifier.describe_task_row(task, tasks) for task in tasks_to_read
        ]
        return targets, diagnostics, await page.evaluate("window.clicks"), page.url

    return scenario


def test_wishlist_target_is_read_from_each_task_row_not_the_reward_link() -> None:
    # Regression: every Wishlist task targeted the first Steam store link of
    # the page, i.e. the reward game (5080410 here).
    attribute_row = GiveeTask(
        task_id="1515:2",
        type="STEAM_WISHLIST",
        target="steam_game",
        parameters=(),
        required=True,
        status="DISCOVERED",
        source_description="Wishlist this game on Steam store",
    )
    tasks = (EMAIL_TASK, attribute_row, WISHLIST_TASK)

    (targets, diagnostics, clicks, url), requests = asyncio.run(
        _with_givee_page(
            _read_targets(attribute_row, WISHLIST_TASK, tasks=tasks),
            check_succeeds=True,
            extra_rows=_wishlist_row(
                '<a href="#" class="pseudo" data-steam-wishlist-appid="4529690">'
                "Wishlist this game on Steam store</a>"
            ),
        )
    )

    assert [(item.app_id, item.reason) for item in targets] == [
        (4529690, "resolved"),
        (1, "resolved"),
    ]
    assert "label_links=[appid_attr+pseudo]" in diagnostics[0]
    assert "label_links=[steam_app]" in diagnostics[1]
    assert (clicks, requests, url) == ({}, [], EVENT_URL)


@pytest.mark.parametrize(
    ("label_html", "expected_reason", "expected_links"),
    [
        (
            '<a href="https://givee.test/en/go/private-token">Wishlist the sponsor game</a>',
            "target_link_unrecognized",
            "[other:givee.test]",
        ),
        (
            '<a href="https://store.steampowered.com.evil.test/app/10/">'
            "Wishlist the sponsor game</a>",
            "target_link_unrecognized",
            "[other:store.steampowered.com.evil.test]",
        ),
        (
            '<a href="#" data-steam-wishlist-appid="10abc">Wishlist the sponsor game</a>',
            "target_link_unrecognized",
            "[appid_attr_invalid+pseudo]",
        ),
        (
            '<a href="https://store.steampowered.com/app/10/">Wishlist the sponsor game</a>'
            ' <a href="#" data-steam-wishlist-appid="20">and this</a>',
            "target_ambiguous",
            "[steam_app, appid_attr+pseudo]",
        ),
        (
            '<a href="https://store.steampowered.com/app/10/">Wishlist the sponsor game</a>'
            ' <a href="/en/go/private-token">here</a>',
            "target_ambiguous",
            "[steam_app, other:relative]",
        ),
        ("Wishlist the sponsor game", "target_not_found", "[]"),
    ],
)
def test_wishlist_target_that_cannot_be_read_is_not_guessed_or_followed(
    label_html: str,
    expected_reason: str,
    expected_links: str,
) -> None:
    sponsor = GiveeTask(
        task_id="1515:2",
        type="STEAM_WISHLIST",
        target="steam_game",
        parameters=(),
        required=True,
        status="DISCOVERED",
        source_description="Wishlist the sponsor game",
    )
    tasks = (EMAIL_TASK, sponsor, WISHLIST_TASK)

    (targets, diagnostics, clicks, url), requests = asyncio.run(
        _with_givee_page(
            _read_targets(sponsor, tasks=tasks),
            check_succeeds=True,
            extra_rows=_wishlist_row(label_html),
        )
    )

    assert (targets[0].app_id, targets[0].reason) == (None, expected_reason)
    assert f"label_links={expected_links};" in diagnostics[0]
    assert "private-token" not in diagnostics[0]
    assert (clicks, requests, url) == ({}, [], EVENT_URL)
