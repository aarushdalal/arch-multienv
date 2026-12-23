#!/usr/bin/env bash
# ==============================================================================
# 25-multienv-wallpaper-sync.sh: Atomic Detached Theme & Wallpaper Sync Hook
# Synchronizes wallpaper, blurred bokeh cache, colors.toml palette, and Plymouth
# LUKS unlock screen. Link into both theme-set.d/ and wallpaper-set.d/.
# ==============================================================================
set -euo pipefail

DEST_DIR="${MULTIENV_CACHE_DIR:-/var/cache/multienv}"
DEST_FILE="$DEST_DIR/background.png"
DEST_BLURRED="$DEST_DIR/background_blurred.png"
DEST_COLORS_JS="$DEST_DIR/ThemeColors.js"
DEST_COLORS_JSON="$DEST_DIR/colors.json"
DEST_LOGO_SVG="$DEST_DIR/brand-logo.svg"
SDDM_DEST="/usr/share/sddm/themes/multienv-selector"
LOGO_TPL="/usr/share/plymouth/themes/multienv-monolith/multienv-logo.svg.tpl"
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/omarchy"
LOG_FILE="${STATE_DIR}/multienv-wallpaper-sync.log"
LOCK_FILE="${XDG_RUNTIME_DIR:-/tmp}/multienv-wallpaper-sync.lock"
SYNC_BIN="/usr/local/bin/multienv-plymouth-sync"

CURRENT_BG=""
if [[ -n "${1:-}" && -f "$1" ]]; then
  CURRENT_BG="$1"
elif [[ -n "${OMARCHY_CURRENT_BACKGROUND:-}" && -f "$OMARCHY_CURRENT_BACKGROUND" ]]; then
  CURRENT_BG="$OMARCHY_CURRENT_BACKGROUND"
elif [[ -f "$STATE_DIR/current/background" ]]; then
  CURRENT_BG="$STATE_DIR/current/background"
fi

COLORS_TOML=""
if [[ -f "$STATE_DIR/current/theme/colors.toml" ]]; then
  COLORS_TOML="$STATE_DIR/current/theme/colors.toml"
elif [[ -n "${1:-}" && -f "${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/themes/$1/colors.toml" ]]; then
  COLORS_TOML="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/themes/$1/colors.toml"
fi

mkdir -p "$(dirname "$LOG_FILE")"

# 1. Atomically sync palette & SVG brand logo synchronously before launching worker
if [[ -n "$COLORS_TOML" && -f "$COLORS_TOML" ]]; then
  python3 - "$COLORS_TOML" "$DEST_COLORS_JS" "$DEST_COLORS_JSON" "$SDDM_DEST/ThemeColors.js" "$LOGO_TPL" "$DEST_LOGO_SVG" <<'PY' 2>>"$LOG_FILE" || true
import json, os, sys, tomllib

toml_path, js_out, json_out, sddm_js, logo_tpl, logo_out = sys.argv[1:7]
with open(toml_path, "rb") as f:
    c = tomllib.load(f)

palette = {
    "mode": c.get("mode", "dark"),
    "accent": c.get("accent", "#38bdf8"),
    "accentHover": c.get("bright_blue", c.get("bright_cyan", "#60a5fa")),
    "foreground": c.get("foreground", c.get("fg", "#f1f5f9")),
    "secondary": c.get("dark_fg", "#94a3b8"),
    "muted": c.get("muted", "#64748b"),
    "background": c.get("background", c.get("bg", "#08090d")),
    "lighterBg": c.get("lighter_bg", "#141824"),
    "cyan": c.get("cyan", "#38bdf8"),
    "blue": c.get("blue", "#60a5fa"),
    "red": c.get("red", "#f87171"),
    "green": c.get("green", "#4ade80"),
    "yellow": c.get("yellow", "#facc15"),
}

def atomic_write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp.{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(content)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)

js_content = f"// Generated from colors.toml\n.pragma library\n\nvar palette = {json.dumps(palette, indent=4)};\n"
for target in (js_out, sddm_js):
    try:
        atomic_write(target, js_content)
    except OSError:
        pass

