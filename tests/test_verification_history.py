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


def test_only_cycles_stopped_before_the_event_stay_selectable(tmp_path: Path) -> None:
    history = VerificationHistory(tmp_path / "history.sqlite3")
    for account_key, event_id, status, stage in (
        ("vault:a", "1510", "NEEDS_USER_ACTION", "precondition"),
        ("vault:a", "1511", "NEEDS_USER_ACTION", "eligibility"),
        ("vault:a", "1512", "FAILED", "tasks"),
        ("vault:a", "1513", "NEEDS_USER_ACTION", "reward"),
        ("vault:a", "1514", "SUCCESS", "complete"),
        ("vault:b", "1515", "SUCCESS", "complete"),
    ):
        history.record_cycle(
            account_key=account_key,
            event_id=event_id,
            status=status,
            stage=stage,
            reason="code",
        )

    assert history.processed_event_ids(account_key="vault:a") == {
        "1511",
        "1512",
        "1513",
        "1514",
    }
    assert history.processed_event_ids(account_key="vault:b") == {"1515"}
    assert history.processed_event_ids(account_key="vault:c") == frozenset()


def test_intent_row_precedes_the_outcome_and_marks_the_event_processed(
    tmp_path: Path,
) -> None:
    history = VerificationHistory(tmp_path / "history.sqlite3")

    history.record_cycle_intent(account_key="vault:a", event_id="1515", stage="tasks")
    assert history.processed_event_ids(account_key="vault:a") == {"1515"}
    history.record_cycle(
        account_key="vault:a",
        event_id="1515",
        status="SUCCESS",
        stage="complete",
        reason="all_supported_required_tasks_completed",
    )
    for stage in ("precondition", "eligibility", "complete"):
        with pytest.raises(ValueError):
            history.record_cycle_intent(
                account_key="vault:a",
                event_id="1515",
                stage=stage,  # type: ignore[arg-type]
            )

    cycles = history.cycle_attempts_for_event(account_key="vault:a", event_id="1515")
    assert [(item.status, item.stage, item.reason) for item in cycles] == [
        ("NEEDS_USER_ACTION", "tasks", "intent:tasks_started"),
        ("SUCCESS", "complete", "all_supported_required_tasks_completed"),
    ]


def test_cycle_history_rejects_unknown_status_or_stage(tmp_path: Path) -> None:
    history = VerificationHistory(tmp_path / "history.sqlite3")

    for status, stage in (("VERIFIED", "complete"), ("SUCCESS", "started")):
        with pytest.raises(ValueError):
            history.record_cycle(
                account_key="vault:a",
                event_id="1515",
                status=status,
                stage=stage,  # type: ignore[arg-type]
                reason="guess",
            )

    assert history.cycle_attempts_for_event(account_key="vault:a", event_id="1515") == ()


def test_cycle_table_is_added_to_a_history_from_an_older_version(tmp_path: Path) -> None:
    path = tmp_path / "history.sqlite3"
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "CREATE TABLE verification_attempts (id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "recorded_at TEXT NOT NULL, account_key TEXT NOT NULL, event_id TEXT NOT NULL, "
            "task_id TEXT NOT NULL, task_type TEXT NOT NULL, status TEXT NOT NULL, "
            "reason TEXT NOT NULL, message TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO verification_attempts (recorded_at, account_key, event_id, "
            "task_id, task_type, status, reason, message) VALUES "
            "('t', 'vault:a', '1515', '1515:3', 'STEAM_WISHLIST', 'SUCCESS', "
            "'already_verified', 'ok')"
        )

    history = VerificationHistory(path)
    history.record_cycle(
        account_key="vault:a",
        event_id="1515",
        status="SUCCESS",
        stage="complete",
        reason="all_supported_required_tasks_completed",
        recorded_at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
    )

    old = history.attempts_for_task(
        account_key="vault:a", event_id="1515", task_id="1515:3"
    )
    cycles = history.cycle_attempts_for_event(account_key="vault:a", event_id="1515")
    assert [item.reason for item in old] == ["already_verified"]
    assert [(item.recorded_at, item.stage) for item in cycles] == [
        ("2026-12-01T10:00:00+00:00", "complete")
    ]
