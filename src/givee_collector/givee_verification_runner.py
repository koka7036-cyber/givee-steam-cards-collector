"""Explicit browser runner for one authenticated Givee verification cycle.

The runner uses a dedicated persistent Google Chrome profile supplied by
the user. It never reads or prints credentials, cookies, tokens, or browser
storage. It verifies Givee tasks only; reward submission is deliberately
out of scope.
"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
from urllib.parse import urlparse

from playwright.async_api import Page, async_playwright

from .givee_verification import GiveeBrowserVerifier, GiveeVerificationResult


def validate_givee_url(url: str) -> str:
    """Validate a Givee HTTPS URL."""
    parsed = urlparse(url)

    if parsed.scheme != "https" or parsed.netloc != "givee.club":
        raise ValueError("URL must be an HTTPS URL on givee.club")

    return url


def validate_event_url(event_url: str) -> str:
    """Validate a Givee event URL without network access."""
    validate_givee_url(event_url)
    parsed = urlparse(event_url)

    if "/event/" not in parsed.path:
        raise ValueError("event_url must point to a Givee event")

    return event_url


async def wait_for_manual_auth(
    page: Page,
    *,
    timeout_ms: int,
    poll_ms: int = 250,
) -> bool:
    """Wait for a user-controlled login to leave Givee's auth URL."""
    remaining = timeout_ms

    while remaining > 0:
        if "/account/auth" not in page.url:
            return True

        await asyncio.sleep(poll_ms / 1000)
        remaining -= poll_ms

    return False


async def run_verification(
    *,
    start_url: str | None = None,
    event_url: str | None = None,
    profile_dir: Path,
    headless: bool = False,
    timeout_ms: int = 30_000,
    wait_for_login: bool = False,
) -> GiveeVerificationResult:
    """Open one dedicated persistent Chrome profile and run the requested cycle."""
    if bool(start_url) == bool(event_url):
        raise ValueError("Exactly one of start_url or event_url must be provided")

    target_url = (
        validate_givee_url(start_url)
        if start_url is not None
        else validate_event_url(event_url)
    )

    profile_dir.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as playwright:
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=headless,
            channel="chrome",
        )

        try:
            page = await context.new_page()
            await page.goto(target_url, wait_until="domcontentloaded")

            if "/account/auth" in page.url:
                if not wait_for_login or headless:
                    return GiveeVerificationResult(
                        status="NEEDS_USER_ACTION",
                        verified_tasks=0,
                        message=(
                            "Givee redirected to authentication. "
                            "Sign in manually in this dedicated profile and retry."
                        ),
                    )

                authenticated = await wait_for_manual_auth(
                    page,
                    timeout_ms=timeout_ms,
                )

                if not authenticated:
                    return GiveeVerificationResult(
                        status="NEEDS_USER_ACTION",
                        verified_tasks=0,
                        message=(
                            "Manual Givee authentication did not complete "
                            f"within {timeout_ms} ms."
                        ),
                    )

            if start_url is not None:
                print("Givee start page is open.")
                print(f"Current URL: {page.url}")
                print("Browser will remain open until you press Ctrl+C.")

                while True:
                    await asyncio.sleep(1)

            verifier = GiveeBrowserVerifier(
                page,
                timeout_ms=timeout_ms,
            )

            return await verifier.verify_all()

        finally:
            await context.close()


def main() -> int:
    """Run one explicit Givee browser cycle from the command line."""
    parser = argparse.ArgumentParser(
        prog="givee-verify",
        description="Run one Givee browser verification cycle.",
    )

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--event-url")
    group.add_argument("--start-url")

    parser.add_argument("--profile-dir", required=True)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--wait-for-login", action="store_true")
    parser.add_argument("--timeout-ms", type=int, default=30_000)

    args = parser.parse_args()

    result = asyncio.run(
        run_verification(
            start_url=args.start_url,
            event_url=args.event_url,
            profile_dir=Path(args.profile_dir),
            headless=args.headless,
            timeout_ms=args.timeout_ms,
            wait_for_login=args.wait_for_login,
        )
    )

    print(
        f"{result.status}: {result.message} "
        f"(verified_tasks={result.verified_tasks})"
    )

    return 0 if result.status in {"SUCCESS", "SKIPPED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
