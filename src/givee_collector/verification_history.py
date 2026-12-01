"""Append-only SQLite history of Givee verification attempts and cycle outcomes.

Only non-secret identifiers and result codes are stored: no cookies, tokens,
``data-result`` values, page text or raw browser profile paths.
"""

from __future__ import annotations

import hashlib
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from .givee_verification import GiveeVerificationResult
from .runtime_account import RuntimeAccount
from .task_parser import GiveeTask


_STATUSES = frozenset({"SUCCESS", "FAILED", "SKIPPED", "NEEDS_USER_ACTION"})

# precondition: stopped by session/runtime state before any event action.
# eligibility: the event cannot be completed by supported handlers; no action.
# tasks: Steam and/or Givee task actions may have run.
# reward: the opt-in reward step was reached.
# complete: every task was verified and no reward step was requested.
CycleStage = Literal["precondition", "eligibility", "tasks", "reward", "complete"]
_CYCLE_STAGES = frozenset(
    {"precondition", "eligibility", "tasks", "reward", "complete"}
)
# Stages whose first external action is preceded by an intent row.
ActionStage = Literal["tasks", "reward"]
_ACTION_STAGES = frozenset({"tasks", "reward"})

_SCHEMA = """
CREATE TABLE IF NOT EXISTS verification_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_at TEXT NOT NULL,
    account_key TEXT NOT NULL,
    event_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    task_type TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('SUCCESS', 'FAILED', 'SKIPPED', 'NEEDS_USER_ACTION')),
    reason TEXT NOT NULL,
    message TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS verification_attempts_task
    ON verification_attempts (account_key, event_id, task_id);
CREATE TABLE IF NOT EXISTS event_cycle_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_at TEXT NOT NULL,
    account_key TEXT NOT NULL,
    event_id TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('SUCCESS', 'FAILED', 'SKIPPED', 'NEEDS_USER_ACTION')),
    stage TEXT NOT NULL
        CHECK (stage IN ('precondition', 'eligibility', 'tasks', 'reward', 'complete')),
    reason TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS event_cycle_attempts_event
    ON event_cycle_attempts (account_key, event_id);
"""

_COLUMNS = (
    "recorded_at, account_key, event_id, task_id, task_type, status, reason, message"
)
_CYCLE_COLUMNS = "recorded_at, account_key, event_id, status, stage, reason"


@dataclass(frozen=True)
class VerificationAttempt:
    """One stored Givee verification outcome for one account and task."""

    recorded_at: str
    account_key: str
    event_id: str
    task_id: str
    task_type: str
    status: str
    reason: str
    message: str


@dataclass(frozen=True)
class EventCycleAttempt:
    """One stored outcome of a complete event cycle for one account."""

    recorded_at: str
    account_key: str
    event_id: str
    status: str
    stage: str
    reason: str


def history_account_key(
    *,
    profile_dir: Path,
    runtime_account: RuntimeAccount | None,
) -> str:
    """Return a non-secret key that keeps each account's history separate.

    A Vault-bound run uses the Vault object reference. Otherwise the dedicated
    browser profile identifies the account; its path is hashed because it can
    contain the local user name.
    """
    if runtime_account is not None:
        return f"vault:{runtime_account.object_id}"
    digest = hashlib.sha256(str(profile_dir.resolve()).encode("utf-8")).hexdigest()
    return f"profile:{digest[:16]}"


