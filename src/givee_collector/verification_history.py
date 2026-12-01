"""Append-only SQLite history of Givee verification attempts.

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

from .givee_verification import GiveeVerificationResult
from .runtime_account import RuntimeAccount
from .task_parser import GiveeTask


_STATUSES = frozenset({"SUCCESS", "FAILED", "SKIPPED", "NEEDS_USER_ACTION"})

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
"""

_COLUMNS = (
    "recorded_at, account_key, event_id, task_id, task_type, status, reason, message"
)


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
    """Store verification attempts in the ``verification_attempts`` table."""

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
