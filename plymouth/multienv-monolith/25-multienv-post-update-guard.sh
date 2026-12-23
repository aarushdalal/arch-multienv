#!/usr/bin/env bash
# Re-verify opted-in MultiEnv Plymouth LUKS & SDDM Wayland guards after OS updates.
set -euo pipefail

SYNC_BIN="/usr/local/bin/multienv-plymouth-sync"
[[ -x "$SYNC_BIN" ]] || exit 0

needs_restore=0
[[ -f /etc/mkinitcpio.conf.d/zz-multienv-plymouth.conf ]] || needs_restore=1
[[ -f /etc/pacman.d/hooks/85-multienv-login-restore.hook ]] || needs_restore=1
[[ -f /etc/sddm.conf.d/99-zz-multienv-wayland.conf ]] || needs_restore=1
grep -q '^Theme=multienv-monolith$' /etc/plymouth/plymouthd.conf 2>/dev/null || needs_restore=1
if command -v systemctl >/dev/null 2>&1; then
  systemctl is-enabled --quiet greetd.service 2>/dev/null && needs_restore=1
  systemctl is-enabled --quiet sddm.service 2>/dev/null || needs_restore=1
fi

if (( needs_restore == 1 )); then
  if ! sudo -n "$SYNC_BIN" --restore-guards >/dev/null 2>&1; then
    echo "Run 'sudo $SYNC_BIN --restore-guards' to re-apply MultiEnv boot/login guards." >&2
    if command -v notify-send >/dev/null 2>&1; then
      notify-send -a "MultiEnv Sync" -u normal \
        "Boot Unlock Needs Restore" \
        "Run: sudo $SYNC_BIN --restore-guards" || true
    fi
  fi
fi
