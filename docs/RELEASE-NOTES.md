# arch-multienv 1.5.3

### `systemd-boot` LUKS Sync, Atomic Detached Wallpaper Sync & Post-Update Guards

Release `1.5.3` rolls up the `systemd-boot` / `omarchy-boot-rebuild` fix (`v1.5.2`), the refreshed `boot-unlock-preview.png` showcase image, and new atomic detached theme/wallpaper sync + post-update guard hooks so neither SDDM nor early-boot LUKS unlock screens get stuck on stale backgrounds or reset during OS updates.

### Highlights
- **Atomic Detached Sync Hook (`plymouth/multienv-monolith/25-multienv-wallpaper-sync.sh`)**:
  - Writes `ThemeColors.js`, `colors.json`, `brand-logo.svg`, `background.png`, and `background_blurred.png` atomically (`.tmp` + `mv -f`).
  - Runs ImageMagick blur + `multienv-plymouth-sync` inside a detached `setsid -f` worker with logging (`multienv-wallpaper-sync.log`) so hook exits never kill `magick` or leave `background_blurred.png` stale.
  - Reports `"Boot Sync Failed"` instead of silently failing when an initramfs rebuild returns non-zero.
  - Compatible with both `theme-set.d/` and `wallpaper-set.d/`.
- **Post-Update Invariant Guard (`plymouth/multienv-monolith/25-multienv-post-update-guard.sh`)**:
  - Re-checks `zz-multienv-plymouth.conf`, `85-multienv-login-restore.hook`, `99-zz-multienv-wayland.conf`, `Theme=multienv-monolith`, and `sddm.service` vs `greetd.service` after OS updates.
- **Boot-Backend Aware Rebuilds (`bin/multienv-plymouth-sync`, `v1.5.2`+)**:
  - Pins `PATH`, uses atomic temp writes, prefers `omarchy-boot-rebuild` (`systemd-boot` + Secure Boot verification & publishing), falls back to `limine-mkinitcpio`, guards `mkinitcpio -P` on `/etc/mkinitcpio.d/*.preset`, and fails loudly if no builder exists.
- **Expanded Pacman Hook Triggers (`85-multienv-login-restore.hook`)**:
  - Adds `omarchy-boot-systemd` and `systemd-boot-omarchy-signed` triggers alongside `omarchy`, `omarchy-settings`, `plymouth`, `sddm`, `linux*`, and `mkinitcpio`.
- **Refreshed Preview Render**:
  - Includes the updated crisp `assets/showcase/boot-unlock-preview.png` showcase image.
