"""Observed Givee verification contract models.

This module records only facts confirmed from the current public frontend.
It does not send verification or reward requests.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urljoin


@dataclass(frozen=True)
class GiveeVerificationObservation:
    """Observed client-side contract for one verification action."""

    action_id: str
    check_path: str
    method: str = "POST"
    request_data_source: str = "action"
    request_data_type: str = "form/object"
    response_data_type: str = "json"
    result_field: str = "result"
    result_attribute: str = "data-result"
    pending_status: str = "pending"
    success_field: str = "success"

    def check_url(self, base_url: str = "https://givee.club") -> str:
        """Build the observed check URL without performing a request."""
        return urljoin(
            base_url.rstrip("/") + "/",
            self.check_path.lstrip("/"),
        )

    @property
    def expected_result_attribute(self) -> str:
        """Return the DOM attribute receiving the opaque verification result."""
        return self.result_attribute


@dataclass(frozen=True)
class GiveeRewardFormObservation:
    """Observed client-side reward form facts for an event."""

    event_id: str
    method: str = "POST"
    path_template: str = "/en/event/enter/{event_id}"
    actions_field: str = "actions"
    captcha_present: bool = True

    @property
    def path(self) -> str:
        """Return the observed reward form path for this event."""
        return self.path_template.format(event_id=self.event_id)

    @property
    def has_actions_field(self) -> bool:
        """Return whether the observed form contains the actions field."""
        return bool(self.actions_field)


def make_verification_observation(action_id: str) -> GiveeVerificationObservation:
    """Create a conservative observation for the known public endpoint shape."""
    if not action_id.strip():
        raise ValueError("action_id must not be empty")

    return GiveeVerificationObservation(
        action_id=action_id,
        check_path=f"/action/check/{action_id}",
    )
