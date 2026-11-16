from givee_collector.steam_appid_resolver import (
    SteamAppIdResolver,
    SteamAppReference,
)


def test_resolver_prefers_app_id_from_event_analysis():
    result = SteamAppIdResolver().resolve(
        SteamAppReference(
            steam_app_id=1948450,
            steam_store_url="https://store.steampowered.com/app/9999999/",
            game_title="S. Chess",
        )
    )

    assert result.app_id == 1948450
    assert result.source == "event_analysis"
    assert result.confidence == "HIGH"


def test_resolver_extracts_app_id_from_steam_store_url():
    result = SteamAppIdResolver().resolve(
        SteamAppReference(
            steam_store_url="https://store.steampowered.com/app/1948450/S_Chess/"
        )
    )

    assert result.app_id == 1948450
    assert result.source == "steam_store_url"
    assert result.confidence == "HIGH"


def test_resolver_rejects_non_steam_urls():
    result = SteamAppIdResolver().resolve(
        SteamAppReference(
            steam_store_url="https://steamdb.info/app/1948450/"
        )
    )

    assert result.app_id is None
    assert result.confidence == "NONE"


def test_resolver_does_not_guess_from_title():
    result = SteamAppIdResolver().resolve(
        SteamAppReference(game_title="S. Chess")
    )

    assert result.app_id is None
    assert result.confidence == "NONE"
