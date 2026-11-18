"""CAPTCHA provider abstraction for controlled external integrations.

The provider uses the user's explicitly configured external CAPTCHA service.
Credentials are read from protected runtime configuration and are never
included in result objects or logs.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Protocol

import httpx


CaptchaProviderStatus = str


@dataclass(frozen=True)
class CaptchaRequest:
    """Describe a token-based CAPTCHA challenge."""

    site_key: str
    page_url: str
    challenge_type: str
    action: str | None = None
    min_score: float | None = None
    enterprise: bool = False
    api_domain: str | None = None


@dataclass(frozen=True)
class CaptchaResult:
    """Provider result returned to the caller."""

    status: CaptchaProviderStatus
    token: str | None
    provider: str
    error_code: str | None = None


class CaptchaProvider(Protocol):
    """Interface implemented by concrete CAPTCHA providers."""

    name: str

    def solve(self, request: CaptchaRequest) -> CaptchaResult:
        """Solve a supported challenge or return an explicit failure status."""


class TwoCaptchaProvider:
    """2Captcha API v2 adapter for token-based CAPTCHA flows."""

    name = "2captcha"
    api_url = "https://api.2captcha.com"

    _TASK_TYPES = {
        "hcaptcha": "HCaptchaTaskProxyless",
        "recaptcha-v2": "RecaptchaV2TaskProxyless",
        "recaptcha-v2-enterprise": "RecaptchaV2EnterpriseTaskProxyless",
        "recaptcha-v3": "RecaptchaV3TaskProxyless",
    }

    def __init__(
        self,
        *,
        api_key: str | None = None,
        poll_interval_seconds: float = 5.0,
        timeout_seconds: float = 180.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._api_key = api_key or os.getenv("CAPTCHA_API_KEY")
        self._poll_interval_seconds = max(1.0, poll_interval_seconds)
        self._timeout_seconds = max(5.0, timeout_seconds)
        self._http_client = http_client

    def solve(self, request: CaptchaRequest) -> CaptchaResult:
        """Create a 2Captcha task and wait for its token."""
        if not self._api_key:
            return CaptchaResult(
                status="NOT_CONFIGURED",
                token=None,
                provider=self.name,
                error_code="captcha_api_key_missing",
            )

        challenge_type = request.challenge_type.lower()
        task_type = self._TASK_TYPES.get(challenge_type)
        if task_type is None:
            return CaptchaResult(
                status="UNSUPPORTED",
                token=None,
                provider=self.name,
                error_code=f"unsupported_challenge_type:{challenge_type}",
            )

        task = {
            "type": task_type,
            "websiteURL": request.page_url,
            "websiteKey": request.site_key,
        }

        if challenge_type == "recaptcha-v3":
            task["minScore"] = request.min_score or 0.3
            if request.action:
                task["pageAction"] = request.action
            if request.enterprise:
                task["isEnterprise"] = True
            if request.api_domain:
                task["apiDomain"] = request.api_domain

        elif challenge_type == "recaptcha-v2-enterprise":
            task["isInvisible"] = False

        payload = {
            "clientKey": self._api_key,
            "task": task,
        }

        client = self._http_client or httpx.Client(
            base_url=self.api_url,
            timeout=30.0,
        )
        owns_client = self._http_client is None

        try:
            create_response = client.post("/createTask", json=payload)
            create_response.raise_for_status()
            create_data = create_response.json()

            if create_data.get("errorId", 0) != 0:
                return CaptchaResult(
                    status="FAILED",
                    token=None,
                    provider=self.name,
                    error_code=str(
                        create_data.get("errorCode")
                        or create_data.get("errorDescription")
                        or "create_task_failed"
                    ),
                )

            task_id = create_data.get("taskId")
            if not task_id:
                return CaptchaResult(
                    status="FAILED",
                    token=None,
                    provider=self.name,
                    error_code="create_task_missing_id",
                )

            deadline = time.monotonic() + self._timeout_seconds
            while time.monotonic() < deadline:
                time.sleep(self._poll_interval_seconds)
                result_response = client.post(
                    "/getTaskResult",
                    json={
                        "clientKey": self._api_key,
                        "taskId": task_id,
                    },
                )
                result_response.raise_for_status()
                result_data = result_response.json()

                if result_data.get("errorId", 0) != 0:
                    return CaptchaResult(
                        status="FAILED",
                        token=None,
                        provider=self.name,
                        error_code=str(
                            result_data.get("errorCode")
                            or result_data.get("errorDescription")
                            or "get_task_result_failed"
                        ),
                    )

                if result_data.get("status") != "ready":
                    continue

                solution = result_data.get("solution") or {}
                token = (
                    solution.get("token")
                    or solution.get("hCaptchaResponse")
                    or solution.get("gRecaptchaResponse")
                )
                if not token:
                    return CaptchaResult(
                        status="FAILED",
                        token=None,
                        provider=self.name,
                        error_code="captcha_solution_missing_token",
                    )

                return CaptchaResult(
                    status="SUCCESS",
                    token=token,
                    provider=self.name,
                )

            return CaptchaResult(
                status="FAILED",
                token=None,
                provider=self.name,
                error_code="captcha_solution_timeout",
            )
        except (httpx.HTTPError, ValueError) as exc:
            return CaptchaResult(
                status="FAILED",
                token=None,
                provider=self.name,
                error_code=f"provider_request_error:{type(exc).__name__}",
            )
        finally:
            if owns_client:
                client.close()
