# SolarMesh

MeshCore-based solar-powered repeater for ESP32-C3 SuperMini and EBYTE E22P-868M30S (SX1262), with INA3221 energy monitoring and local management over USB, Wi-Fi and BLE.

## Development status

Experimental firmware. Solar v6.1 addressed interrupted OTA uploads; subsequent USB recovery and Wi-Fi v6.2 changes addressed access during an RF initialization failure. RF is currently not confirmed working: the device reports `radio init failed: -707`. Do not deploy the current revision as a verified release.

## Build baseline

- Upstream MeshCore: https://github.com/meshcore-dev/MeshCore/tree/0ec908371c9e3e6c9244edff323990cfcf794a88
- Target: `SQ6RT_C3_E22P`, PlatformIO espressif32 6.11.0, Arduino-ESP32 2.0.17, RadioLib 7.8.1.
- Application image size limit: 1,310,720 bytes (verify against actual device partition table before flashing).
- Preserve NVS, SPIFFS, device identity and existing radio settings. Do not erase flash for routine upgrades.

## Security

Do not commit device bootstrap keys, admin passwords, Wi-Fi credentials, private identity keys, flash backups or personalized firmware binaries. Rotate existing exposed credentials.

## Source import

The complete source snapshot is pending import; this initial commit documents the project and known failure. No successful new build or hardware test is claimed.
