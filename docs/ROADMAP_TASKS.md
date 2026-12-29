# Development Roadmap & Agent Tasks (KubuKit)

**Current Status:** **v1.0.19+** released on GitHub (`CodeDevB7/kubukit`) — Phases 1–7 complete, **142 unit tests passing**, **Ruff clean (0 errors)**, and **13/13 Kubuntu 26.04 LTS KVM E2E checks verified** via `scripts/vm_self_test.py`. Companion Ubuntu GNOME edition: **[UniKit](https://github.com/CodeDevB7/unikit)**.

Use this checklist to track delivered milestones and assign incremental tasks (e.g., *"Work on Task X.Y following AGENTS.md"*). Remember: **all app UI/CLI/TUI output must be in English**.

## Phase 1 — Foundation & Security (Core + Daemon)
- [x] **Task 1.1:** Project scaffold, `pyproject.toml`, `AGENTS.md`, `docs/BLUEPRINT.md`, and starter unit tests.
- [x] **Task 1.2:** Complete `src/kubukit/core/config.py` with schema validation (TOML/JSON) and XDG path defaults.
- [x] **Task 1.3:** Implement D-Bus daemon contract in `src/kubukit/daemon/service.py` and PolicyKit checks in `src/kubukit/daemon/polkit.py` (`dbus-next`) + mocked unit tests.
- [x] **Task 1.4:** Implement `src/kubukit/backends/apt.py` using `python3-apt` (list packages, sizes, orphan detection, dry-run uninstall/purge) + mocked unit tests.

## Phase 2 — CLI & Core Modules (v0.2)
- [x] **Task 2.1:** Implement `flatpak.py`, `snap.py` (including disabled old revisions detection), and `appimage.py` backends + unit tests.
- [x] **Task 2.2:** Build `modules/apps/` (cross-format aggregation, filtering, and Safe Deep-Clean using `data/app_leftovers.json` + Trash-first).
- [x] **Task 2.3:** Build `modules/cleaner/` (Scan -> Preview with impact notes -> Execute with `--dry-run`).
- [x] **Task 2.4:** Build `modules/troubleshooter/` (`kubukit doctor`: check dpkg/apt health via non-root `apt-get -s check`, `/proc/locks` lock detection, disk space, GPU driver, and VA-API status).
- [x] **Task 2.5:** Build English CLI in `interfaces/cli/` (`apps`, `clean`, `doctor`, `backup`, etc.) supporting `--json` and `--dry-run`.

## Phase 3 — TUI (Textual)
- [x] **Task 3.1:** Build `kubukit tui` in `interfaces/tui/` with interactive tabs (Dashboard, Apps, Cleaner, Doctor, Backup) consuming Core `ProgressEvent` streams.

## Phase 4 — Native KDE GUI (v0.5)
- [x] **Task 4.1:** Build system Qt 6 application shell (inheriting KDE Breeze Light/Dark) with main sidebar navigation.
- [x] **Task 4.2:** Build Dashboard page (system health summary + `kcmshell6` / `plasma-systemmonitor` / Discover deep-links + 1-click Quick Fixes).
- [x] **Task 4.3:** Build Applications page (source badges, search, Uninstall/Deep-Clean preview dialogs) and Cleaner page (3-stage wizard).
- [x] **Task 4.4:** Build `modules/backup/` (JSON package/dotfile metadata export/import & Timeshift/Snapper detection).

## Phase 5 — GPU, Driver Switcher, Media Accel, Lenovo Power & Sandbox
- [x] **Task 5.1:** Implement `backends/gpu_hw.py` and `modules/gpu/` for GPU/driver detection and **Per-App GPU Offload** (`switcheroo-control` & local `.desktop` overrides).
- [x] **Task 5.2:** Add **GPU Driver Switcher** (wrapping `ubuntu-drivers` via D-Bus Daemon for Nouveau / NVIDIA Open `-open` / Legacy Proprietary + Secure Boot MOK check) and `envycontrol`/`supergfxctl` profile integration.
- [x] **Task 5.3:** Implement `backends/media_accel.py` for **Media & Hardware Acceleration Wizard** (Intel Gen 8+ `intel-media-va-driver-non-free` vs `i965-va-driver`, `nvidia-vaapi-driver`, separate Kubuntu multimedia codecs, `vainfo`, OBS APT/Flatpak VA-API/QSV check, and **Firefox** `user.js` + **Google Chrome** / **Chromium** / **Brave** local `.desktop` override setup with backup & 1-click Reset).
- [x] **Task 5.4:** Implement `backends/power_lenovo.py` and `modules/power/` (`platform_profile`/`power-profiles-daemon`, mutually exclusive Lenovo Conservation Mode ~60% & Rapid Charge, ThinkPad thresholds, and optional systemd boot persistence).
- [x] **Task 5.5:** Add simplified Flatpak & Snap sandbox permission toggles in app details (GUI & CLI).

## Phase 5.5 — Quick Integrations & Global Private DNS (v1.0)
- [x] **Task 5.6:** Implement **Global Private DNS (DoT)** in `backends/network_dns.py` via `/etc/systemd/resolved.conf.d/99-kubukit-dns.conf` (Cloudflare, Quad9, Google, AdGuard, 1-click Reset, Flush DNS Cache).
- [x] **Task 5.7:** Implement **Waydroid Control** in `modules/integrations/` (Wayland check, detached container/session Start/Stop/Restart, Full UI launcher, Multi-Window toggle, APK installer, and UFW `waydroid0` network fix).
- [x] **Task 5.8:** Implement **ZeroTier Manager** (Join/Leave + friendly aliases + status/copy IP + route/DNS toggles) and **Proton VPN Helper** (WireGuard `.conf` import to KDE NetworkManager + `pvpn-killswitch` cleanup).

## Phase 6 — Packaging, CI/CD & Kubuntu 26.04 VM Verification (v1.0)
- [x] **Task 6.1:** Complete Debian packaging metadata in `packaging/debian/` (`control`, `rules`, `postinst`, `postrm`, `kubukit.install`), custom GPL-3.0 icon (`org.kubukit.app.svg`), and local builder (`packaging/build_local_deb.py`).
- [x] **Task 6.2:** Add GitHub Actions CI (`.github/workflows/ci.yml`) and automated patch release workflow (`.github/workflows/release.yml`, skipping doc-only pushes).
- [x] **Task 6.3:** Verify installation, D-Bus/Polkit, fuzzing, failure/cancel recovery, headless Qt 6 Breeze GUI, and clean purge inside an isolated Kubuntu 26.04 LTS KVM VM (`scripts/vm_self_test.py` — 13/13 PASS).

## Phase 7 — Post-1.0 Kubuntu Suite Expansion & Hardening (`v1.0.1` – `v1.0.19`)
- [x] **Task 7.1 (Package Sources & Official Web Browser Installer):** Add 1-click Kubuntu Flatpak + Flathub + KDE Discover backend setup, guided reversible Snap removal & restore (`99-kubukit-nosnap.pref`, preserving `~/snap`), and Official Web Browser Installer/Reinstaller (Firefox Mozilla APT, Google Chrome, Brave DEB822 `Architectures: amd64`, Chromium Flathub).
- [x] **Task 7.2 (Kubuntu Gaming & Hybrid GPU Optimus):** Add Gaming tab & CLI (`i386` multiarch, `multiverse`, 64/32-bit Vulkan & matching `libnvidia-gl-<series>:i386`, Steam APT/Flatpak + `steam-devices`, Lutris Flatpak/APT + `wine32:i386`, GameMode, MangoHud) plus auto-detected **Hybrid GPU / NVIDIA PRIME (Optimus)** Steam iGPU/NVIDIA toggle and `switcherooctl launch %command%` helper.
- [x] **Task 7.3 (Snapshot Readiness & Broken Snapshot Safe Cleaner):** Add root filesystem (`ext4`/Btrfs) readiness checks, 1-click Timeshift / Snapper + Btrfs Assistant installer, `< 30 GiB` RSYNC low-disk warning, and 5-layer fail-safe broken/cancelled Timeshift & Snapper snapshot cleaner plus APT/Snap/Flatpak browser cache scanning.
- [x] **Task 7.4 (Virt-Manager KVM & Waydroid ARM64/ARM32 Translation):** Add 1-click Kubuntu Virt-Manager + QEMU/KVM (`qemu-system-x86`, `libvirt-daemon-system`, `ovmf`, `swtpm`, `virbr0`/UFW, `libvirt`/`kvm` groups), official Waydroid repo setup (`GAPPS`/`Vanilla`), and SHA-256 verified **ARM64 + ARM32 APK translation** (`libhoudini` for Intel / `libndk` for AMD via non-destructive overlayfs, 1-click reversible).
- [x] **Task 7.5 (Guarded Uninstall, UX Polish & Auto-Refresh):** Add unified guarded Uninstall across APT/Flatpak/Snap/AppImage with early protected Kubuntu/Linux package blocking, friendly APT resolver error messages, scrollable preview warnings, expanded Safe Deep-Clean aliases (`google-chrome-stable`, Brave, OBS, Lutris, Discord), clean default Applications view (`Manual APT only` + `Show system packages & libraries` toggle), already-installed confirmations, busy/non-cancellable transaction UX, and latest-wins queued auto-refresh across every sidebar page and inner sub-tab.
- [x] **Task 7.6 (Rebrand, Kubuntu-Only Focus & Daemon Hardening):** Complete zero-leftover rebrand to **KubuKit** (`kubukit` / `kkit` / `kubukit-gui` / `org.kubukit.*`), scope support exclusively to **Kubuntu (KDE Plasma 6 / Wayland-first)**, add permanent hardware-safety CI guard (`tests/test_hardware_safety_guard.py`), and harden daemon APT execution with `-o DPkg::Lock::Timeout=120`, `NEEDRESTART_SUSPEND=1`, `/etc/needrestart/conf.d/99-kubukit.conf`, and `python3 -m kubukit.daemon`.
