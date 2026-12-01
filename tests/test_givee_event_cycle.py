from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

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
    assert result.givee_results == tuple(verifier.results)
    assert wishlist.calls == ["1514:3"]


@pytest.mark.parametrize(
    ("descriptions", "with_steam_context", "expected_reason"),
    [
        (
            ("Confirm account email", "Join our Discord server"),
            True,
            "required_task_not_supported:1514:2:DISCORD",
        ),
        (
            ("Wishlist this game on Steam store", "Join our Discord server"),
            True,
            "required_task_not_supported:1514:2:DISCORD",
        ),
        (
            ("Confirm account email", "Wishlist this game on Steam store"),
            False,
            "steam_context_missing:1514:2",
        ),
        ((), True, "no_tasks_found"),
    ],
)
def test_cycle_that_cannot_complete_takes_no_action(
    descriptions: tuple[str, ...],
    with_steam_context: bool,
    expected_reason: str,
) -> None:
    # Regression: tasks were checked one by one, so earlier tasks were
    # executed before the blocker, and an empty task list was a SUCCESS.
    tasks = GiveeTaskParser().parse(descriptions, event_id="1514")
    wishlist = FakeWishlistHandler()
    verifier = FakeVerifier([GiveeVerificationResult("SUCCESS", 1, "ok")] * 2)
    created_verifiers: list[object] = []

    def verifier_factory(page, *, captcha_provider=None):
        created_verifiers.append(page)
        return verifier

    result = asyncio.run(
        GiveeEventCycleRunner(
            wishlist_handler=wishlist,
            verifier_factory=verifier_factory,
        ).run(
            tasks=tasks,
            givee_page=SimpleNamespace(),
            steam_page=SimpleNamespace() if with_steam_context else None,
            steam_context=(
                SteamWishlistTaskContext(
                    app_id=1948450,
                    store_url="https://store.steampowered.com/app/1948450/",
                )
                if with_steam_context
                else None
            ),
        )
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == expected_reason
    assert result.task_results == ()
    assert result.givee_results == ()
    assert wishlist.calls == []
    assert verifier.calls == []
    assert created_verifiers == []
