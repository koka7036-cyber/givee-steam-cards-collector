"""Browser-first Givee task verification.

The implementation intentionally uses Givee's observed DOM verification flow
instead of a guessed HTTP API. It performs only the site's normal task-button
clicks and reports the resulting browser state.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Literal

from playwright.async_api import Locator, Page, TimeoutError as PlaywrightTimeoutError

from .captcha import CaptchaProvider
from .captcha_browser import solve_page_captcha
from .task_parser import GiveeTask


VerificationStatus = Literal["SUCCESS", "FAILED", "SKIPPED", "NEEDS_USER_ACTION"]


@dataclass(frozen=True)
class GiveeVerificationResult:
    """Result of one Givee browser verification operation."""

    status: VerificationStatus
    verified_tasks: int
    message: str


class GiveeBrowserVerifier:
    """Verify Givee tasks through the normal browser UI."""

    TASK_BUTTON_SELECTOR = ".event-action-buttons .glyphicon-refresh"
    TASK_ROW_SELECTOR = ".event-actions tr"
    CHECKING_SELECTOR = ".event-action-checking .glyphicon-refresh"
    RESULT_SELECTOR = "[data-result]"

    def __init__(
        self,
        page: Page,
        *,
        checking_grace_ms: int = 100,
        timeout_ms: int = 30_000,
        captcha_provider: CaptchaProvider | None = None,
    ) -> None:
        self._page = page
        self._checking_grace_ms = checking_grace_ms
        self._timeout_ms = timeout_ms
        self._captcha_provider = captcha_provider

    async def verify_task(
        self,
        task: GiveeTask,
        tasks: tuple[GiveeTask, ...],
    ) -> GiveeVerificationResult:
        """Verify one concrete task row, including repeated task descriptions.

        The occurrence is calculated from the normalized task list rather than
        from a hard-coded DOM position. This keeps repeated Wishlist rows
        addressable while preserving the same visible Givee click flow.
        """
        matching_tasks = [
            item for item in tasks
            if item.source_description == task.source_description
        ]
        if task not in matching_tasks:
            return GiveeVerificationResult(
                status="FAILED",
                verified_tasks=0,
                message=f"Task {task.task_id} is not present in the supplied task list.",
            )

        occurrence = matching_tasks.index(task)
        rows = self._page.locator(self.TASK_ROW_SELECTOR).filter(
            has_text=task.source_description
        )
        if await rows.count() <= occurrence:
            return GiveeVerificationResult(
                status="FAILED",
                verified_tasks=0,
                message=f"Givee task row not found for task {task.task_id}.",
            )

        row = rows.nth(occurrence)
        button = row.locator(self.TASK_BUTTON_SELECTOR)
        if await button.count() == 0 or not await button.is_visible():
            return GiveeVerificationResult(
                status="SKIPPED",
                verified_tasks=0,
                message=f"Givee verification button is unavailable for task {task.task_id}.",
            )

        await button.click()
        await asyncio.sleep(self._checking_grace_ms / 1000)

        if self._captcha_provider is not None:
            captcha_result = await solve_page_captcha(
                self._page,
                self._captcha_provider,
                timeout_ms=self._timeout_ms,
            )
            if captcha_result.status == "FAILED":
                return GiveeVerificationResult(
                    status="FAILED",
                    verified_tasks=0,
                    message=(
                        f"Givee CAPTCHA solving failed for task {task.task_id}: "
                        f"{captcha_result.message}"
                    ),
                )
            if captcha_result.status == "NEEDS_USER_ACTION":
                return GiveeVerificationResult(
                    status="NEEDS_USER_ACTION",
                    verified_tasks=0,
                    message=(
                        f"Givee CAPTCHA requires configuration or manual action "
                        f"for task {task.task_id}: {captcha_result.message}"
                    ),
                )

        try:
            await self._wait_for_checking_to_finish(button)
        except PlaywrightTimeoutError:
            return GiveeVerificationResult(
                status="FAILED",
                verified_tasks=0,
                message=f"Givee verification timed out for task {task.task_id}.",
            )

        if await self._login_required():
            return GiveeVerificationResult(
                status="NEEDS_USER_ACTION",
                verified_tasks=0,
                message="Givee requires account authentication before verification can continue.",
            )

        if not await self._task_is_verified(button):
            return GiveeVerificationResult(
                status="FAILED",
                verified_tasks=0,
                message=f"Givee did not show a verified state for task {task.task_id}.",
            )

        return GiveeVerificationResult(
            status="SUCCESS",
            verified_tasks=1,
            message=f"Givee verification completed for task {task.task_id}.",
        )

    async def verify_all(self) -> GiveeVerificationResult:
        """Click all currently available Givee verification buttons."""
        buttons = self._page.locator(self.TASK_BUTTON_SELECTOR)
        count = await buttons.count()

        if count == 0:
            return GiveeVerificationResult(
                status="SKIPPED",
                verified_tasks=0,
                message="No Givee verification buttons are currently available.",
            )

        verified = 0

        for index in range(count):
            button = buttons.nth(index)

            if not await button.is_visible():
                continue

            await button.click()
            await asyncio.sleep(self._checking_grace_ms / 1000)

            if self._captcha_provider is not None:
                captcha_result = await solve_page_captcha(
                    self._page,
                    self._captcha_provider,
                    timeout_ms=self._timeout_ms,
                )
                if captcha_result.status == "FAILED":
                    return GiveeVerificationResult(
                        status="FAILED",
                        verified_tasks=verified,
                        message=(
                            f"Givee CAPTCHA solving failed for task {index + 1}: "
                            f"{captcha_result.message}"
                        ),
                    )
                if captcha_result.status == "NEEDS_USER_ACTION":
                    return GiveeVerificationResult(
                        status="NEEDS_USER_ACTION",
                        verified_tasks=verified,
                        message=(
                            "Givee CAPTCHA requires configuration or manual action "
                            f"for task {index + 1}: {captcha_result.message}"
                        ),
                    )

            try:
                await self._wait_for_checking_to_finish(button)
            except PlaywrightTimeoutError:
                return GiveeVerificationResult(
                    status="FAILED",
                    verified_tasks=verified,
                    message=f"Givee verification timed out for task {index + 1}.",
                )

            if await self._login_required():
                return GiveeVerificationResult(
                    status="NEEDS_USER_ACTION",
                    verified_tasks=verified,
                    message="Givee requires account authentication before verification can continue.",
                )

            if not await self._task_is_verified(button):
                return GiveeVerificationResult(
                    status="FAILED",
                    verified_tasks=verified,
                    message=f"Givee did not show a verified state for task {index + 1}.",
                )

            verified += 1

        return GiveeVerificationResult(
            status="SUCCESS",
            verified_tasks=verified,
            message=f"Givee verification completed for {verified} task(s).",
        )

    async def collect_action_results(self) -> list[str]:
        """Collect the opaque data-result values prepared by Givee's frontend."""
        values = await self._page.locator(self.RESULT_SELECTOR).evaluate_all(
            """elements => elements
                .map(element => element.getAttribute('data-result'))
                .filter(value => value !== null && value !== '')"""
        )
        return [str(value) for value in values]

    async def _wait_for_checking_to_finish(self, button: Locator) -> None:
        """Wait until Givee removes its normal per-task checking indicator."""
        checking = button.locator(
            "xpath=ancestor::*[self::td or self::tr][1]"
        ).locator(self.CHECKING_SELECTOR)

        deadline = self._timeout_ms
        interval_ms = 100

        while deadline > 0:
            if await checking.count() == 0 or not await checking.first.is_visible():
                return

            await asyncio.sleep(interval_ms / 1000)
            deadline -= interval_ms

        raise PlaywrightTimeoutError(
            f"Givee task verification exceeded {self._timeout_ms} ms"
        )

    async def _task_is_verified(self, button: Locator) -> bool:
        """Require a visible Givee success state before counting a task."""
        row = button.locator("xpath=ancestor::*[self::td or self::tr][1]")
        success_label = row.locator(".label-success")
        return await success_label.count() > 0 and await success_label.is_visible()

    async def _login_required(self) -> bool:
        """Detect an authentication redirect without treating it as success."""
        return "/account/auth" in self._page.url
