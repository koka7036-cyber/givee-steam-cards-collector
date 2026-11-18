from __future__ import annotations

import asyncio
from types import SimpleNamespace

from givee_collector.steam_wishlist_cycle import SteamWishlistCycleRunner
from givee_collector.steam_wishlist_handler import (
    SteamWishlistTaskContext,
    TaskExecutionResult,
)
from givee_collector.givee_verification import GiveeVerificationResult
from givee_collector.task_parser import GiveeTask


def wishlist_task() -> GiveeTask:
    return GiveeTask(
        task_id="1508:5",
        type="STEAM_WISHLIST",
        target="steam_game",
        parameters=(),
        required=True,
        status="DISCOVERED",
        source_description="Wishlist this game on Steam store",
    )


class FakeSteamHandler:
    def __init__(self, result: TaskExecutionResult) -> None:
        self.result = result
        self.calls = 0

    async def execute(self, task, page, context):
        self.calls += 1
        return self.result


class FakeVerifier:
    def __init__(self, result: GiveeVerificationResult, calls: list[str]) -> None:
        self.result = result
        self.calls = calls

    async def verify_all(self):
        self.calls.append("givee")
        return self.result


def test_cycle_stops_before_givee_when_steam_action_fails() -> None:
    steam = FakeSteamHandler(
        TaskExecutionResult(
            task_id="1508:5",
            status="FAILED",
            reason="steam_rejected_wishlist_action",
        )
    )
    calls: list[str] = []

    def verifier_factory(page):
        return FakeVerifier(
            GiveeVerificationResult("SUCCESS", 1, "ok"),
            calls,
        )

    result = asyncio.run(
        SteamWishlistCycleRunner(
            steam_handler=steam,
            givee_verifier_factory=verifier_factory,
        ).run(
            task=wishlist_task(),
            steam_page=SimpleNamespace(),
            givee_page=SimpleNamespace(),
            steam_context=SteamWishlistTaskContext(
                app_id=2792610,
                store_url="https://store.steampowered.com/app/2792610/",
            ),
        )
    )

    assert result.status == "FAILED"
    assert result.reason == "steam_stage:steam_rejected_wishlist_action"
    assert result.givee_result is None
    assert calls == []


def test_cycle_requires_both_stages_for_success() -> None:
    steam = FakeSteamHandler(
        TaskExecutionResult(
            task_id="1508:5",
            status="SUCCESS",
            reason="added_to_wishlist",
        )
    )
    calls: list[str] = []

    def verifier_factory(page):
        return FakeVerifier(
            GiveeVerificationResult("SUCCESS", 1, "Givee verification completed."),
            calls,
        )

    result = asyncio.run(
        SteamWishlistCycleRunner(
            steam_handler=steam,
            givee_verifier_factory=verifier_factory,
        ).run(
            task=wishlist_task(),
            steam_page=SimpleNamespace(),
            givee_page=SimpleNamespace(),
            steam_context=SteamWishlistTaskContext(
                app_id=2792610,
                store_url="https://store.steampowered.com/app/2792610/",
            ),
        )
    )

    assert result.status == "SUCCESS"
    assert result.reason == "steam_action_and_givee_verification_succeeded"
    assert result.givee_result is not None
    assert calls == ["givee"]


def test_cycle_propagates_givee_user_action_requirement() -> None:
    steam = FakeSteamHandler(
        TaskExecutionResult(
            task_id="1508:5",
            status="SUCCESS",
            reason="already_on_wishlist",
        )
    )

    def verifier_factory(page):
        return FakeVerifier(
            GiveeVerificationResult(
                "NEEDS_USER_ACTION",
                0,
                "Givee requires account authentication.",
            ),
            [],
        )

    result = asyncio.run(
        SteamWishlistCycleRunner(
            steam_handler=steam,
            givee_verifier_factory=verifier_factory,
        ).run(
            task=wishlist_task(),
            steam_page=SimpleNamespace(),
            givee_page=SimpleNamespace(),
            steam_context=SteamWishlistTaskContext(
                app_id=2792610,
                store_url="https://store.steampowered.com/app/2792610/",
            ),
        )
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason.startswith("givee_stage:")
