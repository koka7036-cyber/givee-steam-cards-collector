"""Live read-only check of GiveeEventAnalyzer against the public givee.club.

Givee publishes PROMO/RAFFLE events without a single Steam AppID: Epic/GOG
events and multi-title rewards such as #1138 Random Game (observed on
18.11.2026, see docs/ТЕКУЩИЙ_СТАТУС.md). The live check therefore requires at
least one PROMO and one RAFFLE whose AppID comes from an explicit Steam Store
link instead of an AppID for whichever event happens to be listed first.
"""

import asyncio
import dataclasses
from collections.abc import Iterable, Sequence

import pytest
from playwright.async_api import async_playwright

from givee_collector.event_analyzer import GiveeEventAnalysis, GiveeEventAnalyzer
from givee_collector.givee_client import GiveeClient
from givee_collector.steam_appid_resolver import SteamAppIdResolver


REQUIRED_EVENT_TYPES = ("PROMO", "RAFFLE")


def describe_analysis(analysis: GiveeEventAnalysis) -> str:
    """Return one diagnostic line built only from public event page facts."""
    return (
        f"#{analysis.event_id} {analysis.event_type} "
        f"app_id={analysis.steam_app_id} "
        f"store_link={'yes' if analysis.steam_store_url else 'no'} "
        f"steamdb_link={'yes' if analysis.steamdb_url else 'no'} "
        f"title={analysis.page_title[:80]!r}"
    )


def types_with_steam_app_id(analyses: Iterable[GiveeEventAnalysis]) -> set[str]:
    return {
        analysis.event_type
        for analysis in analyses
        if analysis.event_type in REQUIRED_EVENT_TYPES
        and analysis.steam_app_id is not None
    }


def assert_live_analyses(analyses: Sequence[GiveeEventAnalysis]) -> None:
    unbacked = [
        analysis
        for analysis in analyses
        if analysis.steam_app_id is not None
        and SteamAppIdResolver.extract_app_id(analysis.steam_store_url)
        != analysis.steam_app_id
    ]
    assert not unbacked, "AppID without a matching Steam Store link:\n" + "\n".join(
        describe_analysis(analysis) for analysis in unbacked
    )

    found = types_with_steam_app_id(analyses)
    missing = [event_type for event_type in REQUIRED_EVENT_TYPES if event_type not in found]
    summary = "\n".join(describe_analysis(analysis) for analysis in analyses)
    assert not missing, (
        f"No {'/'.join(missing)} event with a Steam Store AppID among "
        f"{len(analyses)} analysed events:\n{summary or '(no events)'}"
    )


@pytest.mark.integration
def test_givee_public_analyzer_observes_promo_and_raffle() -> None:
    analyses = asyncio.run(_analyse_live_events())
    print("\n".join(describe_analysis(analysis) for analysis in analyses))
    assert_live_analyses(analyses)


async def _analyse_live_events() -> list[GiveeEventAnalysis]:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        client = GiveeClient(browser)
        analyzer = GiveeEventAnalyzer()
        analyses: list[GiveeEventAnalysis] = []

        try:
            await client.open()
            for event in await client.list_events():
                page = await client.open_event(event)
                analyses.append(await analyzer.analyze(page, event_id=event.event_id))
                if types_with_steam_app_id(analyses) == set(REQUIRED_EVENT_TYPES):
                    break
        finally:
            await client.close()
            await browser.close()

        return analyses


def _analysis(event_id: str, event_type: str, app_id: int | None = None) -> GiveeEventAnalysis:
    return GiveeEventAnalysis(
        event_id=event_id,
        url=f"https://givee.club/en/event/{event_id}",
        page_title=f"Event {event_id}",
        event_type=event_type,
        reward_count=None,
        game_title=None,
        steam_app_id=app_id,
        steam_store_url=(
            f"https://store.steampowered.com/app/{app_id}/" if app_id is not None else None
        ),
        steamdb_url=None,
        indicators=(),
        tasks=(),
    )


def test_live_check_accepts_first_events_without_single_steam_app() -> None:
    # Synthetic events. CI run 46588155144 failed because the first listed
    # PROMO or RAFFLE had no Steam AppID.
    assert_live_analyses(
        [
            _analysis("9001", "PROMO"),
            _analysis("9002", "RAFFLE"),
            _analysis("9003", "RAFFLE", 1003),
            _analysis("9004", "PROMO", 1004),
        ]
    )


def test_live_check_lists_analysed_events_when_a_type_has_no_steam_app() -> None:
    with pytest.raises(
        AssertionError,
        match=r"No RAFFLE event[\s\S]*#9002 RAFFLE app_id=None store_link=no",
    ):
        assert_live_analyses([_analysis("9002", "RAFFLE"), _analysis("9004", "PROMO", 1004)])


def test_live_check_rejects_app_id_without_matching_store_link() -> None:
    unbacked = dataclasses.replace(_analysis("9003", "RAFFLE", 1003), steam_store_url=None)

    with pytest.raises(AssertionError, match="without a matching Steam Store link"):
        assert_live_analyses([unbacked, _analysis("9004", "PROMO", 1004)])
