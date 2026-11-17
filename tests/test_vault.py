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


def test_synthetic_mafile_round_trip() -> None:
    vault = VaultCore.create("correct horse battery staple")
    protected = vault.protect_synthetic_mafile(SYNTHETIC_MAFILE)

    restored = vault.unprotect_synthetic_mafile(protected)

    assert restored == SYNTHETIC_MAFILE
    assert protected.object_id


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


def test_objects_are_isolated_by_unique_dek_and_object_id() -> None:
    vault = VaultCore.create("master-password")
    first = vault.protect_synthetic_mafile({**SYNTHETIC_MAFILE, "account_name": "one"})
    second = vault.protect_synthetic_mafile({**SYNTHETIC_MAFILE, "account_name": "two"})

    assert first.object_id != second.object_id
    assert first.wrapped_dek != second.wrapped_dek
