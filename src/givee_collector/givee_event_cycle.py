"""Execute one complete Givee event cycle for currently supported task types.

The cycle is intentionally conservative: it starts only when every task has an
explicit capability, so an event is never partially executed. Steam Wishlist
uses the Steam-side handler first; email and Steam-level tasks use Givee's
normal browser verification button.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from playwright.async_api import Page

from .captcha import CaptchaProvider
from .givee_verification import GiveeBrowserVerifier, GiveeVerificationResult
from .steam_wishlist_handler import (
    SteamWishlistHandler,
    SteamWishlistTaskContext,
    TaskExecutionResult,
)
from .task_capability_registry import TaskCapabilityRegistry
from .task_parser import GiveeTask


CycleStatus = Literal["SUCCESS", "SKIPPED", "FAILED", "NEEDS_USER_ACTION"]


@dataclass(frozen=True)
class GiveeTaskCycleResult:
    """Result of one complete event task cycle."""

    status: CycleStatus
    task_results: tuple[TaskExecutionResult, ...]
    givee_results: tuple[GiveeVerificationResult, ...]
    reason: str


def cycle_task_blocker(
    tasks: tuple[GiveeTask, ...],
    registry: TaskCapabilityRegistry | None = None,
) -> str | None:
    """Return why the cycle cannot complete these tasks, or None if it can.

    Only event content is checked here; runtime context is checked by the
    runner. An empty task list is a blocker: there is nothing to verify.
    """
    if not tasks:
        return "no_tasks_found"
    registry = registry or TaskCapabilityRegistry()
    for task in tasks:
        capability = registry.assess(task).capability
        if capability.status != "SUPPORTED" and task.type != "STEAM_WISHLIST":
            return f"required_task_not_supported:{task.task_id}:{task.type}"
    return None


class GiveeEventCycleRunner:
    """Run every required task for an event when a handler is supported."""

    def __init__(
        self,
        *,
        wishlist_handler: SteamWishlistHandler | None = None,
        verifier_factory=GiveeBrowserVerifier,
        captcha_provider: CaptchaProvider | None = None,
    ) -> None:
        self._wishlist_handler = wishlist_handler or SteamWishlistHandler()
        self._verifier_factory = verifier_factory
        self._captcha_provider = captcha_provider
        self._registry = TaskCapabilityRegistry()

    async def run(
        self,
        *,
        tasks: tuple[GiveeTask, ...],
        givee_page: Page,
        steam_page: Page | None,
        steam_context: SteamWishlistTaskContext | None,
    ) -> GiveeTaskCycleResult:
        """Execute all required tasks, preserving each task instance.

        Every task is checked before the first action, so an event that the
        cycle cannot complete is left untouched instead of partially done.
        """
        blocker = cycle_task_blocker(tasks, self._registry)
        if blocker is None and (steam_page is None or steam_context is None):
            blocker = next(
                (
                    f"steam_context_missing:{task.task_id}"
                    for task in tasks
                    if task.type == "STEAM_WISHLIST"
                ),
                None,
            )
        if blocker is not None:
            return GiveeTaskCycleResult(
                status="NEEDS_USER_ACTION",
                task_results=(),
                givee_results=(),
                reason=blocker,
            )

        task_results: list[TaskExecutionResult] = []
        givee_results: list[GiveeVerificationResult] = []
        verifier = self._verifier_factory(
            givee_page,
            captcha_provider=self._captcha_provider,
        )

        for task in tasks:
            if task.type == "STEAM_WISHLIST":
                # The preflight above guarantees the Steam page and context.
                steam_result = await self._wishlist_handler.execute(
                    task,
                    steam_page,
                    steam_context,
                )
                task_results.append(steam_result)
                if steam_result.status != "SUCCESS":
                    return GiveeTaskCycleResult(
                        status=steam_result.status,
                        task_results=tuple(task_results),
                        givee_results=tuple(givee_results),
                        reason=f"steam_stage:{steam_result.reason}",
                    )

            givee_result = await verifier.verify_task(task, tasks)
            givee_results.append(givee_result)
            if givee_result.status != "SUCCESS":
                return GiveeTaskCycleResult(
                    status=givee_result.status,
                    task_results=tuple(task_results),
                    givee_results=tuple(givee_results),
                    reason=f"givee_stage:{givee_result.message}",
                )

        return GiveeTaskCycleResult(
            status="SUCCESS",
            task_results=tuple(task_results),
            givee_results=tuple(givee_results),
            reason="all_supported_required_tasks_completed",
        )
