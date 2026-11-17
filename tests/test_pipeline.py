import asyncio

from givee_collector.discovery import EventCandidate
from givee_collector.event_analyzer import GiveeEventAnalysis
from givee_collector.filter_engine import FilterDecision
from givee_collector.givee_client import GiveeEvent
from givee_collector.pipeline import GiveeDiscoveryPipeline
from givee_collector.steam_appid_resolver import SteamAppResolution
from givee_collector.steam_cards_checker import SteamCardsResult


class FakeClient:
    async def open_event(self, event):
        return FakePage(event.url)


class FakePage:
    def __init__(self, url):
        self.url = url


class FakeDiscovery:
    def __init__(self, candidates):
        self.candidates = candidates

    async def discover(self):
        return self.candidates


class FakeAnalyzer:
    async def analyze(self, page, *, event_id):
        return GiveeEventAnalysis(
            event_id=event_id,
            url=page.url,
            page_title="Mossmingle - Free Steam cd keys raffle",
            event_type="RAFFLE",
            reward_count=3000,
            game_title="Mossmingle",
            steam_app_id=5495900,
            steam_store_url="https://store.steampowered.com/app/5495900",
            steamdb_url=None,
            indicators=("steam_trading_cards",),
            tasks=("Get game",),
        )


class FakeResolver:
    def resolve(self, reference):
        return SteamAppResolution(
            app_id=5495900,
            source="event_analysis",
            confidence="HIGH",
        )


class FakeCardsChecker:
    async def check(self, app_id):
        assert app_id == 5495900
        return SteamCardsResult(
            app_id=app_id,
            has_trading_cards=True,
            source="test",
            confidence="HIGH",
            reason="test",
        )


class FakeFilter:
    def evaluate(self, event, cards):
        return FilterDecision(
            status="SELECTED",
            reasons=("steam_app_id_confirmed", "steam_trading_cards_confirmed"),
        )


def make_candidate(status="AVAILABLE"):
    event = GiveeEvent(
        event_id="1495",
        url="https://givee.club/en/event/1495",
        title="Mossmingle",
    )
    return EventCandidate(event=event, status=status)


def test_pipeline_composes_all_read_only_components():
    pipeline = GiveeDiscoveryPipeline(
        FakeClient(),
        discovery=FakeDiscovery([make_candidate()]),
        analyzer=FakeAnalyzer(),
        app_id_resolver=FakeResolver(),
        cards_checker=FakeCardsChecker(),
        filter_engine=FakeFilter(),
    )

    results = asyncio.run(pipeline.run())

    assert len(results) == 1
    result = results[0]
    assert result.candidate.status == "AVAILABLE"
    assert result.analysis is not None
    assert result.app_resolution is not None
    assert result.app_resolution.app_id == 5495900
    assert result.cards is not None
    assert result.cards.has_trading_cards is True
    assert result.decision is not None
    assert result.decision.status == "SELECTED"


def test_pipeline_preserves_inaccessible_candidate_without_analysis():
    pipeline = GiveeDiscoveryPipeline(
        FakeClient(),
        discovery=FakeDiscovery([make_candidate("INACCESSIBLE")]),
        analyzer=FakeAnalyzer(),
        app_id_resolver=FakeResolver(),
        cards_checker=FakeCardsChecker(),
        filter_engine=FakeFilter(),
    )

    results = asyncio.run(pipeline.run())

    assert len(results) == 1
    result = results[0]
    assert result.candidate.status == "INACCESSIBLE"
    assert result.analysis is None
    assert result.decision is None


def test_pipeline_limit_is_applied_after_discovery():
    candidates = [make_candidate(), make_candidate(), make_candidate()]
    pipeline = GiveeDiscoveryPipeline(
        FakeClient(),
        discovery=FakeDiscovery(candidates),
        analyzer=FakeAnalyzer(),
        app_id_resolver=FakeResolver(),
        cards_checker=FakeCardsChecker(),
        filter_engine=FakeFilter(),
    )

    results = asyncio.run(pipeline.run(limit=2))

    assert len(results) == 2
