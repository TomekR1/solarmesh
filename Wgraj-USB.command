#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
if command -v pio >/dev/null 2>&1; then
  PIO="$(command -v pio)"
elif [ -x "$HOME/.platformio/penv/bin/pio" ]; then
  PIO="$HOME/.platformio/penv/bin/pio"
else
  PIO="$(find "$HOME/Documents/Codex/2026-12-14/new-chat" -type f -path '*/bin/pio' -print -quit 2>/dev/null || true)"
fi
if [ -z "${PIO:-}" ]; then
  echo 'Nie znaleziono PlatformIO. Nie zapisano niczego w ESP32.'; exit 1
fi
PY="$(dirname "$PIO")/python"
if [ ! -x "$PY" ]; then PY="$(command -v python3)"; fi
CORE="${PLATFORMIO_CORE_DIR:-$HOME/.platformio}"
export ESPTOOL_PATH="$CORE/packages/tool-esptoolpy/esptool.py"
if [ ! -f "$ESPTOOL_PATH" ]; then
  export ESPTOOL_PATH="$(find "$CORE/packages" -path '*/tool-esptoolpy*/esptool.py' -type f -print -quit 2>/dev/null || true)"
fi
printf '\nKompilacja Solar v6.2 (USB)\n'
"$PY" generate-access.py
"$PY" makepanel.py
"$PIO" run -e SQ6RT_C3_E22P
if [ ! -f "$ESPTOOL_PATH" ]; then
  export ESPTOOL_PATH="$CORE/packages/tool-esptoolpy/esptool.py"
fi
"$PY" flash_usb.py
