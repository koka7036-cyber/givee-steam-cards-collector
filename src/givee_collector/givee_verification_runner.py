"""Run controlled Givee verification flows using a persistent browser profile.

The runner intentionally keeps account authentication outside source control and
only records redacted verification traces when explicitly requested.
"""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse

from playwright.async_api import BrowserContext, Page, async_playwright

from .captcha import CaptchaProvider, TwoCaptchaProvider
from .givee_event_cycle import GiveeEventCycleRunner, GiveeTaskCycleResult
from .givee_event_analyzer import GiveeEventAnalyzer
from .givee_reward import GiveeRewardSubmitter
from .givee_verification import GiveeBrowserVerifier, GiveeVerificationResult
from .steam_wishlist_cycle import SteamWishlistCycleRunner
from .steam_wishlist_handler import SteamWishlistHandler, SteamWishlistTaskContext
from .task_parser import GiveeTaskParser


def validate_event_url(event_url: str) -> str:
    parsed = urlparse(event_url)
    if parsed.scheme != "https" or parsed.netloc != "givee.club":
        raise ValueError("event_url must target https://givee.club")
    if not re.fullmatch(r"/(?:[a-z]{2}/)?event/\d+/?", parsed.path):
        raise ValueError("event_url must target a Givee event path")
    return event_url


def event_id_from_url(event_url: str) -> str | None:
    match = re.search(r"/event/(\d+)", urlparse(event_url).path)
    return match.group(1) if match else None


def _redact_trace_value(value: str) -> str:
    """Redact credential/token-like values before writing a trace."""
    sensitive = (
        "token",
        "secret",
        "password",
        "cookie",
        "csrf",
        "captcha",
        "session",
    )

    try:
        parsed_json = json.loads(value)
    except (TypeError, json.JSONDecodeError):
        parsed_json = None

    if parsed_json is not None:
        def has_sensitive_key(item) -> bool:
            if isinstance(item, dict):
                return any(
                    any(marker in key.lower() for marker in sensitive)
                    or has_sensitive_key(val)
                    for key, val in item.items()
                )
            if isinstance(item, list):
                return any(has_sensitive_key(val) for val in item)
            return False

        if not has_sensitive_key(parsed_json):
            return value

        def redact_json(item):
            if isinstance(item, dict):
                return {
                    key: "[REDACTED]"
                    if any(marker in key.lower() for marker in sensitive)
                    else redact_json(val)
                    for key, val in item.items()
                }
            if isinstance(item, list):
                return [redact_json(val) for val in item]
            return item

        return json.dumps(redact_json(parsed_json), ensure_ascii=False)

    try:
        pairs = parse_qsl(value, keep_blank_values=True)
    except ValueError:
        return value

    if not pairs:
        return value

    redacted = []
    for key, val in pairs:
        if any(marker in key.lower() for marker in sensitive):
            redacted.append((key, "[REDACTED]"))
        else:
            redacted.append((key, val))
    return urlencode(redacted)


