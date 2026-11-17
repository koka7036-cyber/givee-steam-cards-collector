import pytest

from givee_collector.task_parser import GiveeTaskParser


@pytest.mark.parametrize(
    ("description", "expected_type", "expected_target", "expected_parameters"),
    [
        ("Confirm account email", "EMAIL_CONFIRMATION", None, ()),
        (
            "Have 1+ profile level on Steam",
            "STEAM_LEVEL",
            "steam_profile",
            (("minimum_level", "1"),),
        ),
        (
            "Play this free game for 30 minutes",
            "STEAM_PLAYTIME",
            "steam_game",
            (("minutes", "30"),),
        ),
        (
            "Play the Steam demo for 30 mins",
            "STEAM_DEMO_PLAYTIME",
            "steam_demo",
            (("minutes", "30"),),
        ),
        ("Wishlist this game on Steam store", "STEAM_WISHLIST", "steam_game", ()),
        ("Follow this game on Steam", "STEAM_FOLLOW_GAME", "steam_game", ()),
        (
            "Follow this curator on Steam",
            "STEAM_FOLLOW_CURATOR",
            "steam_curator",
            (),
        ),
        (
            'Join "GameScrapper" Steam group',
            "STEAM_GROUP",
            "GameScrapper",
            (),
        ),
    ],
)
def test_parses_known_task_types(
    description, expected_type, expected_target, expected_parameters
):
    result = GiveeTaskParser().parse((description,), event_id="1508")

    assert len(result) == 1
    task = result[0]
    assert task.task_id == "1508:1"
    assert task.type == expected_type
    assert task.target == expected_target
    assert task.parameters == expected_parameters
    assert task.required is True
    assert task.status == "DISCOVERED"


def test_preserves_repeated_task_instances():
    result = GiveeTaskParser().parse(
        (
            "Wishlist this game on Steam store",
            "Follow this game on Steam",
            "Wishlist this game on Steam store",
        ),
        event_id="1508",
    )

    assert [task.task_id for task in result] == ["1508:1", "1508:2", "1508:3"]
    assert [task.type for task in result] == [
        "STEAM_WISHLIST",
        "STEAM_FOLLOW_GAME",
        "STEAM_WISHLIST",
    ]


def test_unknown_task_is_not_guessed():
    result = GiveeTaskParser().parse(
        ("Vote for something on a website",), event_id="1508"
    )

    task = result[0]
    assert task.type == "UNKNOWN"
    assert task.target is None
    assert task.parameters == ()
    assert task.status == "UNKNOWN"
    assert task.required is True


def test_discord_is_parsed_but_not_assigned_external_target():
    result = GiveeTaskParser().parse(
        ("Join this Discord server",),
        event_id="1508",
    )

    task = result[0]
    assert task.type == "DISCORD"
    assert task.target is None
    assert task.status == "DISCOVERED"
