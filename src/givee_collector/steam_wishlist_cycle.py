"""Coordinate one Steam Wishlist action with one Givee verification step.

The cycle intentionally keeps the two states separate:
1. Steam-side action result.
2. Givee-side verification result.

It does not claim a task as successful unless both stages succeed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from playwright.async_api import Page

from .givee_verification import GiveeBrowserVerifier, GiveeVerificationResult
from .steam_wishlist_handler import (
    SteamWishlistHandler,
    SteamWishlistTaskContext,
    TaskExecutionResult,
)
from .task_parser import GiveeTask


CycleStatus = Literal["SUCCESS", "SKIPPED", "FAILED", "NEEDS_USER_ACTION"]


@dataclass(frozen=True)
class SteamWishlistCycleResult:
    """Combined result of one Steam Wishlist task cycle."""

    task_id: str
    status: CycleStatus
    steam_result: TaskExecutionResult
    givee_result: GiveeVerificationResult | None
    reason: str


class SteamWishlistCycleRunner:
    """Run the Steam action and then the normal Givee verification flow."""

    def __init__(
        self,
        *,
        steam_handler: SteamWishlistHandler | None = None,
        givee_verifier_factory=GiveeBrowserVerifier,
    ) -> None:
        self._steam_handler = steam_handler or SteamWishlistHandler()
        self._givee_verifier_factory = givee_verifier_factory

    async def run(
        self,
        *,
        task: GiveeTask,
        steam_page: Page,
        givee_page: Page,
        steam_context: SteamWishlistTaskContext,
    ) -> SteamWishlistCycleResult:
        """Execute the Steam action, then verify the Givee page normally.

        The current Givee verifier verifies all currently available verification
        buttons. Therefore this method is a cycle harness, not yet a proof that
        one specific repeated Wishlist row was independently verified.
        """
        steam_result = await self._steam_handler.execute(
            task,
            steam_page,
            steam_context,
        )

        if steam_result.status != "SUCCESS":
            return SteamWishlistCycleResult(
                task_id=task.task_id,
                status=steam_result.status,
                steam_result=steam_result,
                givee_result=None,
                reason=f"steam_stage:{steam_result.reason}",
            )

        givee_result = await self._givee_verifier_factory(givee_page).verify_task(
            task,
            (task,),
        )

        if givee_result.status == "SUCCESS":
            return SteamWishlistCycleResult(
                task_id=task.task_id,
                status="SUCCESS",
                steam_result=steam_result,
                givee_result=givee_result,
                reason="steam_action_and_givee_verification_succeeded",
            )

        return SteamWishlistCycleResult(
            task_id=task.task_id,
            status=givee_result.status,
            steam_result=steam_result,
            givee_result=givee_result,
            reason=f"givee_stage:{givee_result.message}",
        )
