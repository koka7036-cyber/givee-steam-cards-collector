"""Choose one public Givee event for the Steam Wishlist cycle.

Selection only reads results of the read-only discovery pipeline. The cycle
re-checks the authenticated event page itself before its first action, so a
wrong anonymous observation can stop the cycle but cannot widen what it does.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .discovery import DiscoveryClient
from .givee_client import GiveeEvent
from .givee_event_cycle import cycle_task_blocker
from .pipeline import DiscoveryPipelineResult
from .task_capability_registry import TaskCapabilityRegistry
from .task_parser import GiveeTaskParser


@dataclass(frozen=True)
class WishlistEventSelection:
    """The chosen event, if any, and why each earlier candidate was rejected."""

    selected: GiveeEvent | None
    rejected: tuple[tuple[str, str], ...]


def wishlist_cycle_rejection(
    result: DiscoveryPipelineResult,
    *,
    registry: TaskCapabilityRegistry | None = None,
) -> str | None:
    """Return why the Wishlist cycle must not run this event, or None."""
    candidate = result.candidate
    if candidate.status != "AVAILABLE":
        return f"candidate_{candidate.status.lower()}:{candidate.reason or 'unknown'}"
    if result.error is not None:
        return f"analysis_error:{result.error}"
    if result.decision is None or result.decision.status != "SELECTED":
        reasons = ",".join(result.decision.reasons) if result.decision else "none"
        return f"filter_not_selected:{reasons}"

    analysis = result.analysis
    if analysis is None or not analysis.steam_app_id or not analysis.steam_store_url:
        return "steam_store_url_missing"

    tasks = GiveeTaskParser().parse(analysis.tasks, event_id=analysis.event_id)
    blocker = cycle_task_blocker(tasks, registry)
    if blocker is not None:
        return blocker
    if not any(task.type == "STEAM_WISHLIST" for task in tasks):
        return "wishlist_task_not_found"
    return None


def select_wishlist_cycle_event(
    results: Sequence[DiscoveryPipelineResult],
    *,
    registry: TaskCapabilityRegistry | None = None,
) -> WishlistEventSelection:
    """Pick the first event, in discovery order, the cycle can complete."""
    rejected: list[tuple[str, str]] = []
    for result in results:
        reason = wishlist_cycle_rejection(result, registry=registry)
        if reason is None:
            return WishlistEventSelection(
                selected=result.candidate.event,
                rejected=tuple(rejected),
            )
        rejected.append((result.candidate.event.event_id, reason))
    return WishlistEventSelection(selected=None, rejected=tuple(rejected))


class UnprocessedEventSource:
    """Offer discovery at most ``max_events`` events not processed before.

    Discovery opens every listed event, so processed events are dropped and
    the list is capped before any event page is opened.
    """

    def __init__(
        self,
        client: DiscoveryClient,
        *,
        skip_event_ids: frozenset[str],
        max_events: int,
    ) -> None:
        if max_events < 1:
            raise ValueError("max_events must be >= 1")
        self._client = client
        self._skip_event_ids = skip_event_ids
        self._max_events = max_events

    async def list_events(self) -> list[GiveeEvent]:
        """Return listed events this account has not processed, capped."""
        events = await self._client.list_events()
        fresh = [event for event in events if event.event_id not in self._skip_event_ids]
        return fresh[: self._max_events]

    async def open_event(self, event: GiveeEvent) -> object:
        """Open one event through the wrapped read-only client."""
        return await self._client.open_event(event)
