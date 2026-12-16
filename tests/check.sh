#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmpdir="$(mktemp -d)"
trap 'rm -f "$tmpdir/energy"; rmdir "$tmpdir"' EXIT
bash -n Archiwum-Mac.command
python tests/archive.py
python tests/adverts.py
python tests/mqtt.py
bash -n Wgraj-USB.command
bash Wgraj-USB.command --check
g++ -std=c++11 -I variants/sq6rt tests/energy.cpp -o "$tmpdir/energy"
"$tmpdir/energy"
for suite in radio profile mesh roof services ota test_usb
do
  python "tests/${suite}.py"
done
node tests/panel.cjs firmware/SolarMesh-6.6-rc6-app.bin
node tests/statistics.cjs
node tests/features.cjs
node tests/wifi.cjs
python tests/mdns.py
node tests/login.cjs
