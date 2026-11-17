"""Import validated plaintext maFiles into the encrypted Vault."""

from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass
from io import BytesIO
from typing import Any

from .mafile_validator import MaFileValidationError, MaFileValidator
from .vault import VaultAccountRecord, VaultCore, VaultDuplicateObjectError


@dataclass(frozen=True)
class MaFileImportResult:
    status: str
    steam_id64: str | None
    account_name: str | None
    object_id: str | None
    source_name: str
    error_code: str | None = None


class MaFileImporter:
    """Validate first, then encrypt the complete source object in VaultCore."""

    def __init__(self, vault: VaultCore, validator: MaFileValidator | None = None) -> None:
        self._vault = vault
        self._validator = validator or MaFileValidator()

    def import_json(
        self,
        payload: bytes | str,
        *,
        source_name: str = "<memory>",
    ) -> MaFileImportResult:
        try:
            result = self._validator.validate_json(payload, source_name=source_name)
        except MaFileValidationError as exc:
            return MaFileImportResult(
                status="FAILED",
                steam_id64=None,
                account_name=None,
                object_id=None,
                source_name=source_name,
                error_code=str(exc),
            )

        data = self._parse_json(payload)
        return self._store(data, result.steam_id64, result.account_name, source_name)

    def import_zip(
        self,
        payload: bytes,
        *,
        source_name: str = "<memory>",
    ) -> tuple[MaFileImportResult, ...]:
        validation_results = self._validator.validate_zip(payload, source_name=source_name)
        results: list[MaFileImportResult] = []
        with zipfile.ZipFile(BytesIO(payload)) as archive:
            for validation in validation_results:
                entry_name = validation.source_name.rsplit(":", 1)[-1]
                data = self._parse_json(archive.read(entry_name))
                results.append(
                    self._store(
                        data,
                        validation.steam_id64,
                        validation.account_name,
                        validation.source_name,
                    )
                )
        return tuple(results)

    @staticmethod
    def _parse_json(payload: bytes | str) -> dict[str, Any]:
        raw = payload.decode("utf-8") if isinstance(payload, bytes) else payload
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise MaFileValidationError("root_not_object")
        return data

    def _store(
        self,
        data: dict[str, Any],
        steam_id64: str | None,
        account_name: str | None,
        source_name: str,
    ) -> MaFileImportResult:
        if steam_id64 is None:
            return MaFileImportResult(
                status="FAILED",
                steam_id64=None,
                account_name=account_name,
                object_id=None,
                source_name=source_name,
                error_code="missing_steam_id64",
            )
        try:
            record: VaultAccountRecord = self._vault.import_mafile(
                data,
                steam_id64=steam_id64,
            )
        except VaultDuplicateObjectError:
            return MaFileImportResult(
                status="SKIPPED",
                steam_id64=steam_id64,
                account_name=account_name,
                object_id=None,
                source_name=source_name,
                error_code="steam_id64_already_imported",
            )
        return MaFileImportResult(
            status="SUCCESS",
            steam_id64=steam_id64,
            account_name=account_name,
            object_id=record.object_id,
            source_name=source_name,
        )
