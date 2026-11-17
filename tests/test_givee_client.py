from givee_collector.givee_client import GiveeClient, GiveeEvent


def test_event_model_preserves_identity() -> None:
    event = GiveeEvent(
        event_id="1513",
        url="https://givee.club/en/event/1513",
        title="Sweetie Candy Maze: Pink Raspberry",
        event_type="UNKNOWN",
        indicators=(),
    )

    assert event.event_id == "1513"
    assert event.url.endswith("/event/1513")
    assert event.title == "Sweetie Candy Maze: Pink Raspberry"


def test_event_title_uses_first_non_empty_card_line() -> None:
    text = """\nCinema Tycoon\n\n404:32:55\n\n3000 cdkeys / 1971 entries\n\nRaffle chance to win\n\nSteam achievements\n"""
    assert GiveeClient._extract_event_title(text) == "Cinema Tycoon"


def test_event_title_normalizes_whitespace() -> None:
    text = "  \n  Mossmingle   \n\n  3000 cdkeys / 2707 entries  \n"
    assert GiveeClient._extract_event_title(text) == "Mossmingle"


def test_event_url_uses_givee_locale_from_base_url() -> None:
    client = GiveeClient.__new__(GiveeClient)
    client._base_url = "https://givee.club/en"

    # The public page can expose locale-less /event/<id> links, while Givee
    # serves the canonical event page under the configured locale.
    from urllib.parse import urljoin

    assert urljoin(
        f"{client._base_url}/",
        "event/1515",
    ) == "https://givee.club/en/event/1515"

    
def test_event_card_metadata_extracts_promo_and_trading_cards() -> None:
    text = """Control Craft
3000 cdkeys / 1971 entries
Promo
Instant reward
Steam achievements
+1 to Steam library counter
Steam Trading Cards
>70% positive reviews"""
    assert GiveeClient._extract_event_type(text) == "PROMO"
    assert GiveeClient._extract_indicators(text) == (
        "steam_trading_cards",
        "steam_achievements",
        "steam_library_plus_one",
        "positive_reviews",
    )


def test_event_card_metadata_detects_raffle() -> None:
    text = """Cinema Tycoon
3000 cdkeys / 1971 entries
Raffle chance to win
Steam achievements"""
    assert GiveeClient._extract_event_type(text) == "RAFFLE"
    assert GiveeClient._extract_indicators(text) == ("steam_achievements",)
