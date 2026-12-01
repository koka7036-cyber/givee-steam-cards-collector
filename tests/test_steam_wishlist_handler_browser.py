"""Offline Chromium checks for the Steam Store wishlist control.

The store page and ``/api/addtowishlist`` are served by ``page.route``; no
request leaves the browser. The DOM is synthetic: it follows the signed-in
app page structure and the ``AddToWishlist`` behaviour recorded in
``docs/исследования/STEAM-WISHLIST-DOM-2026-12-01.md``, not a captured page.
The wishlist area is a block element wider than its link (Steam's real width
is UNKNOWN), the layout in which a click on the area's centre misses the link.
"""

import asyncio
from pathlib import Path

import pytest
from playwright.async_api import async_playwright

from givee_collector.steam_wishlist_handler import (
    SteamWishlistHandler,
    SteamWishlistTaskContext,
)
from givee_collector.task_parser import GiveeTask


APP_ID = 5080410
STORE_URL = f"https://store.steampowered.test/app/{APP_ID}/"
API_URL = "https://store.steampowered.test/api/addtowishlist"

WISHLIST_LINK = (
    "<a class=\"btnv6_blue_hoverfade btn_medium add_to_wishlist\" "
    "href=\"javascript:AddToWishlist( {app_id}, 'add_to_wishlist_area', "
    "'add_to_wishlist_area_success', 'add_to_wishlist_area_fail', "
    "'1_5_9__407', 'add_to_wishlist_area2' );\"><span>Add to your wishlist"
    "</span></a>"
)

PAGE_TEMPLATE = """<!doctype html>
<html><head>
<style>
body { margin: 0; }
#add_to_wishlist_area { display: block; width: 600px; height: 40px; }
.add_to_wishlist { display: inline-block; width: 120px; height: 40px; }
</style>
</head><body>
<div id="global_action_menu"><button id="account_pulldown">account</button></div>
<div id="queueActionsCtn" class="queue_actions_ctn">
  __WISHLIST_AREA__
  <div id="add_to_wishlist_area_success" style="display: __SUCCESS_DISPLAY__;">
    <a href="javascript:RemoveFromWishlist( __APP_ID__ );">On Wishlist</a>
  </div>
  <div id="add_to_wishlist_area_fail" style="display: none;"><b>Oops</b></div>
</div>
__EXTRA__
<script>
function AddToWishlist(appid, divToHide, divToShowSuccess, divToShowError) {
  fetch('/api/addtowishlist', {method: 'POST', body: 'appid=' + appid})
    .then(response => response.json())
    .then(data => {
      document.getElementById(divToHide).style.display = 'none';
      const shown = data.success ? divToShowSuccess : divToShowError;
      document.getElementById(shown).style.display = 'block';
    })
    .catch(() => {
      document.getElementById(divToShowError).style.display = 'block';
    });
}
</script>
</body></html>"""

WISHLIST_TASK = GiveeTask(
    task_id="1515:3",
    type="STEAM_WISHLIST",
    target="steam_game",
    parameters=(),
    required=True,
    status="DISCOVERED",
    source_description="Wishlist this game on Steam store",
)


def _store_page(*, wishlisted: bool, with_area: bool, extra: str) -> str:
    area = ""
    if with_area:
        display = "none" if wishlisted else "block"
        link = WISHLIST_LINK.format(app_id=APP_ID)
        area = f'<div id="add_to_wishlist_area" style="display: {display};">{link}</div>'
    return (
        PAGE_TEMPLATE.replace("__WISHLIST_AREA__", area)
        .replace("__SUCCESS_DISPLAY__", "block" if wishlisted else "none")
        .replace("__APP_ID__", str(APP_ID))
        .replace("__EXTRA__", extra)
    )


async def _run_handler(
    *,
    runs: int = 1,
    api_response: str = "success",
    with_area: bool = True,
    extra: str = "",
):
    api_requests: list[str] = []

    async def serve_store(route) -> None:
        # Like Steam, the server renders the page from the stored wishlist.
        html = _store_page(
            wishlisted=api_response == "success" and bool(api_requests),
            with_area=with_area,
            extra=extra,
        )
        await route.fulfill(body=html, content_type="text/html")

    async def serve_api(route) -> None:
        api_requests.append(route.request.post_data or "")
        if api_response == "network_error":
            await route.abort("internetdisconnected")
        else:
            await route.fulfill(json={"success": api_response == "success"})

    async with async_playwright() as playwright:
        if not Path(playwright.chromium.executable_path).exists():
            pytest.skip(
                "Playwright Chromium is not installed: "
                "python -m playwright install chromium"
            )
        browser = await playwright.chromium.launch()
        try:
            page = await browser.new_page()
            await page.route(STORE_URL, serve_store)
            await page.route(API_URL, serve_api)
            handler = SteamWishlistHandler(result_timeout_ms=2_000, poll_ms=20)
            context = SteamWishlistTaskContext(app_id=APP_ID, store_url=STORE_URL)
            results = [
                await handler.execute(WISHLIST_TASK, page, context)
                for _ in range(runs)
            ]
            return results, api_requests
        finally:
            await browser.close()


def test_click_reaches_wishlist_link_and_rerun_does_not_repeat_it() -> None:
    (first, rerun), requests = asyncio.run(_run_handler(runs=2))

    # A click on the wide area's centre would miss the link and time out.
    assert (first.status, first.reason) == ("SUCCESS", "added_to_wishlist")
    assert (rerun.status, rerun.reason) == ("SUCCESS", "already_on_wishlist")
    assert requests == [f"appid={APP_ID}"]


@pytest.mark.parametrize("api_response", ["rejected", "network_error"])
def test_steam_wishlist_failure_is_not_reported_as_success(
    api_response: str,
) -> None:
    (result,), requests = asyncio.run(_run_handler(api_response=api_response))

    assert result.status == "FAILED"
    assert result.reason == "steam_rejected_wishlist_action"
    assert requests == [f"appid={APP_ID}"]


def test_add_to_wishlist_links_outside_the_area_are_never_clicked() -> None:
    # Two such links made Playwright's strict is_visible() raise, and either
    # could belong to another app.
    other_links = "".join(
        f"<p>{WISHLIST_LINK.format(app_id=app_id)}</p>" for app_id in (10, 20)
    )

    (result,), requests = asyncio.run(
        _run_handler(with_area=False, extra=other_links)
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "wishlist_control_not_available"
    assert requests == []
