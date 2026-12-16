"""End-to-end Paho subscriber on loopback with a small MQTT 3.1.1 fixture."""
import json
import socket
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

topic = b"sq6rt/solar/state"


def packet(conn):
    f = conn.makefile("rb", buffering=0)
    header = f.read(1)[0]
    length = 0
    for i in range(4):
        b = f.read(1)[0]
        length |= (b & 127) << (7*i)
        if b < 128:
            break
    data = b""
    while len(data) < length:
        chunk = f.read(length - len(data))
        assert chunk
        data += chunk
    f.close()
    return header, data


def publish(conn, t, retained=False):
    data = json.dumps(dict(valid=True, epoch=1, uptime=t, measured_ms=t*1000,
                      pvWh=t*.001, loadWh=t*.0002, inWh=0, outWh=0,
                      shunts_confirmed=1, low=0, fault=0)).encode()
    body = struct.pack(">H",len(topic)) + topic + data
    assert 128 <= len(body) < 16384
    conn.sendall(bytes([0x30+retained, 128+len(body)%128, len(body)//128])+body)


with socket.socket() as server, tempfile.TemporaryDirectory() as folder:
    server.bind(("127.0.0.1",0))
    server.listen(1)
    server.settimeout(8)
    port = server.getsockname()[1]
    run = f"""
import paho.mqtt.client as m
from archiwum.solar import run
original=m.Client.connect_async
m.Client.connect_async=lambda self,host,port,keepalive: original(self,host,{port},keepalive)
run()
"""
    proc = subprocess.Popen([sys.executable,"-c",run,"127.0.0.1","--folder",folder])
    try:
        conn,_ = server.accept()
        with conn:
            conn.settimeout(5)
            assert packet(conn)[0]==0x10
            conn.sendall(bytes([32,2,0,0]))
            header, data = packet(conn)
            assert header==0x82 and data[4:-1]==topic
            conn.sendall(bytes([0x90,3])+data[:2]+bytes([0]))
            publish(conn,10,True)
            publish(conn,11)
            publish(conn,12)
            path = Path(folder)/"historia.json"
            for _ in range(100):
                if path.exists() and json.loads(path.read_bytes())["days"]:
                    break
                time.sleep(.025)
            assert json.loads(path.read_bytes())["days"][0][1:]==[1000,.001,.0002,0,0]
    finally:
        proc.terminate()
        proc.wait(timeout=3)
print("PASS: Paho MQTT subscriber, local loopback broker fixture, retained replay excluded and JSON exported")
