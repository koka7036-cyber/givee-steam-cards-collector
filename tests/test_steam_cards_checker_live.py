import asyncio

import pytest

from givee_collector.steam_cards_checker import SteamCardsChecker


@pytest.mark.integration
def test_current_givee_games_have_steam_trading_cards() -> None:
    asyncio.run(_test_current_givee_games_have_steam_trading_cards())


async def _test_current_givee_games_have_steam_trading_cards() -> None:
    checker = SteamCardsChecker()
    app_ids = {
        "Cinema Tycoon": 5080410,
        "Mossmingle": 5495900,
        "Stickman Killing Zombie": 2792610,
    }

    for game_title, app_id in app_ids.items():
        result = await checker.check(app_id)
        assert result.has_trading_cards is True, (
            f"{game_title} ({app_id}) returned "
            f"{result.has_trading_cards!r}: {result.reason}"
        )
