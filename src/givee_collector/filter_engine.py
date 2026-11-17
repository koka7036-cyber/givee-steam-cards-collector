"""Configurable read-only filter for analyzed Givee events."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .event_analyzer import GiveeEventAnalysis
from .steam_cards_checker import SteamCardsResult


FilterStatus = Literal["SELECTED", "SKIPPED", "UNKNOWN"]


@dataclass(frozen=True)
class FilterCriteria:
    """Configurable criteria for selecting Givee events."""

    require_steam: bool = True
    require_trading_cards: bool = True


@dataclass(frozen=True)
class FilterDecision:
    """Explain why an event was selected or skipped."""

    status: FilterStatus
    reasons: tuple[str, ...]


class GiveeFilterEngine:
    """Apply deterministic criteria without executing any event action."""

    def __init__(self, criteria: FilterCriteria | None = None) -> None:
        self._criteria = criteria or FilterCriteria()

    def evaluate(
        self,
        event: GiveeEventAnalysis,
        cards: SteamCardsResult | None = None,
    ) -> FilterDecision:
        """Return a conservative selection decision for one event."""
        reasons: list[str] = []

        if self._criteria.require_steam and event.steam_app_id is None:
            reasons.append("steam_app_id_missing")

        if self._criteria.require_trading_cards:
            if cards is None:
                reasons.append("trading_cards_not_checked")
            elif cards.has_trading_cards is True:
                reasons.append("steam_trading_cards_confirmed")
            elif cards.has_trading_cards is False:
                reasons.append("steam_trading_cards_absent")
            else:
                reasons.append("steam_trading_cards_unknown")

        if any(
            reason in reasons
            for reason in (
                "steam_app_id_missing",
                "steam_trading_cards_absent",
                "steam_trading_cards_unknown",
                "trading_cards_not_checked",
            )
        ):
            return FilterDecision(status="SKIPPED", reasons=tuple(reasons))

        if not reasons:
            return FilterDecision(status="UNKNOWN", reasons=("no_filter_criteria",))

        return FilterDecision(status="SELECTED", reasons=tuple(reasons))
