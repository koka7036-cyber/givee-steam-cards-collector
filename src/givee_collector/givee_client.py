"""Minimal browser client for the Givee public event surface."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

from playwright.async_api import Browser, BrowserContext, Page


@dataclass(frozen=True)
class GiveeEvent:
    """Public Givee event discovered from an event link."""

    event_id: str
    url: str
    title: str
    event_type: str = "UNKNOWN"
    indicators: tuple[str, ...] = ()


@dataclass(frozen=True)
class GiveeSessionState:
    """Authentication state observed from the current page."""

    authenticated: bool
    url: str
    login_link_found: bool


class GiveeClient:
    """Read-only Givee client for the public event surface.

    This client deliberately does not execute giveaway tasks or claim rewards.
    """

    def __init__(
        self,
        browser: Browser,
        *,
        base_url: str = "https://givee.club/en",
        context: BrowserContext | None = None,
    ) -> None:
        self._browser = browser
        self._base_url = base_url.rstrip("/")
        self._context = context
        self._page: Page | None = None

    async def open(self) -> Page:
        """Open Givee in an existing isolated context or a new context."""
        if self._context is None:
            self._context = await self._browser.new_context()
        self._page = await self._context.new_page()
        await self._page.goto(self._base_url, wait_until="domcontentloaded")
        return self._page

    async def check_authentication(self) -> GiveeSessionState:
        """Infer authentication state from the visible account navigation."""
        page = self._require_page()
        login_link = page.get_by_role("link", name="Login", exact=True)
        login_found = await login_link.count() > 0
        account_link = page.get_by_role("link", name="Account", exact=True)
        account_found = await account_link.count() > 0
        return GiveeSessionState(
            authenticated=account_found and not login_found,
            url=page.url,
            login_link_found=login_found,
        )

    async def list_events(self) -> list[GiveeEvent]:
        """Read public event links from the current Givee page."""
        page = self._require_page()
        links = page.locator('a[href*="/event/"]')
        await links.first.wait_for(state="attached", timeout=30_000)

        result: list[GiveeEvent] = []
        seen: set[str] = set()

        for index in range(await links.count()):
            link = links.nth(index)
            href = await link.get_attribute("href")
            if not href:
                continue

            absolute_url = urljoin(page.url, href)
            parsed = urlparse(absolute_url)
            parts = [part for part in parsed.path.split("/") if part]

            if len(parts) < 2 or parts[-2] != "event":
                continue

            event_id = parts[-1]
            if event_id in seen:
                continue

            link_text = await link.inner_text()
            title = self._extract_event_title(link_text)
            if not title:
                continue

            event_type = self._extract_event_type(link_text)
            indicators = self._extract_indicators(link_text)

            canonical_url = urljoin(
                f"{self._base_url}/",
                f"event/{event_id}",
            )
            result.append(
                GiveeEvent(
                    event_id=event_id,
                    url=canonical_url,
                    title=title,
                    event_type=event_type,
                    indicators=indicators,
                )
            )
            seen.add(event_id)

        return result

    async def open_event(self, event: GiveeEvent) -> Page:
        """Open one event without performing any task."""
        page = self._require_page()
        await page.goto(event.url, wait_until="domcontentloaded")
        return page

    async def close(self) -> None:
        """Close the client-owned browser context."""
        if self._context is not None:
            await self._context.close()
            self._context = None
            self._page = None

    @staticmethod
    def _extract_event_title(link_text: str) -> str:
        """Extract the event title from the first non-empty card line."""
        for line in link_text.splitlines():
            title = " ".join(line.split()).strip()
            if title:
                return title
        return ""

    @staticmethod
    def _extract_event_type(link_text: str) -> str:
        text = link_text.lower()
        if "promo" in text or "instant reward" in text or "instant giveaway" in text:
            return "PROMO"
        if "raffle" in text:
            return "RAFFLE"
        return "UNKNOWN"

    @staticmethod
    def _extract_indicators(link_text: str) -> tuple[str, ...]:
        text = link_text.lower()
        patterns = (
            ("steam_trading_cards", "steam trading cards"),
            ("steam_achievements", "steam achievements"),
            ("steam_library_plus_one", "+1 to steam library"),
            ("positive_reviews", "positive reviews"),
            ("removed_from_steam", "removed from steam"),
        )
        return tuple(label for label, marker in patterns if marker in text)

    def _require_page(self) -> Page:
        if self._page is None:
            raise RuntimeError("GiveeClient.open() must be called first")
        return self._page
