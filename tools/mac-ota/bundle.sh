set -eu
app="../../outputs/SolarMesh OTA.app"
c="$app/Contents"
mkdir -p "$c/MacOS" "$c/Resources"
cp Info.plist "$c/"
cp SolarOTA "$c/MacOS/"
cp worker.py ../six/ota_mac.py ../six/.pio/build/SQ6RT_C3_E22P/firmware.bin "$c/Resources/"
codesign --force --sign - "$app"
codesign --verify --strict --verbose=2 "$app"
