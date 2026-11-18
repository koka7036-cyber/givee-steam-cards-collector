"""Describe which normalized Givee task types are currently executable."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .task_parser import GiveeTask, TaskType


CapabilityStatus = Literal[
    "SUPPORTED",
    "PARTIALLY_SUPPORTED",
    "NEEDS_USER_ACTION",
    "UNSUPPORTED",
    "DISABLED",
]


@dataclass(frozen=True)
class TaskCapability:
    """Execution capability metadata for one normalized Givee task type."""

    task_type: TaskType
    handler: str | None
    version: str
    status: CapabilityStatus
    limitations: tuple[str, ...]
    verification_method: str | None
    requires_user_action: bool


@dataclass(frozen=True)
class TaskCapabilityAssessment:
    """Capability matched to one concrete Givee task instance."""

    task: GiveeTask
    capability: TaskCapability


class TaskCapabilityRegistry:
    """Conservative registry used before any task execution is attempted."""

    def __init__(self) -> None:
        self._capabilities = {
            task_type: TaskCapability(
                task_type=task_type,
                handler=None,
                version="0",
                status="UNSUPPORTED",
                limitations=("handler_not_implemented",),
                verification_method=None,
                requires_user_action=False,
            )
            for task_type in (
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
        }

        self._capabilities["EMAIL_CONFIRMATION"] = TaskCapability(
            task_type="EMAIL_CONFIRMATION",
            handler="GiveeBrowserVerifier",
            version="1",
            status="SUPPORTED",
            limitations=("requires_confirmed_account_email",),
            verification_method="browser_dom",
            requires_user_action=False,
        )

        self._capabilities["STEAM_LEVEL"] = TaskCapability(
            task_type="STEAM_LEVEL",
            handler="GiveeBrowserVerifier",
            version="1",
            status="SUPPORTED",
            limitations=("requires_steam_profile_level_requirement",),
            verification_method="browser_dom",
            requires_user_action=False,
        )

        self._capabilities["STEAM_WISHLIST"] = TaskCapability(
            task_type="STEAM_WISHLIST",
            handler="SteamWishlistHandler",
            version="1",
            status="PARTIALLY_SUPPORTED",
            limitations=("authenticated_e2e_not_proven",),
            verification_method="browser_dom",
            requires_user_action=False,
        )

    def get(self, task_type: TaskType) -> TaskCapability:
        """Return the capability for a known normalized task type."""
        return self._capabilities[task_type]

    def assess(self, task: GiveeTask) -> TaskCapabilityAssessment:
        """Match one concrete task instance to its current capability."""
        return TaskCapabilityAssessment(
            task=task,
            capability=self.get(task.type),
        )

    def assess_all(
        self, tasks: tuple[GiveeTask, ...]
    ) -> tuple[TaskCapabilityAssessment, ...]:
        """Match every task instance without collapsing repeated tasks."""
        return tuple(self.assess(task) for task in tasks)

    def all(self) -> tuple[TaskCapability, ...]:
        """Return the complete registry in stable TaskType order."""
        return tuple(self._capabilities.values())

    def can_execute(self, task_type: TaskType) -> bool:
        """Return True only for a capability explicitly marked executable."""
        return self.get(task_type).status == "SUPPORTED"

    def blocks_required_task(self, task_type: TaskType) -> bool:
        """Return whether this capability blocks a required task from proceeding."""
        return not self.can_execute(task_type)
