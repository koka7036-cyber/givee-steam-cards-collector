import asyncio

import pytest
from playwright.async_api import async_playwright

from givee_collector.givee_client import GiveeClient


@pytest.mark.integration
def test_givee_public_read_only_cycle() -> None:
    asyncio.run(_test_givee_public_read_only_cycle())


async def _test_givee_public_read_only_cycle() -> None:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        client = GiveeClient(browser)

        try:
            await client.open()
            auth = await client.check_authentication()
            assert auth.url.startswith("https://givee.club/")

            events = await client.list_events()
            assert events, "Givee public page returned no event links"
            assert all(event.event_id for event in events)

            event = events[0]
            page = await client.open_event(event)
            assert page.url == event.url
            assert "/event/" in page.url
        finally:
            await client.close()
            await browser.close()
