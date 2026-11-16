"""Read-only discovery layer for public Givee events."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .givee_client import GiveeEvent


class DiscoveryClient(Protocol):
    """Minimal client contract required by Discovery."""

    async def list_events(self) -> list[GiveeEvent]:
        """Return public event links from the current Givee page."""
        ...

    async def open_event(self, event: GiveeEvent) -> object:
        """Open an event without executing tasks or claiming rewards."""
        ...


@dataclass(frozen=True)
class EventCandidate:
    """Normalized discovery result for one Givee event."""

    event: GiveeEvent
    status: str
    reason: str | None = None


class GiveeDiscovery:
    """Discover public Givee events without executing any giveaway action."""

    def __init__(self, client: DiscoveryClient) -> None:
        self._client = client

    async def discover(self) -> list[EventCandidate]:
        """Discover, deduplicate and validate public event candidates."""
        events = await self._client.list_events()
        candidates: list[EventCandidate] = []
        seen: set[str] = set()

        for event in events:
            if not event.event_id or not event.url or not event.title:
                candidates.append(
                    EventCandidate(
                        event=event,
                        status="INVALID",
                        reason="missing_event_field",
                    )
                )
                continue

            if event.event_id in seen:
                continue
            seen.add(event.event_id)

            try:
                page = await self._client.open_event(event)
                final_url = getattr(page, "url", "")
                if not final_url or "/event/" not in final_url:
                    candidates.append(
                        EventCandidate(
                            event=event,
                            status="INVALID",
                            reason="unexpected_event_url",
                        )
                    )
                    continue
            except Exception as exc:
                candidates.append(
                    EventCandidate(
                        event=event,
                        status="INACCESSIBLE",
                        reason=type(exc).__name__,
                    )
                )
                continue

            candidates.append(
                EventCandidate(
                    event=event,
                    status="AVAILABLE",
                )
            )

        return candidates
