# arch-multienv 1.5.2

### `systemd-boot` / `omarchy-boot-rebuild` Initramfs Sync Fix

Release `1.5.2` fixes theme-synced Plymouth LUKS unlock screens getting stuck on the previous boot image after Omarchy migrated from Limine to `systemd-boot` (`omarchy-boot-systemd`).

### Highlights
- **Boot-Backend Aware Rebuilds (`bin/multienv-plymouth-sync`)**:
  - Uses `omarchy-boot-rebuild` first (supporting `systemd-boot` + Secure Boot verification & publishing as well as Limine), falls back to `limine-mkinitcpio`, and only invokes `mkinitcpio -P` when `/etc/mkinitcpio.d/*.preset` exists.
  - Exits non-zero instead of succeeding silently when no supported builder is present.
- **Expanded Pacman Hook Triggers (`85-multienv-login-restore.hook`)**:
  - Triggers on `omarchy-boot-systemd` and `systemd-boot-omarchy-signed` upgrades in addition to `omarchy`, `omarchy-settings`, `plymouth`, `sddm`, `linux*`, and `mkinitcpio`.
