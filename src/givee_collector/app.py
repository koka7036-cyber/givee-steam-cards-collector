"""Application entry point for the Givee Steam Cards Collector."""

from __future__ import annotations

import argparse
import getpass
from collections.abc import Sequence
from pathlib import Path

from .mafile_importer import MaFileImporter
from .vault import VaultCore


def _vault_import_mafile(mafile_path: Path, vault_path: Path) -> int:
    master_password = getpass.getpass("Vault master password: ")
    if vault_path.exists():
        vault = VaultCore.load_from(vault_path, master_password)
    else:
        vault = VaultCore.create(master_password)

    result = MaFileImporter(vault).import_json(
        mafile_path.read_bytes(),
        source_name=mafile_path.name,
    )
    print(
        f"{result.status}: source={result.source_name} "
        f"steam_id64={result.steam_id64 or '-'} "
        f"object_id={result.object_id or '-'} "
        f"error={result.error_code or '-'}"
    )
    if result.status == "SUCCESS":
        vault.save_to(vault_path)
    return 0 if result.status in {"SUCCESS", "SKIPPED"} else 1


def main(argv: Sequence[str] | None = None) -> int:
    """Run the application CLI."""
    parser = argparse.ArgumentParser(prog="givee-collector")
    parser.add_argument(
        "--version",
        action="version",
        version="givee-steam-cards-collector 0.2.0",
    )
    subparsers = parser.add_subparsers(dest="command")

    import_parser = subparsers.add_parser(
        "vault-import-mafile",
        help="Import one JSON MaFile into the encrypted Vault.",
    )
    import_parser.add_argument("mafile", type=Path)
    import_parser.add_argument("vault", type=Path)

    args = parser.parse_args(argv)
    if args.command == "vault-import-mafile":
        return _vault_import_mafile(args.mafile, args.vault)

    print("Givee Steam Cards Collector: ready")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
