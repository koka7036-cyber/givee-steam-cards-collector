from __future__ import annotations

import asyncio
from types import SimpleNamespace

from givee_collector.givee_event_cycle import GiveeEventCycleRunner
from givee_collector.givee_verification import GiveeVerificationResult
from givee_collector.steam_wishlist_handler import (
    SteamWishlistTaskContext,
    TaskExecutionResult,
)
from givee_collector.task_parser import GiveeTaskParser


class FakeWishlistHandler:
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def execute(self, task, page, context):
        self.calls.append(task.task_id)
        return TaskExecutionResult(
            task_id=task.task_id,
            status="SUCCESS",
            reason="added_to_wishlist",
        )


class FakeVerifier:
    def __init__(self, results: list[GiveeVerificationResult]) -> None:
        self.results = results
        self.calls: list[str] = []

    async def verify_task(self, task, tasks):
        self.calls.append(task.task_id)
        return self.results[len(self.calls) - 1]


def test_complete_cycle_executes_email_level_and_wishlist() -> None:
    tasks = GiveeTaskParser().parse(
        (
            "Confirm account email",
            "Have 1+ profile level on Steam",
            "Wishlist this game on Steam store",
        ),
        event_id="1514",
    )
    wishlist = FakeWishlistHandler()
    verifier = FakeVerifier(
        [
            GiveeVerificationResult("SUCCESS", 1, "email ok"),
            GiveeVerificationResult("SUCCESS", 1, "level ok"),
            GiveeVerificationResult("SUCCESS", 1, "wishlist ok"),
        ]
    )

    def verifier_factory(page, *, captcha_provider=None):
        return verifier

    result = asyncio.run(
        GiveeEventCycleRunner(
            wishlist_handler=wishlist,
            verifier_factory=verifier_factory,
        ).run(
            tasks=tasks,
            givee_page=SimpleNamespace(),
            steam_page=SimpleNamespace(),
            steam_context=SteamWishlistTaskContext(
                app_id=1948450,
                store_url="https://store.steampowered.com/app/1948450/",
            ),
        )
    )

    assert result.status == "SUCCESS"
    assert result.reason == "all_supported_required_tasks_completed"
    assert [item.task_id for item in result.givee_results] == [
        "1514:1",
        "1514:2",
        "1514:3",
    ]
    assert wishlist.calls == ["1514:3"]


def test_complete_cycle_stops_on_unsupported_required_task() -> None:
    tasks = GiveeTaskParser().parse(
        (
            "Confirm account email",
            "Join our Discord server",
        ),
        event_id="1514",
    )
    verifier = FakeVerifier(
        [GiveeVerificationResult("SUCCESS", 1, "email ok")]
    )

    def verifier_factory(page, *, captcha_provider=None):
        return verifier

    result = asyncio.run(
        GiveeEventCycleRunner(
            verifier_factory=verifier_factory,
        ).run(
            tasks=tasks,
            givee_page=SimpleNamespace(),
            steam_page=None,
            steam_context=None,
        )
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "required_task_not_supported:1514:2:DISCORD"
    assert [item.task_id for item in result.givee_results] == ["1514:1"]
