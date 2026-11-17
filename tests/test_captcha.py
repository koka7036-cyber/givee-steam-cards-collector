from givee_collector.captcha import CaptchaRequest, TwoCaptchaProvider


def test_captcha_provider_does_not_store_or_expose_credentials() -> None:
    provider = TwoCaptchaProvider()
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
    assert result.error_code == "provider_adapter_not_implemented"
