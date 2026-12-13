# arch-multienv 1.5.1

### Adaptive Greeter HiDPI Scaling, Greeter Motion States & OS-Update Resilience Guards

Release `1.5.1` keeps the SDDM greeter crisp and properly scaled across both Wayland HiDPI and X11 displays, completes `MotionPreset` / `MotionIntensity` / exit-transition state propagation, and adds opt-in Wayland + pre-initramfs `pacman` hook guards (`--wayland-greeter`, `--protect-updates`) so upstream OS updates stop overwriting SDDM or resetting early-boot LUKS unlock screens.

### Highlights
- **Opt-In Wayland HiDPI Greeter (`--wayland-greeter`)**:
  - Installs `/usr/local/share/multienv/sddm-hyprland.lua` and `/etc/sddm.conf.d/99-zz-multienv-wayland.conf` with `EnableHiDPI=true` and `QT_WAYLAND_SHELL_INTEGRATION=layer-shell`.
- **Pre-Initramfs `pacman` & `mkinitcpio` Guards (`--protect-updates`)**:
  - Installs `/etc/mkinitcpio.conf.d/zz-multienv-plymouth.conf` and `/etc/pacman.d/hooks/85-multienv-login-restore.hook` (running `multienv-plymouth-sync --no-initramfs --restore-guards` before `90-mkinitcpio-install.hook` / `91-*` hooks) so upstream `omarchy-settings`, kernel, or SDDM upgrades cannot reset early-boot LUKS Plymouth screens or switch `sddm.service` away.
- **Adaptive Scaling & Exit Motion (`SecurePanel.qml`, `Main.qml`)**:
  - Computes `uiScale` using `Screen.devicePixelRatio` via `px(v)` across cards, typography, controls, and frosted glass surfaces, paired with `MotionPreset` / `MotionIntensity` / `exiting` transition choreography.
- **Verified**:
  - Full `tests/run_all_tests.sh`, `tests/test_refinement.py`, `tools/release_privacy_check.py`, `GreeterTests.qml`, and `qmltestrunner` suites pass cleanly.
