"""Browser-side CAPTCHA orchestration using the configured provider.

This module detects token-based CAPTCHA widgets on the current page and uses
the normal page form/callback fields to inject the provider token. It does not
attempt to defeat non-token anti-bot controls or mandatory phone verification.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

from playwright.async_api import Page

from .captcha import CaptchaProvider, CaptchaRequest


@dataclass(frozen=True)
class CaptchaPageResult:
    """Outcome of one page CAPTCHA pass."""

    status: str
    challenge_type: str | None
    message: str


async def solve_page_captcha(
    page: Page,
    provider: CaptchaProvider,
    *,
    timeout_ms: int = 180_000,
) -> CaptchaPageResult:
    """Solve a detectable token CAPTCHA on the current page, if present."""
    challenge = await _detect_challenge(page)
    if challenge is None:
        return CaptchaPageResult(
            status="SKIPPED",
            challenge_type=None,
            message="No supported token CAPTCHA was detected on the page.",
        )

    result = await asyncio.to_thread(
        provider.solve,
        CaptchaRequest(
            site_key=challenge["site_key"],
            page_url=page.url,
            challenge_type=challenge["challenge_type"],
            action=challenge.get("action"),
            min_score=challenge.get("min_score"),
            enterprise=bool(challenge.get("enterprise")),
            api_domain=challenge.get("api_domain"),
        ),
    )

    if result.status != "SUCCESS" or not result.token:
        if result.status == "NOT_CONFIGURED" and result.error_code == "captcha_api_key_missing":
            return CaptchaPageResult(
                status="NEEDS_USER_ACTION",
                challenge_type=challenge["challenge_type"],
                message="CAPTCHA_API_KEY missing",
            )
        return CaptchaPageResult(
            status=(
                "NEEDS_USER_ACTION"
                if result.status in {"NOT_CONFIGURED", "UNSUPPORTED"}
                else "FAILED"
            ),
            challenge_type=challenge["challenge_type"],
            message=(
                "CAPTCHA provider did not return a usable token: "
                f"{result.error_code or result.status}."
            ),
        )

    await _inject_token(page, result.token)
    return CaptchaPageResult(
        status="SUCCESS",
        challenge_type=challenge["challenge_type"],
        message="CAPTCHA token injected into the current page.",
    )


async def _detect_challenge(page: Page) -> dict[str, object] | None:
    """Detect the most concrete token CAPTCHA configuration available."""
    hcaptcha = page.locator(".h-captcha[data-sitekey]")
    if await hcaptcha.count() > 0:
        site_key = await hcaptcha.first.get_attribute("data-sitekey")
        if site_key:
            return {
                "challenge_type": "hcaptcha",
                "site_key": site_key,
            }

    recaptcha_v2 = page.locator(".g-recaptcha[data-sitekey]")
    if await recaptcha_v2.count() > 0:
        site_key = await recaptcha_v2.first.get_attribute("data-sitekey")
        if site_key:
            enterprise = (
                await recaptcha_v2.first.get_attribute("data-enterprise")
            ) == "true"
            return {
                "challenge_type": (
                    "recaptcha-v2-enterprise"
                    if enterprise
                    else "recaptcha-v2"
                ),
                "site_key": site_key,
            }

    v3 = page.locator(
        "script[src*='recaptcha/api.js?render='], "
        "script[src*='recaptcha/enterprise.js?render=']"
    )
    if await v3.count() > 0:
        src = await v3.first.get_attribute("src")
        if src:
            parsed = urlparse(src)
            render_values = parse_qs(parsed.query).get("render", [])
            if render_values and render_values[0]:
                action = None
                action_locator = page.locator(
                    "[data-sitekey][data-action], [data-recaptcha-action]"
                )
                if await action_locator.count() > 0:
                    action = (
                        await action_locator.first.get_attribute("data-action")
                        or await action_locator.first.get_attribute(
                            "data-recaptcha-action"
                        )
                    )
                return {
                    "challenge_type": "recaptcha-v3",
                    "site_key": render_values[0],
                    "action": action,
                    "enterprise": "enterprise.js" in src,
                }

    return None


async def _inject_token(page: Page, token: str) -> None:
    """Populate standard response fields without logging the token."""
    await page.evaluate(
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
