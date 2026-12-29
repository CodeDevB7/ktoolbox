"""Module entrypoint for ``python3 -m kubukit.daemon`` without runpy warnings."""

from __future__ import annotations

import asyncio

from kubukit.daemon.service import run_daemon


def main() -> None:
    """Start the KubuKit privileged D-Bus daemon."""
    asyncio.run(run_daemon())


if __name__ == "__main__":  # pragma: no cover
    main()
