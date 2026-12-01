"""Browser-first Givee task verification.

The implementation intentionally uses Givee's observed DOM verification flow
instead of a guessed HTTP API. It performs only the site's normal task-button
clicks and reports the resulting browser state.

Every decision is scoped to one task row. Row markers are read with native CSS
matching (``Element.matches``) over the row's descendants: Playwright's scoped
CSS ignores ancestor classes placed on the scope element itself, so a
``.event-action-checking`` class on the row or the table would be missed.
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass, replace
from typing import Literal
from urllib.parse import urlparse

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Locator, Page

from .captcha import CaptchaProvider
from .captcha_browser import solve_page_captcha
from .task_parser import GiveeTask


VerificationStatus = Literal["SUCCESS", "FAILED", "SKIPPED", "NEEDS_USER_ACTION"]

_VISIBLE_MATCH_SCRIPT = """(elements, selector) => elements.some(element =>
    element.matches(selector)
    && !!(element.offsetWidth || element.offsetHeight || element.getClientRects().length))"""

_ROW_DIAGNOSTIC_SCRIPT = """(elements, selectors) => {
    const visible = element => !!(
        element.offsetWidth || element.offsetHeight || element.getClientRects().length
    );
    const state = selector => {
        const matched = elements.filter(element => element.matches(selector));
        if (matched.length === 0) return 'absent';
        return matched.some(visible) ? 'visible' : 'hidden';
    };
    return {
        controls: elements
            .filter(element => element.matches(selectors.controls))
            .map(element => ({
                tag: element.tagName.toLowerCase(),
                classes: Array.from(element.classList),
                dataType: element.getAttribute('data-type') || '',
                visible: visible(element),
            })),
        checking: state(selectors.checking),
        verified: state(selectors.verified),
        auth: state(selectors.auth),
        dataResult: elements.some(element => element.hasAttribute('data-result')),
    };
}"""

_DIAGNOSTIC_CONTROL_LIMIT = 6


@dataclass(frozen=True)
class GiveeVerificationResult:
    """Result of one Givee browser verification operation.

    ``reason`` is a machine-readable code; ``message`` stays human-readable.
    """

    status: VerificationStatus
    verified_tasks: int
    message: str
    reason: str = ""


class GiveeBrowserVerifier:
    """Verify Givee tasks through the normal browser UI."""

    TASK_BUTTON_SELECTOR = ".event-action-buttons .glyphicon-refresh"
    TASK_ROW_SELECTOR = ".event-actions tr"
    CHECKING_SELECTOR = ".event-action-checking .glyphicon-refresh"
    RESULT_SELECTOR = "[data-result]"
    # Independent Givee userscripts treat a success-styled control in the
    # buttons cell as a completed row (INFERRED, not observed live yet).
    TASK_SUCCESS_SELECTOR = ".event-action-buttons .btn-success"
    # Anonymous visitors get links to the Givee login page instead of checks.
    AUTH_CONTROL_SELECTOR = '.event-action-buttons a[href*="/account/auth"]'

    def __init__(
        self,
        page: Page,
        *,
        checking_grace_ms: int = 100,
        timeout_ms: int = 30_000,
        captcha_provider: CaptchaProvider | None = None,
        poll_ms: int = 100,
    ) -> None:
        if poll_ms <= 0:
            raise ValueError("poll_ms must be > 0")
        self._page = page
        self._checking_grace_ms = checking_grace_ms
        self._timeout_ms = timeout_ms
        self._captcha_provider = captcha_provider
        self._poll_ms = poll_ms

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
        located = self._task_rows(task, tasks)
        if located is None:
            return GiveeVerificationResult(
                status="FAILED",
                verified_tasks=0,
                message=f"Task {task.task_id} is not present in the supplied task list.",
                reason="task_not_in_task_list",
            )

        rows, occurrence = located
        try:
            if await self._login_required():
                return self._login_result()
            row_count = await rows.count()
        except PlaywrightError as exc:
            return self._browser_error_result(task.task_id, exc, click_sent="no")

        if row_count <= occurrence:
            return GiveeVerificationResult(
                status="FAILED",
                verified_tasks=0,
                message=f"Givee task row not found for task {task.task_id}.",
                reason="task_row_not_found",
            )

        return await self._verify_row(rows.nth(occurrence), task.task_id)

    async def verify_all(self) -> GiveeVerificationResult:
        """Verify every task row that currently offers a Givee check."""
        rows = self._page.locator(self.TASK_ROW_SELECTOR)
        try:
            count = await rows.count()
        except PlaywrightError as exc:
            return self._browser_error_result("rows", exc, click_sent="no")

        verified = 0
        for index in range(count):
            result = await self._verify_row(rows.nth(index), str(index + 1))
            if result.reason in {"already_verified", "verification_control_missing"}:
                continue
            if result.status != "SUCCESS":
                return replace(result, verified_tasks=verified)
            verified += 1

        if verified == 0:
            return GiveeVerificationResult(
                status="SKIPPED",
                verified_tasks=0,
                message="No Givee verification buttons are currently available.",
                reason="no_unverified_controls",
            )

        return GiveeVerificationResult(
            status="SUCCESS",
            verified_tasks=verified,
            message=f"Givee verification completed for {verified} task(s).",
            reason="available_tasks_verified",
        )

    async def collect_action_results(self) -> list[str]:
        """Collect the opaque data-result values prepared by Givee's frontend."""
        values = await self._page.locator(self.RESULT_SELECTOR).evaluate_all(
            """elements => elements
                .map(element => element.getAttribute('data-result'))
                .filter(value => value !== null && value !== '')"""
        )
        return [str(value) for value in values]

    async def describe_task_row(
        self,
        task: GiveeTask,
        tasks: tuple[GiveeTask, ...],
    ) -> str:
        """Summarize one task row's verification markers for diagnostics.

        Only tag names, CSS classes, ``data-type`` values and marker states are
        reported. Row text, links, query strings and ``data-result`` values
        never reach the output.
        """
        parsed = urlparse(self._page.url)
        parts = [f"url={parsed.netloc}{parsed.path}"]
        located = self._task_rows(task, tasks)
        if located is None:
            parts.append("row=not_in_task_list")
            return "; ".join(parts)

        rows, occurrence = located
        try:
            row_count = await rows.count()
            if row_count <= occurrence:
                parts.append(f"row=missing:{occurrence + 1}/{row_count}")
                return "; ".join(parts)

            # The row itself is included: where Givee puts data-result is UNKNOWN.
            row_elements = rows.nth(occurrence).locator("xpath=descendant-or-self::*")
            state = await row_elements.evaluate_all(
                _ROW_DIAGNOSTIC_SCRIPT,
                {
                    "controls": (
                        ".event-action-buttons a, .event-action-buttons button"
                    ),
                    "checking": self.CHECKING_SELECTOR,
                    "verified": self.TASK_SUCCESS_SELECTOR,
                    "auth": self.AUTH_CONTROL_SELECTOR,
                },
            )
        except Exception as exc:
            parts.append(f"error={type(exc).__name__}")
            return "; ".join(parts)

        controls = [
            _describe_control(control)
            for control in state["controls"][:_DIAGNOSTIC_CONTROL_LIMIT]
        ]
        parts.extend(
            [
                f"row={occurrence + 1}/{row_count}",
                f"controls=[{', '.join(controls)}]",
                f"checking={state['checking']}",
                f"verified_marker={state['verified']}",
                f"auth_control={state['auth']}",
                f"data_result={'present' if state['dataResult'] else 'absent'}",
            ]
        )
        return "; ".join(parts)

    def _task_rows(
        self,
        task: GiveeTask,
        tasks: tuple[GiveeTask, ...],
    ) -> tuple[Locator, int] | None:
        """Return the rows sharing the task description and its occurrence."""
        matching_tasks = [
            item for item in tasks
            if item.source_description == task.source_description
        ]
        if task not in matching_tasks:
            return None

        rows = self._page.locator(self.TASK_ROW_SELECTOR).filter(
            has_text=task.source_description
        )
        return rows, matching_tasks.index(task)

    async def _verify_row(self, row: Locator, label: str) -> GiveeVerificationResult:
        """Check one row at most once and classify only that row's state."""
        click_sent = "no"
        try:
            if await self._login_required():
                return self._login_result()

            if await self._row_shows(row, self.TASK_SUCCESS_SELECTOR):
                return GiveeVerificationResult(
                    status="SUCCESS",
                    verified_tasks=1,
                    message=(
                        f"Givee already shows task {label} as verified; "
                        "no check was sent."
                    ),
                    reason="already_verified",
                )

            if await self._row_shows(row, self.AUTH_CONTROL_SELECTOR):
                return self._login_result()

            if await self._row_shows(row, self.CHECKING_SELECTOR):
                # A check is already running; clicking again would repeat it.
                return await self._wait_for_row_result(row, label, saw_checking=True)

            controls = row.locator(f"{self.TASK_BUTTON_SELECTOR}:visible")
            control_count = await controls.count()
            if control_count == 0:
                return GiveeVerificationResult(
                    status="NEEDS_USER_ACTION",
                    verified_tasks=0,
                    message=f"Givee verification button is unavailable for task {label}.",
                    reason="verification_control_missing",
                )
            if control_count > 1:
                return GiveeVerificationResult(
                    status="NEEDS_USER_ACTION",
                    verified_tasks=0,
                    message=(
                        f"Givee task {label} shows {control_count} verification "
                        "buttons; refusing to guess which one to use."
                    ),
                    reason="verification_control_ambiguous",
                )

            click_sent = "unknown"
            await controls.first.click()
            click_sent = "yes"
            await asyncio.sleep(self._checking_grace_ms / 1000)

            captcha_result = await self._solve_captcha(label)
            if captcha_result is not None:
                return captcha_result

            return await self._wait_for_row_result(row, label)
        except PlaywrightError as exc:
            return self._browser_error_result(label, exc, click_sent=click_sent)

    async def _solve_captcha(self, label: str) -> GiveeVerificationResult | None:
        """Solve a CAPTCHA presented by the normal flow, or stop safely."""
        if self._captcha_provider is None:
            return None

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
                    f"Givee CAPTCHA solving failed for task {label}: "
                    f"{captcha_result.message}"
                ),
                reason="captcha_failed",
            )
        if captcha_result.status == "NEEDS_USER_ACTION":
            return GiveeVerificationResult(
                status="NEEDS_USER_ACTION",
                verified_tasks=0,
                message=(
                    "Givee CAPTCHA requires configuration or manual action "
                    f"for task {label}: {captcha_result.message}"
                ),
                reason="captcha_requires_user_action",
            )
        return None

    async def _wait_for_row_result(
        self,
        row: Locator,
        label: str,
        *,
        saw_checking: bool = False,
    ) -> GiveeVerificationResult:
        """Poll one row until Givee shows a result; never re-send the check."""
        deadline = time.monotonic() + self._timeout_ms / 1000

        while True:
            if await self._login_required():
                return self._login_result()

            if await self._row_shows(row, self.CHECKING_SELECTOR):
                saw_checking = True
            elif await self._row_shows(row, self.TASK_SUCCESS_SELECTOR):
                return self._verified_result(label)
            elif saw_checking:
                # Givee may restyle the control shortly after the spinner stops.
                await asyncio.sleep(self._checking_grace_ms / 1000)
                if await self._row_shows(row, self.TASK_SUCCESS_SELECTOR):
                    return self._verified_result(label)
                if not await self._row_shows(row, self.CHECKING_SELECTOR):
                    return GiveeVerificationResult(
                        status="FAILED",
                        verified_tasks=0,
                        message=f"Givee did not show a verified state for task {label}.",
                        reason="not_verified_after_check",
                    )

            if time.monotonic() >= deadline:
                if saw_checking:
                    return GiveeVerificationResult(
                        status="NEEDS_USER_ACTION",
                        verified_tasks=0,
                        message=(
                            f"Givee verification timed out for task {label} after "
                            f"{self._timeout_ms} ms while the check was still "
                            "running; the result is unknown and the check was "
                            "not repeated."
                        ),
                        reason="checking_timeout",
                    )
                return GiveeVerificationResult(
                    status="NEEDS_USER_ACTION",
                    verified_tasks=0,
                    message=(
                        f"Givee showed no verification result for task {label} "
                        f"within {self._timeout_ms} ms; the check was not repeated."
                    ),
                    reason="result_not_shown",
                )

            await asyncio.sleep(self._poll_ms / 1000)

    async def _row_shows(self, row: Locator, selector: str) -> bool:
        """Return whether a visible element inside the row matches selector."""
        return bool(
            await row.locator("*").evaluate_all(_VISIBLE_MATCH_SCRIPT, selector)
        )

    async def _login_required(self) -> bool:
        """Detect an authentication redirect without treating it as success."""
        return "/account/auth" in self._page.url

    @staticmethod
    def _verified_result(label: str) -> GiveeVerificationResult:
        return GiveeVerificationResult(
            status="SUCCESS",
            verified_tasks=1,
            message=f"Givee verification completed for task {label}.",
            reason="verified_after_check",
        )

    @staticmethod
    def _login_result() -> GiveeVerificationResult:
        return GiveeVerificationResult(
            status="NEEDS_USER_ACTION",
            verified_tasks=0,
            message="Givee requires account authentication before verification can continue.",
            reason="givee_login_required",
        )

    @staticmethod
    def _browser_error_result(
        label: str,
        exc: PlaywrightError,
        *,
        click_sent: str,
    ) -> GiveeVerificationResult:
        # Only the error type is reported: Playwright messages can embed
        # page markup and URLs.
        error_type = type(exc).__name__
        return GiveeVerificationResult(
            status="FAILED",
            verified_tasks=0,
            message=(
                f"Browser error during Givee verification of task {label} "
                f"(check click sent: {click_sent}): {error_type}."
            ),
            reason=f"browser_error:{error_type}",
        )


def _describe_control(control: dict[str, object]) -> str:
    """Render one control as tag.classes[data-type] with safe characters only."""
    tag = _safe_token(str(control.get("tag", "")))
    classes = [
        _safe_token(str(item)) for item in control.get("classes", []) or []
    ]
    text = ".".join([tag, *[item for item in classes if item]])
    data_type = _safe_token(str(control.get("dataType", "")))
    if data_type:
        text += f"[data-type={data_type}]"
    if not control.get("visible"):
        text += "(hidden)"
    return text


def _safe_token(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.:-]", "", value)[:40]
