"""Conservative observations of the Givee verification frontend.

This module records only facts confirmed from the currently observed
Givee frontend. It does not send verification or reward requests and
does not guess an HTTP payload or response schema.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GiveeVerificationEndpointObservation:
    """Live-observed Givee verification/reward endpoint facts."""

    check_path: str = "/ru/event/check"
    action_submit_path: str = "/ru/event/submit/event_action"
    claim_reward_path: str = "/ru/event/claim_reward"
    method: str = "POST"
    request_body: str = "UNKNOWN"
    response_schema: str = "UNKNOWN"
    claim_captcha_present: bool = True

    @property
    def transport_contract_is_complete(self) -> bool:
        """Return whether the request/response contract is actually known."""
        return (
            self.request_body != "UNKNOWN"
            and self.response_schema != "UNKNOWN"
        )


@dataclass(frozen=True)
class GiveeFrontendAssetObservation:
    """Current browser-observed frontend asset facts."""

    loaded_assets: tuple[str, ...]
    direct_fetch_status: str = "UNKNOWN"

    @property
    def has_loaded_checker_assets(self) -> bool:
        """Return whether the observation contains checker-related assets."""
        return any("checker" in asset.lower() for asset in self.loaded_assets)


def make_verification_endpoint_observation() -> GiveeVerificationEndpointObservation:
    """Create the current conservative endpoint observation."""
    return GiveeVerificationEndpointObservation()


def make_frontend_asset_observation() -> GiveeFrontendAssetObservation:
    """Create the current browser resource observation."""
    return GiveeFrontendAssetObservation(
        loaded_assets=(
            "/assets/js/pages/event.js",
            "/assets/js/pages/checker.js",
            "/assets/js/pages/action.js",
            "/assets/js/frontend.js",
            "/assets/js/bundle.js?v=1.209.0",
            "/assets/js/main.js?v=1.7.1",
        ),
        direct_fetch_status="checker.js direct fetch returned 404",
    )
