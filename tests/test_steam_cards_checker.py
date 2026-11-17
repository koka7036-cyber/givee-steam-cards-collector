import httpx

from givee_collector.steam_cards_checker import SteamCardsChecker


def test_cards_present_from_category_id():
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={
                "5495900": {
                    "success": True,
                    "data": {
                        "categories": [
                            {"id": 1, "description": "Single-player"},
                            {"id": 29, "description": "Steam Trading Cards"},
                        ]
                    },
                }
            },
        )
    )

    async def run():
        async with httpx.AsyncClient(transport=transport) as client:
            result = await SteamCardsChecker(client=client).check(5495900)
            assert result.has_trading_cards is True
            assert result.confidence == "HIGH"

    import asyncio

    asyncio.run(run())


def test_cards_absent_when_category_is_missing():
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={
                "5080410": {
                    "success": True,
                    "data": {
                        "categories": [
                            {"id": 1, "description": "Single-player"},
                        ]
                    },
                }
            },
        )
    )

    async def run():
        async with httpx.AsyncClient(transport=transport) as client:
            result = await SteamCardsChecker(client=client).check(5080410)
            assert result.has_trading_cards is False
            assert result.confidence == "HIGH"

    import asyncio

    asyncio.run(run())


def test_cards_are_unknown_when_categories_are_unavailable():
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={"1948450": {"success": True, "data": {}}},
        )
    )

    async def run():
        async with httpx.AsyncClient(transport=transport) as client:
            result = await SteamCardsChecker(client=client).check(1948450)
            assert result.has_trading_cards is None
            assert result.reason == "categories_unavailable"

    import asyncio

    asyncio.run(run())


def test_invalid_app_id_is_unknown():
    import asyncio

    async def run():
        result = await SteamCardsChecker().check(0)
        assert result.has_trading_cards is None
        assert result.reason == "invalid_app_id"

    asyncio.run(run())
