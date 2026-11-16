"""Application entry point for the Givee Steam Cards Collector."""

from __future__ import annotations

import argparse


def main() -> int:
    """Run the application CLI."""
    parser = argparse.ArgumentParser(prog="givee-collector")
    parser.add_argument(
        "--version",
        action="version",
        version="givee-steam-cards-collector 0.2.0",
    )
    parser.parse_args()
    print("Givee Steam Cards Collector: ready")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
