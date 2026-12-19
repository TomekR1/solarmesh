#!/usr/bin/env bash
# Host and simulation suites. None of these prove behaviour of the real node.
set -uo pipefail
cd "$(dirname "$0")/.."
bad=0
run(){ echo "== $*"; "$@" || { echo "FAILED: $*"; bad=1; }; }
for t in services ota roles home roof meter txlimit clockstep radio mdns profile adverts mesh prefs network mqtt archive; do run python3 "tests/$t.py"; done
for t in energy stations vault webout flight batttemp; do run g++ -std=c++11 -Ivariants/sq6rt "tests/$t.cpp" -o "/tmp/sq-$t" && run "/tmp/sq-$t"; done
for t in relogin phone_login txauto console roles login_small panel_small stations loss outage wifi features statistics flight batttemp; do run node "tests/$t.cjs"; done
run python3 ota_mac.py --pack .pio/build/SQ6RT_C3_E22P/firmware.bin SolarMesh-rc23-OTA.command
run python3 tests/mac_ota.py SolarMesh-rc23-OTA.command
run python3 pack_usb.py .pio/build/SQ6RT_C3_E22P/firmware.bin .pio/build/SQ6RT_C3_E22P/partitions.bin SolarMesh-rc23-USB.command
run bash SolarMesh-rc23-USB.command --check
mkdir -p firmware && cp .pio/build/SQ6RT_C3_E22P/partitions.bin firmware/ && cp .pio/build/SQ6RT_C3_E22P/firmware.bin firmware/SolarMesh-6.6-rc23-app.bin
for f in firmware/partitions.bin firmware/SolarMesh-6.6-rc23-app.bin; do sha256sum "$f" > "$f.sha256"; done
run python3 tests/test_usb.py
exit $bad
