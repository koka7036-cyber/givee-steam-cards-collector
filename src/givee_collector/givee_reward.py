"""Givee reward submission through the site's normal event form.

The module keeps task verification and reward submission separate. It does not
construct a guessed HTTP client: it fills the observed event form in the
authenticated browser context and submits it normally.

Only the hCaptcha widget inside the event form is solved, and its token is put
into that form. What Givee shows after the submission is UNKNOWN: no page
marker is evidenced to mean that the reward was delivered, so a submission is
never reported as SUCCESS.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlparse

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page, TimeoutError as PlaywrightTimeoutError

from .captcha import CaptchaProvider
from .captcha_browser import solve_form_hcaptcha


RewardStatus = Literal["SUCCESS", "FAILED", "SKIPPED", "NEEDS_USER_ACTION"]

# Class names of the visible alerts only, never their text: a result page may
# show the reward key.
_VISIBLE_ALERT_CLASSES_SCRIPT = """(nodes) => {
    const classes = new Set();
    for (const node of nodes) {
        if (node.getClientRects().length === 0
                || getComputedStyle(node).visibility === 'hidden') {
            continue;
        }
        for (const name of node.classList) {
            if (/^alert-[a-z-]+$/.test(name)) {
                classes.add(name);
            }
        }
    }
    return [...classes].sort();
}"""


@dataclass(frozen=True)
class GiveeRewardResult:
    """Result of one Givee reward submission attempt.

    ``submitted`` turns True when the submit button is clicked: from then on
    the form may have reached Givee, whatever ``status`` says.
    """

    status: RewardStatus
    event_id: str
    message: str
    response_status: int | None = None
    final_url: str | None = None
    submitted: bool = False


class GiveeRewardSubmitter:
    """Submit the observed Givee event form after task verification."""

    FORM_SELECTOR = "#event-form"
    ACTIONS_SELECTOR = "#event-form input[name='actions']"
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
        before_submit: Callable[[], object] | None = None,
    ) -> GiveeRewardResult:
        """Fill and submit the event form once; never report SUCCESS.

        ``before_submit`` runs once every precondition holds, right before the
        click. If it raises, the form is not submitted.
        """
        form_count = await self._page.locator(self.FORM_SELECTOR).count()
        if form_count != 1:
            return _not_submitted(
                event_id,
                "Givee reward form was not found."
                if form_count == 0
                else f"Givee reward form is ambiguous: {form_count} forms matched.",
            )

        captcha_result = await solve_form_hcaptcha(
            self._page,
            self._captcha_provider,
            form_selector=self.FORM_SELECTOR,
            timeout_ms=self._timeout_ms,
        )
        if captcha_result.status != "SUCCESS":
            return _not_submitted(
                event_id,
                f"Givee CAPTCHA was not solved: {captcha_result.message}",
                status="FAILED" if captcha_result.status == "FAILED" else "NEEDS_USER_ACTION",
            )

        actions_field = self._page.locator(self.ACTIONS_SELECTOR)
        actions_count = await actions_field.count()
        if actions_count != 1:
            return _not_submitted(
                event_id,
                f"Expected one Givee reward actions field, found {actions_count}.",
            )
        await actions_field.evaluate(
            "(element, value) => { element.value = value; }",
            json.dumps(action_results, ensure_ascii=False),
        )

        submit_button = self._page.locator(self.SUBMIT_SELECTOR)
        button_count = await submit_button.count()
        if button_count != 1:
            return _not_submitted(
                event_id,
                f"Expected one Givee reward submit button, found {button_count}.",
            )

        if before_submit is not None:
            before_submit()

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
                    "Givee reward form was submitted, but no page load "
                    "followed; whether Givee received it is UNKNOWN. Check "
                    "the Givee event page in this browser profile."
                ),
                final_url=_url_without_query(self._page.url),
                submitted=True,
            )

        response_status = response.status if response is not None else None
        final_url = _url_without_query(self._page.url)
        if response_status is not None and response_status >= 400:
            return GiveeRewardResult(
                status="FAILED",
                event_id=event_id,
                message=(
                    f"Givee reward submission returned HTTP {response_status}. "
                    "Check the Givee event page in this browser profile."
                ),
                response_status=response_status,
                final_url=final_url,
                submitted=True,
            )

        return GiveeRewardResult(
            status="NEEDS_USER_ACTION",
            event_id=event_id,
            message=(
                "Givee reward form was submitted "
                f"(HTTP {response_status if response_status is not None else 'unknown'}, "
                f"page {urlparse(final_url).path}, "
                f"visible alerts: {await self._visible_alert_classes()}). "
                "Reward delivery is not confirmed: check the Givee event page "
                "in this browser profile."
            ),
            response_status=response_status,
            final_url=final_url,
            submitted=True,
        )

    async def _visible_alert_classes(self) -> str:
        """Describe the visible alerts by class name for the result message."""
        try:
            classes = await self._page.locator(".alert").evaluate_all(
                _VISIBLE_ALERT_CLASSES_SCRIPT
            )
        except PlaywrightError:
            return "unavailable"
        return ", ".join(classes) or "none"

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


def _not_submitted(
    event_id: str,
    message: str,
    *,
    status: RewardStatus = "NEEDS_USER_ACTION",
) -> GiveeRewardResult:
    """Return a result for a form that was left unsent."""
    return GiveeRewardResult(status=status, event_id=event_id, message=message)


def _url_without_query(url: str) -> str:
    """Drop the query and fragment, which may carry tokens."""
    return urlparse(url)._replace(params="", query="", fragment="").geturl()
