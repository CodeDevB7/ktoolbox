"""Main CLI entry point for KubuKit (`kubukit` / `kkit`)."""

from __future__ import annotations

import sys

from kubukit.interfaces.cli.commands import build_parser, run_cli

__all__ = ["build_parser", "main"]


def main(argv: list[str] | None = None) -> int:
    """Invoke the KubuKit command-line interface."""
    return run_cli(argv)


if __name__ == "__main__":
    sys.exit(main())
