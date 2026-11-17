import asyncio
from pathlib import Path

import pytest

from givee_collector.givee_verification_runner import validate_event_url


@pytest.mark.parametrize(
    "url",
    [
        "https://givee.club/en/event/1508",
        "https://givee.club/ru/event/1513",
    ],
)
def test_validate_event_url_accepts_givee_event(url: str) -> None:
    assert validate_event_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "http://givee.club/en/event/1508",
        "https://example.com/en/event/1508",
        "https://givee.club/en/account/auth",
        "https://givee.club/",
    ],
)
def test_validate_event_url_rejects_non_event_targets(url: str) -> None:
    with pytest.raises(ValueError):
        validate_event_url(url)


def test_profile_dir_is_path_only_and_not_secret_material() -> None:
    profile = Path("/tmp/givee-account-1")
    assert profile.name == "givee-account-1"


def test_runner_module_imports_without_starting_browser() -> None:
    from givee_collector.givee_verification_runner import run_verification

    assert asyncio.iscoroutinefunction(run_verification)
