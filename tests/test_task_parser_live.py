import asyncio

import pytest
from playwright.async_api import async_playwright

from givee_collector.givee_client import GiveeClient
from givee_collector.pipeline import GiveeDiscoveryPipeline
from givee_collector.task_parser import GiveeTaskParser


@pytest.mark.integration
def test_current_givee_tasks_are_normalized_read_only() -> None:
    asyncio.run(_test_current_givee_tasks_are_normalized_read_only())


async def _test_current_givee_tasks_are_normalized_read_only() -> None:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        client = GiveeClient(browser)
        try:
            await client.open()
            results = await GiveeDiscoveryPipeline(client).run(limit=3)

            parser = GiveeTaskParser()
            available = [
                result
                for result in results
                if result.analysis is not None
            ]

            assert available

            for result in available:
                assert result.analysis is not None
                tasks = parser.parse(
                    result.analysis.tasks,
                    event_id=result.analysis.event_id,
                )
                assert len(tasks) == len(result.analysis.tasks)
                assert all(task.task_id for task in tasks)
                assert all(task.source_description for task in tasks)
        finally:
            await client.close()
            await browser.close()