class VerificationHistory:
    """Store verification attempts and event cycle outcomes in SQLite."""

    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as connection, connection:
            connection.executescript(_SCHEMA)

    def record(
        self,
        *,
        account_key: str,
        event_id: str,
        task: GiveeTask,
        result: GiveeVerificationResult,
        recorded_at: datetime | None = None,
    ) -> VerificationAttempt:
        """Append one attempt; earlier attempts are never rewritten."""
        if result.status not in _STATUSES:
            raise ValueError(f"unsupported verification status: {result.status!r}")

        attempt = VerificationAttempt(
            recorded_at=(recorded_at or datetime.now(UTC)).isoformat(timespec="seconds"),
            account_key=account_key,
            event_id=event_id,
            task_id=task.task_id,
            task_type=task.type,
            status=result.status,
            reason=result.reason,
            message=result.message,
        )
        with closing(sqlite3.connect(self._path)) as connection, connection:
            connection.execute(
                f"INSERT INTO verification_attempts ({_COLUMNS}) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    attempt.recorded_at,
                    attempt.account_key,
                    attempt.event_id,
                    attempt.task_id,
                    attempt.task_type,
                    attempt.status,
                    attempt.reason,
                    attempt.message,
                ),
            )
        return attempt

    def attempts_for_task(
        self,
        *,
        account_key: str,
        event_id: str,
        task_id: str,
    ) -> tuple[VerificationAttempt, ...]:
        """Return one account's attempts for one task, oldest first."""
        with closing(sqlite3.connect(self._path)) as connection:
            rows = connection.execute(
                f"SELECT {_COLUMNS} FROM verification_attempts "
                "WHERE account_key = ? AND event_id = ? AND task_id = ? "
                "ORDER BY id",
                (account_key, event_id, task_id),
            ).fetchall()
        return tuple(VerificationAttempt(*row) for row in rows)

    def record_cycle(
        self,
        *,
        account_key: str,
        event_id: str,
        status: str,
        stage: CycleStage,
        reason: str,
        recorded_at: datetime | None = None,
    ) -> EventCycleAttempt:
        """Append one cycle outcome; ``reason`` must be a machine code."""
        if status not in _STATUSES:
            raise ValueError(f"unsupported cycle status: {status!r}")
        if stage not in _CYCLE_STAGES:
            raise ValueError(f"unsupported cycle stage: {stage!r}")

        attempt = EventCycleAttempt(
            recorded_at=(recorded_at or datetime.now(UTC)).isoformat(timespec="seconds"),
            account_key=account_key,
            event_id=event_id,
            status=status,
            stage=stage,
            reason=reason,
        )
        with closing(sqlite3.connect(self._path)) as connection, connection:
            connection.execute(
                f"INSERT INTO event_cycle_attempts ({_CYCLE_COLUMNS}) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    attempt.recorded_at,
                    attempt.account_key,
                    attempt.event_id,
                    attempt.status,
                    attempt.stage,
                    attempt.reason,
                ),
            )
        return attempt

    def record_cycle_intent(
        self,
        *,
        account_key: str,
        event_id: str,
        stage: ActionStage,
        recorded_at: datetime | None = None,
    ) -> EventCycleAttempt:
        """Append the intent row of ``stage`` before its first external action.

        A normal run follows it with the outcome row. If it stays the last row,
        the process stopped while actions may have run, so its status is
        ``NEEDS_USER_ACTION``: the Givee and Steam state must be checked before
        a rerun. Like any row past ``precondition``, it keeps the event out of
        automatic selection.
        """
        if stage not in _ACTION_STAGES:
            raise ValueError(f"unsupported action stage: {stage!r}")
        return self.record_cycle(
            account_key=account_key,
            event_id=event_id,
            status="NEEDS_USER_ACTION",
            stage=stage,
            reason=f"intent:{stage}_started",
            recorded_at=recorded_at,
        )

    def cycle_attempts_for_event(
        self,
        *,
        account_key: str,
        event_id: str,
    ) -> tuple[EventCycleAttempt, ...]:
        """Return one account's cycle outcomes for one event, oldest first."""
        with closing(sqlite3.connect(self._path)) as connection:
            rows = connection.execute(
                f"SELECT {_CYCLE_COLUMNS} FROM event_cycle_attempts "
                "WHERE account_key = ? AND event_id = ? ORDER BY id",
                (account_key, event_id),
            ).fetchall()
        return tuple(EventCycleAttempt(*row) for row in rows)

    def processed_event_ids(self, *, account_key: str) -> frozenset[str]:
        """Return events that automatic selection must not pick again.

        Every stage except ``precondition`` counts: the cycle either acted on
        the event or found that it cannot complete it. A rerun of such an
        event stays an explicit user decision.
        """
        with closing(sqlite3.connect(self._path)) as connection:
            rows = connection.execute(
                "SELECT DISTINCT event_id FROM event_cycle_attempts "
                "WHERE account_key = ? AND stage != 'precondition'",
                (account_key,),
            ).fetchall()
        return frozenset(row[0] for row in rows)
