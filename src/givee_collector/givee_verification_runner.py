"""Explicit browser runner for one authenticated Givee verification cycle.

The runner uses a dedicated persistent Playwright profile supplied by the user.
It never reads or prints credentials, cookies, tokens, or browser storage.
It verifies Givee tasks only; reward submission is deliberately out of scope.
"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
from urllib.parse import urlparse

from playwright.async_api import async_playwright

from .givee_verification import GiveeBrowserVerifier, GiveeVerificationResult


def validate_event_url(event_url: str) -> str:
    """Validate and normalize a Givee event URL without network access."""
    parsed = urlparse(event_url)
    if parsed.scheme != "https" or parsed.netloc != "givee.club":
        raise ValueError("event_url must be an HTTPS URL on givee.club")
    if "/event/" not in parsed.path:
        raise ValueError("event_url must point to a Givee event")
    return event_url


async def run_verification(
    *,
    event_url: str,
    profile_dir: Path,
    headless: bool = False,
    timeout_ms: int = 30_000,
) -> GiveeVerificationResult:
    """Open one dedicated persistent browser profile and verify one event."""
    validate_event_url(event_url)
    profile_dir.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as playwright:
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=headless,
        )
        try:
            page = await context.new_page()
            await page.goto(event_url, wait_until="domcontentloaded")

            if "/account/auth" in page.url:
                return GiveeVerificationResult(
                    status="NEEDS_USER_ACTION",
                    verified_tasks=0,
                    message=(
                        "Givee redirected to authentication. "
                        "Sign in manually in this dedicated profile and retry."
                    ),
                )

            verifier = GiveeBrowserVerifier(page, timeout_ms=timeout_ms)
            return await verifier.verify_all()
        finally:
            await context.close()


def main() -> int:
    """Run one explicit verification cycle from the command line."""
    parser = argparse.ArgumentParser(
        prog="givee-verify",
        description="Verify Givee tasks for one event using a dedicated browser profile.",
    )
    parser.add_argument("--event-url", required=True)
    parser.add_argument("--profile-dir", required=True)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--timeout-ms", type=int, default=30_000)
    args = parser.parse_args()

    result = asyncio.run(
        run_verification(
            event_url=args.event_url,
            profile_dir=Path(args.profile_dir),
            headless=args.headless,
            timeout_ms=args.timeout_ms,
        )
    )
    print(
        f"{result.status}: {result.message} "
        f"(verified_tasks={result.verified_tasks})"
    )
    return 0 if result.status in {"SUCCESS", "SKIPPED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
