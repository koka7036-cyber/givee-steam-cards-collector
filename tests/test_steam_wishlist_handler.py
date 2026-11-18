from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

from givee_collector.steam_wishlist_handler import (
    SteamWishlistHandler,
    SteamWishlistTaskContext,
)
from givee_collector.task_parser import GiveeTask


def wishlist_task() -> GiveeTask:
    return GiveeTask(
        task_id="1508:5",
        type="STEAM_WISHLIST",
        target="steam_game",
        parameters=(),
        required=True,
        status="DISCOVERED",
        source_description="Wishlist this game on Steam store",
    )


def locator(
    *, count: int, visible: bool = False, child_count: int = 0,
    visible_sequence: list[bool] | None = None,
) -> MagicMock:
    value = MagicMock()
    value.count = AsyncMock(return_value=count)
    if visible_sequence is None:
        value.is_visible = AsyncMock(return_value=visible)
    else:
        value.is_visible = AsyncMock(side_effect=visible_sequence)
    value.click = AsyncMock()
    child = MagicMock()
    child.count = AsyncMock(return_value=child_count)
    child.click = AsyncMock()
    value.locator.return_value = child
    return value


def test_already_wishlisted_is_success() -> None:
    page = MagicMock()
    page.url = "https://store.steampowered.com/app/2792610/"
    page.goto = AsyncMock()
    page.locator.side_effect = [locator(count=1, visible=True)]

    result = asyncio.run(
        SteamWishlistHandler().execute(
            wishlist_task(),
            page,
            SteamWishlistTaskContext(
                app_id=2792610,
                store_url="https://store.steampowered.com/app/2792610/",
            ),
        )
    )

    assert result.status == "SUCCESS"
    assert result.reason == "already_on_wishlist"


def test_adds_wishlist_and_confirms_success() -> None:
    page = MagicMock()
    page.url = "https://store.steampowered.com/app/2792610/"
    page.goto = AsyncMock()
    page.locator.side_effect = [
        locator(count=1, visible=False),
        locator(count=1, visible=False),
        locator(count=1, visible=False),
        locator(count=1, visible=True, child_count=1),
        locator(count=1, visible=True),
    ]

    result = asyncio.run(
        SteamWishlistHandler().execute(
            wishlist_task(),
            page,
            SteamWishlistTaskContext(
                app_id=2792610,
                store_url="https://store.steampowered.com/app/2792610/",
            ),
        )
    )

    assert result.status == "SUCCESS"
    assert result.reason == "added_to_wishlist"


def test_falls_back_to_known_steam_wishlist_button_variant() -> None:
    page = MagicMock()
    page.url = "https://store.steampowered.com/app/5080410/"
    page.goto = AsyncMock()
    page.locator.side_effect = [
        locator(count=0),
        locator(count=0),
        locator(count=0),
        locator(count=1, visible=True),
        locator(count=0),
        locator(count=1, visible=True),
    ]

    result = asyncio.run(
        SteamWishlistHandler().execute(
            wishlist_task(),
            page,
            SteamWishlistTaskContext(
                app_id=5080410,
                store_url="https://store.steampowered.com/app/5080410/",
            ),
        )
    )

    assert result.status == "SUCCESS"
    assert result.reason == "added_to_wishlist"


def test_login_redirect_requires_user_action() -> None:
    page = MagicMock()
    page.url = "https://store.steampowered.com/login/"
    page.goto = AsyncMock()

    result = asyncio.run(
        SteamWishlistHandler().execute(
            wishlist_task(),
            page,
            SteamWishlistTaskContext(
                app_id=2792610,
                store_url="https://store.steampowered.com/app/2792610/",
            ),
        )
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "steam_login_required"


def test_unconfirmed_state_does_not_claim_success() -> None:
    page = MagicMock()
    page.url = "https://store.steampowered.com/app/2792610/"
    page.goto = AsyncMock()
    page.locator.side_effect = [
        locator(count=0),
        locator(count=0),
        locator(count=0),
        locator(count=0),
        locator(count=0),
        locator(count=0),
        locator(count=0),
        locator(count=0),
        locator(count=0),
        locator(count=0),
        locator(count=0),
        locator(count=0),
        locator(count=1, visible=False),
    ]

    result = asyncio.run(
        SteamWishlistHandler().execute(
            wishlist_task(),
            page,
            SteamWishlistTaskContext(
                app_id=2792610,
                store_url="https://store.steampowered.com/app/2792610/",
            ),
        )
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "wishlist_control_not_available"