async def capture_givee_verification_exchange(
    page: Page,
    trace_path: Path,
) -> None:
    """Capture one Givee action-check exchange without credentials or cookies."""
    pending: dict[int, dict[str, object]] = {}

    def on_request(request) -> None:
        parsed = urlparse(request.url)
        if request.method.upper() != "POST" or "/action/check/" not in parsed.path:
            return
        pending[id(request)] = {
            "request": {
                "url": request.url,
                "method": request.method,
                "body": _redact_trace_value(request.post_data or ""),
            }
        }

    async def on_response(response) -> None:
        request = response.request
        item = pending.pop(id(request), None)
        if item is None:
            return
        try:
            response_body = await response.text()
        except Exception:
            response_body = "[UNAVAILABLE]"
        item["response"] = {
            "status": response.status,
            "body": _redact_trace_value(response_body),
        }
        trace_path.parent.mkdir(parents=True, exist_ok=True)
        trace_path.write_text(
            json.dumps(item, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    page.on("request", on_request)
    page.on("response", on_response)


async def wait_for_manual_auth(
    page: Page,
    *,
    timeout_ms: int = 300_000,
    poll_ms: int = 1_000,
) -> bool:
    deadline = asyncio.get_running_loop().time() + timeout_ms / 1000
    while asyncio.get_running_loop().time() < deadline:
        if "/account/auth" not in page.url:
            return True
        await asyncio.sleep(poll_ms / 1000)
    return False


async def wait_for_steam_auth(
    page: Page,
    *,
    timeout_ms: int = 300_000,
    poll_ms: int = 1_000,
) -> bool:
    deadline = asyncio.get_running_loop().time() + timeout_ms / 1000
    while asyncio.get_running_loop().time() < deadline:
        if "/login" not in page.url:
            return True
        await asyncio.sleep(poll_ms / 1000)
    return False


async def _launch_context(
    playwright,
    profile_dir: Path,
    *,
    headless: bool,
):
    return await playwright.chromium.launch_persistent_context(
        user_data_dir=str(profile_dir),
        headless=headless,
    )


async def run_verification(
    *,
    event_url: str,
    profile_dir: Path,
    headless: bool = False,
    timeout_ms: int = 180_000,
    wait_for_login: bool = False,
    verification_trace_path: Path | None = None,
    claim_reward: bool = False,
    captcha_provider: CaptchaProvider | None = None,
) -> GiveeTaskCycleResult:
    validate_event_url(event_url)
    profile_dir.mkdir(parents=True, exist_ok=True)
    provider = captcha_provider or TwoCaptchaProvider()

    async with async_playwright() as playwright:
        context = await _launch_context(
            playwright,
            profile_dir,
            headless=headless,
        )
        try:
            pages = context.pages
            givee_page = pages[0] if pages else await context.new_page()
            await givee_page.goto(event_url, wait_until="domcontentloaded")
            if "/account/auth" in givee_page.url:
                if not wait_for_login:
                    return GiveeTaskCycleResult(
                        status="NEEDS_USER_ACTION",
                        task_results=(),
                        givee_results=(),
                        reason="givee_login_required",
                    )
                if not await wait_for_manual_auth(
                    givee_page,
                    timeout_ms=timeout_ms,
                ):
                    return GiveeTaskCycleResult(
                        status="NEEDS_USER_ACTION",
                        task_results=(),
                        givee_results=(),
                        reason="givee_manual_auth_timeout",
                    )
                await givee_page.goto(
                    event_url,
                    wait_until="domcontentloaded",
                )

            analyzer = GiveeEventAnalyzer()
            parsed_event = await analyzer.analyze(givee_page, event_url)
            tasks = GiveeTaskParser().parse(
                parsed_event.task_descriptions,
                event_id=parsed_event.event_id,
            )
            if verification_trace_path is not None:
                await capture_givee_verification_exchange(
                    givee_page,
                    verification_trace_path,
                )

            steam_page = await context.new_page()
            steam_context = None
            for task in tasks:
                if task.type == "STEAM_WISHLIST":
                    app_id = int(dict(task.parameters)["app_id"])
                    steam_context = SteamWishlistTaskContext(
                        app_id=app_id,
                        store_url=(
                            f"https://store.steampowered.com/app/{app_id}/"
                        ),
                    )
                    break

            if steam_context is not None:
                await steam_page.goto(
                    steam_context.store_url,
                    wait_until="domcontentloaded",
                )
                if "/login" in steam_page.url:
                    if not await wait_for_steam_auth(
                        steam_page,
                        timeout_ms=timeout_ms,
                    ):
                        return GiveeTaskCycleResult(
                            status="NEEDS_USER_ACTION",
                            task_results=(),
                            givee_results=(),
                            reason="steam_login_required",
                        )

            result = await GiveeEventCycleRunner(
                wishlist_handler=SteamWishlistHandler(),
                captcha_provider=provider,
            ).run(
                tasks=tasks,
                givee_page=givee_page,
                steam_page=steam_page if steam_context else None,
                steam_context=steam_context,
            )

            if claim_reward and result.status == "SUCCESS":
                reward_result = await GiveeRewardSubmitter(
                    captcha_provider=provider,
                ).submit(
                    givee_page,
                    event_id=parsed_event.event_id,
                    tasks=tasks,
                    givee_results=result.givee_results,
                )
                if reward_result.status != "SUCCESS":
                    return GiveeTaskCycleResult(
                        status=reward_result.status,
                        task_results=result.task_results,
                        givee_results=result.givee_results,
                        reason=f"reward_stage:{reward_result.reason}",
                    )

            return result
        finally:
            await context.close()


def _givee_result_for_task(
    task,
    tasks,
    givee_results,
):
    """Map a Givee result to its concrete task instance by list order."""
    try:
        task_index = tasks.index(task)
    except ValueError:
        return None
    return givee_results[task_index] if task_index < len(givee_results) else None


async def run_wishlist_cycle(
    *,
    event_url: str,
    profile_dir: Path,
    wishlist_occurrence: int,
    headless: bool = False,
    timeout_ms: int = 180_000,
    wait_for_login: bool = False,
    verification_trace_path: Path | None = None,
    claim_reward: bool = False,
    captcha_provider: CaptchaProvider | None = None,
):
    if wishlist_occurrence < 1:
        raise ValueError("wishlist_occurrence must be >= 1")

    validate_event_url(event_url)
    profile_dir.mkdir(parents=True, exist_ok=True)
    provider = captcha_provider or TwoCaptchaProvider()

    async with async_playwright() as playwright:
        context = await _launch_context(
            playwright,
            profile_dir,
            headless=headless,
        )
        try:
            pages = context.pages
            givee_page = pages[0] if pages else await context.new_page()
            await givee_page.goto(event_url, wait_until="domcontentloaded")
            if "/account/auth" in givee_page.url:
                if not wait_for_login:
                    return None
                if not await wait_for_manual_auth(
                    givee_page,
                    timeout_ms=timeout_ms,
                ):
                    return None
                await givee_page.goto(
                    event_url,
                    wait_until="domcontentloaded",
                )

            parsed_event = await GiveeEventAnalyzer().analyze(
                givee_page,
                event_url,
            )
            tasks = GiveeTaskParser().parse(
                parsed_event.task_descriptions,
                event_id=parsed_event.event_id,
            )
            matching = [
                task
                for task in tasks
                if task.type == "STEAM_WISHLIST"
            ]
            if wishlist_occurrence > len(matching):
                raise ValueError(
                    f"wishlist_occurrence {wishlist_occurrence} exceeds "
                    f"available Wishlist tasks ({len(matching)})"
                )
            task = matching[wishlist_occurrence - 1]
            app_id = int(dict(task.parameters)["app_id"])
            steam_page = await context.new_page()
            steam_context = SteamWishlistTaskContext(
                app_id=app_id,
                store_url=(
                    f"https://store.steampowered.com/app/{app_id}/"
                ),
            )
            await steam_page.goto(
                steam_context.store_url,
                wait_until="domcontentloaded",
            )
            if "/login" in steam_page.url:
                if not await wait_for_steam_auth(
                    steam_page,
                    timeout_ms=timeout_ms,
                ):
                    return None

            if verification_trace_path is not None:
                await capture_givee_verification_exchange(
                    givee_page,
                    verification_trace_path,
                )

            return await SteamWishlistCycleRunner(
                steam_handler=SteamWishlistHandler(),
                captcha_provider=provider,
            ).run(
                task=task,
                steam_page=steam_page,
                givee_page=givee_page,
                steam_context=steam_context,
                all_tasks=tasks,
            )
        finally:
            await context.close()
