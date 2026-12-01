"""Explicit browser runner for one authenticated Givee verification cycle.

The runner uses a dedicated persistent Google Chrome profile supplied by
the user. It never reads or prints credentials, cookies, tokens, or browser
storage. Reward submission runs only with an explicit ``--claim-reward`` and a
``--history-db`` for one named event; the history keeps the reward form from
being submitted twice. The opt-in auto mode first selects one public event in a
separate anonymous browser, then runs the same cycle for it.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import re
import sqlite3
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page, async_playwright

from .event_analyzer import GiveeEventAnalyzer
from .captcha import TwoCaptchaProvider
from .captcha_browser import solve_page_captcha
from .givee_client import GiveeClient
from .givee_reward import GiveeRewardResult, GiveeRewardSubmitter
from .givee_event_cycle import GiveeEventCycleRunner, GiveeTaskCycleResult
from .givee_verification import GiveeBrowserVerifier, GiveeVerificationResult
from .pipeline import DiscoveryPipelineResult, GiveeDiscoveryPipeline
from .runtime_account import RuntimeAccount, RuntimeAccountError, load_runtime_account
from .steam_wishlist_cycle import SteamWishlistCycleResult
from .steam_wishlist_handler import (
    TaskExecutionResult,
    describe_steam_store_page,
    is_steam_store_logged_in,
    is_steam_store_logged_out,
)
from .task_parser import GiveeTask, GiveeTaskParser
from .verification_history import (
    ActionStage,
    CycleStage,
    VerificationHistory,
    history_account_key,
)
from .wishlist_event_selection import (
    UnprocessedEventSource,
    select_wishlist_cycle_event,
)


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


def event_id_from_url(url: str) -> str | None:
    """Extract the event ID from a Givee event URL, if present."""
    parsed = urlparse(url)
    parts = [part for part in parsed.path.split("/") if part]

    try:
        event_index = parts.index("event")
    except ValueError:
        return None

    if event_index + 1 >= len(parts):
        return None

    event_id = parts[event_index + 1]
    return event_id or None


async def wait_for_auth_exit(
    page: Page,
    *,
    auth_markers: tuple[str, ...],
    timeout_ms: int,
    poll_ms: int = 250,
) -> bool:
    """Wait for a user-controlled login to leave known authentication URLs."""
    remaining = timeout_ms

    while remaining > 0:
        if not any(marker in page.url.lower() for marker in auth_markers):
            return True

        await asyncio.sleep(poll_ms / 1000)
        remaining -= poll_ms

    return False


async def wait_for_manual_auth(
    page: Page,
    *,
    timeout_ms: int,
    poll_ms: int = 250,
) -> bool:
    """Wait for a user-controlled Givee login to leave its auth URL."""
    return await wait_for_auth_exit(
        page,
        auth_markers=("/account/auth",),
        timeout_ms=timeout_ms,
        poll_ms=poll_ms,
    )



_TRACE_SENSITIVE_MARKERS = (
    "token",
    "secret",
    "password",
    "cookie",
    "csrf",
    "captcha",
    "session",
    # Givee's opaque per-task ``data-result`` value.
    "result",
)
_TRACE_FORM_KEY = re.compile(r"[A-Za-z0-9_.\-\[\]]+")
_NOT_JSON = object()


def _is_sensitive_trace_key(key: str) -> bool:
    lowered = key.lower()
    return any(marker in lowered for marker in _TRACE_SENSITIVE_MARKERS)


def _redact_trace_leaf(value):
    """Hide a value that carries markup: it can embed a CSRF token."""
    if isinstance(value, str) and "<" in value:
        return "[REDACTED]"
    return value


def _redact_trace_json(item):
    if isinstance(item, dict):
        return {
            key: "[REDACTED]" if _is_sensitive_trace_key(key) else _redact_trace_json(val)
            for key, val in item.items()
        }
    if isinstance(item, list):
        return [_redact_trace_json(val) for val in item]
    return _redact_trace_leaf(item)


def _redact_trace_value(value: str) -> str:
    """Redact credential/token-like values before writing a trace.

    JSON and plain ``key=value`` forms keep their structure with sensitive
    keys and markup values hidden. Any other body (HTML, multipart, text) is
    replaced by its size, because its secrets cannot be located reliably.
    """
    if not value:
        return value

    try:
        parsed_json = json.loads(value)
    except (TypeError, json.JSONDecodeError):
        parsed_json = _NOT_JSON

    if parsed_json is not _NOT_JSON:
        redacted_json = _redact_trace_json(parsed_json)
        if redacted_json == parsed_json:
            return value
        return json.dumps(redacted_json, ensure_ascii=False)

    try:
        pairs = parse_qsl(value, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        pairs = []

    if not pairs or not all(_TRACE_FORM_KEY.fullmatch(key) for key, _ in pairs):
        return f"[REDACTED: {len(value.encode('utf-8'))} bytes]"

    return urlencode(
        [
            (key, "[REDACTED]" if _is_sensitive_trace_key(key) else _redact_trace_leaf(val))
            for key, val in pairs
        ]
    )


def _redact_trace_url(url: str) -> str:
    """Redact sensitive query parameters before persisting a trace URL."""
    parsed = urlparse(url)
    if not parsed.query:
        return url
    return urlunparse(parsed._replace(query=_redact_trace_value(parsed.query)))


def _is_givee_check_request(method: str, url: str) -> bool:
    """Match the historical action check and the currently observed event check.

    The method, body and response of ``/event/check`` are UNKNOWN, so any
    method is captured for it.
    """
    path = urlparse(url).path
    if "/action/check/" in path:
        return method.upper() == "POST"
    return path.rstrip("/").endswith("/event/check")


async def capture_givee_verification_exchange(
    page: Page,
    trace_path: Path,
) -> None:
    """Capture the last Givee check exchange without credentials or cookies."""
    pending: dict[int, dict[str, object]] = {}

    def on_request(request) -> None:
        if not _is_givee_check_request(request.method, request.url):
            return
        pending[id(request)] = {
            "request": {
                "url": _redact_trace_url(request.url),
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
            raw_body = await response.text()
        except Exception:
            response_body = "[UNAVAILABLE]"
        else:
            response_body = _redact_trace_value(raw_body)
        item["response"] = {
            "status": response.status,
            "body": response_body,
        }
        trace_path.parent.mkdir(parents=True, exist_ok=True)
        trace_path.write_text(
            json.dumps(item, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    page.on("request", on_request)
    page.on("response", on_response)


async def wait_for_steam_auth(
    page: Page,
    *,
    timeout_ms: int,
    poll_ms: int = 250,
) -> bool:
    """Wait for a user-controlled Steam login to leave its login URL."""
    return await wait_for_auth_exit(
        page,
        auth_markers=("/login",),
        timeout_ms=timeout_ms,
        poll_ms=poll_ms,
    )


async def wait_for_steam_store_login(
    page: Page,
    *,
    timeout_ms: int,
    poll_ms: int = 250,
) -> bool:
    """Wait for a user-controlled sign-in to show the Steam Store account menu."""
    remaining = timeout_ms

    while remaining > 0:
        try:
            if await is_steam_store_logged_in(page):
                return True
        except PlaywrightError:
            # The page may be between Steam login navigations.
            pass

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
    runtime_account: RuntimeAccount | None = None,
) -> GiveeVerificationResult:
    """Open one dedicated persistent Chrome profile and run the requested cycle."""
    if bool(start_url) == bool(event_url):
        raise ValueError("Exactly one of start_url or event_url must be provided")

    target_url = (
        validate_givee_url(start_url)
        if start_url is not None
        else validate_event_url(event_url)
    )

    profile_dir = _resolve_runtime_profile(profile_dir, runtime_account)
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
                captcha_result = await solve_page_captcha(
                    page,
                    TwoCaptchaProvider(),
                    timeout_ms=timeout_ms,
                )
                if captcha_result.status == "FAILED":
                    return GiveeVerificationResult(
                        status="FAILED",
                        verified_tasks=0,
                        message=f"Givee login CAPTCHA failed: {captcha_result.message}",
                    )
                if captcha_result.status == "NEEDS_USER_ACTION":
                    return GiveeVerificationResult(
                        status="NEEDS_USER_ACTION",
                        verified_tasks=0,
                        message=f"Givee login CAPTCHA requires action: {captcha_result.message}",
                    )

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
                captcha_provider=TwoCaptchaProvider(),
            )

            return await verifier.verify_all()

        finally:
            await context.close()


@dataclass
class _CycleProgress:
    """Furthest stage one cycle reached; holds machine codes only.

    An action stage is entered through ``enter_action_stage``: the intent is
    persisted first (architecture §8, step 1), so a process that dies during
    the actions still leaves a history row.
    """

    stage: CycleStage = "precondition"
    reason: str = ""
    record_intent: Callable[[ActionStage], object] | None = None

    def enter_action_stage(self, stage: ActionStage) -> None:
        """Persist the intent, then advance; a storage error propagates."""
        if self.record_intent is not None:
            self.record_intent(stage)
        self.stage = stage


async def run_wishlist_cycle(
    *,
    event_url: str,
    profile_dir: Path,
    wishlist_occurrence: int = 1,
    headless: bool = False,
    timeout_ms: int = 30_000,
    wait_for_login: bool = False,
    verification_trace_path: Path | None = None,
    claim_reward: bool = False,
    runtime_account: RuntimeAccount | None = None,
    history_db: Path | None = None,
) -> SteamWishlistCycleResult:
    """Run one real Steam Wishlist -> Givee verification cycle.

    With ``history_db`` every Givee verification result of the cycle is
    appended to ``verification_attempts`` and the cycle outcome, with the
    furthest stage it reached, to ``event_cycle_attempts``. An intent row is
    appended before the first task action and right before the reward form
    is submitted. ``claim_reward`` requires the history: once this account's
    cycle for the event reached the ``reward`` stage, the form may have been
    sent, so the cycle stops before opening the browser. After argument
    validation an unexpected error ends the cycle with a status instead of
    escaping, so the outcome is still recorded.
    """
    if wishlist_occurrence < 1:
        raise ValueError("wishlist_occurrence must be >= 1")
    if claim_reward and history_db is None:
        raise ValueError(
            "claim_reward requires history_db: the history keeps the reward "
            "form from being submitted twice"
        )

    target_url = validate_event_url(event_url)
    target_event_id = event_id_from_url(target_url)
    if target_event_id is None:
        raise ValueError("event_url must contain a Givee event ID")

    profile_dir = _resolve_runtime_profile(profile_dir, runtime_account)
    profile_dir.mkdir(parents=True, exist_ok=True)
    history = VerificationHistory(history_db) if history_db is not None else None
    account_key = history_account_key(
        profile_dir=profile_dir,
        runtime_account=runtime_account,
    )
    progress = _CycleProgress()
    if history is not None:
        progress.record_intent = lambda stage: history.record_cycle_intent(
            account_key=account_key,
            event_id=target_event_id,
            stage=stage,
        )

    try:
        if claim_reward and _reward_stage_reached(
            history,
            account_key=account_key,
            event_id=target_event_id,
        ):
            result = _cycle_needs_user_action(
                "The Givee reward form of this event may already have been "
                "submitted by this account: its history reached the reward "
                "stage. The form is not submitted again. Check the event page "
                "in this browser profile and, if the reward is missing, finish "
                "it there manually.",
                "reward_already_attempted",
            )
        else:
            result = await _run_wishlist_cycle_in_browser(
                target_url=target_url,
                target_event_id=target_event_id,
                profile_dir=profile_dir,
                wishlist_occurrence=wishlist_occurrence,
                headless=headless,
                timeout_ms=timeout_ms,
                wait_for_login=wait_for_login,
                verification_trace_path=verification_trace_path,
                claim_reward=claim_reward,
                history=history,
                account_key=account_key,
                progress=progress,
            )
    except Exception as exc:
        # The traceback still reaches stderr; history keeps only the type.
        traceback.print_exception(exc)
        result = _unexpected_cycle_error(exc, progress)

    if history is not None:
        _record_cycle_outcome(
            history,
            account_key=account_key,
            event_id=target_event_id,
            result=result,
            progress=progress,
        )
    return result


async def _run_wishlist_cycle_in_browser(
    *,
    target_url: str,
    target_event_id: str,
    profile_dir: Path,
    wishlist_occurrence: int,
    headless: bool,
    timeout_ms: int,
    wait_for_login: bool,
    verification_trace_path: Path | None,
    claim_reward: bool,
    history: VerificationHistory | None,
    account_key: str,
    progress: _CycleProgress,
) -> SteamWishlistCycleResult:
    """Run the browser part of the cycle, advancing ``progress`` as it goes."""
    async with async_playwright() as playwright:
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=headless,
            channel="chrome",
        )

        try:
            givee_page = await context.new_page()
            await givee_page.goto(target_url, wait_until="domcontentloaded")

            if "/account/auth" in givee_page.url:
                captcha_result = await solve_page_captcha(
                    givee_page,
                    TwoCaptchaProvider(),
                    timeout_ms=timeout_ms,
                )
                if captcha_result.status == "FAILED":
                    return _cycle_needs_user_action(
                        f"Givee login CAPTCHA failed: {captcha_result.message}",
                        "givee_login_captcha_failed",
                    )
                if captcha_result.status == "NEEDS_USER_ACTION":
                    return _cycle_needs_user_action(
                        f"Givee login CAPTCHA requires action: {captcha_result.message}",
                        "givee_login_captcha_requires_user_action",
                    )

                if not wait_for_login or headless:
                    return _cycle_needs_user_action(
                        "Givee requires authentication before the Wishlist cycle can start.",
                        "givee_login_required",
                    )
                authenticated = await wait_for_manual_auth(
                    givee_page, timeout_ms=timeout_ms
                )
                if not authenticated:
                    return _cycle_needs_user_action(
                        f"Manual Givee authentication did not complete within {timeout_ms} ms.",
                        "givee_login_timeout",
                    )

            observed_event_id = event_id_from_url(givee_page.url)
            if observed_event_id != target_event_id:
                return _cycle_needs_user_action(
                    "Givee redirected to a different event. "
                    f"Requested event_id={target_event_id}, "
                    f"observed event_id={observed_event_id!r}, "
                    f"current_url={givee_page.url!r}.",
                    "givee_event_redirected",
                )

            try:
                await givee_page.locator(
                    ".event-actions .event-action-label"
                ).first.wait_for(timeout=timeout_ms)
            except Exception as exc:
                return _cycle_needs_user_action(
                    "Givee event action rows were not available after "
                    f"{timeout_ms} ms. Current URL: {givee_page.url}. "
                    f"Page title: {await givee_page.title()!r}. "
                    f"Reason: {type(exc).__name__}.",
                    "givee_event_tasks_not_loaded",
                )

            analysis = await GiveeEventAnalyzer().analyze(
                givee_page, event_id=target_event_id
            )
            if not analysis.steam_app_id or not analysis.steam_store_url:
                progress.stage = "eligibility"
                return _cycle_needs_user_action(
                    "Givee event has no single resolved Steam AppID/store URL.",
                    "steam_app_not_resolved",
                )

            tasks = GiveeTaskParser().parse(
                analysis.tasks, event_id=analysis.event_id
            )
            wishlist_tasks = [
                task for task in tasks if task.type == "STEAM_WISHLIST"
            ]
            if len(wishlist_tasks) < wishlist_occurrence:
                task_summary = ", ".join(
                    f"{task.task_id}:{task.type}:{task.source_description!r}"
                    for task in tasks
                )
                print(
                    "Givee task diagnostic: "
                    f"current_url={givee_page.url!r}; "
                    f"task_count={len(tasks)}; "
                    f"tasks=[{task_summary}]"
                )
                progress.stage = "eligibility"
                return _cycle_needs_user_action(
                    f"Wishlist occurrence {wishlist_occurrence} was not found on the event page.",
                    "wishlist_task_not_found",
                )

            task = wishlist_tasks[wishlist_occurrence - 1]
            steam_page = await context.new_page()
            # The reward page only serves the Steam sign-in check; each
            # Wishlist task targets the app linked from its own Givee row.
            await steam_page.goto(
                analysis.steam_store_url, wait_until="domcontentloaded"
            )

            if "/login" in steam_page.url.lower():
                captcha_result = await solve_page_captcha(
                    steam_page,
                    TwoCaptchaProvider(),
                    timeout_ms=timeout_ms,
                )
                if captcha_result.status == "FAILED":
                    return _cycle_needs_user_action(
                        f"Steam login CAPTCHA failed: {captcha_result.message}",
                        "steam_login_captcha_failed",
                    )
                if captcha_result.status == "NEEDS_USER_ACTION":
                    return _cycle_needs_user_action(
                        f"Steam login CAPTCHA requires action: {captcha_result.message}",
                        "steam_login_captcha_requires_user_action",
                    )

                if not wait_for_login or headless:
                    return _cycle_needs_user_action(
                        "Steam requires authentication before the Wishlist cycle can continue.",
                        "steam_login_required",
                    )
                authenticated = await wait_for_steam_auth(
                    steam_page, timeout_ms=timeout_ms
                )
                if not authenticated:
                    return _cycle_needs_user_action(
                        f"Manual Steam authentication did not complete within {timeout_ms} ms.",
                        "steam_login_timeout",
                    )

            steam_sign_in_blocker = await _require_steam_store_sign_in(
                steam_page,
                wait_for_login=wait_for_login,
                headless=headless,
                timeout_ms=timeout_ms,
            )
            if steam_sign_in_blocker is not None:
                return steam_sign_in_blocker

            if verification_trace_path is not None:
                await capture_givee_verification_exchange(
                    givee_page, verification_trace_path
                )

            event_cycle_result = await GiveeEventCycleRunner(
                captcha_provider=TwoCaptchaProvider(),
            ).run(
                tasks=tasks,
                givee_page=givee_page,
                steam_page=steam_page,
                before_first_action=lambda: progress.enter_action_stage("tasks"),
            )
            progress.stage, progress.reason = _event_cycle_outcome(event_cycle_result)
            for target_task_id, target_app_id in event_cycle_result.wishlist_targets:
                print(
                    f"Wishlist target {target_task_id}: Steam app {target_app_id} "
                    "(from the task row link)."
                )
            if event_cycle_result.reason.startswith("wishlist_target_unresolved:"):
                await _print_wishlist_row_diagnostics(givee_page, tasks)
            if event_cycle_result.reason.startswith("steam_stage:"):
                print(
                    "Steam store diagnostic: "
                    f"{await describe_steam_store_page(steam_page)}"
                )
            if history is not None:
                record_givee_history(
                    history,
                    account_key=account_key,
                    event_id=target_event_id,
                    tasks=tasks,
                    givee_results=event_cycle_result.givee_results,
                )
            await _print_givee_row_diagnostics(
                givee_page,
                tasks,
                event_cycle_result.givee_results,
            )

            wishlist_steam_result = next(
                (
                    item
                    for item in event_cycle_result.task_results
                    if item.task_id == task.task_id
                ),
                TaskExecutionResult(
                    task_id=task.task_id,
                    status="FAILED",
                    reason="wishlist_result_missing_from_event_cycle",
                ),
            )
            wishlist_givee_result = _givee_result_for_task(
                task,
                tasks,
                event_cycle_result.givee_results,
            )
            cycle_result = SteamWishlistCycleResult(
                task_id=task.task_id,
                status=event_cycle_result.status,
                steam_result=wishlist_steam_result,
                givee_result=wishlist_givee_result,
                reason=event_cycle_result.reason,
            )

            if not claim_reward or cycle_result.status != "SUCCESS":
                return cycle_result

            return await _claim_reward(
                givee_page=givee_page,
                tasks=tasks,
                cycle_result=cycle_result,
                target_event_id=target_event_id,
                timeout_ms=timeout_ms,
                progress=progress,
            )
        finally:
            await context.close()


async def _claim_reward(
    *,
    givee_page: Page,
    tasks: tuple[GiveeTask, ...],
    cycle_result: SteamWishlistCycleResult,
    target_event_id: str,
    timeout_ms: int,
    progress: _CycleProgress,
) -> SteamWishlistCycleResult:
    """Submit the Givee reward form once every task result is present.

    The ``reward`` stage, with its intent row, is entered right before the
    click: a cycle that left the form unsent keeps the ``complete`` stage, and
    one that may have sent it can be recognized from the history.
    """
    action_results = await GiveeBrowserVerifier(
        givee_page,
        timeout_ms=timeout_ms,
        captcha_provider=TwoCaptchaProvider(),
    ).collect_action_results()
    if len(action_results) != len(tasks):
        return _cycle_needs_user_action(
            "Reward claim was requested, but Givee has not produced "
            f"results for every required task: "
            f"{len(action_results)}/{len(tasks)}.",
            "reward_results_incomplete",
        )

    reward_result = await GiveeRewardSubmitter(
        givee_page,
        TwoCaptchaProvider(),
        timeout_ms=timeout_ms,
    ).submit(
        event_id=target_event_id,
        action_results=action_results,
        before_submit=lambda: progress.enter_action_stage("reward"),
    )
    progress.reason = _reward_history_reason(reward_result)

    return SteamWishlistCycleResult(
        task_id=cycle_result.task_id,
        status=reward_result.status,
        steam_result=cycle_result.steam_result,
        givee_result=cycle_result.givee_result,
        reason=f"givee_reward:{reward_result.message}",
    )


def _reward_stage_reached(
    history: VerificationHistory | None,
    *,
    account_key: str,
    event_id: str,
) -> bool:
    """Tell whether this account's cycle for the event reached ``reward``.

    That stage starts right before the reward form is submitted, so such a
    row means the form may already have reached Givee.
    """
    if history is None:
        return False
    return any(
        attempt.stage == "reward"
        for attempt in history.cycle_attempts_for_event(
            account_key=account_key,
            event_id=event_id,
        )
    )


async def run_auto_wishlist_cycle(
    *,
    profile_dir: Path,
    history_db: Path,
    max_events: int = 10,
    headless: bool = False,
    timeout_ms: int = 30_000,
    wait_for_login: bool = False,
    verification_trace_path: Path | None = None,
    runtime_account: RuntimeAccount | None = None,
) -> SteamWishlistCycleResult:
    """Select one eligible public Givee event and run its Wishlist cycle.

    Discovery is anonymous and read-only, in a separate non-persistent browser,
    because the account profile cannot be opened twice. Events this account
    already processed (any history stage except ``precondition``) are not
    offered again: rerunning one stays an explicit ``--wishlist-cycle-event-url``
    decision. At most one event is run, and the reward is never claimed.
    """
    if max_events < 1:
        raise ValueError("max_events must be >= 1")

    profile_dir = _resolve_runtime_profile(profile_dir, runtime_account)
    processed = VerificationHistory(history_db).processed_event_ids(
        account_key=history_account_key(
            profile_dir=profile_dir,
            runtime_account=runtime_account,
        )
    )
    if processed:
        print(
            f"Auto selection: skipping {len(processed)} event(s) already "
            "processed by this account."
        )

    try:
        results = await _discover_public_events(
            skip_event_ids=processed,
            max_events=max_events,
            headless=headless,
        )
    except Exception as exc:
        traceback.print_exception(exc)
        error_type = type(exc).__name__
        return _cycle_runtime_result(
            "FAILED",
            f"Givee event discovery failed: {error_type}.",
            f"event_discovery_failed:{error_type}",
        )

    selection = select_wishlist_cycle_event(results)
    for event_id, reason in selection.rejected:
        print(f"Auto selection: event {event_id} rejected: {reason}")
    if selection.selected is None:
        return _cycle_runtime_result(
            "SKIPPED",
            f"No eligible Givee event among {len(results)} analyzed event(s).",
            "no_eligible_event",
        )

    print(
        f"Auto selection: event {selection.selected.event_id} selected: "
        f"{selection.selected.url}"
    )
    return await run_wishlist_cycle(
        event_url=selection.selected.url,
        profile_dir=profile_dir,
        headless=headless,
        timeout_ms=timeout_ms,
        wait_for_login=wait_for_login,
        verification_trace_path=verification_trace_path,
        runtime_account=runtime_account,
        history_db=history_db,
    )


async def _discover_public_events(
    *,
    skip_event_ids: frozenset[str],
    max_events: int,
    headless: bool,
) -> list[DiscoveryPipelineResult]:
    """Run the read-only discovery pipeline in an anonymous browser."""
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            channel="chrome",
            headless=headless,
        )
        try:
            client = GiveeClient(browser)
            try:
                await client.open()
                return await GiveeDiscoveryPipeline(
                    UnprocessedEventSource(
                        client,
                        skip_event_ids=skip_event_ids,
                        max_events=max_events,
                    )
                ).run()
            finally:
                await client.close()
        finally:
            await browser.close()


async def _require_steam_store_sign_in(
    steam_page: Page,
    *,
    wait_for_login: bool,
    headless: bool,
    timeout_ms: int,
) -> SteamWishlistCycleResult | None:
    """Stop, or wait for the user, while the Steam Store page is anonymous.

    An anonymous store page is not redirected to /login, so the URL check used
    for the Steam login page cannot detect it.
    """
    try:
        logged_out = await is_steam_store_logged_out(steam_page)
    except PlaywrightError:
        # The wishlist handler re-opens the page and classifies it.
        return None

    if not logged_out:
        return None

    if not wait_for_login or headless:
        return _cycle_needs_user_action(
            "Steam Store is not signed in for this browser profile: the store "
            "page shows a sign-in prompt instead of the Wishlist control. Sign "
            "in to store.steampowered.com in this profile or rerun with "
            "--wait-for-login.",
            "steam_store_login_required",
        )

    print(
        "Steam Store is not signed in for this browser profile. Sign in to "
        "Steam in the opened browser tab; waiting up to "
        f"{timeout_ms} ms (--timeout-ms)."
    )
    if await wait_for_steam_store_login(steam_page, timeout_ms=timeout_ms):
        return None

    return _cycle_needs_user_action(
        f"Steam Store sign-in did not complete within {timeout_ms} ms.",
        "steam_store_login_timeout",
    )


def record_givee_history(
    history: VerificationHistory,
    *,
    account_key: str,
    event_id: str,
    tasks: tuple[GiveeTask, ...],
    givee_results: tuple[GiveeVerificationResult, ...],
) -> None:
    """Persist each Givee result against its task instance.

    The event cycle appends one Givee result per processed task, in task order,
    and stops at the first unsuccessful one. A storage error is reported, not
    raised: the Givee checks already ran and their result must still be shown.
    """
    try:
        for task, result in zip(tasks, givee_results):
            history.record(
                account_key=account_key,
                event_id=event_id,
                task=task,
                result=result,
            )
    except sqlite3.Error as exc:
        print(f"Verification history was not fully saved: {type(exc).__name__}: {exc}.")


async def _print_givee_row_diagnostics(
    page: Page,
    tasks: tuple[GiveeTask, ...],
    givee_results: tuple[GiveeVerificationResult, ...],
) -> None:
    """Print safe row markers for every task that reached Givee verification."""
    verifier = GiveeBrowserVerifier(page)
    for task in tasks[: len(givee_results)]:
        print(
            f"Givee task row diagnostic {task.task_id}: "
            f"{await verifier.describe_task_row(task, tasks)}"
        )


async def _print_wishlist_row_diagnostics(
    page: Page,
    tasks: tuple[GiveeTask, ...],
) -> None:
    """Print safe row markers, including label link kinds, of Wishlist tasks."""
    verifier = GiveeBrowserVerifier(page)
    for task in tasks:
        if task.type == "STEAM_WISHLIST":
            print(
                f"Givee task row diagnostic {task.task_id}: "
                f"{await verifier.describe_task_row(task, tasks)}"
            )


def _givee_result_for_task(
    task,
    tasks,
    givee_results: tuple[GiveeVerificationResult, ...],
) -> GiveeVerificationResult | None:
    """Map a successful event-cycle result back to its concrete task instance."""
    try:
        task_index = tasks.index(task)
    except ValueError:
        return None

    if task_index >= len(givee_results):
        return None

    return givee_results[task_index]


def _cycle_needs_user_action(
    message: str,
    code: str = "runtime_precondition",
) -> SteamWishlistCycleResult:
    """Create a conservative result when a runtime precondition blocks execution.

    ``message`` is shown to the user; ``code`` is the machine reason that the
    cycle history stores.
    """
    return _cycle_runtime_result("NEEDS_USER_ACTION", message, code)


def _cycle_runtime_result(
    status: str,
    message: str,
    code: str,
) -> SteamWishlistCycleResult:
    """Create a cycle result that no task produced, keeping ``code`` with it."""
    steam_result = TaskExecutionResult(
        task_id="runtime",
        status=status,
        reason=code,
    )
    return SteamWishlistCycleResult(
        task_id="runtime",
        status=status,
        steam_result=steam_result,
        givee_result=None,
        reason=message,
    )


def _event_cycle_outcome(result: GiveeTaskCycleResult) -> tuple[CycleStage, str]:
    """Return the history stage and machine reason of an event cycle result.

    The event cycle rejects an event it cannot complete before any action,
    with no task results. Its Givee-stage reason is the verifier's message,
    so the verifier's machine code is stored instead.
    """
    if not result.task_results and not result.givee_results:
        return "eligibility", result.reason
    if result.status == "SUCCESS":
        return "complete", result.reason
    if result.reason.startswith("steam_stage:"):
        return "tasks", f"steam:{result.task_results[-1].reason}"
    return "tasks", f"givee:{result.givee_results[-1].reason or 'unknown'}"


def _reward_history_reason(result: GiveeRewardResult) -> str:
    """Return a machine reason for a reward attempt; its message is prose."""
    if not result.submitted:
        return "givee_reward:not_submitted"
    if result.response_status is None:
        return "givee_reward:no_response"
    return f"givee_reward:http_{result.response_status}"


def _unexpected_cycle_error(
    exc: Exception,
    progress: _CycleProgress,
) -> SteamWishlistCycleResult:
    """Classify an unexpected error by the furthest stage the cycle reached.

    Before task processing nothing was done on the event, so the cycle simply
    failed. Once Steam or Givee actions may have run, their external state is
    unknown and the user must check it before another attempt.
    """
    error_type = type(exc).__name__
    if progress.stage in ("precondition", "eligibility"):
        return _cycle_runtime_result(
            "FAILED",
            f"Unexpected {error_type} before any event action.",
            f"unexpected_error:{error_type}",
        )
    return _cycle_runtime_result(
        "NEEDS_USER_ACTION",
        f"Unexpected {error_type} after event actions may have run "
        f"(stage={progress.stage}). Check the Givee event and Steam state "
        "before rerunning.",
        f"unexpected_error_after_action:{error_type}",
    )


def _record_cycle_outcome(
    history: VerificationHistory,
    *,
    account_key: str,
    event_id: str,
    result: SteamWishlistCycleResult,
    progress: _CycleProgress,
) -> None:
    """Persist the cycle outcome with the furthest stage it reached.

    A runtime result carries its machine code in ``steam_result.reason``. A
    storage error is reported, not raised, as in ``record_givee_history``.
    """
    reason = (
        result.steam_result.reason if result.task_id == "runtime" else progress.reason
    )
    try:
        history.record_cycle(
            account_key=account_key,
            event_id=event_id,
            status=result.status,
            stage=progress.stage,
            reason=reason or "unknown",
        )
    except sqlite3.Error as exc:
        print(f"Cycle history was not saved: {type(exc).__name__}: {exc}.")


def _resolve_runtime_profile(
    profile_dir: Path,
    runtime_account: RuntimeAccount | None,
) -> Path:
    """Refuse a profile that is not the one validated from the Vault."""
    resolved_profile = profile_dir.resolve()
    if runtime_account is None:
        return resolved_profile
    if resolved_profile != runtime_account.profile_dir:
        raise ValueError("runtime account profile does not match --profile-dir")
    return resolved_profile


def _load_runtime_account_from_args(args, parser: argparse.ArgumentParser) -> RuntimeAccount | None:
    """Load optional Vault identity after an interactive, non-logged unlock."""
    if bool(args.vault_path) != bool(args.steam_id64):
        parser.error("--vault-path and --steam-id64 must be provided together.")
    if not args.vault_path:
        return None

    master_password = getpass.getpass("Vault master password: ")
    try:
        return load_runtime_account(
            vault_path=Path(args.vault_path),
            master_password=master_password,
            steam_id64=args.steam_id64,
            profile_dir=Path(args.profile_dir),
        )
    except (OSError, RuntimeAccountError) as exc:
        parser.error(f"Vault runtime account could not be loaded: {exc}")


def validate_reward_claim_mode(
    *,
    claim_reward: bool,
    wishlist_cycle_event_url: str | None,
    history_db: str | None,
) -> None:
    """Reject reward claims outside the complete task-cycle command path."""
    if not claim_reward:
        return
    if wishlist_cycle_event_url is None:
        raise ValueError(
            "--claim-reward requires --wishlist-cycle-event-url."
        )
    if not history_db:
        raise ValueError(
            "--claim-reward requires --history-db: the history keeps the "
            "reward form from being submitted twice."
        )


def main() -> int:
    """Run one explicit Givee browser cycle from the command line."""
    parser = argparse.ArgumentParser(
        prog="givee-verify",
        description="Run one Givee browser verification cycle.",
    )

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--event-url")
    group.add_argument("--start-url")
    group.add_argument("--wishlist-cycle-event-url")
    group.add_argument(
        "--auto-wishlist-cycle",
        action="store_true",
        help=(
            "Select one eligible public event that this account has not "
            "processed yet and run its Wishlist cycle (requires --history-db)."
        ),
    )

    parser.add_argument("--profile-dir", required=True)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--wait-for-login", action="store_true")
    parser.add_argument("--timeout-ms", type=int, default=30_000)
    parser.add_argument("--verification-trace-path")
    parser.add_argument(
        "--history-db",
        help=(
            "SQLite file that records Givee verification attempts and cycle "
            "outcomes (Wishlist cycle modes only)."
        ),
    )
    parser.add_argument(
        "--max-events",
        type=int,
        default=10,
        help="Auto mode: maximum number of not yet processed events to analyze.",
    )
    parser.add_argument("--vault-path")
    parser.add_argument("--steam-id64")
    parser.add_argument(
        "--claim-reward",
        action="store_true",
        help=(
            "Submit the Givee reward form after all required task results are "
            "present (requires --history-db; the form is never submitted twice "
            "for one account and event)."
        ),
    )

    args = parser.parse_args()

    try:
        validate_reward_claim_mode(
            claim_reward=args.claim_reward,
            wishlist_cycle_event_url=args.wishlist_cycle_event_url,
            history_db=args.history_db,
        )
    except ValueError as exc:
        parser.error(str(exc))
    if (
        args.history_db
        and args.wishlist_cycle_event_url is None
        and not args.auto_wishlist_cycle
    ):
        parser.error(
            "--history-db requires --wishlist-cycle-event-url or --auto-wishlist-cycle."
        )
    if args.auto_wishlist_cycle and not args.history_db:
        parser.error(
            "--auto-wishlist-cycle requires --history-db: the history keeps "
            "one event from being processed twice."
        )
    if args.max_events < 1:
        parser.error("--max-events must be >= 1.")

    runtime_account = _load_runtime_account_from_args(args, parser)
    trace_path = (
        Path(args.verification_trace_path) if args.verification_trace_path else None
    )

    cycle = None
    if args.auto_wishlist_cycle:
        cycle = run_auto_wishlist_cycle(
            profile_dir=Path(args.profile_dir),
            history_db=Path(args.history_db),
            max_events=args.max_events,
            headless=args.headless,
            timeout_ms=args.timeout_ms,
            wait_for_login=args.wait_for_login,
            verification_trace_path=trace_path,
            runtime_account=runtime_account,
        )
    elif args.wishlist_cycle_event_url is not None:
        cycle = run_wishlist_cycle(
            event_url=args.wishlist_cycle_event_url,
            profile_dir=Path(args.profile_dir),
            headless=args.headless,
            timeout_ms=args.timeout_ms,
            wait_for_login=args.wait_for_login,
            verification_trace_path=trace_path,
            claim_reward=args.claim_reward,
            runtime_account=runtime_account,
            history_db=Path(args.history_db) if args.history_db else None,
        )

    if cycle is not None:
        result = asyncio.run(cycle)
        print(
            f"{result.status}: {result.reason} "
            f"(task_id={result.task_id})"
        )
        return 0 if result.status in {"SUCCESS", "SKIPPED"} else 1

    result = asyncio.run(
        run_verification(
            start_url=args.start_url,
            event_url=args.event_url,
            profile_dir=Path(args.profile_dir),
            headless=args.headless,
            timeout_ms=args.timeout_ms,
            wait_for_login=args.wait_for_login,
            runtime_account=runtime_account,
        )
    )

    print(
        f"{result.status}: {result.message} "
        f"(verified_tasks={result.verified_tasks})"
    )

    return 0 if result.status in {"SUCCESS", "SKIPPED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
