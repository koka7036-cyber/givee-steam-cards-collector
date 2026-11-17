"""Cryptographic foundation for the MaFile Vault.

This module is intentionally limited to local cryptographic primitives and
synthetic-object tests. It does not read real MaFiles, browser profiles,
cookies, or external account secrets.
"""

from __future__ import annotations

import json
import os
import secrets
import uuid
from dataclasses import dataclass
from typing import Any, Mapping

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id


class VaultError(Exception):
    """Base error for Vault operations."""


class VaultAuthenticationError(VaultError):
    """Raised when the master password is invalid."""


class VaultIntegrityError(VaultError):
    """Raised when authenticated Vault data cannot be decrypted."""


@dataclass(frozen=True)
class VaultEnvelope:
    """Non-secret metadata required to unlock a Vault."""

    vault_id: str
    version: int
    salt: bytes
    nonce: bytes
    wrapped_vrk: bytes


@dataclass(frozen=True)
class ProtectedObject:
    """One encrypted account object."""

    object_id: str
    revision: int
    nonce: bytes
    wrapped_dek: bytes
    ciphertext: bytes


def _derive_kek(master_password: str, salt: bytes) -> bytes:
    if not master_password:
        raise ValueError("master_password must not be empty")
    return Argon2id(
        salt=salt,
        length=32,
        iterations=1,
        lanes=4,
        memory_cost=64 * 1024,
    ).derive(master_password.encode("utf-8"))


def _aad(vault_id: str, object_id: str, revision: int, purpose: str) -> bytes:
    return f"givee-vault|{vault_id}|{object_id}|{revision}|{purpose}|v1".encode()


class VaultCore:
    """Small, testable Vault core with password-protected root key."""

    def __init__(self, envelope: VaultEnvelope, vrk: bytes) -> None:
        if len(vrk) != 32:
            raise ValueError("vrk must be 32 bytes")
        self.envelope = envelope
        self._vrk = vrk

    @classmethod
    def create(cls, master_password: str) -> "VaultCore":
        vault_id = str(uuid.uuid4())
        salt = os.urandom(16)
        kek = _derive_kek(master_password, salt)
        vrk = AESGCM.generate_key(bit_length=256)
        nonce = os.urandom(12)
        wrapped_vrk = AESGCM(kek).encrypt(
            nonce,
            vrk,
            _aad(vault_id, "vault-root", 1, "vrk"),
        )
        envelope = VaultEnvelope(
            vault_id=vault_id,
            version=1,
            salt=salt,
            nonce=nonce,
            wrapped_vrk=wrapped_vrk,
        )
        return cls(envelope, vrk)

    @classmethod
    def unlock(cls, envelope: VaultEnvelope, master_password: str) -> "VaultCore":
        try:
            kek = _derive_kek(master_password, envelope.salt)
            vrk = AESGCM(kek).decrypt(
                envelope.nonce,
                envelope.wrapped_vrk,
                _aad(envelope.vault_id, "vault-root", 1, "vrk"),
            )
        except (InvalidTag, ValueError, TypeError) as exc:
            raise VaultAuthenticationError("invalid master password or envelope") from exc
        return cls(envelope, vrk)

    def protect_synthetic_mafile(
        self,
        data: Mapping[str, Any],
        *,
        object_id: str | None = None,
        revision: int = 1,
    ) -> ProtectedObject:
        object_id = object_id or secrets.token_hex(16)
        payload = json.dumps(
            dict(data),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")

        dek = AESGCM.generate_key(bit_length=256)
        wrap_nonce = os.urandom(12)
        wrapped_dek = AESGCM(self._vrk).encrypt(
            wrap_nonce,
            dek,
            _aad(self.envelope.vault_id, object_id, revision, "dek"),
        )
        object_nonce = os.urandom(12)
        ciphertext = AESGCM(dek).encrypt(
            object_nonce,
            payload,
            _aad(self.envelope.vault_id, object_id, revision, "object"),
        )
        return ProtectedObject(
            object_id=object_id,
            revision=revision,
            nonce=object_nonce,
            wrapped_dek=wrap_nonce + wrapped_dek,
            ciphertext=ciphertext,
        )

    def unprotect_synthetic_mafile(self, obj: ProtectedObject) -> dict[str, Any]:
        wrap_nonce, wrapped_dek = obj.wrapped_dek[:12], obj.wrapped_dek[12:]
        try:
            dek = AESGCM(self._vrk).decrypt(
                wrap_nonce,
                wrapped_dek,
                _aad(self.envelope.vault_id, obj.object_id, obj.revision, "dek"),
            )
            payload = AESGCM(dek).decrypt(
                obj.nonce,
                obj.ciphertext,
                _aad(self.envelope.vault_id, obj.object_id, obj.revision, "object"),
            )
        except InvalidTag as exc:
            raise VaultIntegrityError("protected object authentication failed") from exc
        result = json.loads(payload.decode("utf-8"))
        if not isinstance(result, dict):
            raise VaultIntegrityError("protected object payload is not a JSON object")
        return result
