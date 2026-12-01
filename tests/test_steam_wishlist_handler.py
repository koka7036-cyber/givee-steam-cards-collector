from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest

from givee_collector.steam_wishlist_handler import (
    SteamWishlistHandler,
    SteamWishlistTaskContext,
    TaskExecutionResult,
    describe_steam_store_page,
)
from givee_collector.task_parser import GiveeTask


STORE_URL = "https://store.steampowered.com/app/5080410/"
ADD_AREA = "#add_to_wishlist_area"
ADD_LINK = '#add_to_wishlist_area a[href*="AddToWishlist"]'
PAGE_WIDE_ADD_LINK = 'a[href*="AddToWishlist"]'
SUCCESS_AREA = "#add_to_wishlist_area_success"
FAIL_AREA = "#add_to_wishlist_area_fail"
WISHLIST_SIGN_IN_PROMPT = '#queueActionsCtn a[href*="/login"]'
HEADER_SIGN_IN = '#global_action_menu a.global_action_link[href*="/login"]'


def wishlist_task() -> GiveeTask:
    return GiveeTask(
        task_id="1515:3",
        type="STEAM_WISHLIST",
        target="steam_game",
        parameters=(),
        required=True,
        status="DISCOVERED",
        source_description="Wishlist this game on Steam store",
    )


class StrictModeViolation(Exception):
    """Stands in for Playwright's strict-mode error on multi-match locators."""


class FakeLocator:
    def __init__(self, page: FakeSteamPage, selector: str) -> None:
        self._page = page
        self._selector = selector

    async def count(self) -> int:
        if self._selector not in self._page.elements:
            return 0
        return self._page.counts.get(self._selector, 1)

    async def is_visible(self) -> bool:
        # Playwright's Locator.is_visible() is strict like click().
        if await self.count() > 1:
            raise StrictModeViolation(self._selector)
        return self._page.elements.get(self._selector, False)

    async def click(self) -> None:
        self._page.clicked.append(self._selector)
        if self._page.click_error is not None:
            raise self._page.click_error
        self._page.lookups_until_response = self._page.response_delay_lookups


class FakeSteamPage:
    """Steam Store page double: selector -> visibility of a present element.

    ``after_click`` is applied only after ``response_delay_lookups`` further
    locator lookups, mirroring Steam's asynchronous AddToWishlist response.
    ``counts`` overrides the default single match of a present selector.
    """

    def __init__(
        self,
        elements: dict[str, bool],
        *,
        url: str = STORE_URL,
        after_click: dict[str, bool] | None = None,
        response_delay_lookups: int = 0,
        counts: dict[str, int] | None = None,
        click_error: Exception | None = None,
    ) -> None:
        self.url = url
        self.elements = dict(elements)
        self.after_click = dict(after_click or {})
        self.response_delay_lookups = response_delay_lookups
        self.counts = dict(counts or {})
        self.click_error = click_error
        self.lookups_until_response: int | None = None
        self.clicked: list[str] = []
        self.goto = AsyncMock()

    def locator(self, selector: str) -> FakeLocator:
        if self.lookups_until_response is not None:
            if self.lookups_until_response <= 0:
                self.elements.update(self.after_click)
                self.lookups_until_response = None
            else:
                self.lookups_until_response -= 1
        return FakeLocator(self, selector)


def signed_in_store_page(
    *,
    wishlisted: bool = False,
    **kwargs,
) -> FakeSteamPage:
    """Signed-in app page as captured from the live Steam Store DOM."""
    return FakeSteamPage(
        {
            "#account_pulldown": True,
            "#queueActionsCtn": True,
            ADD_AREA: not wishlisted,
            ADD_LINK: not wishlisted,
            SUCCESS_AREA: wishlisted,
            FAIL_AREA: False,
        },
        **kwargs,
    )


def run_handler(
    page: FakeSteamPage,
    handler: SteamWishlistHandler | None = None,
) -> TaskExecutionResult:
    return asyncio.run(
        (handler or SteamWishlistHandler()).execute(
            wishlist_task(),
            page,
            SteamWishlistTaskContext(app_id=5080410, store_url=STORE_URL),
        )
    )


