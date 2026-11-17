from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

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


def locator(*, count: int, visible: bool = False, click=None) -> MagicMock:
    value = MagicMock()
    value.count = AsyncMock(return_value=count)
    value.is_visible = AsyncMock(return_value=visible)
    value.click = AsyncMock(side_effect=click)
    value.locator.return_value = locator(count=0)
    return value


@pytest.mark.asyncio
async def test_already_wishlisted_is_success() -> None:
    page = MagicMock()
    page.url = "https://store.steampowered.com/app/2792610/"
    page.goto = AsyncMock()
    page.locator.side_effect = [
        locator(count=1, visible=True),
    ]

    result = await SteamWishlistHandler().execute(
        wishlist_task(),
        page,
        SteamWishlistTaskContext(
            app_id=2792610,
            store_url="https://store.steampowered.com/app/2792610/",
        ),
    )

    assert result.status == "SUCCESS"
    assert result.reason == "already_on_wishlist"


@pytest.mark.asyncio
async def test_adds_wishlist_and_confirms_success() -> None:
    page = MagicMock()
    page.url = "https://store.steampowered.com/app/2792610/"
    page.goto = AsyncMock()
    page.locator.side_effect = [
        locator(count=1, visible=False),  # success area before action
        locator(count=1, visible=True),  # add area
        locator(count=1, visible=False),  # add button
        locator(count=1, visible=True),  # success area after click
    ]

    result = await SteamWishlistHandler().execute(
        wishlist_task(),
        page,
        SteamWishlistTaskContext(
            app_id=2792610,
            store_url="https://store.steampowered.com/app/2792610/",
        ),
    )

    assert result.status == "SUCCESS"
    assert result.reason == "added_to_wishlist"


@pytest.mark.asyncio
async def test_login_redirect_requires_user_action() -> None:
    page = MagicMock()
    page.url = "https://store.steampowered.com/login/"
    page.goto = AsyncMock()

    result = await SteamWishlistHandler().execute(
        wishlist_task(),
        page,
        SteamWishlistTaskContext(
            app_id=2792610,
            store_url="https://store.steampowered.com/app/2792610/",
        ),
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "steam_login_required"


@pytest.mark.asyncio
async def test_unconfirmed_state_does_not_claim_success() -> None:
    page = MagicMock()
    page.url = "https://store.steampowered.com/app/2792610/"
    page.goto = AsyncMock()
    page.locator.side_effect = [
        locator(count=1, visible=False),  # success before action
        locator(count=1, visible=True),  # add area
        locator(count=1, visible=False),  # add button
        locator(count=1, visible=False),  # success after action
        locator(count=1, visible=False),  # fail area
    ]

    result = await SteamWishlistHandler().execute(
        wishlist_task(),
        page,
        SteamWishlistTaskContext(
            app_id=2792610,
            store_url="https://store.steampowered.com/app/2792610/",
        ),
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == "wishlist_state_not_confirmed"
