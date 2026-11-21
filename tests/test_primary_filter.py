from givee_collector.givee_client import GiveeEvent
from givee_collector.primary_filter import GiveePrimaryFilter, PrimaryFilterCriteria


def make_event(
    *,
    event_type: str = "PROMO",
    indicators: tuple[str, ...] = ("steam_trading_cards",),
) -> GiveeEvent:
    return GiveeEvent(
        event_id="1515",
        url="https://givee.club/en/event/1515",
        title="Control Craft",
        event_type=event_type,
        indicators=indicators,
    )


def test_selects_promo_with_trading_cards():
    result = GiveePrimaryFilter().evaluate(make_event())

    assert result.status == "SELECTED"
    assert result.reasons == (
        "promo_confirmed",
        "steam_trading_cards_advertised",
    )


def test_skips_raffle_even_when_trading_cards_are_advertised():
    result = GiveePrimaryFilter().evaluate(
        make_event(event_type="RAFFLE")
    )

    assert result.status == "SKIPPED"
    assert result.reasons == ("not_promo",)


def test_skips_promo_without_trading_cards():
    result = GiveePrimaryFilter().evaluate(
        make_event(indicators=("steam_achievements",))
    )

    assert result.status == "SKIPPED"
    assert result.reasons == ("steam_trading_cards_not_advertised",)


def test_can_disable_promo_requirement():
    result = GiveePrimaryFilter(
        PrimaryFilterCriteria(
            require_steam_trading_cards=True,
            require_promo=False,
        )
    ).evaluate(make_event(event_type="RAFFLE"))

    assert result.status == "SELECTED"
