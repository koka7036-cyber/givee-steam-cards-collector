"""Live read-only check of the Wishlist auto-selection on current Givee data.

Nothing is clicked: event pages are only opened anonymously, as the
``--auto-wishlist-cycle`` discovery does (bundled Chromium here instead of
Chrome). The public event set rotates, so an eligible event is not required.
The printed summary, shown by ``-rA``, records which event auto mode would
run and why every other analysed event was rejected.
"""

from __future__ import annotations

import asyncio

import pytest
from playwright.async_api import async_playwright

from givee_collector.givee_client import GiveeClient
from givee_collector.pipeline import DiscoveryPipelineResult, GiveeDiscoveryPipeline
from givee_collector.task_parser import GiveeTaskParser
from givee_collector.wishlist_event_selection import (
    UnprocessedEventSource,
    select_wishlist_cycle_event,
)

_MAX_EVENTS = 10


@pytest.mark.integration
def test_live_wishlist_auto_selection_reports_every_event() -> None:
    results = asyncio.run(_discover())
    selection = select_wishlist_cycle_event(results)

    for result in results:
        print(_summary(result))
    for event_id, reason in selection.rejected:
        print(f"rejected {event_id}: {reason}")
    selected = selection.selected.event_id if selection.selected else "none"
    print(f"selected: {selected}")

    assert results, "Givee discovery returned no events"
    event_ids = [result.candidate.event.event_id for result in results]
    assert len(event_ids) <= _MAX_EVENTS
    assert len(event_ids) == len(set(event_ids))


async def _discover() -> list[DiscoveryPipelineResult]:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        client = GiveeClient(browser)
        try:
            await client.open()
            return await GiveeDiscoveryPipeline(
                UnprocessedEventSource(
                    client,
                    skip_event_ids=frozenset(),
                    max_events=_MAX_EVENTS,
                )
            ).run()
        finally:
            await client.close()
            await browser.close()


def _summary(result: DiscoveryPipelineResult) -> str:
    """Describe one event with public identifiers and codes only."""
    candidate = result.candidate
    parts = [f"event {candidate.event.event_id}", f"candidate={candidate.status}"]
    analysis = result.analysis
    if analysis is not None:
        tasks = GiveeTaskParser().parse(analysis.tasks, event_id=analysis.event_id)
        parts += [
            f"type={analysis.event_type}",
            f"app_id={analysis.steam_app_id}",
            f"tasks={[task.type for task in tasks]}",
        ]
    if result.cards is not None:
        parts.append(f"cards={result.cards.has_trading_cards}")
    if result.decision is not None:
        parts.append(f"filter={result.decision.status}")
    if result.error is not None:
        parts.append(f"error={result.error}")
    return "; ".join(parts)
