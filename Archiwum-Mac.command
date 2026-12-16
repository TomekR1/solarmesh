#!/bin/bash
set -eu
cd "$(dirname "$0")"
python3 -c 'import sys; sys.exit(sys.version_info<(3,9))' || { echo "Potrzebny Python 3.9 lub nowszy"; exit 1; }
if [ ! -x .venv-archive/bin/python ]; then python3 -m venv .venv-archive; fi
py=.venv-archive/bin/python
"$py" -c 'import paho.mqtt.client as mqtt; assert mqtt.CallbackAPIVersion.VERSION2' 2>/dev/null || "$py" -m pip install paho-mqtt==2.1.0
if [ "$#" -eq 0 ]; then
  read -r -p "Adres IPv4 lokalnego brokera MQTT > " broker
  set -- "$broker"
fi
exec "$py" archiwum/solar.py "$@"
