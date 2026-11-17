from givee_collector.givee_client import GiveeClient, GiveeEvent


def test_event_model_preserves_identity() -> None:
    event = GiveeEvent(
        event_id="1513",
        url="https://givee.club/en/event/1513",
        title="Sweetie Candy Maze: Pink Raspberry",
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
