import asyncio
import sys
from pathlib import Path

import pytest
from playwright.async_api import Error as PlaywrightError

from givee_collector import givee_verification_runner as runner
from givee_collector.discovery import EventCandidate, GiveeDiscovery
from givee_collector.event_analyzer import GiveeEventAnalysis
from givee_collector.filter_engine import FilterDecision
from givee_collector.givee_client import GiveeEvent
from givee_collector.givee_verification_runner import (
    _cycle_needs_user_action,
    main,
    run_auto_wishlist_cycle,
)
from givee_collector.pipeline import DiscoveryPipelineResult
from givee_collector.verification_history import VerificationHistory, history_account_key
from givee_collector.wishlist_event_selection import (
    UnprocessedEventSource,
    select_wishlist_cycle_event,
)


EMAIL = "Confirm account email"
WISHLIST = "Wishlist this game on Steam store"
STEAM_GROUP = 'Join the "Givee" Steam group'


def _event(event_id: str) -> GiveeEvent:
    return GiveeEvent(
        event_id=event_id,
        url=f"https://givee.club/en/event/{event_id}",
        title=f"Game {event_id}",
    )


def _result(
    event_id: str,
    *,
    tasks: tuple[str, ...] = (EMAIL, WISHLIST),
    filter_status: str = "SELECTED",
    store_url: str | None = "https://store.steampowered.com/app/5080410/",
) -> DiscoveryPipelineResult:
    analysis = GiveeEventAnalysis(
        event_id=event_id,
        url=f"https://givee.club/en/event/{event_id}",
        page_title="Game - Free Steam key",
        event_type="PROMO",
        reward_count=None,
        game_title="Game",
        steam_app_id=5080410,
        steam_store_url=store_url,
        steamdb_url=None,
        indicators=("steam_trading_cards",),
        tasks=tasks,
    )
    reasons = (
        ("steam_app_id_confirmed", "steam_trading_cards_confirmed")
        if filter_status == "SELECTED"
        else ("steam_trading_cards_absent",)
    )
    return DiscoveryPipelineResult(
        candidate=EventCandidate(event=_event(event_id), status="AVAILABLE"),
        analysis=analysis,
        app_resolution=None,
        cards=None,
        decision=FilterDecision(status=filter_status, reasons=reasons),
    )


def _failed(event_id: str, *, status: str = "AVAILABLE", error: str | None = None):
    return DiscoveryPipelineResult(
        candidate=EventCandidate(
            event=_event(event_id),
            status=status,
            reason=None if status == "AVAILABLE" else "TimeoutError",
        ),
        analysis=None,
        app_resolution=None,
        cards=None,
        decision=None,
        error=error,
    )


def test_first_event_the_cycle_can_complete_is_selected() -> None:
    selection = select_wishlist_cycle_event(
        [
            _failed("1501", status="INACCESSIBLE"),
            _failed("1502", error="TimeoutError"),
            _result("1503", filter_status="SKIPPED"),
            _result("1504", store_url=None),
            _result("1505", tasks=()),
            _result("1506", tasks=(WISHLIST, STEAM_GROUP)),
            _result("1507", tasks=(EMAIL,)),
            _result("1508"),
            _result("1509"),
        ]
    )

    assert selection.selected == _event("1508")
    assert selection.rejected == (
        ("1501", "candidate_inaccessible:TimeoutError"),
        ("1502", "analysis_error:TimeoutError"),
        ("1503", "filter_not_selected:steam_trading_cards_absent"),
        ("1504", "steam_store_url_missing"),
        ("1505", "no_tasks_found"),
        ("1506", "required_task_not_supported:1506:2:STEAM_GROUP"),
        ("1507", "wishlist_task_not_found"),
    )


def test_no_event_is_selected_when_none_qualifies() -> None:
    selection = select_wishlist_cycle_event([_result("1507", tasks=(EMAIL,))])

    assert selection.selected is None
    assert selection.rejected == (("1507", "wishlist_task_not_found"),)


class _ListingClient:
    def __init__(self, event_ids: list[str]) -> None:
        self._events = [_event(event_id) for event_id in event_ids]
        self.opened: list[str] = []

    async def list_events(self) -> list[GiveeEvent]:
        return self._events

    async def open_event(self, event: GiveeEvent):
        self.opened.append(event.event_id)

        class _Page:
            url = event.url

        return _Page()


def test_processed_events_are_dropped_before_any_event_page_opens() -> None:
    client = _ListingClient(["1501", "1502", "1503", "1504", "1505"])
    source = UnprocessedEventSource(
        client,
        skip_event_ids=frozenset({"1501", "1503"}),
        max_events=2,
    )

    candidates = asyncio.run(GiveeDiscovery(source).discover())

    assert [item.event.event_id for item in candidates] == ["1502", "1504"]
    assert client.opened == ["1502", "1504"]


