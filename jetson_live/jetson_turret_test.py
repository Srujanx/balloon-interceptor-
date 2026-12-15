#!/usr/bin/env python3
"""Jetson-side test for the turret controller (Python 3.6 compatible).

Sends "HB <n>" every 20 ms, plus whatever you type (AIM <pan> <tilt> / FIRE).
Prints every reply from the Pi with a timestamp.
Ctrl+C stops the heartbeat (use it for the fail-safe test).
"""
import threading
import time

import serial

PORT = "/dev/ttyTHS1"
BAUD = 115200

ser = serial.Serial(PORT, BAUD, timeout=0.05)
hb_stop = threading.Event()
lock = threading.Lock()
t0 = time.time()


def stamp():
    return "[%8.3f]" % (time.time() - t0)


def send(line):
    with lock:
        ser.write((line + "\n").encode())


def heartbeat():
    n = 0
    nxt = time.monotonic()
    while not hb_stop.is_set():
        send("HB %d" % n)
        n += 1
        nxt += 0.02
        wait = nxt - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        else:
            nxt = time.monotonic()


def reader():
    buf = b""
    while True:
        buf += ser.read(64)
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            print("%s PI:   %s" % (stamp(), line.decode("ascii", "replace").strip()))


threading.Thread(target=heartbeat, daemon=True).start()
threading.Thread(target=reader, daemon=True).start()

print("Heartbeat running (every 20 ms).")
print("Type:  AIM <pan> <tilt>   or   FIRE      Ctrl+C = stop heartbeat")
try:
    while True:
        cmd = input().strip()
        if cmd:
            send(cmd)
            print("%s SENT: %s" % (stamp(), cmd))
except (KeyboardInterrupt, EOFError):
    hb_stop.set()
    print("\n%s HEARTBEAT STOPPED" % stamp())
    time.sleep(0.5)  # wait to see the Pi's STATE SAFE
