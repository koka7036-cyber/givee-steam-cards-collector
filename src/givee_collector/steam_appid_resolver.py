"""Resolve Steam AppIDs from Givee/Steam references without guessing IDs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass(frozen=True)
class SteamAppReference:
    """Input facts that may identify a Steam application."""

    steam_store_url: str | None = None
    steam_app_id: int | None = None
    game_title: str | None = None


@dataclass(frozen=True)
class SteamAppResolution:
    """Deterministic AppID resolution result."""

    app_id: int | None
    source: str | None
    confidence: str


class SteamAppIdResolver:
    """Resolve an AppID from already observed Steam references.

    Stage 8 deliberately does not guess an AppID from a game title.
    Title-based lookup is deferred until a verified Steam search contract
    and exact-match policy are established.
    """

    def resolve(self, reference: SteamAppReference) -> SteamAppResolution:
        """Resolve an AppID using the strongest available deterministic source."""
        if reference.steam_app_id is not None:
            if reference.steam_app_id > 0:
                return SteamAppResolution(
                    app_id=reference.steam_app_id,
                    source="event_analysis",
                    confidence="HIGH",
                )
            return SteamAppResolution(app_id=None, source=None, confidence="NONE")

        app_id = self.extract_app_id(reference.steam_store_url)
        if app_id is not None:
            return SteamAppResolution(
                app_id=app_id,
                source="steam_store_url",
                confidence="HIGH",
            )

        return SteamAppResolution(app_id=None, source=None, confidence="NONE")

    @staticmethod
    def extract_app_id(url: str | None) -> int | None:
        """Extract a positive numeric AppID from a Steam Store app URL."""
        if not url:
            return None

        parsed = urlparse(url)
        if parsed.netloc.lower() not in {
            "store.steampowered.com",
            "www.store.steampowered.com",
        }:
            return None

        match = re.fullmatch(r"/app/(\d+)(?:/.*)?", parsed.path)
        if not match:
            return None

        app_id = int(match.group(1))
        return app_id if app_id > 0 else None
