"""Application entry point for the Givee Steam Cards Collector."""

from __future__ import annotations

import argparse
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    """Run the application CLI.

    argv is injectable so callers and tests can invoke the CLI without
    accidentally consuming the host process arguments.
    """
    parser = argparse.ArgumentParser(prog="givee-collector")
    parser.add_argument(
        "--version",
        action="version",
        version="givee-steam-cards-collector 0.2.0",
    )
    parser.parse_args(argv)
    print("Givee Steam Cards Collector: ready")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
