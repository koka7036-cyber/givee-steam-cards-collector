"""CAPTCHA provider abstraction for controlled external integrations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


CaptchaProviderStatus = str


@dataclass(frozen=True)
class CaptchaRequest:
    """Describe a CAPTCHA challenge without containing provider credentials."""

    site_key: str
    page_url: str
    challenge_type: str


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
    """2Captcha adapter placeholder.

    This stage defines the integration boundary only. It deliberately does not
    call 2Captcha, store an API key, or bypass CAPTCHA protections.
    """

    name = "2captcha"

    def solve(self, request: CaptchaRequest) -> CaptchaResult:
        del request
        return CaptchaResult(
            status="NOT_CONFIGURED",
            token=None,
            provider=self.name,
            error_code="provider_adapter_not_implemented",
        )
