"""Global Private DNS (DoT) manager delegating mutations to org.kubukit.Daemon (Task 5.6)."""

from __future__ import annotations

from collections.abc import AsyncIterator

from kubukit.backends.network_dns import (
    DnsStatus,
    NetworkDnsBackend,
    validate_dns_preset_id,
)
from kubukit.core.dbus_client import PrivilegedDaemonClient
from kubukit.core.engine import KubuKitEngine
from kubukit.core.events import CancellationToken, ProgressEvent


class DnsManager:
    """Async Core manager for Global Private DNS drop-ins and DNS cache flushing."""

    def __init__(
        self,
        *,
        engine: KubuKitEngine | None = None,
        backend: NetworkDnsBackend | None = None,
        daemon_client: PrivilegedDaemonClient | None = None,
    ) -> None:
        self.engine = engine or KubuKitEngine()
        self.backend = backend or NetworkDnsBackend()
        self._daemon_client = daemon_client

    async def get_status(self, *, token: CancellationToken | None = None) -> DnsStatus:
        """Inspect current DNS drop-in status and active VPN interfaces."""
        return await self.backend.inspect_status(token=token)

    def apply_preset_job(
        self,
        preset_id: str,
        *,
        dry_run: bool | None = None,
        token: CancellationToken | None = None,
    ) -> AsyncIterator[ProgressEvent]:
        """Apply a Global Private DNS preset (or reset with 'automatic') via the daemon."""
        valid_preset = validate_dns_preset_id(preset_id)
        effective_dry_run = self.engine.config.default_dry_run if dry_run is None else dry_run

        async def worker(
            job_id: str,
            cancel_token: CancellationToken,
        ) -> AsyncIterator[ProgressEvent]:
            if effective_dry_run:
                yield ProgressEvent(
                    job_id=job_id,
                    message=f"Dry run: DNS preset '{valid_preset}' validated.",
                    percent=95.0,
                    payload={"preset_id": valid_preset, "dry_run": True},
                )
                return

            if self._daemon_client is not None:
                response = await self._daemon_client.apply_global_dns(
                    valid_preset, dry_run=False, token=cancel_token
                )
            else:
                async with PrivilegedDaemonClient() as client:
                    response = await client.apply_global_dns(
                        valid_preset, dry_run=False, token=cancel_token
                    )
            yield ProgressEvent(
                job_id=job_id,
                message=response.message,
                percent=95.0,
                payload={"preset_id": valid_preset, "dry_run": False, "ok": response.ok},
            )

        return self.engine.run_job(
            action="dns.apply",
            target=valid_preset,
            worker=worker,
            dry_run=effective_dry_run,
            token=token,
        )

    def flush_cache_job(
        self,
        *,
        dry_run: bool | None = None,
        token: CancellationToken | None = None,
    ) -> AsyncIterator[ProgressEvent]:
        """Flush the systemd-resolved DNS cache via the privileged daemon."""
        effective_dry_run = self.engine.config.default_dry_run if dry_run is None else dry_run

        async def worker(
            job_id: str,
            cancel_token: CancellationToken,
        ) -> AsyncIterator[ProgressEvent]:
            if effective_dry_run:
                yield ProgressEvent(
                    job_id=job_id,
                    message="Dry run: DNS cache flush validated.",
                    percent=95.0,
                    payload={"action": "flush-dns-cache", "dry_run": True},
                )
                return

            if self._daemon_client is not None:
                response = await self._daemon_client.run_system_repair(
                    "flush-dns-cache", dry_run=False, token=cancel_token
                )
            else:
                async with PrivilegedDaemonClient() as client:
                    response = await client.run_system_repair(
                        "flush-dns-cache", dry_run=False, token=cancel_token
                    )
            yield ProgressEvent(
                job_id=job_id,
                message=response.message,
                percent=95.0,
                payload={"action": "flush-dns-cache", "dry_run": False, "ok": response.ok},
            )

        return self.engine.run_job(
            action="dns.flush_cache",
            target="systemd-resolved",
            worker=worker,
            dry_run=effective_dry_run,
            token=token,
        )
