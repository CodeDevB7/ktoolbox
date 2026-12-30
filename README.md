# KubuKit

[![Latest Release](https://img.shields.io/github/v/release/CodeDevB7/kubukit?display_name=tag)](https://github.com/CodeDevB7/kubukit/releases/latest)
[![CI](https://github.com/CodeDevB7/kubukit/actions/workflows/ci.yml/badge.svg)](https://github.com/CodeDevB7/kubukit/actions/workflows/ci.yml)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)

**KubuKit** is an open-source, KDE-focused System Management Suite built exclusively for **Kubuntu (KDE Plasma 6 / Wayland-first)**. A single async Python Core powers its native **Qt 6 / KDE Breeze GUI** (`kubukit-gui`), **CLI** (`kubukit` / `kkit`), and **Textual TUI** (`kubukit tui`), with privileged system changes delegated strictly to an on-demand **PolicyKit-protected D-Bus daemon** (`org.kubukit.Daemon`).

> Looking for standard Ubuntu Desktop (GNOME / GTK 4)? See the companion project **[UniKit](https://github.com/CodeDevB7/unikit)**.

## Why KubuKit?

I built KubuKit as a longtime Windows user transitioning to Linux. Moving to Linux is exciting, but everyday tasks that Windows users take for granted — like managing apps across multiple formats, setting up NVIDIA/VA-API video acceleration, fixing muffled built-in laptop mics, configuring gaming dependencies, or toggling Lenovo battery conservation mode — are often scattered across terminal commands and forum guides.

KubuKit brings those everyday essentials together in one native KDE Breeze app, keeping Linux approachable without taking control away from you, running the GUI as root, or replacing KDE's built-in tools.

## Screenshots (Native KDE Plasma 6 Breeze)

### System Health Dashboard, Dual-Boot Recovery & Quick Fixes
![KubuKit Dashboard and System Doctor](docs/screenshots/dashboard.png)

### GPU Drivers, VA-API Hardware Acceleration, Codecs & Clean Mic DSP
![KubuKit GPU, Media and Audio](docs/screenshots/gpu-media.png)

### Kubuntu Gaming Setup (Steam, Hybrid GPU / PRIME, Lutris & 32-bit Vulkan)
![KubuKit Gaming Setup](docs/screenshots/gaming.png)

## Features

- **Unified App Manager, Package Sources & Web Browsers**
  - Browse, search, and filter **APT**, **Flatpak**, **Snap**, and **AppImage** apps in one place, with a clean default view (`Manual APT only` + optional **Show system packages & libraries** toggle) and auto-refreshing tabs.
  - **Guarded Uninstall** across all 4 formats with preview, space estimate, optional purge/data-delete, Trash-first removal for AppImages, and early blocking of protected Kubuntu/Plasma/kernel/core OS packages.
  - **1-Click Add AppImage to Start Menu:** copies any verified ELF `.AppImage` into `~/Applications/` (`chmod +x`), creates a local `.desktop` launcher (`~/.local/share/applications/`), and offers optional 1-click installation of `libfuse2t64` (never installs legacy `fuse` or breaks `fuse3`).
  - **Safe Deep-Clean** (Trash-first via `gio trash --` so folders can be restored from Dolphin) covering curated profiles including Firefox, Google Chrome (`google-chrome-stable`), Brave, Chromium, VLC, GIMP, VS Code, OBS Studio, Lutris, and Discord.
  - **Startup Apps Manager (`FreeDesktop Autostart`):** inspect and enable/disable user & non-essential system login apps strictly in `~/.config/autostart/` (100% synced with KDE System Settings Autostart; Trash-first restore for system overrides; essential Plasma/PipeWire/Polkit daemons protected).
  - Simplified **Flatpak & Snap sandbox permissions** toggles.
  - Official **Kubuntu Flatpak + Flathub + KDE Discover** 1-click setup, **Office & Windows Document Fonts Compatibility Pack** (`fonts-crosextra-carlito` ≈ Calibri, `fonts-crosextra-caladea` ≈ Cambria, `fonts-liberation2` ≈ Arial/Times New Roman — zero EULA hangs, never alters KDE UI fonts), plus a **guided, reversible Snap removal & restore** workflow (`99-kubukit-nosnap.pref`, preserving `~/snap`).
  - Official **Web Browser Installer / Reinstaller** for **Firefox** (Mozilla APT), **Google Chrome**, and **Brave** (DEB822 repositories scoped to `Architectures: amd64`), plus **Chromium** via Flathub.
- **3-Stage Safe Cleaner (`Scan -> Preview -> Execute`)**
  - APT orphan dependencies & package archive cache, disabled old Snap revisions, unused Flatpak runtimes (read-only metadata inspection), `systemd-journald` logs, incomplete/cancelled **Timeshift & Snapper** snapshots (5-layer safety guard; never touches valid restore points), thumbnails, and opt-in **Firefox / Chrome / Chromium / Brave** web caches across **APT, Snap, and Flatpak**.
- **GPU Drivers, Media VA-API, Browser Acceleration & Built-in Mic Clean DSP**
  - Live detection of active **Intel (`i915`/`xe`, `vainfo` iHD)** and **NVIDIA** drivers (`nvidia-driver-*` + module version) and Secure Boot MOK notices.
  - NVIDIA driver switcher (`nouveau`, `nvidia-open`, `nvidia-proprietary` via `ubuntu-drivers`), **Intel/NVIDIA VA-API** presets, separate **Multimedia Codecs** (`kubuntu-restricted-extras` / `ubuntu-restricted-extras`), **OBS Studio** APT/Flatpak diagnostics, **Browser VA-API status & 1-click setup/reset**, Wayland **Per-App GPU Offload**, and 1-click user-space **Built-in Microphone Clean DSP (PipeWire WebRTC)** fixing stereo phase inversion (`FL`/`FR`), DC offset, fan rumble, echo, and keyboard clicks (reversible via Trash, zero root required).
- **Gaming Setup (Steam, Lutris, Vulkan 32-bit, Hybrid GPU, GameMode & MangoHud)**
  - Preflight readiness checks for 32-bit multiarch (`i386`), Ubuntu `multiverse`, 64/32-bit Vulkan & OpenGL (`libvulkan1:i386`, `mesa-vulkan-drivers:i386`, `libgl1:i386`), matching 32-bit NVIDIA GL (`libnvidia-gl-<series>:i386`), `wine32:i386`, and `steam-devices` controller udev rules.
  - 1-click installation for **Steam** (Native APT `steam-installer` recommended, or Flatpak + `steam-devices`) and **Lutris** (Flatpak from Flathub or Native APT from `multiverse` + Wine 32-bit), plus optional **GameMode** & **MangoHud** — warning against Snap Steam and NTFS game libraries.
  - Auto-detected **Hybrid GPU / NVIDIA PRIME (Optimus)** controls for dual-GPU laptops: keep the Steam UI on Intel/AMD iGPU to save battery while launching games on NVIDIA (`switcherooctl launch %command%`), with automatic `.desktop` backup and 1-click reset.
- **Laptop Power, Lenovo Battery & ZRAM Memory Compression**
  - Performance profiles (`low-power`, `balanced`, `performance`) via ACPI `platform_profile` / `powerprofilesctl`.
  - Live read-only **Battery Telemetry** via `upower` (percentage, real charging state, real-time **Watt** draw, **Battery Health %**, and charge cycles) plus Lenovo Vantage-style mutually exclusive battery modes (**Normal / Conservation ~60% / Rapid Charge** on supported IdeaPad/Legion and ThinkPad thresholds) with optional boot persistence and dual-boot guidance.
  - **1-Click ZRAM Memory Compression (Anti-Freeze)** via official `systemd-zram-generator` drop-in (`/etc/systemd/zram-generator.conf.d/99-kubukit-zram.conf`, `zstd`, `min(ram / 2, 8 GiB)`, priority 100) — helps prevent out-of-memory freezes like Windows Memory Compression without touching `/etc/fstab` or existing disk swapfiles, blocks conflicts with legacy `zram-config`, and is 1-click reversible.
- **Quick Integrations & Global Private DNS**
  - **Global Private DNS (DoT)** via `/etc/systemd/resolved.conf.d/99-kubukit-dns.conf` (Cloudflare, Quad9, AdGuard, Google, or 1-click reset to Automatic/ISP) + DNS cache flush.
  - **Waydroid** official repo setup (`GAPPS` / `Vanilla`), **GPU hardware acceleration selector** (pin Intel/AMD iGPU on hybrid laptops, AMD/Intel/Nouveau dGPU, SwiftShader software fallback for NVIDIA-only PCs, or Automatic via `drm_device` + `waydroid upgrade -o`), SHA-256 verified **ARM64 + ARM32 APK translation** (`libhoudini` for Intel / `libndk` for AMD via non-destructive overlayfs, 1-click reversible), 1-click **Open Storage Folder** (Android `/sdcard` with safe POSIX ACL access preserving UID 1023), session controls, APK install & `waydroid0` UFW repair; **ZeroTier** network manager with friendly aliases; **Proton VPN** WireGuard `.conf` import into KDE NetworkManager + stuck `pvpn-*` kill-switch cleanup; and **Virt-Manager (QEMU/KVM + libvirt)** 1-click Kubuntu VM setup (`qemu-system-x86`, `libvirt-daemon-system`, UEFI `ovmf`, TPM 2.0 `swtpm`, `default` NAT network, UFW `virbr0`, and `libvirt`/`kvm` user groups).
- **System Doctor, Dual-Boot Wellness & Lightweight Backup**
  - Read-only diagnostics (`dpkg --audit`, non-root `apt-get -s check`, `/proc/locks` lock detection, `/` & `/boot` disk space, GPU, VA-API, **Wi-Fi dual-boot driver/rfkill health**, **NVIDIA sleep/resume services**, and **dual-boot clock sync**) with 1-click recovery actions (**Reset/Reload Wi-Fi**, non-root **Restart Audio PipeWire**, **Restart Bluetooth**, and **Enable NVIDIA Sleep Services**).
  - Metadata-only JSON app/dotfile backup & dry-run restore, root filesystem (`ext4`/Btrfs) readiness detection, 1-click **Timeshift** (`ext4` RSYNC / Btrfs `@`) and **Snapper + Btrfs Assistant** installation, native snapshot-app launchers, and low-free-space (`< 30 GiB`) RSYNC warnings.
- **Updates & About (LTS-Aligned GitHub Self-Updater)**
  - Dedicated **Updates & About** tab plus a live bottom-right version indicator (`v1.x.x` / `Update available`) that checks GitHub Releases politely (read-only, zero telemetry, cached 24h, silent offline, toggleable on startup) and automatically aligns with your host OS LTS from `/etc/os-release` (locking Kubuntu 26.04 LTS to `v1.x.x` and unlocking `v2.x.x` only after upgrading to 28.04 LTS).
  - Includes **1-click Download & Install Update** via PolicyKit daemon (`SHA256SUMS.txt` + `dpkg-deb` verification, automatic cleanup of all temporary `.deb`/checksum files, and optional 1-click app restart), auto-generated release changelogs, and **1-Click Copy Safe System Summary** (privacy-sanitized Markdown report stripping usernames, home paths, hostnames, IPs, MACs, and emails for bug reports).

---

> [!IMPORTANT]
> **Kubuntu-Only Support (KDE Plasma 6):**
> KubuKit is built and tested **exclusively for Kubuntu** (KDE Plasma 6 / Wayland-first). Standard Ubuntu (GNOME) and other Linux distributions — including Debian, KDE neon, Linux Mint, Pop!_OS, Fedora, and Arch-based distros — are **untested and unsupported**.
>
> Read-only diagnostics (`kubukit doctor`, `kubukit power status`, `--dry-run`) are safe to run anytime. Before running major system changes (NVIDIA driver switching, Snap removal, Gaming multiarch setup, or firewall/VPN fixes), creating a **Timeshift** snapshot is recommended.

## Installation

### Release Versioning & Kubuntu LTS Compatibility
KubuKit aligns its **major version number** with each **Kubuntu LTS** generation so users staying on a specific LTS can always pick the matching release from the [GitHub Releases](https://github.com/CodeDevB7/kubukit/releases) tab without breaking changes:

| Release Series | Target Kubuntu Version | Updates Included |
| :--- | :--- | :--- |
| **`v1.x.x`** (Current) | **Kubuntu 26.04 LTS** (KDE Plasma 6) | All feature additions & bugfixes (`v1.FEATURES.BUGFIXES`) |
| **`v2.x.x`** (Future) | **Kubuntu 28.04 LTS** (Next LTS) | Reserved for the next LTS generation |

### Option 1: Download `.deb` from GitHub Releases (Recommended)
Download the latest `kubukit_*_all.deb` package from the **[GitHub Releases](https://github.com/CodeDevB7/kubukit/releases/latest)** page and install it with APT so system dependencies (`python3-apt`, `python3-dbus-next`, `python3-pyqt6`, PolicyKit, D-Bus, and systemd units) are configured automatically:

```bash
sudo apt install ./kubukit_*_all.deb
```

### Option 2: Build `.deb` Locally from Source
```bash
sudo apt install debhelper dh-python pybuild-plugin-pyproject dpkg-dev python3-all python3-setuptools
git clone https://github.com/CodeDevB7/kubukit.git
cd kubukit
cp -r packaging/debian debian
chmod +x debian/rules debian/postinst debian/postrm
dpkg-buildpackage -us -uc -b
sudo apt install ../kubukit_*.deb
```

### Option 3: Developer Virtualenv Setup
```bash
git clone https://github.com/CodeDevB7/kubukit.git
cd kubukit
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,dbus]"
pytest -v
ruff check .
```

---

## Usage & Manual

### Launching Interfaces
```bash
kubukit-gui          # Native KDE Plasma 6 (Qt 6 / Breeze) desktop app
kubukit tui          # Interactive terminal UI (requires kubukit[tui])
kubukit --help       # Full CLI help (alias: kkit)
```

> [!TIP]
> **Safe Dry-Run Mode (GUI Safety Lock):**
> Every time you open `kubukit-gui`, the global **Dry-Run Mode** checkbox at the **bottom-left of the sidebar** starts **enabled (checked)** so accidental clicks only preview actions without changing your system. **Uncheck `Dry-Run Mode`** at the bottom-left whenever you are ready to apply real changes.
>
> In the CLI, most mutating commands support **`--dry-run`** to preview actions safely and **`--json`** for structured machine-readable output.

### CLI Command Reference

| Area | Common Commands | Description |
| :--- | :--- | :--- |
| **Doctor** | `kubukit doctor [--summary]` | Run read-only system health checks (or print a privacy-sanitized bug-report summary with `--summary`) |
| | `kubukit doctor --fix <action> [--dry-run]` | Run a whitelisted recovery action (`dpkg-configure`, `apt-fix-broken`, `flush-dns-cache`, `wifi-reset`, `audio-restart`, `bluetooth-restart`, `nvidia-sleep-enable`, `waydroid-ufw`, `protonvpn-killswitch-fix`) |
| **Apps** | `kubukit apps list [--source apt\|flatpak\|snap\|appimage] [--search QUERY] [--manual-only]` | List and filter installed applications with sizes |
| | `kubukit apps uninstall <apt\|flatpak\|snap\|appimage> <app_id> [--purge] [--dry-run]` | Preview and safely uninstall an app (blocks essential Kubuntu/Plasma packages; Trash-first for AppImages) |
| | `kubukit apps add-appimage <path> [--name NAME] [--dry-run]` | Copy a verified `.AppImage` to `~/Applications/`, `chmod +x`, and add to Start Menu (`kubukit apps install-fuse2` for optional `libfuse2t64`) |
| | `kubukit apps startup <list\|enable\|disable> [<id>] [--dry-run]` | List or toggle FreeDesktop login apps in `~/.config/autostart/` (essential Plasma daemons protected) |
| | `kubukit apps deep-clean <app_id> [--dry-run]` | Move curated leftover app folders to Trash (`gio trash --`) |
| | `kubukit apps permissions <flatpak\|snap> <app_id> [--grant\|--revoke PERM]` | Inspect or toggle sandbox permissions |
| **Package Sources** | `kubukit apps sources status` | Check Flatpak/Flathub readiness, Office fonts status, and Snap preflight warnings |
| | `kubukit apps sources setup-flatpak [--dry-run]` | Install `flatpak`, `plasma-discover-backend-flatpak`, `kde-config-flatpak`, and Flathub |
| | `kubukit apps sources install-office-fonts [--dry-run]` | Install open-source Office metric-compatible fonts (Carlito/Calibri, Caladea/Cambria, Liberation 2) |
| | `kubukit apps sources remove-snap [--dry-run] [--allow-no-browser]` | Safely remove Snap in dependency order + pin APT (`99-kubukit-nosnap.pref`, preserves `~/snap`) |
| | `kubukit apps sources restore-snap [--dry-run]` | Reverse Snap removal and reinstall `snapd` |
| **Web Browsers** | `kubukit apps browsers status` | Show installed packaging format (APT / Snap / Flatpak) for Firefox, Chrome, Brave, Chromium |
| | `kubukit apps browsers install <firefox\|google-chrome\|brave\|chromium> [--method apt\|flatpak] [--dry-run]` | Install or reinstall official browsers via DEB822 APT repos (`Architectures: amd64`) or Flathub |
| **Safe Cleaner** | `kubukit clean scan [--browser-cache]` | Stage 1 & 2 scan/preview (add `--browser-cache` for Firefox/Chrome/Chromium/Brave across APT/Snap/Flatpak) |
| | `kubukit clean run --all [--browser-cache] [--dry-run]` | Stage 3 execute cleanup (or select specific items with `--id <id>`) |
| **GPU & Media** | `kubukit gpu status` | Show GPUs, active Intel/NVIDIA drivers, VA-API profiles, OBS, and browser GPU acceleration status |
| | `kubukit gpu driver <nouveau\|nvidia-open\|nvidia-proprietary> [--dry-run]` | Switch NVIDIA driver flavor via `ubuntu-drivers` |
| | `kubukit gpu media <intel-modern\|intel-legacy\|nvidia-vaapi\|ubuntu-codecs> [--dry-run]` | Install VA-API drivers or multimedia codecs (`kubuntu-restricted-extras`) |
| | `kubukit gpu browser <firefox\|google-chrome\|chromium\|brave> [--reset] [--dry-run]` | Enable or reset browser hardware video acceleration (with automatic backup) |
| | `kubukit gpu offload <app.desktop> [--nvidia-env] [--reset] [--dry-run]` | Configure or reset Wayland per-app discrete GPU offload |
| | `kubukit gpu mic <status\|enable\|disable> [--channel fl\|fr\|auto] [--hw-gain 28\|50\|keep] [--dry-run]` | Inspect, enable, or revert user-space PipeWire WebRTC Clean Mic DSP (fixes phase inversion, DC offset & noise) |
| **Gaming** | `kubukit gaming status` | Inspect `i386`, `multiverse`, 64/32-bit Vulkan/NVIDIA libs, Steam, Lutris, GameMode, and MangoHud |
| | `kubukit gaming install-steam [--method apt\|flatpak] [--dry-run]` | Install Steam (Native APT `steam-installer` + 32-bit Vulkan/GPU libs, or Flatpak + `steam-devices`) |
| | `kubukit gaming install-lutris [--method flatpak\|apt] [--dry-run]` | Install Lutris (Flatpak from Flathub, or Native APT + `wine32:i386` + `winetricks` + 32-bit Vulkan) |
| | `kubukit gaming install-extras [--dry-run]` | Install GameMode (+ 32-bit libs), MangoHud, and `vulkan-tools` |
| | `kubukit gaming steam-gpu <igpu\|nvidia\|reset> [--dry-run]` | On hybrid Intel/AMD + NVIDIA laptops, keep Steam GUI on iGPU (save battery) or run on NVIDIA / reset |
| **Power** | `kubukit power status` | Inspect thermal profile and Lenovo battery charging state |
| | `kubukit power profile <low-power\|balanced\|performance> [--dry-run]` | Set system performance profile |
| | `kubukit power charging <normal\|conservation\|rapid> [--no-persist] [--dry-run]` | Set Lenovo battery charging mode (with optional boot persistence) |
| | `kubukit power zram <status\|enable\|disable> [--dry-run]` | Inspect, enable, or disable ZRAM memory compression (`systemd-zram-generator`, `zstd`) |
| **DNS** | `kubukit dns status` | Inspect Global Private DNS (DoT) drop-in and active VPN links |
| | `kubukit dns set <automatic\|cloudflare\|quad9\|adguard\|google> [--dry-run]` | Apply or reset Global Private DNS via `systemd-resolved` |
| | `kubukit dns flush [--dry-run]` | Flush `systemd-resolved` DNS cache |
| **Integrations** | `kubukit integrations waydroid <status\|setup\|gpu\|arm-install\|arm-remove\|open-storage\|grant-storage\|start\|stop\|restart\|multi-window\|install-apk\|fix-network>` | Install Waydroid (`--variant gapps\|vanilla`), select GPU (`gpu <auto\|igpu\|dgpu\|software>`), add/remove ARM64+ARM32 translation, open Android internal storage (`/sdcard`) with safe ACL access, control sessions, install APKs, or fix UFW `waydroid0` |
| | `kubukit integrations zerotier <list\|join\|leave\|alias>` | Manage ZeroTier networks and friendly XDG aliases |
| | `kubukit integrations protonvpn <status\|import-wg\|fix-killswitch>` | Import WireGuard `.conf` into KDE NetworkManager or remove stuck `pvpn-*` kill-switch interfaces |
| | `kubukit integrations virt-manager <status\|setup\|fix-network\|fix-groups>` | Inspect VT-x/AMD-V & KVM readiness, install Virt-Manager + libvirt/OVMF/swtpm, fix `virbr0`/UFW, or add user to `libvirt`/`kvm` |
| **Backup** | `kubukit backup snapshots` | Inspect root filesystem (`ext4`/Btrfs) and Timeshift/Snapper readiness |
| | `kubukit backup install-snapshot <timeshift\|snapper> [--dry-run]` | Install Timeshift (`ext4` RSYNC / Btrfs `@`) or Snapper + Btrfs Assistant (Btrfs only) |
| | `kubukit backup export [--output FILE]` | Export installed app list & dotfile metadata to JSON |
| | `kubukit backup inspect <FILE>` | Inspect an exported KubuKit backup bundle |
| **Updates** | `kubukit update [--force] [--install] [--dry-run] [--json]` | Check GitHub Releases or run SHA-256 verified 1-click self-update with automatic temp cleanup |

---

## Security & Architecture

- **No `sudo` / `pkexec` in user interfaces:** Privileged actions communicate exclusively with `org.kubukit.Daemon` over the system D-Bus, validated server-side against strict whitelists, authorized via **PolicyKit** (`org.freedesktop.PolicyKit1`), and recorded in `/var/log/kubukit/audit.jsonl`.
- **Hardware-Safety & Privacy CI Guard:** Automated CI checks (`tests/test_hardware_safety_guard.py`) fail builds if any motherboard/firmware/voltage/raw-disk risk (`i2c`, `smbus`, `gpio`, `ec_sys`, `acpi_call`, `/dev/mem`, `/dev/port`, `msr`, `undervolt`, `ryzenadj`, `flashrom`, `fwupdmgr`, `efivars`, `efibootmgr`, `setpci`, `mkfs`, `fdisk`, `parted`, `/dev/sd*`, `/dev/nvme*`), non-whitelisted `/sys/` path, or personal data/secret leak is ever introduced.
- **Background Upgrade Resilience:** Daemon APT transactions use `-o DPkg::Lock::Timeout=120`, `NEEDRESTART_SUSPEND=1`, and `/etc/needrestart/conf.d/99-kubukit.conf` so concurrent `unattended-upgrades` or `needrestart` hooks never interrupt active operations.
- **Trash-first & Reversible:** User-space cleanup always moves files to Trash (`gio trash --`), browser/desktop overrides create automatic backups before modifying `~/.local/share/applications/` or `user.js`, DNS uses a single drop-in (`/etc/systemd/resolved.conf.d/99-kubukit-dns.conf`), and Snap removal is reversible via `99-kubukit-nosnap.pref` while preserving `~/snap`.
- **Native KDE Breeze UI:** The Qt 6 GUI uses zero hardcoded stylesheets so KDE Breeze Light/Dark themes and Plasma 6 Wayland integration work natively, with automatic live status refresh whenever you switch sidebar pages or sub-tabs.
- **Verified End-to-End:** Backed by **162 automated unit tests** (`pytest` + `ruff`) and a reusable 13-step Kubuntu 26.04 LTS KVM E2E self-test suite ([scripts/vm_self_test.py](scripts/vm_self_test.py)).

## Project Documentation
- [AGENTS.md](AGENTS.md) — Architecture boundaries, English-only app standard, and security guardrails.
- [docs/BLUEPRINT.md](docs/BLUEPRINT.md) — Full system blueprint and v1.0 scope.
- [docs/ROADMAP_TASKS.md](docs/ROADMAP_TASKS.md) — Incremental task checklist from Phase 1 to Release 1.0.
- [docs/VM_TEST_CHECKLIST.md](docs/VM_TEST_CHECKLIST.md) — End-to-end verification checklist for Kubuntu 26.04 LTS.
- Repository: https://github.com/CodeDevB7/kubukit

## Trademark Notice
KubuKit is an independent open-source project and is not affiliated with, endorsed by, or sponsored by KDE e.V., Canonical Ltd. / Ubuntu, Lenovo, NVIDIA Corporation, Valve Corporation, Lutris, Proton AG, ZeroTier, Inc., or Google LLC. All trademarks and product names are the property of their respective owners and are used solely for descriptive compatibility purposes. KubuKit uses its own custom GPL-3.0 application icon (`org.kubukit.app.svg`) alongside standard KDE Breeze UI theme icons and does not bundle third-party brand logos.

## License
Copyright (C) 2026 CodeDevB7

KubuKit is free software licensed under the **GNU General Public License v3.0 or later (GPL-3.0-or-later)**. See [LICENSE](LICENSE) for the full license text.
