"""Cheap read-only filter for Givee home-page event cards.

This filter is intentionally conservative. It only uses metadata already
visible on Givee's public event cards and does not replace event-page or Steam
verification.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .givee_client import GiveeEvent


PrimaryFilterStatus = Literal["SELECTED", "SKIPPED"]


@dataclass(frozen=True)
class PrimaryFilterCriteria:
    """Configurable criteria for the first-pass Givee card filter."""

    require_steam_trading_cards: bool = True
    require_promo: bool = True


@dataclass(frozen=True)
class PrimaryFilterDecision:
    """Explain the first-pass selection decision."""

    status: PrimaryFilterStatus
    reasons: tuple[str, ...]


class GiveePrimaryFilter:
    """Filter Givee cards before opening individual event pages."""

    def __init__(self, criteria: PrimaryFilterCriteria | None = None) -> None:
        self._criteria = criteria or PrimaryFilterCriteria()

    def evaluate(self, event: GiveeEvent) -> PrimaryFilterDecision:
        reasons: list[str] = []

        if self._criteria.require_promo:
            if event.event_type != "PROMO":
                return PrimaryFilterDecision(
                    status="SKIPPED",
                    reasons=("not_promo",),
                )
            reasons.append("promo_confirmed")

        if self._criteria.require_steam_trading_cards:
            if "steam_trading_cards" not in event.indicators:
                return PrimaryFilterDecision(
                    status="SKIPPED",
                    reasons=("steam_trading_cards_not_advertised",),
                )
            reasons.append("steam_trading_cards_advertised")

        return PrimaryFilterDecision(
            status="SELECTED",
            reasons=tuple(reasons),
        )
