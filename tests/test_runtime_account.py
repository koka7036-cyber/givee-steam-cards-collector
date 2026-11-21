import pytest

from givee_collector.runtime_account import (
    RuntimeAccountProfileMismatch,
    load_runtime_account,
)
from givee_collector.vault import VaultCore


def _vault_with_echo_account(tmp_path):
    vault = VaultCore.create("test master password")
    vault.import_mafile(
        {
            "account_name": "echo_base_009",
            "steamid": "76561198656404719",
            "shared_secret": "test-only-secret",
        },
        steam_id64="76561198656404719",
    )
    vault_path = tmp_path / "vault.json"
    vault.save_to(vault_path)
    return vault_path


def test_load_runtime_account_binds_vault_record_to_matching_profile(tmp_path) -> None:
    """A runner receives safe account identity, never the decrypted MaFile."""
    vault_path = _vault_with_echo_account(tmp_path)
    profile_dir = tmp_path / "profiles" / "echo_base_009"

    account = load_runtime_account(
        vault_path=vault_path,
        master_password="test master password",
        steam_id64="76561198656404719",
        profile_dir=profile_dir,
    )

    assert account.steam_id64 == "76561198656404719"
    assert account.account_name == "echo_base_009"
    assert account.object_id
    assert not hasattr(account, "shared_secret")


def test_load_runtime_account_rejects_profile_for_different_account(tmp_path) -> None:
    """A profile mismatch must stop the runner before browser state can mix."""
    vault_path = _vault_with_echo_account(tmp_path)

    with pytest.raises(RuntimeAccountProfileMismatch):
        load_runtime_account(
            vault_path=vault_path,
            master_password="test master password",
            steam_id64="76561198656404719",
            profile_dir=tmp_path / "profiles" / "another-account",
        )
