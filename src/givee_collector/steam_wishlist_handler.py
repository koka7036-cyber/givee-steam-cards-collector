"""Execute and verify the Steam-side state change for a Givee wishlist task.

The handler deliberately stops at the Steam-side result. Givee verification is
implemented separately in a later stage.

Every Steam Store selector used here is backed by public evidence recorded in
``docs/исследования/STEAM-WISHLIST-DOM-2026-12-01.md``.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Literal, Protocol
from urllib.parse import urlparse


from .task_parser import GiveeTask


ActionStatus = Literal["SUCCESS", "SKIPPED", "FAILED", "NEEDS_USER_ACTION"]

# Anonymous store pages are not redirected to /login: Steam renders a
# "Sign in to add this item to your wishlist" link instead of the control.
_STEAM_STORE_LOGGED_OUT_SELECTORS = (
    '#queueActionsCtn a[href*="/login"]',
    '#global_action_menu a.global_action_link[href*="/login"]',
)
_STEAM_STORE_LOGGED_IN_SELECTOR = "#account_pulldown"
_STEAM_AGE_GATE_SELECTOR = "#app_agegate"
_STEAM_STORE_ERROR_SELECTOR = "#error_box"
_STEAM_ALREADY_OWNED_SELECTOR = ".game_area_already_owned"
_STEAM_STORE_DIAGNOSTIC_MARKERS = (
    ("account_menu", _STEAM_STORE_LOGGED_IN_SELECTOR),
    ("wishlist_sign_in_prompt", _STEAM_STORE_LOGGED_OUT_SELECTORS[0]),
    ("header_sign_in", _STEAM_STORE_LOGGED_OUT_SELECTORS[1]),
    ("queue_actions", "#queueActionsCtn"),
    ("wishlist_add", "#add_to_wishlist_area"),
    ("wishlist_success", "#add_to_wishlist_area_success"),
    ("wishlist_fail", "#add_to_wishlist_area_fail"),
    ("already_owned", _STEAM_ALREADY_OWNED_SELECTOR),
    ("age_gate", _STEAM_AGE_GATE_SELECTOR),
    ("error_box", _STEAM_STORE_ERROR_SELECTOR),
)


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


async def is_steam_store_logged_out(page: PageLike) -> bool:
    """Return whether a Steam Store page shows the anonymous sign-in state."""
    for selector in _STEAM_STORE_LOGGED_OUT_SELECTORS:
        if await page.locator(selector).count() > 0:
            return True
    return False


async def is_steam_store_logged_in(page: PageLike) -> bool:
    """Return whether a Steam Store page shows the signed-in account menu."""
    if "/login" in page.url.lower() or await is_steam_store_logged_out(page):
        return False
    return await page.locator(_STEAM_STORE_LOGGED_IN_SELECTOR).count() > 0


async def describe_steam_store_page(page: PageLike) -> str:
    """Summarize known Steam Store markers without reading page text.

    Only the URL host/path and marker states are reported, so account names,
    query strings and other page content never reach the output.
    """
    parsed = urlparse(page.url)
    parts = [f"url={parsed.netloc}{parsed.path}"]
    for name, selector in _STEAM_STORE_DIAGNOSTIC_MARKERS:
        parts.append(f"{name}={await _marker_state(page, selector)}")
    return "; ".join(parts)


async def _marker_state(page: PageLike, selector: str) -> str:
    try:
        locator = page.locator(selector)
        count = await locator.count()
        if count == 0:
            return "absent"
        if count > 1:
            return f"present:{count}"
        return "visible" if await locator.is_visible() else "hidden"
    except Exception as exc:
        return f"error:{type(exc).__name__}"


class SteamWishlistHandler:
    """Move one Steam game to the wishlist and verify the Steam-side state."""

    _WISHLIST_SUCCESS_SELECTORS = ("#add_to_wishlist_area_success",)
    _WISHLIST_ADD_SELECTORS = (
        "#add_to_wishlist_area",
        'a[href*="AddToWishlist"]',
    )
    _WISHLIST_FAIL_SELECTORS = ("#add_to_wishlist_area_fail",)

    def __init__(
        self,
        *,
        result_timeout_ms: int = 10_000,
        poll_ms: int = 250,
    ) -> None:
        if result_timeout_ms < 0:
            raise ValueError("result_timeout_ms must be >= 0")
        if poll_ms <= 0:
            raise ValueError("poll_ms must be > 0")
        self._result_timeout_ms = result_timeout_ms
        self._poll_ms = poll_ms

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

            # Checked before any click: Steam answers an anonymous
            # AddToWishlist with a login dialog and redirect, not a result.
            if "/login" in page.url.lower() or await is_steam_store_logged_out(
                page
            ):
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
                    reason=await self._missing_control_reason(page),
                )

            await add_control.click()
            return await self._wait_for_wishlist_result(task, page)
        except Exception as exc:
            return TaskExecutionResult(
                task_id=task.task_id,
                status="FAILED",
                reason=f"steam_action_error:{type(exc).__name__}",
            )

    async def _missing_control_reason(self, page: PageLike) -> str:
        """Explain a missing wishlist control using known Steam page states."""
        if "/agecheck" in page.url.lower() or await page.locator(
            _STEAM_AGE_GATE_SELECTOR
        ).count() > 0:
            return "steam_age_check_required"
        if await page.locator(_STEAM_STORE_ERROR_SELECTOR).count() > 0:
            return "steam_store_page_unavailable"
        # Owned is reported separately: Givee has not confirmed that a game in
        # the library satisfies a Wishlist task.
        if await page.locator(_STEAM_ALREADY_OWNED_SELECTOR).count() > 0:
            return "steam_game_already_owned"
        return "wishlist_control_not_available"

    async def _wait_for_wishlist_result(
        self,
        task: GiveeTask,
        page: PageLike,
    ) -> TaskExecutionResult:
        """Wait for Steam's asynchronous AddToWishlist response to render."""
        remaining_ms = self._result_timeout_ms
        while True:
            if await self._first_visible(page, self._WISHLIST_SUCCESS_SELECTORS):
                return TaskExecutionResult(
                    task_id=task.task_id,
                    status="SUCCESS",
                    reason="added_to_wishlist",
                )

            if await self._first_visible(page, self._WISHLIST_FAIL_SELECTORS):
                return TaskExecutionResult(
                    task_id=task.task_id,
                    status="FAILED",
                    reason="steam_rejected_wishlist_action",
                )

            if remaining_ms <= 0:
                return TaskExecutionResult(
                    task_id=task.task_id,
                    status="NEEDS_USER_ACTION",
                    reason="wishlist_state_not_confirmed",
                )

            await asyncio.sleep(self._poll_ms / 1000)
            remaining_ms -= self._poll_ms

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
