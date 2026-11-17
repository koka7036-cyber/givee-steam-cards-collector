import asyncio

import pytest
from playwright.async_api import async_playwright

from givee_collector.filter_engine import GiveeFilterEngine
from givee_collector.givee_client import GiveeClient
from givee_collector.pipeline import GiveeDiscoveryPipeline


@pytest.mark.integration
def test_current_givee_read_only_discovery_pipeline() -> None:
    asyncio.run(_test_current_givee_read_only_discovery_pipeline())


async def _test_current_givee_read_only_discovery_pipeline() -> None:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        client = GiveeClient(browser)
        try:
            await client.open()

            pipeline = GiveeDiscoveryPipeline(
                client,
                filter_engine=GiveeFilterEngine(),
            )
            results = await pipeline.run(limit=3)

            assert results
            assert all(result.candidate.event.event_id for result in results)
            assert all(
                result.candidate.status == "AVAILABLE"
                or result.candidate.status in {"INVALID", "INACCESSIBLE"}
                for result in results
            )

            available = [
                result for result in results if result.candidate.status == "AVAILABLE"
            ]
            assert available
            assert all(result.analysis is not None for result in available)
            assert all(result.decision is not None for result in available)

            for result in available:
                assert result.analysis is not None
                assert result.analysis.event_id == result.candidate.event.event_id
                assert result.decision is not None
                assert result.decision.status in {"SELECTED", "SKIPPED", "UNKNOWN"}
        finally:
            await client.close()
            await browser.close()