def test_already_wishlisted_is_success_without_click() -> None:
    page = signed_in_store_page(wishlisted=True)

    result = run_handler(page)

    assert result.status == "SUCCESS"
    assert result.reason == "already_on_wishlist"
    assert page.clicked == []


def test_adds_wishlist_and_confirms_success() -> None:
    page = signed_in_store_page(
        after_click={ADD_AREA: False, ADD_LINK: False, SUCCESS_AREA: True},
    )

    result = run_handler(page)

    assert result.status == "SUCCESS"
    assert result.reason == "added_to_wishlist"
    # The link itself is clicked: a click on the area's centre can miss it.
    assert page.clicked == [ADD_LINK]


def test_waits_for_asynchronous_wishlist_confirmation() -> None:
    # Steam's AddToWishlist() shows the success area only after its
    # /api/addtowishlist request completes, not synchronously with the click.
    page = signed_in_store_page(
        after_click={ADD_AREA: False, ADD_LINK: False, SUCCESS_AREA: True},
        response_delay_lookups=5,
    )

    result = run_handler(
        page,
        SteamWishlistHandler(result_timeout_ms=1_000, poll_ms=1),
    )

    assert result.status == "SUCCESS"
    assert result.reason == "added_to_wishlist"
    assert page.clicked == [ADD_LINK]


def test_steam_rejection_after_click_is_failed() -> None:
    page = signed_in_store_page(
        after_click={ADD_AREA: False, ADD_LINK: False, FAIL_AREA: True},
        response_delay_lookups=3,
    )

    result = run_handler(
        page,
        SteamWishlistHandler(result_timeout_ms=1_000, poll_ms=1),
    )

    assert result.status == "FAILED"
    assert result.reason == "steam_rejected_wishlist_action"
    assert page.clicked == [ADD_LINK]


