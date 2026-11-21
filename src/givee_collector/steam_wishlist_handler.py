"""Execute and verify the Steam-side state change for a Givee wishlist task.

The handler deliberately stops at the Steam-side result. Givee verification is
implemented separately in a later stage.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol


from .task_parser import GiveeTask


ActionStatus = Literal["SUCCESS", "SKIPPED", "FAILED", "NEEDS_USER_ACTION"]


@dataclass(frozen=True)
class SteamWishlistTaskContext:
    """Resolved Steam target required by the wishlist handler."""

    app_id: int
    store_url: str


@dataclass(frozen=True)
class TaskExecutionResult:
    """Result of one attempted Steam-side task action."""

    task_id: str
    status: ActionStatus
    reason: str


class LocatorLike(Protocol):
    async def count(self) -> int:
        """Return the number of matching elements."""

    async def is_visible(self) -> bool:
        """Return whether the first matching element is visible."""

    async def click(self) -> None:
        """Click the first matching element."""

    def locator(self, selector: str) -> "LocatorLike":
        """Return a nested locator."""


class PageLike(Protocol):
    url: str

    async def goto(self, url: str, *, wait_until: str = "domcontentloaded") -> object:
        """Navigate to a page."""

    def locator(self, selector: str) -> LocatorLike:
        """Return a page locator."""


class SteamWishlistHandler:
    """Move one Steam game to the wishlist and verify the Steam-side state."""

    _WISHLIST_SUCCESS_SELECTORS = (
        "#add_to_wishlist_area_success",
        ".queue_wishlist_ctn .queue_btn_active",
        ".btn_wishlist_active",
    )
    _WISHLIST_ADD_SELECTORS = (
        "#add_to_wishlist_area",
        ".queue_wishlist_ctn .add_to_wishlist",
        ".queue_wishlist_ctn .queue_wishlist_button",
        'a[href*="AddToWishlist"]',
    )

    async def execute(
        self,
        task: GiveeTask,
        page: PageLike,
        context: SteamWishlistTaskContext,
    ) -> TaskExecutionResult:
        """Execute one wishlist task without claiming Givee completion."""
        if task.type != "STEAM_WISHLIST":
            return TaskExecutionResult(
                task_id=task.task_id,
                status="FAILED",
                reason="task_type_mismatch",
            )

        if context.app_id <= 0:
            return TaskExecutionResult(
                task_id=task.task_id,
                status="FAILED",
                reason="invalid_app_id",
            )

        try:
            await page.goto(context.store_url, wait_until="domcontentloaded")

            if "/login" in page.url.lower():
                return TaskExecutionResult(
                    task_id=task.task_id,
                    status="NEEDS_USER_ACTION",
                    reason="steam_login_required",
                )

            if await self._first_visible(page, self._WISHLIST_SUCCESS_SELECTORS):
                return TaskExecutionResult(
                    task_id=task.task_id,
                    status="SUCCESS",
                    reason="already_on_wishlist",
                )

            add_control = await self._first_visible(
                page, self._WISHLIST_ADD_SELECTORS
            )
            if add_control is None:
                return TaskExecutionResult(
                    task_id=task.task_id,
                    status="NEEDS_USER_ACTION",
                    reason="wishlist_control_not_available",
                )

            await add_control.click()

            if await self._first_visible(page, self._WISHLIST_SUCCESS_SELECTORS):
                return TaskExecutionResult(
                    task_id=task.task_id,
                    status="SUCCESS",
                    reason="added_to_wishlist",
                )

            fail_area = page.locator("#add_to_wishlist_area_fail")
            if await fail_area.count() > 0 and await fail_area.is_visible():
                return TaskExecutionResult(
                    task_id=task.task_id,
                    status="FAILED",
                    reason="steam_rejected_wishlist_action",
                )

            return TaskExecutionResult(
                task_id=task.task_id,
                status="NEEDS_USER_ACTION",
                reason="wishlist_state_not_confirmed",
            )
        except Exception as exc:
            return TaskExecutionResult(
                task_id=task.task_id,
                status="FAILED",
                reason=f"steam_action_error:{type(exc).__name__}",
            )

    async def _first_visible(
        self,
        page: PageLike,
        selectors: tuple[str, ...],
    ) -> LocatorLike | None:
        """Return the first visible matching control from known Steam variants."""
        for selector in selectors:
            locator = page.locator(selector)
            if await locator.count() > 0 and await locator.is_visible():
                return locator
        return None
