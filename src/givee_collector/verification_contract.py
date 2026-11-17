"""Observed Givee verification/reward contract models.

This module records only facts confirmed from the currently observed
authenticated Givee frontend. It does not send verification or reward
requests.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urljoin


@dataclass(frozen=True)
class GiveeEventCheckerObservation:
    """Observed current event-checker form contract."""

    form_action: str
    method: str = "POST"
    checker_attribute: str = "data-checker"
    checker_value: str = "true"
    task_data_source: str = "all elements with data-action"
    task_data_encoding: str = "JSON.stringify(Array.from(actions).map(action => action.dataset))"
    csrf_field: str = "_token"
    csrf_present: bool = True

    def form_url(self, base_url: str = "https://givee.club") -> str:
        """Build the observed event-checker form URL without submitting it."""
        return urljoin(
            base_url.rstrip("/") + "/",
            self.form_action.lstrip("/"),
        )

    @property
    def submits_task_datasets(self) -> bool:
        """Return whether the observed frontend submits task dataset JSON."""
        return bool(self.task_data_source and self.task_data_encoding)


@dataclass(frozen=True)
class GiveeRewardFormObservation:
    """Observed current reward/event form facts."""

    event_id: str
    method: str = "POST"
    actions_field: str = "actions"
    captcha_present: bool = True

    @property
    def has_actions_field(self) -> bool:
        """Return whether the observed form contains the actions field."""
        return bool(self.actions_field)


def make_event_checker_observation(form_action: str) -> GiveeEventCheckerObservation:
    """Create a conservative observation for the currently observed form."""
    if not form_action.strip():
        raise ValueError("form_action must not be empty")

    return GiveeEventCheckerObservation(form_action=form_action)
