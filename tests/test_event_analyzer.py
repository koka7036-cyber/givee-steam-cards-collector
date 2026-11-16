import asyncio

from givee_collector.event_analyzer import GiveeEventAnalyzer
from givee_collector.givee_client import GiveeEvent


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
    def __init__(self, title, body, steam_url=None, steamdb_url=None, task_rows=None):
        self._title = title
        self._body = body
        self.url = "https://givee.club/en/event/1515"
        self.steam_url = steam_url
        self.steamdb_url = steamdb_url
        self.task_rows = task_rows or []

    async def title(self):
        return self._title

    def locator(self, selector):
        if selector == 'a[href*="store.steampowered.com/app/"]':
            return FakeLocator(hrefs=[self.steam_url] if self.steam_url else [], counts=1 if self.steam_url else 0)
        if selector == 'a[href*="steamdb.info/app/"]':
            return FakeLocator(hrefs=[self.steamdb_url] if self.steamdb_url else [], counts=1 if self.steamdb_url else 0)
        if selector == "body":
            return FakeLocator(texts=[self._body], counts=1)
        if selector == "table tr":
            rows = []
            for row in self.task_rows:
                rows.append(FakeLocator(texts=row, counts=3))
            return FakeRowsLocator(rows)
        raise AssertionError(f"Unexpected selector: {selector}")


class FakeRowsLocator:
    def __init__(self, rows):
        self.rows = rows

    async def count(self):
        return len(self.rows)

    def nth(self, index):
        return FakeRowLocator(self.rows[index])


class FakeRowLocator:
    def __init__(self, cells):
        self.cells = cells

    def locator(self, selector):
        assert selector == "td"
        return FakeCellsLocator(self.cells)


class FakeCellsLocator:
    def __init__(self, cells):
        self.cells = cells

    async def count(self):
        return len(self.cells)

    def nth(self, index):
        return FakeCellLocator(self.cells[index])


class FakeCellLocator:
    def __init__(self, text):
        self.text = text

    async def inner_text(self):
        return self.text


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
        task_rows=[
            ["", "Confirm account email", ""],
            ["", "Have 1+ profile level on Steam", ""],
            ["", "Wishlist this game on Steam store", ""],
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
