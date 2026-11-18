import pytest

from givee_collector.task_capability_registry import TaskCapabilityRegistry


EXPECTED_TASK_TYPES = (
    "EMAIL_CONFIRMATION",
    "STEAM_LEVEL",
    "STEAM_PLAYTIME",
    "STEAM_DEMO_PLAYTIME",
    "STEAM_WISHLIST",
    "STEAM_FOLLOW_GAME",
    "STEAM_FOLLOW_CURATOR",
    "STEAM_GROUP",
    "DISCORD",
    "UNKNOWN",
)


def test_registry_contains_all_current_task_types():
    registry = TaskCapabilityRegistry()

    assert tuple(capability.task_type for capability in registry.all()) == EXPECTED_TASK_TYPES


def test_registry_is_conservative_before_handlers_exist():
    registry = TaskCapabilityRegistry()

    for task_type in EXPECTED_TASK_TYPES:
        capability = registry.get(task_type)
        if task_type in {"EMAIL_CONFIRMATION", "STEAM_LEVEL"}:
            assert capability.status == "SUPPORTED"
            assert capability.handler == "GiveeBrowserVerifier"
            assert capability.version == "1"
            assert capability.verification_method == "browser_dom"
        elif task_type == "STEAM_WISHLIST":
            assert capability.status == "PARTIALLY_SUPPORTED"
            assert capability.handler == "SteamWishlistHandler"
            assert capability.version == "1"
            assert capability.verification_method == "browser_dom"
            assert capability.limitations == ("authenticated_e2e_not_proven",)
        else:
            assert capability.status == "UNSUPPORTED"
            assert capability.handler is None
            assert capability.version == "0"
            assert capability.verification_method is None
        assert capability.requires_user_action is False
        expected_executable = task_type in {"EMAIL_CONFIRMATION", "STEAM_LEVEL"}
        assert registry.can_execute(task_type) is expected_executable
        assert registry.blocks_required_task(task_type) is (not expected_executable)


def test_unknown_task_is_also_blocked():
    registry = TaskCapabilityRegistry()

    assert registry.get("UNKNOWN").status == "UNSUPPORTED"
    assert registry.blocks_required_task("UNKNOWN") is True


@pytest.mark.parametrize("task_type", EXPECTED_TASK_TYPES)
def test_no_capability_is_marked_supported_without_a_handler(task_type):
    registry = TaskCapabilityRegistry()

    capability = registry.get(task_type)
    assert not (
        capability.status == "SUPPORTED" and capability.handler is None
    )


def test_assess_preserves_each_task_instance_and_matches_handler():
    from givee_collector.task_parser import GiveeTaskParser

    tasks = GiveeTaskParser().parse(
        (
            "Wishlist this game on Steam store",
            "Follow this game on Steam",
            "Wishlist this game on Steam store",
        ),
        event_id="1508",
    )

    assessments = TaskCapabilityRegistry().assess_all(tasks)

    assert [item.task.task_id for item in assessments] == [
        "1508:1",
        "1508:2",
        "1508:3",
    ]
    assert [item.capability.handler for item in assessments] == [
        "SteamWishlistHandler",
        None,
        "SteamWishlistHandler",
    ]
    assert assessments[0].capability.status == "PARTIALLY_SUPPORTED"
    assert assessments[1].capability.status == "UNSUPPORTED"
