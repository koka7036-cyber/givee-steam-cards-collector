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

            # Event 1508 is used only as a read-only fixture against the
            # current public Givee surface. No task action is submitted.
            event = next(
                event
                for event in await client.list_events()
                if event.event_id == "1508"
            )
            page = await client.open_event(event)
            from givee_collector.event_analyzer import GiveeEventAnalyzer

            analysis = await GiveeEventAnalyzer().analyze(
                page, event_id=event.event_id
            )
            tasks = parser.parse(analysis.tasks, event_id=analysis.event_id)

            assert tasks
            assert any(task.type == "STEAM_PLAYTIME" for task in tasks)
            assert any(task.type == "STEAM_WISHLIST" for task in tasks)
            wishlist_tasks = [
                task for task in tasks if task.type == "STEAM_WISHLIST"
            ]
            assert len(wishlist_tasks) >= 2
            assert len({task.task_id for task in wishlist_tasks}) == len(
                wishlist_tasks
            )
        finally:
            await client.close()
            await browser.close()
