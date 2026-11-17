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
        if task_type == "STEAM_WISHLIST":
            assert capability.status == "PARTIALLY_SUPPORTED"
            assert capability.handler == "SteamWishlistHandler"
            assert capability.version == "1"
        else:
            assert capability.status == "UNSUPPORTED"
            assert capability.handler is None
            assert capability.version == "0"
        if task_type == "STEAM_WISHLIST":
            assert capability.verification_method == "steam_store_state"
        else:
            assert capability.verification_method is None
        assert capability.requires_user_action is False
        assert registry.can_execute(task_type) is False
        assert registry.blocks_required_task(task_type) is True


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
