import asyncio
from pathlib import Path

import pytest
from playwright.async_api import async_playwright

from givee_collector.event_analyzer import (
    STEAM_STORE_APP_LINK_SELECTOR,
    STEAMDB_APP_LINK_SELECTOR,
    GiveeEventAnalyzer,
)


class FakeLocator:
    def __init__(self, texts=None, hrefs=None, counts=None):
        self.texts = texts or []
        self.hrefs = hrefs or []
        self.counts = counts

    async def count(self):
        return self.counts if self.counts is not None else max(len(self.texts), len(self.hrefs))

    def nth(self, index):
        return FakeLocator(
            texts=[self.texts[index]] if index < len(self.texts) else [],
            hrefs=[self.hrefs[index]] if index < len(self.hrefs) else [],
            counts=1,
        )

    @property
    def first(self):
        return self.nth(0)

    async def inner_text(self):
        return self.texts[0]

    async def get_attribute(self, name):
        return self.hrefs[0]


class FakePage:
    def __init__(self, title, body, steam_url=None, steamdb_url=None, task_labels=None):
        self._title = title
        self._body = body
        self.url = "https://givee.club/en/event/1515"
        self.steam_url = steam_url
        self.steamdb_url = steamdb_url
        self.task_labels = task_labels or []

    async def title(self):
        return self._title

    def locator(self, selector):
        if selector == STEAM_STORE_APP_LINK_SELECTOR:
            return FakeLocator(
                hrefs=[self.steam_url] if self.steam_url else [],
                counts=1 if self.steam_url else 0,
            )
        if selector == STEAMDB_APP_LINK_SELECTOR:
            return FakeLocator(
                hrefs=[self.steamdb_url] if self.steamdb_url else [],
                counts=1 if self.steamdb_url else 0,
            )
        if selector == "body":
            return FakeLocator(texts=[self._body], counts=1)
        if selector == ".event-actions tr .event-action-label":
            return FakeLocator(texts=self.task_labels)
        raise AssertionError(f"Unexpected selector: {selector}")


def test_analyzer_extracts_promo_steam_game_and_tasks():
    page = FakePage(
        title="3000x S. Chess - Free Steam cd keys giveaway",
        body=(
            "Get a free Steam cdkey\n"
            "Adult players can now get a reward through our instant giveaway.\n"
            "Supports Steam achievements\n"
            "Drops Steam trading cards\n"
            "Over 70% positive reviews\n"
            '3000 Steam cdkeys for "S. Chess"'
        ),
        steam_url="https://store.steampowered.com/app/1948450",
        steamdb_url="https://steamdb.info/app/1948450",
        task_labels=[
            "Confirm account email",
            "Have 1+ profile level on Steam",
            "Wishlist this game on Steam store",
        ],
    )

    result = asyncio.run(
        GiveeEventAnalyzer().analyze(page, event_id="1514")
    )

    assert result.event_type == "PROMO"
    assert result.reward_count == 3000
    assert result.game_title == "S. Chess"
    assert result.steam_app_id == 1948450
    assert result.steam_store_url.endswith("/app/1948450")
    assert result.steamdb_url.endswith("/app/1948450")
    assert result.indicators == (
        "steam_achievements",
        "steam_trading_cards",
        "positive_reviews",
    )
    assert result.tasks == (
        "Confirm account email",
        "Have 1+ profile level on Steam",
        "Wishlist this game on Steam store",
    )


def test_analyzer_preserves_repeated_wishlist_tasks():
    page = FakePage(
        title="3000x Stickman Killing Zombie - Free Steam cd keys giveaway",
        body="3000 Steam cdkeys for \"Stickman Killing Zombie\"",
        steam_url="https://store.steampowered.com/app/2792610",
        task_labels=[
            "Wishlist this game on Steam store",
            "Follow this game on Steam",
            "Wishlist this game on Steam store",
            "Wishlist this game on Steam store",
        ],
    )

    result = asyncio.run(
        GiveeEventAnalyzer().analyze(page, event_id="1508")
    )

    assert result.tasks.count("Wishlist this game on Steam store") == 3
    assert result.tasks == (
        "Wishlist this game on Steam store",
        "Follow this game on Steam",
        "Wishlist this game on Steam store",
        "Wishlist this game on Steam store",
    )


def test_analyzer_extracts_raffle_and_reward_count():
    page = FakePage(
        title="3000x Cinema Tycoon - Free Steam cd keys raffle",
        body=(
            "Enter this raffle to win a free Steam cdkey\n"
            "The raffle pool contains 3000 Steam cdkeys for "
            '"Cinema Tycoon"'
        ),
        steam_url="https://store.steampowered.com/app/5080410",
    )

    result = asyncio.run(
        GiveeEventAnalyzer().analyze(page, event_id="1515")
    )

    assert result.event_type == "RAFFLE"
    assert result.reward_count == 3000
    assert result.game_title == "Cinema Tycoon"
    assert result.steam_app_id == 5080410


# Synthetic offline page: the task row comes before the reward link and links
# straight to its own Steam target, as on the signed-in #1508 page
# (docs/исследования/ИССЛЕДОВАНИЕ-GIVEE.md, 10.21). Real link order: UNKNOWN.
SIGNED_IN_EVENT_PAGE = """<!doctype html>
<html><head><title>3000x Stickman Killing Zombie - Free Steam cd keys giveaway</title></head>
<body>
<div class="event-actions"><table><tbody>
<tr>
  <td class="event-action-icon"><i class="fa fa-steam"></i></td>
  <td class="event-action-label">
    <a href="https://store.steampowered.com/app/4529690/Cowgirl_Milk_Cafe/">Wishlist this game on Steam store</a>
  </td>
  <td class="event-action-buttons"></td>
</tr>
</tbody></table></div>
__REWARD_LINKS__
</body></html>"""


async def _analyze_offline(html: str):
    async with async_playwright() as playwright:
        if not Path(playwright.chromium.executable_path).exists():
            pytest.skip(
                "Playwright Chromium is not installed: "
                "python -m playwright install chromium"
            )
        browser = await playwright.chromium.launch()
        try:
            page = await browser.new_page()
            await page.set_content(html)
            return await GiveeEventAnalyzer().analyze(page, event_id="1508")
        finally:
            await browser.close()


@pytest.mark.parametrize(
    ("reward_links", "expected_app_id", "expected_steamdb_url"),
    [
        (
            '<a href="https://store.steampowered.com/app/2792610/">Stickman Killing Zombie</a>'
            ' <a href="https://steamdb.info/app/2792610/">SteamDB</a>',
            2792610,
            "https://steamdb.info/app/2792610/",
        ),
        ("", None, None),
    ],
    ids=["reward_link_after_task_row", "only_task_row_links"],
)
def test_task_row_store_link_is_not_taken_for_the_reward_game(
    reward_links: str,
    expected_app_id: int | None,
    expected_steamdb_url: str | None,
) -> None:
    # Regression (#65): the first store link of the page was the reward game,
    # so a task row placed before the reward link replaced its AppID.
    result = asyncio.run(
        _analyze_offline(
            SIGNED_IN_EVENT_PAGE.replace("__REWARD_LINKS__", reward_links)
        )
    )

    assert result.steam_app_id == expected_app_id
    assert result.steamdb_url == expected_steamdb_url
    assert result.tasks == ("Wishlist this game on Steam store",)
