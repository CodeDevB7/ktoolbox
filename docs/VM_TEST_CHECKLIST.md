# Kubuntu 26.04 LTS VM Integration Test Checklist (Task 6.3)

**Status:** **PASSED (13/13 — 100%)** against `kubukit` inside an isolated **Kubuntu 26.04 LTS (KDE Plasma 6.6.7 / Wayland)** QEMU/KVM test VM (`-m 4096 -smp 2`, clean QCOW2 snapshot `clean-base`) using the reusable automated E2E runner [`scripts/vm_self_test.py`](../scripts/vm_self_test.py).

> Always run integration mutations **strictly inside a disposable Kubuntu 26.04 LTS VM with snapshots** (or dedicated test hardware for physical NVIDIA/Lenovo features). Never install test PolicyKit rules or run mutating tests on a production host.

## Automated Runner Command
```bash
python3 scripts/vm_self_test.py \
  --vm-dir /path/to/mounted/external-ssd/kubukit-vm \
  --deb ../kubukit_*_all.deb \
  --snapshot clean-base \
  --ram-mb 4096 \
  --cpus 2
```

## 1. VM Preparation & Resource Safety
- [x] Isolated Kubuntu 26.04 LTS (`resolute`, Plasma 6.6.7) QEMU/KVM VM stored as a `.qcow2` file on an external mounted filesystem (zero host block-device access).
- [x] Strict resource cap enforced (`-m <= 4096`, `-smp <= 2`) with automatic stray-QEMU cleanup and guaranteed clean VM poweroff on exit.
- [x] Baseline snapshot `clean-base` verified and reverted before each full run.

## 2. Package Installation & System Wiring (`[a]`)
- [x] Clean install of `kubukit_*_all.deb` via `apt-get` (`-o DPkg::Lock::Timeout=120`).
- [x] Verified installed paths and units:
  - `/usr/bin/kubukit`, `/usr/bin/kkit`, `/usr/bin/kubukit-gui`
  - `/usr/share/applications/org.kubukit.app.desktop` (`Icon=org.kubukit.app`)
  - `/usr/share/icons/hicolor/scalable/apps/org.kubukit.app.svg`
  - `/usr/share/dbus-1/system.d/org.kubukit.Daemon.conf`
  - `/usr/share/dbus-1/system-services/org.kubukit.Daemon.service`
  - `/usr/share/polkit-1/actions/org.kubukit.daemon.policy`
  - `/lib/systemd/system/kubukit-daemon.service` (`ExecStart=/usr/bin/python3 -m kubukit.daemon`)
  - `/etc/needrestart/conf.d/99-kubukit.conf` (registered in `DEBIAN/conffiles`)
- [x] Verified `kubukit --version` matches `kkit --version` and D-Bus on-demand activation (`Ping` -> `True`).

## 3. Privileged D-Bus Daemon, Fuzzing & Concurrency (`[b]`, `[c]`)
- [x] 6 malicious `busctl` payloads (shell metacharacters, path traversal, non-whitelisted sysfs paths, invalid repair IDs) rejected fail-closed with zero side effects.
- [x] Concurrent mutating daemon calls serialized cleanly without APT lock races.
- [x] `CancellationToken` abort, forced GPU/APT failure error handling, zero leftover `.tmp` files, live `/proc/locks` held-lock detection, and recovery fixes verified.
- [x] Verified `/var/log/kubukit/audit.jsonl` records `rejected`, `completed`, and `failed` entries without leaking secrets.

## 4. System Doctor, App Manager, Sources, Browsers & Cleaner (`[d]`, `[e]`, `[f]`)
- [x] Non-root `kubukit doctor --json` reported 5 healthy checks with zero false positives; `flush-dns-cache` and `apt-fix-broken` repairs succeeded.
- [x] Listed 2,200+ installed apps; installed Flatpak + Flathub + KDE Discover backend; verified Trash-first Safe Deep-Clean (`gio trash`); completed reversible Snap removal (`99-kubukit-nosnap.pref`, preserving `~/snap`) and full Snap restore.
- [x] Verified Browser Installer readiness (`kubukit apps browsers status`) and dry-runs (`firefox:apt`, `google-chrome:apt`, `brave:apt`, `chromium:flatpak` + `chromium:apt` guard rejection).
- [x] Verified 3-stage Safe Cleaner (`scan` -> `--dry-run` -> live Trash-first execute).

## 5. DNS, Gaming, Backup, Hardware Fallback & Integrations (`[g]`–`[k]`)
- [x] Applied Cloudflare Global Private DNS (DoT) drop-in (`/etc/systemd/resolved.conf.d/99-kubukit-dns.conf`) leaving `/etc/systemd/resolved.conf` untouched, flushed cache, and reset cleanly.
- [x] Enabled `i386` multiarch and installed GameMode, MangoHud, and `vulkan-tools` with clean `dpkg --audit`.
- [x] Exported metadata-only backup JSON (zero dotfile secret contents), ran `backup inspect`, dry-run restore, and `backup snapshots`.
- [x] Verified graceful VM hardware fallback (`power status`, `gpu status`), Firefox VA-API `user.js` + `.desktop` offload apply/reset.
- [x] Verified Waydroid status + Wayland guard, ZeroTier alias CRUD, Proton VPN WireGuard zero-leak check, and Virt-Manager diagnostic fields + dry-runs (`setup`, `fix-network`, `fix-groups`).

## 6. Headless Qt 6 GUI, TUI & Clean Purge (`[l]`, `[m]`)
- [x] Headless Qt 6 GUI under `xvfb-run` cycled all 9 sidebar tabs (`GUI_TABS_OK=9`) and Textual TUI controller (`TUI_OK=5`) passed with zero uncaught exceptions.
- [x] Clean `apt-get remove` & `apt-get purge kubukit` removed binaries and `/etc/needrestart/conf.d/99-kubukit.conf`, stopped `kubukit-daemon.service`, and left `dpkg --audit` empty.

## 7. Physical Hardware Spot-Checks (Dedicated Laptop / Desktop Only)
*(Skipped inside virtual VM; verify on physical hardware when testing hardware-specific drivers)*
- [ ] Real NVIDIA GPU driver switching (`ubuntu-drivers` + Secure Boot MOK notice) and Hybrid GPU / NVIDIA PRIME (Optimus) Steam toggle on a dual-GPU laptop.
- [ ] Real Lenovo `ideapad_laptop` / `thinkpad_acpi` battery charging mode switching (`conservation` / `rapid` / `normal`) and boot persistence.
- [ ] Interactive Plasma 6 Breeze Light/Dark theme switching and KDE deep-link launches (`plasma-systemmonitor`, `plasma-discover`, `kcmshell6`).
