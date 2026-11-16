import asyncio

from playwright.async_api import async_playwright

from givee_collector.event_analyzer import GiveeEventAnalyzer
from givee_collector.givee_client import GiveeClient
from givee_collector.steam_appid_resolver import SteamAppIdResolver, SteamAppReference


def test_givee_public_analyzer_observes_promo_and_raffle() -> None:
    asyncio.run(_test_givee_public_analyzer_observes_promo_and_raffle())


async def _test_givee_public_analyzer_observes_promo_and_raffle() -> None:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        client = GiveeClient(browser)
        analyzer = GiveeEventAnalyzer()
        resolver = SteamAppIdResolver()

        try:
            await client.open()
            events = await client.list_events()

            observed: dict[str, object] = {}

            for event in events:
                page = await client.open_event(event)
                analysis = await analyzer.analyze(page, event_id=event.event_id)
                if analysis.event_type in {"PROMO", "RAFFLE"}:
                    observed.setdefault(analysis.event_type, analysis)
                if len(observed) == 2:
                    break

            assert set(observed) == {"PROMO", "RAFFLE"}
            assert all(
                analysis.steam_app_id is not None
                for analysis in observed.values()
            )
            assert all(
                resolver.resolve(
                    SteamAppReference(
                        steam_app_id=analysis.steam_app_id,
                        steam_store_url=analysis.steam_store_url,
                        game_title=analysis.game_title,
                    )
                ).app_id
                == analysis.steam_app_id
                for analysis in observed.values()
            )
        finally:
            await client.close()
            await browser.close()
