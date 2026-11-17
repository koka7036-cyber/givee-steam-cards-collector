"""Check Steam Trading Cards support from Steam Store app details."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx


@dataclass(frozen=True)
class SteamCardsResult:
    """Read-only Steam Trading Cards check result."""

    app_id: int
    has_trading_cards: bool | None
    source: str
    confidence: str
    reason: str


class SteamCardsChecker:
    """Check Steam Trading Cards using Steam's public Store appdetails endpoint."""

    def __init__(
        self,
        *,
        client: httpx.AsyncClient | None = None,
        base_url: str = "https://store.steampowered.com/api/appdetails",
    ) -> None:
        self._client = client
        self._base_url = base_url.rstrip("/")

    async def check(self, app_id: int) -> SteamCardsResult:
        """Return a conservative Trading Cards result for one AppID."""
        if app_id <= 0:
            return SteamCardsResult(
                app_id=app_id,
                has_trading_cards=None,
                source="steam_appdetails",
                confidence="NONE",
                reason="invalid_app_id",
            )

        client = self._client
        owns_client = client is None
        if owns_client:
            client = httpx.AsyncClient(timeout=20.0)

        try:
            response = await client.get(
                self._base_url,
                params={"appids": str(app_id), "l": "english"},
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError):
            return SteamCardsResult(
                app_id=app_id,
                has_trading_cards=None,
                source="steam_appdetails",
                confidence="NONE",
                reason="request_or_response_error",
            )
        finally:
            if owns_client:
                await client.aclose()

        return self._parse_result(app_id, payload)

    @staticmethod
    def _parse_result(app_id: int, payload: Any) -> SteamCardsResult:
        """Parse the minimal appdetails structure without guessing."""
        entry = payload.get(str(app_id)) if isinstance(payload, dict) else None
        if not isinstance(entry, dict) or entry.get("success") is not True:
            return SteamCardsResult(
                app_id=app_id,
                has_trading_cards=None,
                source="steam_appdetails",
                confidence="NONE",
                reason="app_not_found_or_unavailable",
            )

        data = entry.get("data")
        if not isinstance(data, dict):
            return SteamCardsResult(
                app_id=app_id,
                has_trading_cards=None,
                source="steam_appdetails",
                confidence="NONE",
                reason="missing_app_data",
            )

        categories = data.get("categories")
        if not isinstance(categories, list):
            return SteamCardsResult(
                app_id=app_id,
                has_trading_cards=None,
                source="steam_appdetails",
                confidence="NONE",
                reason="categories_unavailable",
            )

        for category in categories:
            if not isinstance(category, dict):
                continue
            if category.get("id") == 29 or category.get("description") == "Steam Trading Cards":
                return SteamCardsResult(
                    app_id=app_id,
                    has_trading_cards=True,
                    source="steam_appdetails",
                    confidence="HIGH",
                    reason="steam_trading_cards_category_present",
                )

        return SteamCardsResult(
            app_id=app_id,
            has_trading_cards=False,
            source="steam_appdetails",
            confidence="HIGH",
            reason="steam_trading_cards_category_absent",
        )
