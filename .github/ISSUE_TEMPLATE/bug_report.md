---
name: Bug report
about: Report a bug or unexpected behavior in KubuKit on Kubuntu (KDE Plasma 6)
title: "[Bug]: "
labels: bug
assignees: ""
---

> [!IMPORTANT]
> **Kubuntu-Only Support (KDE Plasma 6):**
> Bug reports are accepted **only for Kubuntu (KDE Plasma 6 / Wayland-first)**. Standard Ubuntu (GNOME) and other Linux distributions (Debian, KDE neon, Linux Mint, Pop!_OS, Fedora, Arch-based distros, etc.) are untested and unsupported.

## Describe the Bug
A clear and concise description of what went wrong.

## Steps to Reproduce
1. Open KubuKit (`kubukit-gui` or CLI command `kubukit ...`)
2. Click / run '...'
3. Observe error: '...'

## Expected Behavior
What you expected to happen instead.

## System Information
Please run the commands below in Konsole / terminal and paste the output here:

- **Kubuntu version** (e.g., Kubuntu 24.04 / 26.04 — run `lsb_release -a`):
  ```text
  (paste output here)
  ```
- **KDE Plasma version & desktop session** (`echo "$XDG_SESSION_TYPE" && plasmashell --version`):
  ```text
  (paste output here)
  ```
- **Laptop / Desktop model & GPU** (`cat /sys/devices/virtual/dmi/id/product_name && lspci -nnk | grep -A2 -iE 'vga|3d'`):
  ```text
  (paste output here)
  ```
- **KubuKit version** (`kubukit --version` or `dpkg -l kubukit`):
  ```text
  (paste output here)
  ```

## `kubukit doctor` Output
```text
(paste output of `kubukit doctor` here)
```

## Additional Diagnostic Output (Optional)
If related to GPU, Gaming, Package Sources, Waydroid, or Virt-Manager, please include `kubukit gpu status`, `kubukit gaming status`, `kubukit apps sources status`, `kubukit integrations waydroid status`, or `kubukit integrations virt-manager status`:
```text
(paste output here if relevant)
```

## Screenshots / Logs
If applicable, attach screenshots or recent daemon logs (`journalctl -u kubukit-daemon.service -n 50 --no-pager`).
