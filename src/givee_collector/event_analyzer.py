"""Read-only analyzer for public Givee event pages."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlparse

from playwright.async_api import Page


EventType = Literal["PROMO", "RAFFLE", "UNKNOWN"]

# A link in a task row's label is that task's own target (signed-in #1508,
# docs/исследования/ИССЛЕДОВАНИЕ-GIVEE.md 10.21), never the reward game.
_OUTSIDE_TASK_LABELS = ":not(.event-action-label a)"
STEAM_STORE_APP_LINK_SELECTOR = (
    f'a[href*="store.steampowered.com/app/"]{_OUTSIDE_TASK_LABELS}'
)
STEAMDB_APP_LINK_SELECTOR = f'a[href*="steamdb.info/app/"]{_OUTSIDE_TASK_LABELS}'


@dataclass(frozen=True)
class GiveeEventAnalysis:
    """Structured facts observed on one Givee event page."""

    event_id: str
    url: str
    page_title: str
    event_type: EventType
    reward_count: int | None
    game_title: str | None
    steam_app_id: int | None
    steam_store_url: str | None
    steamdb_url: str | None
    indicators: tuple[str, ...]
    tasks: tuple[str, ...]


class GiveeEventAnalyzer:
    """Extract read-only structured facts from a Givee event page."""

    async def analyze(self, page: Page, *, event_id: str) -> GiveeEventAnalysis:
        """Analyze visible page content without executing any event action."""
        page_title = (await page.title()).strip()
        body = await page.locator("body").inner_text()
        event_type = self._detect_event_type(page_title, body)

        steam_store_url = await self._find_app_url(page, STEAM_STORE_APP_LINK_SELECTOR)
        steamdb_url = await self._find_app_url(page, STEAMDB_APP_LINK_SELECTOR)

        steam_app_id = self._extract_app_id(steam_store_url)
        game_title = self._extract_game_title(page_title, body)
        reward_count = self._extract_reward_count(body)

        indicators = tuple(
            label
            for label in (
                "steam_achievements",
                "steam_library_plus_one",
                "steam_trading_cards",
                "positive_reviews",
                "aaa_game",
                "removed_from_steam",
            )
            if self._indicator_present(label, body)
        )

        tasks = tuple(await self._extract_tasks(page))

        return GiveeEventAnalysis(
            event_id=event_id,
            url=page.url,
            page_title=page_title,
            event_type=event_type,
            reward_count=reward_count,
            game_title=game_title,
            steam_app_id=steam_app_id,
            steam_store_url=steam_store_url,
            steamdb_url=steamdb_url,
            indicators=indicators,
            tasks=tasks,
        )

    @staticmethod
    def _detect_event_type(page_title: str, body: str) -> EventType:
        text = f"{page_title}\n{body}".lower()
        if "enter this raffle to win" in text or "raffle" in page_title.lower():
            return "RAFFLE"
        if "instant giveaway" in text or "instant reward" in text:
            return "PROMO"
        return "UNKNOWN"

    @staticmethod
    async def _find_app_url(page: Page, selector: str) -> str | None:
        links = page.locator(selector)
        if await links.count() == 0:
            return None
        return await links.first.get_attribute("href")

    @staticmethod
    def _extract_app_id(url: str | None) -> int | None:
        if not url:
            return None
        path = urlparse(url).path
        match = re.search(r"/app/(\d+)", path)
        return int(match.group(1)) if match else None

    @staticmethod
    def _extract_reward_count(body: str) -> int | None:
        match = re.search(r"(\d[\d,]*)\s+Steam cdkeys\b", body, re.IGNORECASE)
        if not match:
            return None
        return int(match.group(1).replace(",", ""))

    @staticmethod
    def _extract_game_title(page_title: str, body: str) -> str | None:
        title_match = re.match(
            r"\d[\d,]*x\s+(.+?)\s+-\s+Free Steam cd keys(?:\s+raffle)?$",
            page_title,
            re.IGNORECASE,
        )
        if title_match:
            return title_match.group(1).strip()

        body_match = re.search(
            r'for\s+"([^"]+)"(?:\s+\(this game|\s+game|\s+right now|\s*$)',
            body,
            re.IGNORECASE,
        )
        return body_match.group(1).strip() if body_match else None

    @staticmethod
    def _indicator_present(label: str, body: str) -> bool:
        text = body.lower()
        patterns = {
            "steam_achievements": "supports steam achievements",
            "steam_library_plus_one": "adds +1 to steam library counter",
            "steam_trading_cards": "drops steam trading cards",
            "positive_reviews": "positive reviews",
            "aaa_game": "aaa game",
            "removed_from_steam": "removed from steam",
        }
        return patterns[label] in text

    @staticmethod
    async def _extract_tasks(page: Page) -> list[str]:
        """Extract only task labels from Givee's event action table."""
        tasks: list[str] = []
        labels = page.locator(".event-actions tr .event-action-label")

        for index in range(await labels.count()):
            label = " ".join((await labels.nth(index).inner_text()).split())
            if label and label.lower() not in {"get cdkey", "register entry"}:
                tasks.append(label)

        return tasks
