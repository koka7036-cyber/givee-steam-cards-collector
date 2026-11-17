"""Read-only orchestration of the Givee discovery and filtering pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .discovery import EventCandidate, GiveeDiscovery
from .event_analyzer import GiveeEventAnalysis, GiveeEventAnalyzer
from .filter_engine import FilterDecision, GiveeFilterEngine
from .givee_client import GiveeEvent
from .steam_appid_resolver import (
    SteamAppIdResolver,
    SteamAppReference,
    SteamAppResolution,
)
from .steam_cards_checker import SteamCardsChecker, SteamCardsResult


class PipelineClient(Protocol):
    """Minimal Givee client contract required by the read-only pipeline."""

    async def open_event(self, event: GiveeEvent) -> object:
        """Open one Givee event page without executing actions."""
        ...


@dataclass(frozen=True)
class DiscoveryPipelineResult:
    """Complete read-only result for one discovered Givee event."""

    candidate: EventCandidate
    analysis: GiveeEventAnalysis | None
    app_resolution: SteamAppResolution | None
    cards: SteamCardsResult | None
    decision: FilterDecision | None
    error: str | None = None


class GiveeDiscoveryPipeline:
    """Compose existing read-only components into one deterministic pipeline."""

    def __init__(
        self,
        client: PipelineClient,
        *,
        discovery: GiveeDiscovery | None = None,
        analyzer: GiveeEventAnalyzer | None = None,
        app_id_resolver: SteamAppIdResolver | None = None,
        cards_checker: SteamCardsChecker | None = None,
        filter_engine: GiveeFilterEngine | None = None,
    ) -> None:
        self._client = client
        self._discovery = discovery or GiveeDiscovery(client)
        self._analyzer = analyzer or GiveeEventAnalyzer()
        self._app_id_resolver = app_id_resolver or SteamAppIdResolver()
        self._cards_checker = cards_checker or SteamCardsChecker()
        self._filter_engine = filter_engine or GiveeFilterEngine()

    async def run(self, *, limit: int | None = None) -> list[DiscoveryPipelineResult]:
        """Run discovery through filtering without external event actions."""
        candidates = await self._discovery.discover()
        if limit is not None:
            candidates = candidates[:limit]

        results: list[DiscoveryPipelineResult] = []

        for candidate in candidates:
            if candidate.status != "AVAILABLE":
                results.append(
                    DiscoveryPipelineResult(
                        candidate=candidate,
                        analysis=None,
                        app_resolution=None,
                        cards=None,
                        decision=None,
                    )
                )
                continue

            try:
                page = await self._client.open_event(candidate.event)
                analysis = await self._analyzer.analyze(
                    page, event_id=candidate.event.event_id
                )
                resolution = self._app_id_resolver.resolve(
                    SteamAppReference(
                        steam_store_url=analysis.steam_store_url,
                        steam_app_id=analysis.steam_app_id,
                        game_title=analysis.game_title,
                    )
                )

                if resolution.app_id is None:
                    decision = self._filter_engine.evaluate(analysis, None)
                    results.append(
                        DiscoveryPipelineResult(
                            candidate=candidate,
                            analysis=analysis,
                            app_resolution=resolution,
                            cards=None,
                            decision=decision,
                        )
                    )
                    continue

                cards = await self._cards_checker.check(resolution.app_id)
                decision = self._filter_engine.evaluate(analysis, cards)

                results.append(
                    DiscoveryPipelineResult(
                        candidate=candidate,
                        analysis=analysis,
                        app_resolution=resolution,
                        cards=cards,
                        decision=decision,
                    )
                )
            except Exception as exc:
                results.append(
                    DiscoveryPipelineResult(
                        candidate=candidate,
                        analysis=None,
                        app_resolution=None,
                        cards=None,
                        decision=None,
                        error=type(exc).__name__,
                    )
                )

        return results
