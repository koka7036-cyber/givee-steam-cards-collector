import pytest

from givee_collector.vault import (
    VaultAuthenticationError,
    VaultCore,
    VaultIntegrityError,
)


SYNTHETIC_MAFILE = {
    "account_name": "synthetic-account",
    "steamid": "76561198000000000",
    "shared_secret": "synthetic-shared-secret",
}


def test_synthetic_mafile_round_trip_after_reunlock() -> None:
    vault = VaultCore.create("correct horse battery staple")
    protected = vault.protect_synthetic_mafile(SYNTHETIC_MAFILE)
    unlocked = VaultCore.unlock(vault.envelope, "correct horse battery staple")

    assert unlocked.unprotect_synthetic_mafile(protected) == SYNTHETIC_MAFILE


def test_wrong_master_password_is_rejected() -> None:
    vault = VaultCore.create("master-password")
    with pytest.raises(VaultAuthenticationError):
        VaultCore.unlock(vault.envelope, "wrong-password")


def test_tampered_object_is_rejected() -> None:
    vault = VaultCore.create("master-password")
    protected = vault.protect_synthetic_mafile(SYNTHETIC_MAFILE)
    tampered = type(protected)(
        object_id=protected.object_id,
        revision=protected.revision,
        nonce=protected.nonce,
        wrapped_dek=protected.wrapped_dek,
        ciphertext=protected.ciphertext[:-1] + bytes([protected.ciphertext[-1] ^ 1]),
    )

    with pytest.raises(VaultIntegrityError):
        vault.unprotect_synthetic_mafile(tampered)


def test_object_context_is_authenticated() -> None:
    vault = VaultCore.create("master-password")
    protected = vault.protect_synthetic_mafile(SYNTHETIC_MAFILE)
    tampered = type(protected)(
        object_id="different-object",
        revision=protected.revision,
        nonce=protected.nonce,
        wrapped_dek=protected.wrapped_dek,
        ciphertext=protected.ciphertext,
    )

    with pytest.raises(VaultIntegrityError):
        vault.unprotect_synthetic_mafile(tampered)


def test_objects_are_isolated_by_unique_dek_and_object_id() -> None:
    vault = VaultCore.create("master-password")
    first = vault.protect_synthetic_mafile({**SYNTHETIC_MAFILE, "account_name": "one"})
    second = vault.protect_synthetic_mafile({**SYNTHETIC_MAFILE, "account_name": "two"})

    assert first.object_id != second.object_id
    assert first.wrapped_dek != second.wrapped_dek


def test_persistent_vault_round_trip(tmp_path) -> None:
    vault = VaultCore.create("master-password")
    vault.import_mafile(
        {
            **SYNTHETIC_MAFILE,
            "account_name": "echo_base_009",
            "steamid": "76561198656404719",
        },
        steam_id64="76561198656404719",
    )
    path = tmp_path / "vault.json"
    vault.save_to(path)

    raw = path.read_text(encoding="utf-8")
    assert "synthetic-shared-secret" not in raw
    assert "echo_base_009" not in raw

    reopened = VaultCore.load_from(path, "master-password")
    assert reopened.get_account("76561198656404719") is not None
    assert reopened.read_account("76561198656404719") == {
        **SYNTHETIC_MAFILE,
        "account_name": "echo_base_009",
        "steamid": "76561198656404719",
    }


def test_persistent_vault_rejects_wrong_password(tmp_path) -> None:
    vault = VaultCore.create("master-password")
    path = tmp_path / "vault.json"
    vault.save_to(path)

    with pytest.raises(VaultAuthenticationError):
        VaultCore.load_from(path, "wrong-password")


@pytest.mark.parametrize(
    "contents",
    [
        "not-json",
        "[]",
        '{"format":"givee-vault","version":1,"envelope":[]}',
    ],
)
def test_persistent_vault_rejects_malformed_file_structure(tmp_path, contents) -> None:
    path = tmp_path / "vault.json"
    path.write_text(contents, encoding="utf-8")

    with pytest.raises(VaultIntegrityError):
        VaultCore.load_from(path, "master-password")


def test_persistent_vault_rejects_malformed_object_index(tmp_path) -> None:
    vault = VaultCore.create("master-password")
    vault.import_mafile(SYNTHETIC_MAFILE, steam_id64="76561198000000000")
    path = tmp_path / "vault.json"
    vault.save_to(path)

    payload = __import__("json").loads(path.read_text(encoding="utf-8"))
    object_id = next(iter(payload["objects"]))
    payload["objects"][object_id]["revision"] = "invalid"
    path.write_text(__import__("json").dumps(payload), encoding="utf-8")

    with pytest.raises(VaultIntegrityError):
        VaultCore.load_from(path, "master-password")


def test_persistent_vault_rejects_boolean_format_version(tmp_path) -> None:
    vault = VaultCore.create("master-password")
    path = tmp_path / "vault.json"
    vault.save_to(path)

    payload = __import__("json").loads(path.read_text(encoding="utf-8"))
    payload["version"] = True
    path.write_text(__import__("json").dumps(payload), encoding="utf-8")

    with pytest.raises(VaultIntegrityError):
        VaultCore.load_from(path, "master-password")


def test_persistent_vault_detects_missing_object(tmp_path) -> None:
    vault = VaultCore.create("master-password")
    vault.import_mafile(SYNTHETIC_MAFILE, steam_id64="76561198000000000")
    path = tmp_path / "vault.json"
    vault.save_to(path)

    payload = __import__("json").loads(path.read_text(encoding="utf-8"))
    object_id = next(iter(payload["objects"]))
    del payload["objects"][object_id]
    path.write_text(__import__("json").dumps(payload), encoding="utf-8")

    with pytest.raises(VaultIntegrityError):
        VaultCore.load_from(path, "master-password")


def test_persistent_vault_detects_tampered_manifest(tmp_path) -> None:
    vault = VaultCore.create("master-password")
    vault.import_mafile(SYNTHETIC_MAFILE, steam_id64="76561198000000000")
    path = tmp_path / "vault.json"
    vault.save_to(path)

    payload = __import__("json").loads(path.read_text(encoding="utf-8"))
    ciphertext = payload["manifest"]["ciphertext"]
    payload["manifest"]["ciphertext"] = ciphertext[:-1] + ("A" if ciphertext[-1] != "A" else "B")
    path.write_text(__import__("json").dumps(payload), encoding="utf-8")

    with pytest.raises(VaultIntegrityError):
        VaultCore.load_from(path, "master-password")


def test_cli_imports_mafile_into_persistent_vault(tmp_path, monkeypatch, capsys) -> None:
    from givee_collector.app import main

    mafile = tmp_path / "echo_base_009.mafile"
    vault = tmp_path / "vault.json"
    mafile.write_text(
        __import__("json").dumps(
            {
                **SYNTHETIC_MAFILE,
                "account_name": "echo_base_009",
                "steamid": "76561198656404719",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr("getpass.getpass", lambda prompt: "master-password")
    monkeypatch.setattr(
        "sys.argv",
        ["givee-collector", "vault-import-mafile", str(mafile), str(vault)],
    )

    assert main() == 0
    output = capsys.readouterr().out
    assert "SUCCESS" in output
    assert "synthetic-shared-secret" not in output

    reopened = VaultCore.load_from(vault, "master-password")
    assert reopened.get_account("76561198656404719") is not None