try:
    atomic_write(json_out, json.dumps(palette, indent=2))
except OSError:
    pass

if os.path.isfile(logo_tpl):
    try:
        with open(logo_tpl, "r", encoding="utf-8") as f:
            svg = f.read().format(FG=palette["foreground"], ACCENT=palette["accent"])
        atomic_write(logo_out, svg)
    except OSError:
        pass
PY
fi

# 2. Detached background worker (setsid -f) so hook exits never kill magick or rebuilds
WORKER_SCRIPT=$(cat <<'EOF'
set -euo pipefail
CURRENT_BG="$1"
DEST_DIR="$2"
DEST_FILE="$3"
DEST_BLURRED="$4"
SYNC_BIN="$5"
LOG_FILE="$6"
LOCK_FILE="$7"

exec 9>"$LOCK_FILE"
flock -w 60 9

echo "[$(date -Iseconds)] multienv sync start (bg=${CURRENT_BG:-none})"

if [[ -n "$CURRENT_BG" && -f "$CURRENT_BG" && -d "$DEST_DIR" ]]; then
  REAL_SRC="$(readlink -f "$CURRENT_BG" 2>/dev/null || echo "$CURRENT_BG")"
  REAL_DST="$(readlink -f "$DEST_FILE" 2>/dev/null || echo "$DEST_FILE")"
  if [[ "$REAL_SRC" != "$REAL_DST" ]]; then
    tmp_bg="${DEST_FILE}.tmp.$$"
    cp -L "$CURRENT_BG" "$tmp_bg"
    chmod 644 "$tmp_bg"
    mv -f "$tmp_bg" "$DEST_FILE"
  fi

  if command -v magick >/dev/null 2>&1; then
    tmp_blur="${DEST_BLURRED}.tmp.$$"
    magick "$DEST_FILE" -resize 1920x1080^ -gravity center -extent 1920x1080 -blur 0x20 "$tmp_blur"
    chmod 644 "$tmp_blur"
    mv -f "$tmp_blur" "$DEST_BLURRED"
  fi
fi

if [[ -x "$SYNC_BIN" ]]; then
  if command -v notify-send >/dev/null 2>&1; then
    notify-send -a "MultiEnv Sync" -h string:x-canonical-private-synchronous:boot-sync \
      -u low "Syncing Boot and Login Screens" "Updating SDDM greeter and LUKS unlock backgrounds..." || true
  fi

  if sudo -n "$SYNC_BIN"; then
    echo "[$(date -Iseconds)] multienv-plymouth-sync ok"
    if command -v notify-send >/dev/null 2>&1; then
      notify-send -a "MultiEnv Sync" -h string:x-canonical-private-synchronous:boot-sync \
        -u low "Sync Complete" "Encrypted disk unlock and login greeter updated with active theme." || true
    fi
  else
    rc=$?
    echo "[$(date -Iseconds)] multienv-plymouth-sync failed (rc=$rc)"
    if command -v notify-send >/dev/null 2>&1; then
      notify-send -a "MultiEnv Sync" -h string:x-canonical-private-synchronous:boot-sync \
        -u normal "Boot Sync Failed" "Check $LOG_FILE for details." || true
    fi
  fi
fi
EOF
)

if command -v setsid >/dev/null 2>&1; then
  setsid -f bash -c "$WORKER_SCRIPT" _ \
    "$CURRENT_BG" "$DEST_DIR" "$DEST_FILE" "$DEST_BLURRED" "$SYNC_BIN" "$LOG_FILE" "$LOCK_FILE" \
    </dev/null >>"$LOG_FILE" 2>&1
else
  nohup bash -c "$WORKER_SCRIPT" _ \
    "$CURRENT_BG" "$DEST_DIR" "$DEST_FILE" "$DEST_BLURRED" "$SYNC_BIN" "$LOG_FILE" "$LOCK_FILE" \
    </dev/null >>"$LOG_FILE" 2>&1 &
fi
