from givee_collector.event_analyzer import GiveeEventAnalysis
from givee_collector.filter_engine import FilterCriteria, GiveeFilterEngine
from givee_collector.steam_cards_checker import SteamCardsResult


def make_event(*, app_id: int | None = 5495900) -> GiveeEventAnalysis:
    return GiveeEventAnalysis(
        event_id="1495",
        url="https://givee.club/en/event/1495",
        page_title="Mossmingle - Free Steam cd keys raffle",
        event_type="RAFFLE",
        reward_count=3000,
        game_title="Mossmingle",
        steam_app_id=app_id,
        steam_store_url=(
            f"https://store.steampowered.com/app/{app_id}"
            if app_id is not None
            else None
        ),
        steamdb_url=None,
        indicators=("steam_trading_cards",),
        tasks=("Get game",),
    )


def cards(value: bool | None) -> SteamCardsResult:
    return SteamCardsResult(
        app_id=5495900,
        has_trading_cards=value,
        source="steam_appdetails",
        confidence="HIGH" if value is not None else "NONE",
        reason="test",
    )


def test_selects_steam_event_with_trading_cards():
    result = GiveeFilterEngine().evaluate(make_event(), cards(True))

    assert result.status == "SELECTED"
    assert result.reasons == (
        "steam_app_id_confirmed",
        "steam_trading_cards_confirmed",
    )


def test_skips_event_without_trading_cards():
    result = GiveeFilterEngine().evaluate(make_event(), cards(False))

    assert result.status == "SKIPPED"
    assert result.reasons == ("steam_trading_cards_absent",)


def test_skips_when_trading_cards_are_unknown():
    result = GiveeFilterEngine().evaluate(make_event(), cards(None))

    assert result.status == "SKIPPED"
    assert result.reasons == ("steam_trading_cards_unknown",)


def test_skips_when_cards_were_not_checked():
    result = GiveeFilterEngine().evaluate(make_event(), None)

    assert result.status == "SKIPPED"
    assert result.reasons == ("trading_cards_not_checked",)


def test_skips_when_steam_app_id_is_missing():
    result = GiveeFilterEngine().evaluate(make_event(app_id=None), cards(True))

    assert result.status == "SKIPPED"
    assert result.reasons == ("steam_app_id_missing",)


def test_can_disable_trading_cards_requirement():
    result = GiveeFilterEngine(
        FilterCriteria(require_steam=True, require_trading_cards=False)
    ).evaluate(make_event(), None)

    assert result.status == "SELECTED"
    assert result.reasons == ("steam_app_id_confirmed",)


def test_can_disable_all_requirements():
    result = GiveeFilterEngine(
        FilterCriteria(require_steam=False, require_trading_cards=False)
    ).evaluate(make_event(), None)

    assert result.status == "UNKNOWN"
    assert result.reasons == ("no_filter_criteria",)
