"""Browser-first Givee task verification.

The implementation intentionally uses Givee's observed DOM verification flow
instead of a guessed HTTP API. It performs only the site's normal task-button
clicks and reports the resulting browser state.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Literal

from playwright.async_api import Page, TimeoutError as PlaywrightTimeoutError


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
    CHECKING_SELECTOR = ".event-action-checking .glyphicon-refresh"
    LOGIN_SELECTOR = 'a[href*="/account/auth"]'

    def __init__(
        self,
        page: Page,
        *,
        checking_grace_ms: int = 100,
        timeout_ms: int = 30_000,
    ) -> None:
        self._page = page
        self._checking_grace_ms = checking_grace_ms
        self._timeout_ms = timeout_ms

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

            verified += 1

        return GiveeVerificationResult(
            status="SUCCESS",
            verified_tasks=verified,
            message=f"Givee verification completed for {verified} task(s).",
        )

    async def _wait_for_checking_to_finish(self, button) -> None:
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

    async def _login_required(self) -> bool:
        """Detect an authentication redirect without treating it as success."""
        return await self._page.locator(self.LOGIN_SELECTOR).count() > 0
