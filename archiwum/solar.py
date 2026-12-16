"""One local SolarMesh MQTT topic, one SQLite database. Python 3.9+."""
import argparse
import csv
import ipaddress
import json
import os
import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Europe/Warsaw")
TOPIC = "sq6rt/solar/state"
FIELDS = ("pvWh", "loadWh", "inWh", "outWh")


def reading(payload):
    if len(payload) > 1024:
        raise ValueError("rozmiar")
    p = json.loads(payload)
    if not isinstance(p, dict) or type(p.get("valid")) is not bool:
        raise ValueError("format")
    for key in ("epoch", "uptime", "measured_ms", "fault", "shunts_confirmed"):
        if type(p.get(key)) is not int or not 0 <= p[key] < 2**53:
            raise ValueError(key)
    if not p["epoch"] or p["measured_ms"] > p["uptime"] * 1000 + 3000:
        raise ValueError("licznik")
    if p["valid"]:
        for key in (*FIELDS, "low"):
            if type(p.get(key)) not in (int, float) or not abs(p[key]) < 1e10:
                raise ValueError(key)
        if min(p["inWh"], p["outWh"]) < 0:
            raise ValueError("akumulator")
    return p


class Archive:
    def __init__(self, path):
        self.path = Path(path)
        self.path.mkdir(exist_ok=True, parents=True)
        self.db = sqlite3.connect(self.path / "solar.sqlite")
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS last (id INTEGER PRIMARY KEY, ts REAL, value TEXT);
          CREATE TABLE IF NOT EXISTS day (date TEXT PRIMARY KEY, ms INTEGER, pv REAL,
              load REAL, charge REAL, discharge REAL);
        """)
        self.status = None

    def accept(self, payload, ts, retained=False):
        if retained:
            return None
        p = reading(payload)
        now = datetime.fromtimestamp(ts, ZONE)
        date = now.date()
        start = (date - timedelta(days=364)).isoformat()
        with self.db:
            row = self.db.execute("SELECT ts,value FROM last WHERE id=1").fetchone()
            status = []
            if p["fault"]:
                status.append("Awaria radia")
            if not p["valid"]:
                status.append("Brak pomiaru INA3221")
            elif p["low"]:
                status.append("Niskie napięcie")
            if not p["shunts_confirmed"]:
                status.append("Potwierdź boczniki")
            if row:
                prev_ts, raw = row
                q = json.loads(raw)
                dt = p["uptime"] - q["uptime"]
                same = p["epoch"] == q["epoch"]
                if ts <= prev_ts or (same and dt <= 0):
                    return None
                if (same and abs(ts - prev_ts - dt) <= 5 and
                        datetime.fromtimestamp(prev_ts, ZONE).date() == date and
                        all(x["valid"] and x["shunts_confirmed"] for x in (p, q))):
                    ms = p["measured_ms"] - q["measured_ms"]
                    delta = [p[k] - q[k] for k in FIELDS]
                    if (0 < ms <= dt * 1000 + 3500 and min(delta[2:]) >= 0 and
                            all(abs(v) <= ms / 3600 + .001 for v in delta)):
                        self.db.execute("""INSERT INTO day VALUES(?,?,?,?,?,?)
                            ON CONFLICT(date) DO UPDATE SET ms=ms+excluded.ms,
                            pv=pv+excluded.pv,load=load+excluded.load,
                            charge=charge+excluded.charge,discharge=discharge+excluded.discharge""",
                            (date.isoformat(), ms, *delta))
            self.db.execute("INSERT OR REPLACE INTO last VALUES (1,?,?)", (ts, json.dumps(p)))
            self.db.execute("DELETE FROM day WHERE date < ?", (start,))
        state = " · ".join(status) or "Odbieram dane"
        if self.status != state:
            self.status = state
            print(now.isoformat(timespec="seconds"), state, flush=True)
        return date

    def export(self, date):
        rows = [[d, ms, *(round(v, 5) for v in wh)] for d, ms, *wh in
                self.db.execute("SELECT * FROM day ORDER BY date")]
        for ext in ("json", "csv"):
            target = self.path / ("historia." + ext)
            tmp = target.with_suffix("." + ext + ".tmp")
            with tmp.open("w", encoding="utf-8", newline="") as f:
                if ext == "json":
                    json.dump(dict(version=1, end=date.isoformat(), days=rows), f)
                else:
                    writer = csv.writer(f)
                    writer.writerow(["date_PL", "measured_ms", *FIELDS])
                    writer.writerows(rows)
            tmp.replace(target)


def run():
    import paho.mqtt.client as mqtt
    parser = argparse.ArgumentParser(description="Archiwum energii SolarMesh")
    parser.add_argument("broker", type=ipaddress.IPv4Address)
    parser.add_argument("--folder", type=Path, default=Path.home() / "Documents" / "SolarMesh-Archiwum")
    args = parser.parse_args()
    os.umask(0o077)
    store = Archive(args.folder)
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    def connected(c, data, flags, reason, properties):
        if reason.is_failure:
            print("Broker odrzucił połączenie", reason, flush=True)
        else:
            c.subscribe(TOPIC)

    def subscribed(c, data, mid, reasons, properties):
        if not reasons or reasons[0].is_failure:
            print("Broker odrzucił subskrypcję", flush=True)
        else:
            print("Oczekiwanie na świeży raport", TOPIC, flush=True)

    def receive(c, data, msg):
        try:
            date = store.accept(msg.payload, time.time(), msg.retain)
            if date:
                store.export(date)
        except (ValueError, RecursionError, OverflowError) as err:
            print("Pominięto niezgodny raport", str(err)[:100], flush=True)
        except (sqlite3.Error, OSError) as err:
            print("Błąd zapisu archiwum", err, flush=True)

    client.on_connect = connected
    client.on_subscribe = subscribed
    client.on_message = receive
    client.on_connect_fail = lambda c, u: print("Brak łączności z brokerem. Ponawiam.", flush=True)
    client.reconnect_delay_set(2, 60)
    print("Folder archiwum", store.path, flush=True)
    try:
        client.connect_async(str(args.broker), port=1883, keepalive=60)
        client.loop_forever(retry_first_connection=True)
    except KeyboardInterrupt:
        print("Zatrzymano archiwizację")
    finally:
        client.disconnect()
        store.db.close()


if __name__ == "__main__":
    run()
