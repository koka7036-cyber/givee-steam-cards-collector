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
ADD_LINK = 'a[href*="AddToWishlist"]'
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


class FakeLocator:
    def __init__(self, page: FakeSteamPage, selector: str) -> None:
        self._page = page
        self._selector = selector

    async def count(self) -> int:
        return 1 if self._selector in self._page.elements else 0

    async def is_visible(self) -> bool:
        return self._page.elements.get(self._selector, False)

    async def click(self) -> None:
        self._page.clicked.append(self._selector)
        self._page.lookups_until_response = self._page.response_delay_lookups


class FakeSteamPage:
    """Steam Store page double: selector -> visibility of a present element.

    ``after_click`` is applied only after ``response_delay_lookups`` further
    locator lookups, mirroring Steam's asynchronous AddToWishlist response.
    """

    def __init__(
        self,
        elements: dict[str, bool],
        *,
        url: str = STORE_URL,
        after_click: dict[str, bool] | None = None,
        response_delay_lookups: int = 0,
    ) -> None:
        self.url = url
        self.elements = dict(elements)
        self.after_click = dict(after_click or {})
        self.response_delay_lookups = response_delay_lookups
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
        after_click={ADD_AREA: False, SUCCESS_AREA: True},
    )

    result = run_handler(page)

    assert result.status == "SUCCESS"
    assert result.reason == "added_to_wishlist"
    assert page.clicked == [ADD_AREA]


def test_waits_for_asynchronous_wishlist_confirmation() -> None:
    # Steam's AddToWishlist() shows the success area only after its
    # /api/addtowishlist request completes, not synchronously with the click.
    page = signed_in_store_page(
        after_click={ADD_AREA: False, SUCCESS_AREA: True},
        response_delay_lookups=5,
    )

    result = run_handler(
        page,
        SteamWishlistHandler(result_timeout_ms=1_000, poll_ms=1),
    )

    assert result.status == "SUCCESS"
    assert result.reason == "added_to_wishlist"
    assert page.clicked == [ADD_AREA]


def test_steam_rejection_after_click_is_failed() -> None:
    page = signed_in_store_page(
        after_click={ADD_AREA: False, FAIL_AREA: True},
        response_delay_lookups=3,
    )

    result = run_handler(
        page,
        SteamWishlistHandler(result_timeout_ms=1_000, poll_ms=1),
    )

    assert result.status == "FAILED"
    assert result.reason == "steam_rejected_wishlist_action"
    assert page.clicked == [ADD_AREA]


def test_missing_wishlist_response_is_not_retried_or_claimed() -> None:
    page = signed_in_store_page()

    result = run_handler(
        page,
        SteamWishlistHandler(result_timeout_ms=5, poll_ms=1),
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "wishlist_state_not_confirmed"
    assert page.clicked == [ADD_AREA]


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


def test_falls_back_to_steam_add_to_wishlist_link() -> None:
    page = FakeSteamPage(
        {"#account_pulldown": True, ADD_LINK: True},
        after_click={ADD_LINK: False, SUCCESS_AREA: True},
    )

    result = run_handler(page)

    assert result.status == "SUCCESS"
    assert result.reason == "added_to_wishlist"
    assert page.clicked == [ADD_LINK]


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
    assert "wishlist_success=hidden" in diagnostic
    assert "wishlist_sign_in_prompt=absent" in diagnostic
    assert "already_owned=absent" in diagnostic
