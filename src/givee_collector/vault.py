"""Cryptographic foundation for the MaFile Vault.

This module provides the encrypted object boundary used by the MaFile
importer and a small durable encrypted file format for the Vault itself.
Durable business state such as event history remains outside this module.
"""

from __future__ import annotations

import base64
import json
import os
import secrets
import uuid
from pathlib import Path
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


class VaultDuplicateObjectError(VaultError):
    """Raised when an object for the same logical account already exists."""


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


@dataclass(frozen=True)
class VaultAccountRecord:
    """Opaque in-memory index entry for one imported Steam account."""

    steam_id64: str
    object_id: str
    revision: int


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _b64decode(value: str) -> bytes:
    if not isinstance(value, str):
        raise VaultIntegrityError("invalid encoded vault field")
    try:
        return base64.b64decode(value.encode("ascii"), validate=True)
    except (ValueError, TypeError) as exc:
        raise VaultIntegrityError("invalid encoded vault field") from exc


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
        self._objects: dict[str, ProtectedObject] = {}
        self._accounts: dict[str, VaultAccountRecord] = {}

    @classmethod
    def create(cls, master_password: str) -> "VaultCore":
        vault_id = str(uuid.uuid4())
        salt = os.urandom(16)
        kek = _derive_kek(master_password, salt)
        vrk = AESGCM.generate_key(bit_length=256)
        nonce = os.urandom(12)
        wrapped_vrk = AESGCM(kek).encrypt(
            nonce, vrk, _aad(vault_id, "vault-root", 1, "vrk")
        )
        envelope = VaultEnvelope(vault_id, 1, salt, nonce, wrapped_vrk)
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

    def save_to(self, path: str | Path) -> None:
        """Persist the encrypted Vault state without writing plaintext secrets."""
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        manifest_nonce = os.urandom(12)
        manifest_plaintext = json.dumps(
            {
                steam_id64: {
                    "object_id": record.object_id,
                    "revision": record.revision,
                }
                for steam_id64, record in self._accounts.items()
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        manifest_ciphertext = AESGCM(self._vrk).encrypt(
            manifest_nonce,
            manifest_plaintext,
            _aad(self.envelope.vault_id, "manifest", 1, "manifest"),
        )
        payload = {
            "format": "givee-vault",
            "version": 1,
            "envelope": {
                "vault_id": self.envelope.vault_id,
                "version": self.envelope.version,
                "salt": _b64(self.envelope.salt),
                "nonce": _b64(self.envelope.nonce),
                "wrapped_vrk": _b64(self.envelope.wrapped_vrk),
            },
            "manifest": {
                "nonce": _b64(manifest_nonce),
                "ciphertext": _b64(manifest_ciphertext),
            },
            "objects": {
                object_id: {
                    "revision": obj.revision,
                    "nonce": _b64(obj.nonce),
                    "wrapped_dek": _b64(obj.wrapped_dek),
                    "ciphertext": _b64(obj.ciphertext),
                }
                for object_id, obj in self._objects.items()
            },
        }
        temporary = destination.with_name(f".{destination.name}.{secrets.token_hex(8)}.tmp")
        try:
            temporary.write_text(
                json.dumps(payload, sort_keys=True, separators=(",", ":")),
                encoding="utf-8",
            )
            os.replace(temporary, destination)
        finally:
            if temporary.exists():
                temporary.unlink()

    @classmethod
    def load_from(cls, path: str | Path, master_password: str) -> "VaultCore":
        """Load and decrypt only the Vault root key; account objects stay encrypted."""
        source = Path(path)
        try:
            payload = json.loads(source.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise VaultIntegrityError("invalid vault file") from exc
        if not isinstance(payload, dict):
            raise VaultIntegrityError("invalid vault file")
        if (
            payload.get("format") != "givee-vault"
            or type(payload.get("version")) is not int
            or payload.get("version") != 1
        ):
            raise VaultIntegrityError("unsupported vault format")

        raw_envelope = payload.get("envelope")
        if not isinstance(raw_envelope, dict):
            raise VaultIntegrityError("invalid vault envelope")
        if (
            not isinstance(raw_envelope.get("vault_id"), str)
            or type(raw_envelope.get("version")) is not int
            or any(
                not isinstance(raw_envelope.get(field), str)
                for field in ("salt", "nonce", "wrapped_vrk")
            )
        ):
            raise VaultIntegrityError("invalid vault envelope")
        envelope = VaultEnvelope(
            vault_id=raw_envelope["vault_id"],
            version=raw_envelope["version"],
            salt=_b64decode(raw_envelope["salt"]),
            nonce=_b64decode(raw_envelope["nonce"]),
            wrapped_vrk=_b64decode(raw_envelope["wrapped_vrk"]),
        )
        vault = cls.unlock(envelope, master_password)

        raw_manifest = payload.get("manifest")
        objects = payload.get("objects", {})
        if not isinstance(raw_manifest, dict) or not isinstance(objects, dict):
            raise VaultIntegrityError("invalid vault index")
        try:
            manifest_plaintext = AESGCM(vault._vrk).decrypt(
                _b64decode(raw_manifest["nonce"]),
                _b64decode(raw_manifest["ciphertext"]),
                _aad(vault.envelope.vault_id, "manifest", 1, "manifest"),
            )
            accounts = json.loads(manifest_plaintext.decode("utf-8"))
        except (InvalidTag, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            raise VaultIntegrityError("manifest authentication failed") from exc
        if not isinstance(accounts, dict):
            raise VaultIntegrityError("invalid vault manifest")

        for object_id, raw_object in objects.items():
            if (
                not isinstance(raw_object, dict)
                or type(raw_object.get("revision")) is not int
                or any(
                    not isinstance(raw_object.get(field), str)
                    for field in ("nonce", "wrapped_dek", "ciphertext")
                )
            ):
                raise VaultIntegrityError("invalid vault object index")
            vault._objects[object_id] = ProtectedObject(
                object_id=object_id,
                revision=raw_object["revision"],
                nonce=_b64decode(raw_object["nonce"]),
                wrapped_dek=_b64decode(raw_object["wrapped_dek"]),
                ciphertext=_b64decode(raw_object["ciphertext"]),
            )
        for steam_id64, raw_account in accounts.items():
            if (
                not isinstance(steam_id64, str)
                or not isinstance(raw_account, dict)
                or not isinstance(raw_account.get("object_id"), str)
                or type(raw_account.get("revision")) is not int
            ):
                raise VaultIntegrityError("invalid vault manifest")
            vault._accounts[steam_id64] = VaultAccountRecord(
                steam_id64=steam_id64,
                object_id=raw_account["object_id"],
                revision=raw_account["revision"],
            )

        for record in vault._accounts.values():
            if record.object_id not in vault._objects:
                raise VaultIntegrityError("account references missing object")
        return vault

    def protect_synthetic_mafile(
        self,
        data: Mapping[str, Any],
        *,
        object_id: str | None = None,
        revision: int = 1,
    ) -> ProtectedObject:
        return self._protect_object(data, object_id=object_id, revision=revision)

    def import_mafile(
        self,
        data: Mapping[str, Any],
        *,
        steam_id64: str,
        object_id: str | None = None,
    ) -> VaultAccountRecord:
        """Encrypt and register one validated maFile without exposing its secrets."""
        if steam_id64 in self._accounts:
            raise VaultDuplicateObjectError(f"steam_id64 already exists: {steam_id64}")
        protected = self._protect_object(data, object_id=object_id, revision=1)
        record = VaultAccountRecord(
            steam_id64=steam_id64,
            object_id=protected.object_id,
            revision=protected.revision,
        )
        self._objects[protected.object_id] = protected
        self._accounts[steam_id64] = record
        return record

    def get_account(self, steam_id64: str) -> VaultAccountRecord | None:
        return self._accounts.get(steam_id64)

    def read_account(self, steam_id64: str) -> dict[str, Any]:
        record = self._accounts[steam_id64]
        return self.unprotect_synthetic_mafile(self._objects[record.object_id])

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

    def _protect_object(
        self,
        data: Mapping[str, Any],
        *,
        object_id: str | None,
        revision: int,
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
