import json

from givee_collector.captcha import CaptchaRequest, TwoCaptchaProvider


def test_captcha_provider_missing_key_is_explicit() -> None:
    provider = TwoCaptchaProvider(api_key=None)
    result = provider.solve(
        CaptchaRequest(
            site_key="synthetic-site-key",
            page_url="https://example.invalid",
            challenge_type="hcaptcha",
        )
    )

    assert provider.name == "2captcha"
    assert result.status == "NOT_CONFIGURED"
    assert result.token is None
    assert result.error_code == "captcha_api_key_missing"


def test_2captcha_maps_supported_token_challenge_types() -> None:
    fake = _FakeHttpClient()
    provider = TwoCaptchaProvider(
        api_key="synthetic-key",
        poll_interval_seconds=0,
        timeout_seconds=5,
        http_client=fake,
    )

    for challenge_type, expected_task_type in (
        ("hcaptcha", "HCaptchaTaskProxyless"),
        ("recaptcha-v2", "RecaptchaV2TaskProxyless"),
        ("recaptcha-v2-enterprise", "RecaptchaV2EnterpriseTaskProxyless"),
        ("recaptcha-v3", "RecaptchaV3TaskProxyless"),
    ):
        fake.requests.clear()
        result = provider.solve(
            CaptchaRequest(
                site_key="synthetic-site-key",
                page_url="https://example.invalid",
                challenge_type=challenge_type,
                action="login",
            )
        )
        assert result.status == "SUCCESS"
        assert fake.requests[0][1]["task"]["type"] == expected_task_type


def test_captcha_provider_rejects_unknown_challenge_type() -> None:
    provider = TwoCaptchaProvider(api_key="synthetic-key")
    result = provider.solve(
        CaptchaRequest(
            site_key="synthetic-site-key",
            page_url="https://example.invalid",
            challenge_type="unknown-challenge",
        )
    )

    assert result.status == "UNSUPPORTED"
    assert result.token is None
    assert result.error_code == "unsupported_challenge_type:unknown-challenge"


class _FakeHttpClient:
    def __init__(self) -> None:
        self.requests: list[tuple[str, dict]] = []

    def post(self, path: str, *, json: dict):
        self.requests.append((path, json))
        if path == "/createTask":
            return _FakeResponse(
                {
                    "errorId": 0,
                    "taskId": 123,
                }
            )
        return _FakeResponse(
            {
                "errorId": 0,
                "status": "ready",
                "solution": {"token": "synthetic-token"},
            }
        )


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self.payload


def test_2captcha_hcaptcha_flow_returns_token_without_logging_secret() -> None:
    fake = _FakeHttpClient()
    provider = TwoCaptchaProvider(
        api_key="synthetic-api-key",
        poll_interval_seconds=0,
        timeout_seconds=5,
        http_client=fake,
    )

    result = provider.solve(
        CaptchaRequest(
            site_key="synthetic-site-key",
            page_url="https://givee.club/en/event/1508",
            challenge_type="hcaptcha",
        )
    )

    assert result.status == "SUCCESS"
    assert result.token == "synthetic-token"
    assert result.provider == "2captcha"
    assert result.error_code is None
    assert fake.requests[0][0] == "/createTask"
    assert fake.requests[0][1]["clientKey"] == "synthetic-api-key"
    assert fake.requests[0][1]["task"]["websiteKey"] == "synthetic-site-key"
    assert fake.requests[1][0] == "/getTaskResult"


def test_2captcha_provider_payload_is_json_serializable() -> None:
    request = CaptchaRequest(
        site_key="synthetic-site-key",
        page_url="https://givee.club/en/event/1508",
        challenge_type="hcaptcha",
    )
    assert json.dumps(request.__dict__) == (
        '{"site_key": "synthetic-site-key", '
        '"page_url": "https://givee.club/en/event/1508", '
        '"challenge_type": "hcaptcha", '
        '"action": null, "min_score": null, "enterprise": false, '
        '"api_domain": null}'
    )
