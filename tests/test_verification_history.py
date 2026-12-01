import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from givee_collector.givee_verification import GiveeVerificationResult
from givee_collector.runtime_account import RuntimeAccount
from givee_collector.task_parser import GiveeTaskParser
from givee_collector.verification_history import (
    VerificationHistory,
    history_account_key,
)


TASKS = GiveeTaskParser().parse(
    (
        "Confirm account email",
        "Have 1+ profile level on Steam",
        "Wishlist this game on Steam store",
    ),
    event_id="1515",
)
WISHLIST = TASKS[2]


def test_history_persists_every_attempt_in_order(tmp_path: Path) -> None:
    path = tmp_path / "data" / "history.sqlite3"
    history = VerificationHistory(path)
    history.record(
        account_key="vault:a",
        event_id="1515",
        task=WISHLIST,
        result=GiveeVerificationResult(
            "NEEDS_USER_ACTION", 0, "timed out", "checking_timeout"
        ),
        recorded_at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
    )
    history.record(
        account_key="vault:a",
        event_id="1515",
        task=WISHLIST,
        result=GiveeVerificationResult("SUCCESS", 1, "already", "already_verified"),
    )

    attempts = VerificationHistory(path).attempts_for_task(
        account_key="vault:a",
        event_id="1515",
        task_id="1515:3",
    )

    assert [(item.status, item.reason) for item in attempts] == [
        ("NEEDS_USER_ACTION", "checking_timeout"),
        ("SUCCESS", "already_verified"),
    ]
    assert attempts[0].recorded_at == "2026-12-01T10:00:00+00:00"
    assert attempts[0].task_type == "STEAM_WISHLIST"


def test_history_keeps_accounts_separate(tmp_path: Path) -> None:
    history = VerificationHistory(tmp_path / "history.sqlite3")
    for account_key, status in (("vault:a", "SUCCESS"), ("vault:b", "FAILED")):
        history.record(
            account_key=account_key,
            event_id="1515",
            task=WISHLIST,
            result=GiveeVerificationResult(status, 0, "result"),
        )

    attempts = history.attempts_for_task(
        account_key="vault:b",
        event_id="1515",
        task_id="1515:3",
    )

    assert [(item.account_key, item.status) for item in attempts] == [
        ("vault:b", "FAILED")
    ]


def test_history_rejects_unknown_status(tmp_path: Path) -> None:
    path = tmp_path / "history.sqlite3"
    history = VerificationHistory(path)

    with pytest.raises(ValueError):
        history.record(
            account_key="vault:a",
            event_id="1515",
            task=WISHLIST,
            result=GiveeVerificationResult("VERIFIED", 1, "guess"),  # type: ignore[arg-type]
        )
    with closing(sqlite3.connect(path)) as connection, pytest.raises(
        sqlite3.IntegrityError
    ):
        connection.execute(
            "INSERT INTO verification_attempts (recorded_at, account_key, event_id, "
            "task_id, task_type, status, reason, message) "
            "VALUES ('t', 'a', '1515', '1515:3', 'STEAM_WISHLIST', 'VERIFIED', '', '')"
        )


def test_history_account_key_hides_profile_path_and_steam_identity(
    tmp_path: Path,
) -> None:
    first = history_account_key(
        profile_dir=tmp_path / "Alice-PC" / "account-one",
        runtime_account=None,
    )
    second = history_account_key(
        profile_dir=tmp_path / "Alice-PC" / "account-two",
        runtime_account=None,
    )
    vault_key = history_account_key(
        profile_dir=tmp_path / "account-one",
        runtime_account=RuntimeAccount(
            steam_id64="76561190000000001",
            account_name="account-one",
            object_id="object-1",
            profile_dir=tmp_path / "account-one",
        ),
    )

    assert first.startswith("profile:") and first != second
    assert "Alice" not in first and "account-one" not in first
    assert vault_key == "vault:object-1"