def _patch_auto_cycle(monkeypatch: pytest.MonkeyPatch, discover) -> list[dict]:
    calls: list[dict] = []

    async def run_cycle(**kwargs):
        calls.append(kwargs)
        return _cycle_needs_user_action("stopped", "givee_login_required")

    monkeypatch.setattr(runner, "_discover_public_events", discover)
    monkeypatch.setattr(runner, "run_wishlist_cycle", run_cycle)
    return calls


def test_auto_cycle_runs_one_eligible_event_this_account_has_not_processed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    profile_dir = tmp_path / "profile"
    history_db = tmp_path / "history.sqlite3"
    history = VerificationHistory(history_db)
    account_key = history_account_key(profile_dir=profile_dir, runtime_account=None)
    for key, event_id, stage in (
        (account_key, "1515", "tasks"),
        (account_key, "1516", "precondition"),
        ("profile:another-account", "1517", "complete"),
    ):
        history.record_cycle(
            account_key=key,
            event_id=event_id,
            status="NEEDS_USER_ACTION",
            stage=stage,
            reason="code",
        )
    discovery_args: list[dict] = []

    async def discover(**kwargs):
        discovery_args.append(kwargs)
        return [_result("1516", tasks=(EMAIL,)), _result("1517"), _result("1518")]

    calls = _patch_auto_cycle(monkeypatch, discover)

    result = asyncio.run(
        run_auto_wishlist_cycle(
            profile_dir=profile_dir,
            history_db=history_db,
            max_events=5,
        )
    )

    assert discovery_args == [
        {"skip_event_ids": frozenset({"1515"}), "max_events": 5, "headless": False}
    ]
    assert [call["event_url"] for call in calls] == ["https://givee.club/en/event/1517"]
    assert calls[0]["history_db"] == history_db
    assert "claim_reward" not in calls[0]
    assert result.steam_result.reason == "givee_login_required"
    assert "event 1516 rejected: wishlist_task_not_found" in capsys.readouterr().out


async def _nothing_eligible(**kwargs):
    return [_result("1507", tasks=(EMAIL,))]


async def _discovery_fails(**kwargs):
    raise PlaywrightError("Timeout 30000ms exceeded.")


@pytest.mark.parametrize(
    ("discover", "expected"),
    [
        (_nothing_eligible, ("SKIPPED", "no_eligible_event")),
        (_discovery_fails, ("FAILED", "event_discovery_failed:Error")),
    ],
)
def test_auto_cycle_without_a_selected_event_runs_no_cycle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    discover,
    expected: tuple[str, str],
) -> None:
    calls = _patch_auto_cycle(monkeypatch, discover)

    result = asyncio.run(
        run_auto_wishlist_cycle(
            profile_dir=tmp_path / "profile",
            history_db=tmp_path / "history.sqlite3",
        )
    )

    assert (result.status, result.steam_result.reason) == expected
    assert calls == []


@pytest.mark.parametrize(
    ("extra_args", "message"),
    [
        ([], "--auto-wishlist-cycle requires --history-db"),
        (
            ["--history-db", "history.sqlite3", "--claim-reward"],
            "--claim-reward requires --wishlist-cycle-event-url",
        ),
    ],
)
def test_auto_cycle_cli_rejects_unsafe_combinations(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    extra_args: list[str],
    message: str,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        sys,
        "argv",
        ["givee-verify", "--auto-wishlist-cycle", "--profile-dir", "profile", *extra_args],
    )

    with pytest.raises(SystemExit) as exc_info:
        main()

    assert exc_info.value.code == 2
    assert message in capsys.readouterr().err
    assert not (tmp_path / "history.sqlite3").exists()


def test_auto_cycle_cli_passes_history_and_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict] = []

    async def auto_cycle(**kwargs):
        calls.append(kwargs)
        return runner._cycle_runtime_result("SKIPPED", "none", "no_eligible_event")

    monkeypatch.setattr(runner, "run_auto_wishlist_cycle", auto_cycle)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "givee-verify",
            "--auto-wishlist-cycle",
            "--profile-dir",
            str(tmp_path / "profile"),
            "--history-db",
            str(tmp_path / "history.sqlite3"),
            "--max-events",
            "3",
        ],
    )

    assert main() == 0
    assert [(call["history_db"], call["max_events"]) for call in calls] == [
        (tmp_path / "history.sqlite3", 3)
    ]
