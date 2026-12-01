from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from givee_collector.givee_event_cycle import GiveeEventCycleRunner
from givee_collector.givee_verification import GiveeVerificationResult, SteamAppTarget
from givee_collector.steam_wishlist_handler import TaskExecutionResult
from givee_collector.task_parser import GiveeTaskParser


class FakeWishlistHandler:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int, str]] = []

    async def execute(self, task, page, context):
        self.calls.append((task.task_id, context.app_id, context.store_url))
        return TaskExecutionResult(
            task_id=task.task_id,
            status="SUCCESS",
            reason="added_to_wishlist",
        )


class FakeVerifier:
    """Givee page double: ``targets`` maps task_id to its row's Steam target."""

    def __init__(
        self,
        results: list[GiveeVerificationResult],
        targets: dict[str, SteamAppTarget] | None = None,
    ) -> None:
        self.results = results
        self.targets = dict(targets or {})
        self.calls: list[str] = []
        self.target_calls: list[str] = []

    async def steam_app_target(self, task, tasks):
        self.target_calls.append(task.task_id)
        return self.targets.get(
            task.task_id, SteamAppTarget(app_id=None, reason="target_not_found")
        )

    async def verify_task(self, task, tasks):
        self.calls.append(task.task_id)
        return self.results[len(self.calls) - 1]


def _run_cycle(
    tasks,
    wishlist,
    verifier,
    *,
    steam_page=None,
    created=None,
    before_first_action=None,
):
    def verifier_factory(page, *, captcha_provider=None):
        if created is not None:
            created.append(page)
        return verifier

    return asyncio.run(
        GiveeEventCycleRunner(
            wishlist_handler=wishlist,
            verifier_factory=verifier_factory,
        ).run(
            tasks=tasks,
            givee_page=SimpleNamespace(),
            steam_page=steam_page,
            before_first_action=before_first_action,
        )
    )


def test_complete_cycle_executes_email_level_and_wishlist() -> None:
    tasks = GiveeTaskParser().parse(
        (
            "Confirm account email",
            "Have 1+ profile level on Steam",
            "Wishlist this game on Steam store",
        ),
        event_id="1514",
    )
    wishlist = FakeWishlistHandler()
    verifier = FakeVerifier(
        [
            GiveeVerificationResult("SUCCESS", 1, "email ok"),
            GiveeVerificationResult("SUCCESS", 1, "level ok"),
            GiveeVerificationResult("SUCCESS", 1, "wishlist ok"),
        ],
        targets={"1514:3": SteamAppTarget(app_id=1948450, reason="resolved")},
    )

    result = _run_cycle(tasks, wishlist, verifier, steam_page=SimpleNamespace())

    assert result.status == "SUCCESS"
    assert result.reason == "all_supported_required_tasks_completed"
    assert result.givee_results == tuple(verifier.results)
    assert result.wishlist_targets == (("1514:3", 1948450),)
    assert wishlist.calls == [
        ("1514:3", 1948450, "https://store.steampowered.com/app/1948450/")
    ]


def test_each_wishlist_task_targets_the_app_linked_from_its_own_row() -> None:
    # Regression: every Wishlist task got the event's reward AppID. Promo
    # #1508 linked three Wishlist rows to three other games (research 10.21).
    tasks = GiveeTaskParser().parse(
        (
            "Добавьте игру в список желаемого Steam",
            "Добавьте игру в список желаемого Steam",
        ),
        event_id="1508",
    )
    wishlist = FakeWishlistHandler()
    verifier = FakeVerifier(
        [GiveeVerificationResult("SUCCESS", 1, "ok")] * 2,
        targets={
            "1508:1": SteamAppTarget(app_id=4529690, reason="resolved"),
            "1508:2": SteamAppTarget(app_id=3634320, reason="resolved"),
        },
    )

    result = _run_cycle(tasks, wishlist, verifier, steam_page=SimpleNamespace())

    assert result.status == "SUCCESS"
    assert wishlist.calls == [
        ("1508:1", 4529690, "https://store.steampowered.com/app/4529690/"),
        ("1508:2", 3634320, "https://store.steampowered.com/app/3634320/"),
    ]
    assert verifier.calls == ["1508:1", "1508:2"]


