from givee_collector.givee_client import GiveeEvent


def test_event_model_preserves_identity() -> None:
    event = GiveeEvent(
        event_id="1513",
        url="https://givee.club/en/event/1513",
        title="Sweetie Candy Maze: Pink Raspberry",
    )

    assert event.event_id == "1513"
    assert event.url.endswith("/event/1513")
    assert event.title == "Sweetie Candy Maze: Pink Raspberry"
