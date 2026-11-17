import json

from givee_collector.mafile_importer import MaFileImporter
from givee_collector.vault import VaultCore


def synthetic_mafile() -> dict:
    return {
        "shared_secret": "synthetic-shared-secret",
        "account_name": "synthetic-account",
        "steamid": "76561198000000000",
        "Session": {
            "SteamID": "76561198000000000",
            "AccessToken": "synthetic-access-token",
            "RefreshToken": "synthetic-refresh-token",
        },
        "future_field": {"keep": True},
    }


def test_import_encrypts_complete_mafile_and_can_read_it_back() -> None:
    vault = VaultCore.create("master-password")
    result = MaFileImporter(vault).import_json(
        json.dumps(synthetic_mafile()),
        source_name="synthetic.maFile",
    )

    assert result.status == "SUCCESS"
    assert result.steam_id64 == "76561198000000000"
    assert result.object_id
    assert vault.read_account("76561198000000000") == synthetic_mafile()


def test_duplicate_steam_id_is_skipped_without_overwrite() -> None:
    vault = VaultCore.create("master-password")
    importer = MaFileImporter(vault)

    first = importer.import_json(json.dumps(synthetic_mafile()))
    second_data = synthetic_mafile()
    second_data["account_name"] = "changed-name"
    second = importer.import_json(json.dumps(second_data))

    assert first.status == "SUCCESS"
    assert second.status == "SKIPPED"
    assert second.error_code == "steam_id64_already_imported"
    assert vault.read_account("76561198000000000")["account_name"] == "synthetic-account"


def test_guard_only_mafile_is_imported_without_session() -> None:
    data = synthetic_mafile()
    del data["Session"]

    vault = VaultCore.create("master-password")
    result = MaFileImporter(vault).import_json(json.dumps(data))

    assert result.status == "SUCCESS"
    assert vault.read_account("76561198000000000")["shared_secret"] == "synthetic-shared-secret"


def test_malformed_mafile_does_not_reach_vault() -> None:
    vault = VaultCore.create("master-password")
    result = MaFileImporter(vault).import_json(
        json.dumps({"steamid": "76561198000000000"}),
        source_name="bad.maFile",
    )

    assert result.status == "FAILED"
    assert result.error_code == "missing_shared_secret"
    assert vault.get_account("76561198000000000") is None