@pytest.mark.parametrize(
    "unresolved_reason",
    ["target_link_unrecognized", "target_ambiguous", "target_not_found"],
)
def test_unresolved_wishlist_target_stops_before_any_action(
    unresolved_reason: str,
) -> None:
    tasks = GiveeTaskParser().parse(
        (
            "Confirm account email",
            "Добавьте игру в список желаемого Steam",
            "Добавьте игру в список желаемого Steam",
        ),
        event_id="1508",
    )
    wishlist = FakeWishlistHandler()
    verifier = FakeVerifier(
        [GiveeVerificationResult("SUCCESS", 1, "ok")] * 3,
        targets={
            "1508:2": SteamAppTarget(app_id=4529690, reason="resolved"),
            "1508:3": SteamAppTarget(app_id=None, reason=unresolved_reason),
        },
    )

    intents: list[str] = []

    result = _run_cycle(
        tasks,
        wishlist,
        verifier,
        steam_page=SimpleNamespace(),
        before_first_action=lambda: intents.append("intent"),
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == f"wishlist_target_unresolved:1508:3:{unresolved_reason}"
    assert intents == []
    assert result.task_results == ()
    assert result.givee_results == ()
    assert result.wishlist_targets == ()
    assert wishlist.calls == []
    assert verifier.calls == []


@pytest.mark.parametrize(
    ("descriptions", "with_steam_page", "expected_reason"),
    [
        (
            ("Confirm account email", "Join our Discord server"),
            True,
            "required_task_not_supported:1514:2:DISCORD",
        ),
        (
            ("Wishlist this game on Steam store", "Join our Discord server"),
            True,
            "required_task_not_supported:1514:2:DISCORD",
        ),
        (
            ("Confirm account email", "Wishlist this game on Steam store"),
            False,
            "steam_context_missing:1514:2",
        ),
        ((), True, "no_tasks_found"),
    ],
)
def test_cycle_that_cannot_complete_takes_no_action(
    descriptions: tuple[str, ...],
    with_steam_page: bool,
    expected_reason: str,
) -> None:
    # Regression: tasks were checked one by one, so earlier tasks were
    # executed before the blocker, and an empty task list was a SUCCESS.
    tasks = GiveeTaskParser().parse(descriptions, event_id="1514")
    wishlist = FakeWishlistHandler()
    verifier = FakeVerifier([GiveeVerificationResult("SUCCESS", 1, "ok")] * 2)
    created_verifiers: list[object] = []
    intents: list[str] = []

    result = _run_cycle(
        tasks,
        wishlist,
        verifier,
        steam_page=SimpleNamespace() if with_steam_page else None,
        created=created_verifiers,
        before_first_action=lambda: intents.append("intent"),
    )

    assert result.status == "NEEDS_USER_ACTION"
    assert result.reason == expected_reason
    assert result.task_results == ()
    assert result.givee_results == ()
    assert wishlist.calls == []
    assert verifier.calls == []
    assert created_verifiers == []
    assert intents == []


def _email_and_wishlist_cycle() -> tuple[tuple, FakeWishlistHandler, FakeVerifier]:
    tasks = GiveeTaskParser().parse(
        ("Confirm account email", "Wishlist this game on Steam store"),
        event_id="1514",
    )
    verifier = FakeVerifier(
        [GiveeVerificationResult("SUCCESS", 1, "ok")] * 2,
        targets={"1514:2": SteamAppTarget(app_id=1948450, reason="resolved")},
    )
    return tasks, FakeWishlistHandler(), verifier


def test_intent_hook_runs_once_after_all_checks_and_before_any_action() -> None:
    tasks, wishlist, verifier = _email_and_wishlist_cycle()
    seen_at_intent: list[tuple[list, list, list]] = []

    result = _run_cycle(
        tasks,
        wishlist,
        verifier,
        steam_page=SimpleNamespace(),
        before_first_action=lambda: seen_at_intent.append(
            (list(verifier.target_calls), list(wishlist.calls), list(verifier.calls))
        ),
    )

    assert result.status == "SUCCESS"
    assert seen_at_intent == [(["1514:2"], [], [])]
    assert verifier.calls == ["1514:1", "1514:2"]


def test_failing_intent_hook_stops_the_cycle_before_any_action() -> None:
    tasks, wishlist, verifier = _email_and_wishlist_cycle()

    def intent_not_saved() -> None:
        raise OSError("history storage unavailable")

    with pytest.raises(OSError):
        _run_cycle(
            tasks,
            wishlist,
            verifier,
            steam_page=SimpleNamespace(),
            before_first_action=intent_not_saved,
        )

    assert wishlist.calls == []
    assert verifier.calls == []
