#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
unset ESPTOOL_PATH
TOOL="${SOLAR_TOOL:-flash_usb.py}"
CORE="${PLATFORMIO_CORE_DIR:-$HOME/.platformio}"
for PY in "$CORE/penv/bin/python" "$HOME/esptool-venv/bin/python" "$(command -v python3 || true)" "$PWD/.venv/bin/python"; do
  [ -x "$PY" ] || continue
  if [ "$#" -eq 1 ] && [ "$1" = "--check" ]; then
    exec "$PY" "$TOOL" --check
  fi
  if "$PY" -m esptool version >/dev/null 2>&1; then
    exec "$PY" "$TOOL" "$@"
  fi
  for tool in "$CORE"/packages/tool-esptoolpy*/esptool.py; do
    if [ -f "$tool" ] && "$PY" "$tool" version >/dev/null 2>&1; then
      export ESPTOOL_PATH="$tool"
      exec "$PY" "$TOOL" "$@"
    fi
  done
done
if command -v esptool >/dev/null 2>&1 && command -v python3 >/dev/null 2>&1 && python3 -c 'import serial' 2>/dev/null; then
  export ESPTOOL_PATH="$(command -v esptool)"
  if python3 "$ESPTOOL_PATH" version >/dev/null 2>&1; then exec python3 "$TOOL" "$@"; fi
fi
echo 'Brak działającego esptool. Zainstalować esptool 4.8.1 w lokalnym katalogu .venv? [tak/N]'
read -r answer
[ "$answer" = tak ] || exit 1
python3 -m venv .venv
.venv/bin/python -m pip install 'esptool==4.8.1'
exec .venv/bin/python "$TOOL" "$@"
