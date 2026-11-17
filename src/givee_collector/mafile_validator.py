"""Validate standard plaintext Steam Desktop Authenticator maFile data."""

from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass
from io import BytesIO
from typing import Any, Mapping


MaFileStatus = str


@dataclass(frozen=True)
class MaFileValidationResult:
    status: MaFileStatus
    steam_id64: str | None
    account_name: str | None
    has_shared_secret: bool
    has_session: bool
    source_name: str
    error_code: str | None = None


class MaFileValidationError(ValueError):
    """Raised for malformed input that cannot be parsed."""


class MaFileValidator:
    """Parse and validate supported plaintext maFile payloads.

    This validator does not decrypt SDA/NebulaAuth encrypted files, does not
    persist secrets, and does not write parsed data to logs.
    """

    def validate_json(self, payload: bytes | str, *, source_name: str = "<memory>") -> MaFileValidationResult:
        try:
            raw = payload.decode("utf-8") if isinstance(payload, bytes) else payload
            data = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise MaFileValidationError("invalid_json") from exc

        if not isinstance(data, dict):
            raise MaFileValidationError("root_not_object")

        return self._validate_object(data, source_name=source_name)

    def validate_zip(self, payload: bytes, *, source_name: str = "<memory>") -> tuple[MaFileValidationResult, ...]:
        try:
            archive = zipfile.ZipFile(BytesIO(payload))
        except (zipfile.BadZipFile, ValueError) as exc:
            raise MaFileValidationError("invalid_zip") from exc

        results: list[MaFileValidationResult] = []
        mafile_names = [
            info.filename
            for info in archive.infolist()
            if info.filename.lower().endswith(".mafile") and not info.is_dir()
        ]
        if not mafile_names:
            raise MaFileValidationError("no_mafile_entries")

        for name in mafile_names:
            info = archive.getinfo(name)
            if info.file_size > 2 * 1024 * 1024:
                raise MaFileValidationError("mafile_too_large")
            results.append(
                self.validate_json(
                    archive.read(name),
                    source_name=f"{source_name}:{name}",
                )
            )

        return tuple(results)

    def validate_file(self, path: str) -> tuple[MaFileValidationResult, ...]:
        """Read a local plaintext .maFile or ZIP without persisting parsed secrets."""
        with open(path, "rb") as handle:
            payload = handle.read()

        if path.lower().endswith(".zip"):
            return self.validate_zip(payload, source_name=path)

        return (self.validate_json(payload, source_name=path),)

    def _validate_object(
        self,
        data: Mapping[str, Any],
        *,
        source_name: str,
    ) -> MaFileValidationResult:
        shared_secret = data.get("shared_secret")
        if not isinstance(shared_secret, str) or not shared_secret.strip():
            raise MaFileValidationError("missing_shared_secret")

        account_name = data.get("account_name")
        if account_name is not None and not isinstance(account_name, str):
            raise MaFileValidationError("account_name_not_string")

        top_level_steam_id = data.get("steamid")
        session = data.get("Session")
        if session is not None and not isinstance(session, dict):
            raise MaFileValidationError("session_not_object")

        session_steam_id = session.get("SteamID") if isinstance(session, dict) else None
        steam_id64 = (
            self._normalize_steam_id(top_level_steam_id, "steamid")
            if top_level_steam_id is not None
            else None
        )
        session_id64 = (
            self._normalize_steam_id(session_steam_id, "Session.SteamID")
            if session_steam_id is not None
            else None
        )

        if steam_id64 and session_id64 and steam_id64 != session_id64:
            raise MaFileValidationError("steam_id_mismatch")

        resolved_steam_id = steam_id64 or session_id64
        if resolved_steam_id is None:
            raise MaFileValidationError("missing_steam_id64")

        has_session = isinstance(session, dict) and any(
            isinstance(session.get(key), str) and session.get(key).strip()
            for key in (
                "AccessToken",
                "RefreshToken",
                "SessionID",
                "SteamLogin",
                "SteamLoginSecure",
                "WebCookie",
                "OAuthToken",
            )
        )

        return MaFileValidationResult(
            status="VALID" if has_session else "MISSING_SESSION",
            steam_id64=resolved_steam_id,
            account_name=account_name,
            has_shared_secret=True,
            has_session=has_session,
            source_name=source_name,
        )

    @staticmethod
    def _normalize_steam_id(value: Any, field_name: str) -> str:
        if isinstance(value, bool):
            raise MaFileValidationError(f"{field_name}_invalid")
        if isinstance(value, int):
            value = str(value)
        if not isinstance(value, str) or not value.isdigit():
            raise MaFileValidationError(f"{field_name}_invalid")
        if not (10 <= len(value) <= 20):
            raise MaFileValidationError(f"{field_name}_invalid")
        return value
