"""Normalize observed Givee task descriptions without executing them."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal


TaskType = Literal[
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
]

TaskStatus = Literal["DISCOVERED", "UNKNOWN"]


@dataclass(frozen=True)
class GiveeTask:
    """Normalized read-only representation of one observed task."""

    task_id: str
    type: TaskType
    target: str | None
    parameters: tuple[tuple[str, str], ...]
    required: bool
    status: TaskStatus
    source_description: str


class GiveeTaskParser:
    """Parse visible Givee task descriptions into conservative task records."""

    def parse(
        self, task_descriptions: tuple[str, ...], *, event_id: str
    ) -> tuple[GiveeTask, ...]:
        """Return one normalized record per observed task row."""
        return tuple(
            self._parse_one(description, event_id=event_id, index=index)
            for index, description in enumerate(task_descriptions, start=1)
        )

    def _parse_one(
        self, description: str, *, event_id: str, index: int
    ) -> GiveeTask:
        text = " ".join(description.split())
        lowered = text.lower()
        task_id = f"{event_id}:{index}"

        if (
            "confirm account email" in lowered
            or "подтвердите почту аккаунта" in lowered
        ):
            return self._known(task_id, "EMAIL_CONFIRMATION", None, text)

        level_match = re.search(
            r"have\s+(\d+)\+?\s+profile level on steam", lowered
        )
        if level_match:
            return self._known(
                task_id,
                "STEAM_LEVEL",
                "steam_profile",
                text,
                (("minimum_level", level_match.group(1)),),
            )

        level_match = re.search(
            r"у вас должен быть\s+(\d+)\+?\s+уровень в steam", lowered
        )
        if level_match:
            return self._known(
                task_id,
                "STEAM_LEVEL",
                "steam_profile",
                text,
                (("minimum_level", level_match.group(1)),),
            )

        playtime_match = re.search(
            r"play (?:the|this) .*?game for (\d+) minutes", lowered
        )
        if playtime_match:
            return self._known(
                task_id,
                "STEAM_PLAYTIME",
                "steam_game",
                text,
                (("minutes", playtime_match.group(1)),),
            )

        playtime_match = re.search(
            r"поиграйте в (?:эту|эту f2p-игру|эту f2p игру)\s+.*?(\d+)\s+минут",
            lowered,
        )
        if playtime_match:
            return self._known(
                task_id,
                "STEAM_PLAYTIME",
                "steam_game",
                text,
                (("minutes", playtime_match.group(1)),),
            )

        demo_match = re.search(
            r"play the steam demo for (\d+) mins?", lowered
        )
        if demo_match:
            return self._known(
                task_id,
                "STEAM_DEMO_PLAYTIME",
                "steam_demo",
                text,
                (("minutes", demo_match.group(1)),),
            )

        demo_match = re.search(
            r"поиграйте в демку в steam\s+(\d+)\s+минут", lowered
        )
        if demo_match:
            return self._known(
                task_id,
                "STEAM_DEMO_PLAYTIME",
                "steam_demo",
                text,
                (("minutes", demo_match.group(1)),),
            )

        if (
            "wishlist this game on steam store" in lowered
            or "добавьте игру в список желаемого steam" in lowered
        ):
            return self._known(task_id, "STEAM_WISHLIST", "steam_game", text)

        if (
            "follow this game on steam" in lowered
            or "подпишитесь на игру в steam" in lowered
        ):
            return self._known(task_id, "STEAM_FOLLOW_GAME", "steam_game", text)

        if (
            "follow this curator on steam" in lowered
            or "подпишитесь на куратора в steam" in lowered
        ):
            return self._known(
                task_id, "STEAM_FOLLOW_CURATOR", "steam_curator", text
            )

        if (
            ("join" in lowered and "steam group" in lowered)
            or ("вступите в группу" in lowered and "steam" in lowered)
        ):
            target = self._extract_quoted_target(text)
            return self._known(task_id, "STEAM_GROUP", target, text)

        if "discord" in lowered:
            return GiveeTask(
                task_id=task_id,
                type="DISCORD",
                target=None,
                parameters=(),
                required=True,
                status="DISCOVERED",
                source_description=text,
            )

        return GiveeTask(
            task_id=task_id,
            type="UNKNOWN",
            target=None,
            parameters=(),
            required=True,
            status="UNKNOWN",
            source_description=text,
        )

    @staticmethod
    def _known(
        task_id: str,
        task_type: TaskType,
        target: str | None,
        source_description: str,
        parameters: tuple[tuple[str, str], ...] = (),
    ) -> GiveeTask:
        return GiveeTask(
            task_id=task_id,
            type=task_type,
            target=target,
            parameters=parameters,
            required=True,
            status="DISCOVERED",
            source_description=source_description,
        )

    @staticmethod
    def _extract_quoted_target(text: str) -> str | None:
        match = re.search(r'"([^"]+)"', text)
        return match.group(1) if match else None
