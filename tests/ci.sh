#!/usr/bin/env bash
# Host and simulation suites. None of these prove behaviour of the real node.
set -uo pipefail
cd "$(dirname "$0")/.."
bad=0
run(){ echo "== $*"; "$@" || { echo "FAILED: $*"; bad=1; }; }
for t in services ota roles home roof meter radio mdns profile adverts mesh prefs network mqtt archive; do run python3 "tests/$t.py"; done
for t in energy stations vault; do run g++ -std=c++11 -Ivariants/sq6rt "tests/$t.cpp" -o "/tmp/sq-$t" && run "/tmp/sq-$t"; done
for t in relogin console roles login_small panel_small stations loss outage wifi features statistics; do run node "tests/$t.cjs"; done
run python3 ota_mac.py --pack .pio/build/SQ6RT_C3_E22P/firmware.bin SolarMesh-rc12-OTA.command
run python3 tests/mac_ota.py SolarMesh-rc12-OTA.command
exit $bad
