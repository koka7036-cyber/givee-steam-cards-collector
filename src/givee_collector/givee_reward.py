"""Givee reward submission through the site's normal event form.

The module keeps task verification and reward submission separate. It does not
construct a guessed HTTP client: it fills the observed event form in the
authenticated browser context and submits it normally.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Literal

from playwright.async_api import Page, TimeoutError as PlaywrightTimeoutError

from .captcha import CaptchaProvider
from .captcha_browser import solve_page_captcha


RewardStatus = Literal["SUCCESS", "FAILED", "SKIPPED", "NEEDS_USER_ACTION"]


@dataclass(frozen=True)
class GiveeRewardResult:
    """Result of one Givee reward submission attempt."""

    status: RewardStatus
    event_id: str
    message: str
    response_status: int | None = None
    final_url: str | None = None


class GiveeRewardSubmitter:
    """Submit the observed Givee event form after task verification."""

    FORM_SELECTOR = "#event-form"
    ACTIONS_SELECTOR = "input[name='actions']"
    SUBMIT_SELECTOR = "#submitEventActions"

    def __init__(
        self,
        page: Page,
        captcha_provider: CaptchaProvider,
        *,
        timeout_ms: int = 30_000,
    ) -> None:
        self._page = page
        self._captcha_provider = captcha_provider
        self._timeout_ms = timeout_ms

    async def submit(
        self,
        *,
        event_id: str,
        action_results: list[str],
    ) -> GiveeRewardResult:
        """Solve the configured CAPTCHA and submit the normal Givee form."""
        form = self._page.locator(self.FORM_SELECTOR)
        if await form.count() == 0:
            return GiveeRewardResult(
                status="NEEDS_USER_ACTION",
                event_id=event_id,
                message="Givee reward form was not found.",
            )

        captcha_result = await solve_page_captcha(
            self._page,
            self._captcha_provider,
            timeout_ms=self._timeout_ms,
        )

        if captcha_result.status != "SUCCESS":
            return GiveeRewardResult(
                status=(
                    "NEEDS_USER_ACTION"
                    if captcha_result.status in {"SKIPPED", "NOT_CONFIGURED", "UNSUPPORTED"}
                    else "FAILED"
                ),
                event_id=event_id,
                message=(
                    "Givee CAPTCHA was not solved: "
                    f"{captcha_result.message}."
                ),
            )

        actions_field = self._page.locator(self.ACTIONS_SELECTOR)
        if await actions_field.count() == 0:
            return GiveeRewardResult(
                status="NEEDS_USER_ACTION",
                event_id=event_id,
                message="Givee reward actions field was not found.",
            )

        serialized_actions = json.dumps(action_results, ensure_ascii=False)
        await actions_field.evaluate(
            "(element, value) => { element.value = value; }",
            serialized_actions,
        )

        submit_button = self._page.locator(self.SUBMIT_SELECTOR)
        if await submit_button.count() == 0:
            return GiveeRewardResult(
                status="NEEDS_USER_ACTION",
                event_id=event_id,
                message="Givee reward submit button was not found.",
            )

        try:
            async with self._page.expect_navigation(
                wait_until="domcontentloaded",
                timeout=self._timeout_ms,
            ) as navigation_info:
                await submit_button.click()
            response = await navigation_info.value
        except PlaywrightTimeoutError:
            return GiveeRewardResult(
                status="NEEDS_USER_ACTION",
                event_id=event_id,
                message=(
                    "Givee reward form did not complete navigation after submission. "
                    "The server response was not confirmed."
                ),
                final_url=self._page.url,
            )

        response_status = response.status if response is not None else None
        if response_status is not None and response_status >= 400:
            return GiveeRewardResult(
                status="FAILED",
                event_id=event_id,
                message=f"Givee reward submission returned HTTP {response_status}.",
                response_status=response_status,
                final_url=self._page.url,
            )

        success_locator = self._page.locator(
            ".alert-success, .alert.alert-success"
        )
        if await success_locator.count() > 0 and await success_locator.first.is_visible():
            return GiveeRewardResult(
                status="SUCCESS",
                event_id=event_id,
                message="Givee reward submission completed with a visible success state.",
                response_status=response_status,
                final_url=self._page.url,
            )

        return GiveeRewardResult(
            status="NEEDS_USER_ACTION",
            event_id=event_id,
            message=(
                "Givee reward form submitted, but no unambiguous success state "
                "was detected. Reward delivery remains unconfirmed."
            ),
            response_status=response_status,
            final_url=self._page.url,
        )

    async def _inject_captcha_token(self, token: str) -> None:
        """Populate the standard hCaptcha response fields without logging token."""
        await self._page.evaluate(
            """(token) => {
                const names = ['h-captcha-response', 'g-recaptcha-response'];
                for (const name of names) {
                    let field = document.querySelector(
                        'textarea[name="' + name + '"]'
                    );
                    if (!field) {
                        field = document.createElement('textarea');
                        field.name = name;
                        field.style.display = 'none';
                        document.body.appendChild(field);
                    }
                    field.value = token;
                    field.dispatchEvent(new Event('input', {bubbles: true}));
                    field.dispatchEvent(new Event('change', {bubbles: true}));
                }
            }""",
            token,
        )
