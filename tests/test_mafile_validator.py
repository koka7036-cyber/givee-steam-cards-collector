import io
import json
import zipfile

import pytest

from givee_collector.mafile_validator import MaFileValidationError, MaFileValidator


def synthetic_mafile(*, with_session: bool = True) -> dict:
    data = {
        "shared_secret": "synthetic-shared-secret",
        "account_name": "synthetic-account",
        "steamid": "76561198000000000",
        "unknown_future_field": {"preserve": True},
    }
    if with_session:
        data["Session"] = {
            "SteamID": "76561198000000000",
            "AccessToken": "synthetic-access-token",
            "RefreshToken": "synthetic-refresh-token",
        }
    return data


def test_valid_plaintext_mafile_with_session() -> None:
    result = MaFileValidator().validate_json(json.dumps(synthetic_mafile()).encode())

    assert result.status == "VALID"
    assert result.steam_id64 == "76561198000000000"
    assert result.account_name == "synthetic-account"
    assert result.has_shared_secret is True
    assert result.has_session is True


def test_guard_only_mafile_is_accepted_with_explicit_status() -> None:
    result = MaFileValidator().validate_json(
        json.dumps(synthetic_mafile(with_session=False)).encode()
    )

    assert result.status == "MISSING_SESSION"
    assert result.has_shared_secret is True
    assert result.has_session is False


def test_top_level_and_session_steam_ids_must_match() -> None:
    data = synthetic_mafile()
    data["Session"]["SteamID"] = "76561198000000001"

    with pytest.raises(MaFileValidationError, match="steam_id_mismatch"):
        MaFileValidator().validate_json(json.dumps(data))


def test_missing_shared_secret_is_rejected() -> None:
    data = synthetic_mafile()
    del data["shared_secret"]

    with pytest.raises(MaFileValidationError, match="missing_shared_secret"):
        MaFileValidator().validate_json(json.dumps(data))


def test_invalid_json_is_rejected() -> None:
    with pytest.raises(MaFileValidationError, match="invalid_json"):
        MaFileValidator().validate_json(b"not-json")


def test_zip_with_plaintext_mafiles_is_supported() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "accounts/76561198000000000.maFile",
            json.dumps(synthetic_mafile()),
        )
        second = synthetic_mafile()
        second["steamid"] = "76561198000000001"
        second["Session"]["SteamID"] = "76561198000000001"
        archive.writestr("accounts/76561198000000001.maFile", json.dumps(second))

    results = MaFileValidator().validate_zip(buffer.getvalue())

    assert [item.steam_id64 for item in results] == [
        "76561198000000000",
        "76561198000000001",
    ]


def test_zip_without_mafile_is_rejected() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("manifest.json", "{}")

    with pytest.raises(MaFileValidationError, match="no_mafile_entries"):
        MaFileValidator().validate_zip(buffer.getvalue())
