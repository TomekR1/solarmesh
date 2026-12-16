"""Replayed, missing and out-of-order reports. No connection to a station."""
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import json
import sys
import csv
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from archiwum.solar import Archive, ZONE


def report(sec, epoch=1, **fields):
    d = dict(valid=True, epoch=epoch, uptime=sec, measured_ms=sec*1000,
             pvWh=sec/1800, loadWh=sec/3600, inWh=sec/3600, outWh=0,
             shunts_confirmed=1, low=0, fault=0)
    d.update(fields)
    return json.dumps(d).encode()


with tempfile.TemporaryDirectory() as folder:
    a = Archive(folder)
    t = datetime(2025, 1, 1, 10, tzinfo=ZONE)
    ts = t.timestamp()
    assert a.accept(report(9), ts, True) is None
    a.accept(report(10), ts)
    a.accept(report(70), ts+60)
    assert a.accept(report(70), ts+61) is None
    assert a.accept(report(9), ts+62) is None
    a.db.close()
    a = Archive(folder)
    date = a.accept(report(3610), ts+3600)
    a.export(date)
    file = Path(folder) / "historia.json"
    assert json.loads(file.read_bytes())["days"] == [["2025-01-01",3600000,2,1,1,0]]
    a.accept(report(1,2), ts+3660)
    a.accept(report(61,2,valid=False), ts+3720)
    a.accept(report(121,2,shunts_confirmed=0), ts+3780)
    a.accept(report(181,2), ts+3840)
    a.accept(report(241,2,measured_ms=190000), ts+3900)
    a.accept(report(301,2), ts+3960) # jumping measurement clock
    a.accept(report(361,2), ts+5000) # jumping wall clock
    a.accept(report(421,2,inWh=0), ts+5060) # counter reset
    assert a.db.execute("SELECT ms FROM day").fetchone()[0] == 3609000
    for i in range(1,368):
        clock = (t + timedelta(days=i)).timestamp()
        sec = int(clock-ts)
        a.accept(report(sec,3),clock)
        date = a.accept(report(sec+60,3),clock+60)
    a.export(date)
    data = json.loads(file.read_bytes())
    assert len(data["days"])==365 and data["days"][0][0]=="2025-01-04"
    assert all(r[1]==60000 for r in data["days"])
    assert file.stat().st_size < 100000
    with file.with_suffix(".csv").open() as f:
        assert len(list(csv.reader(f)))==366
    a.db.close()
print("PASS: MQTT archive, 368 calendar days, DST, outages, restart, duplicate, retained and invalid reports, shunt change, JSON and CSV")
