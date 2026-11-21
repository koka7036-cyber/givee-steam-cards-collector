"""Safe binding between one Vault account record and one browser profile.

The adapter deliberately returns identity metadata only.  Decrypted MaFile
content remains inside this module long enough to validate the account name;
it is never passed to browser automation, logs, or CLI output.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .vault import VaultCore


class RuntimeAccountError(Exception):
    """Base error for a Vault-backed runtime account."""


class RuntimeAccountNotFound(RuntimeAccountError):
    """Raised when the requested Steam account is absent from the Vault."""


class RuntimeAccountProfileMismatch(RuntimeAccountError):
    """Raised when a browser profile belongs to a different account name."""


@dataclass(frozen=True)
class RuntimeAccount:
    """Non-secret account identity allowed to reach a runner."""

    steam_id64: str
    account_name: str
    object_id: str
    profile_dir: Path


def load_runtime_account(
    *,
    vault_path: Path,
    master_password: str,
    steam_id64: str,
    profile_dir: Path,
) -> RuntimeAccount:
    """Unlock one existing Vault account and bind it to its dedicated profile."""
    vault = VaultCore.load_from(vault_path, master_password)
    record = vault.get_account(steam_id64)
    if record is None:
        raise RuntimeAccountNotFound("requested Steam account is not in the Vault")

    account_data = vault.read_account(steam_id64)
    account_name = account_data.get("account_name")
    if not isinstance(account_name, str) or not account_name.strip():
        raise RuntimeAccountError("Vault account has no usable account name")
    if account_data.get("steamid") not in (None, steam_id64):
        raise RuntimeAccountError("Vault account SteamID64 does not match its record")

    resolved_profile = profile_dir.resolve()
    if resolved_profile.name != account_name:
        raise RuntimeAccountProfileMismatch(
            "profile directory does not match the Vault account name"
        )

    return RuntimeAccount(
        steam_id64=steam_id64,
        account_name=account_name,
        object_id=record.object_id,
        profile_dir=resolved_profile,
    )