def test_missing_wishlist_response_is_not_retried_or_claimed() -> None:
    page = signed_in_store_page()

    result = run_handler(
        page,
        SteamWishlistHandler(result_timeout_ms=5, poll_ms=1),
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "wishlist_state_not_confirmed"
    assert page.clicked == [ADD_LINK]


@pytest.mark.parametrize(
    ("result_timeout_ms", "poll_ms"),
    [(-1, 250), (10_000, 0)],
)
def test_rejects_invalid_wishlist_result_wait(
    result_timeout_ms: int,
    poll_ms: int,
) -> None:
    with pytest.raises(ValueError):
        SteamWishlistHandler(result_timeout_ms=result_timeout_ms, poll_ms=poll_ms)


def test_falls_back_to_wishlist_area_without_link() -> None:
    page = FakeSteamPage(
        {"#account_pulldown": True, ADD_AREA: True},
        after_click={ADD_AREA: False, SUCCESS_AREA: True},
    )

    result = run_handler(page)

    assert result.status == "SUCCESS"
    assert result.reason == "added_to_wishlist"
    assert page.clicked == [ADD_AREA]


def test_add_to_wishlist_link_outside_wishlist_area_is_not_clicked() -> None:
    # Such a link may wishlist another app, and its result would not render in
    # this app's wishlist success area.
    page = FakeSteamPage({"#account_pulldown": True, PAGE_WIDE_ADD_LINK: True})

    result = run_handler(
        page,
        SteamWishlistHandler(result_timeout_ms=5, poll_ms=1),
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "wishlist_control_not_available"
    assert page.clicked == []


def test_ambiguous_wishlist_control_is_not_clicked() -> None:
    page = signed_in_store_page(counts={ADD_LINK: 2})

    result = run_handler(page)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "wishlist_control_ambiguous"
    assert page.clicked == []


@pytest.mark.parametrize(
    ("failing_step", "expected_status", "expected_reason", "expected_clicks"),
    [
        ("goto", "FAILED", "steam_action_error:TimeoutError", []),
        (
            "click",
            "NEEDS_USER_ACTION",
            "steam_action_error_after_click:TimeoutError",
            [ADD_LINK],
        ),
    ],
)
def test_browser_error_status_depends_on_whether_click_was_sent(
    failing_step: str,
    expected_status: str,
    expected_reason: str,
    expected_clicks: list[str],
) -> None:
    # After the click Steam may already have wishlisted the game, so the
    # outcome is unknown rather than failed. Messages may contain markup.
    error = TimeoutError("<div id='account_pulldown'>private</div>")
    page = signed_in_store_page(
        click_error=error if failing_step == "click" else None,
    )
    if failing_step == "goto":
        page.goto.side_effect = error

    result = run_handler(page)

    assert result.status == expected_status
    assert result.reason == expected_reason
    assert page.clicked == expected_clicks
    assert "private" not in result.reason


def test_login_redirect_requires_user_action() -> None:
    page = FakeSteamPage({}, url="https://store.steampowered.com/login/")

    result = run_handler(page)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "steam_login_required"


@pytest.mark.parametrize(
    "sign_in_marker",
    [WISHLIST_SIGN_IN_PROMPT, HEADER_SIGN_IN],
)
def test_anonymous_store_page_requires_steam_login(sign_in_marker: str) -> None:
    # Regression for event #1515: an anonymous app page is not redirected to
    # /login, so it used to end as wishlist_control_not_available.
    page = FakeSteamPage({"#queueActionsCtn": True, sign_in_marker: True})

    result = run_handler(page)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "steam_login_required"
    assert page.clicked == []


def test_owned_game_is_not_reported_as_wishlisted() -> None:
    page = FakeSteamPage(
        {
            "#account_pulldown": True,
            "#queueActionsCtn": True,
            ".game_area_already_owned": True,
        }
    )

    result = run_handler(page)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "steam_game_already_owned"
    assert page.clicked == []


@pytest.mark.parametrize(
    ("url", "elements"),
    [
        ("https://store.steampowered.com/agecheck/app/5080410/", {}),
        (STORE_URL, {"#app_agegate": True}),
    ],
)
def test_age_gate_is_left_to_the_user(url: str, elements: dict[str, bool]) -> None:
    page = FakeSteamPage({"#account_pulldown": True, **elements}, url=url)

    result = run_handler(page)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "steam_age_check_required"
    assert page.clicked == []


@pytest.mark.parametrize(
    "landed_url",
    [
        "https://store.steampowered.com/app/1948450/Other_Game/",
        "https://store.steampowered.com/agecheck/app/1948450/",
        "https://store.steampowered.com/",
        "https://store.steampowered.com/app/50804100/",
        "https://store.steampowered.com.evil.test/app/5080410/",
    ],
)
def test_wishlist_markers_of_another_page_are_not_trusted(landed_url: str) -> None:
    # Regression: after a redirect away from the requested app, the success
    # area of that other app was reported as already_on_wishlist.
    page = signed_in_store_page(wishlisted=True, url=landed_url)

    result = run_handler(page)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "steam_app_page_mismatch"
    assert page.clicked == []


def test_unwishlisted_game_on_another_app_page_is_not_clicked() -> None:
    page = signed_in_store_page(
        url="https://store.steampowered.com/app/1948450/",
        after_click={ADD_AREA: False, ADD_LINK: False, SUCCESS_AREA: True},
    )

    result = run_handler(page)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "steam_app_page_mismatch"
    assert page.clicked == []


def test_unavailable_store_page_requires_user_action() -> None:
    page = FakeSteamPage({"#account_pulldown": True, "#error_box": True})

    result = run_handler(page)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "steam_store_page_unavailable"


def test_unconfirmed_state_does_not_claim_success() -> None:
    page = FakeSteamPage({"#account_pulldown": True, "#queueActionsCtn": True})

    result = run_handler(page)

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "wishlist_control_not_available"
    assert page.clicked == []


def test_store_diagnostic_reports_markers_without_query_string() -> None:
    page = signed_in_store_page(
        url=f"{STORE_URL}?snr=1_5_9__205&redir=app%2F5080410#reviews",
    )

    diagnostic = asyncio.run(describe_steam_store_page(page))

    assert diagnostic.startswith("url=store.steampowered.com/app/5080410/;")
    assert "snr" not in diagnostic
    assert "redir" not in diagnostic
    assert "account_menu=visible" in diagnostic
    assert "wishlist_add=visible" in diagnostic
    assert "wishlist_add_link=visible" in diagnostic
    assert "wishlist_success=hidden" in diagnostic
    assert "wishlist_sign_in_prompt=absent" in diagnostic
    assert "already_owned=absent" in diagnostic
