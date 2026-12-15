#!/usr/bin/env python3
"""Turret safety controller (runs on the Pi).

Only this program moves or fires the turret.

States:
  SAFE  - start-up default. Turret centred, rev released, fire at rest.
          AIM and FIRE are refused with "ERR safe".
  ARMED - only while the key switch is ON *and* a heartbeat arrived in the
          last heartbeat_timeout_ms (manual mode: a key was pressed in the
          last manual_keepalive_s).
v3 (Dec 14) — rev only when needed, to save the blaster batteries:
  * ARMED no longer holds the rev. "REV ON" presses it (auto-off after rev_hold_s
    unless sent again); "REV OFF" lets go.
  * FIRE: if the rev has spun for spinup_s, pull at once; otherwise press the rev,
    wait spinup_s, then pull. After the trigger is released the rev lets go.

Messages from the Jetson (one per line):  HB <n> | AIM <pan> <tilt> | FIRE | REV ON | REV OFF
Replies: OK | ERR <reason> | STATE <name>

Usage:
  python3 turret_ctrl.py            # normal mode, listens on the serial port
  python3 turret_ctrl.py --manual   # keyboard mode over SSH, for building/testing
"""
import argparse
import csv
import json
import os
import select
import signal
import sys
import termios
import time
import tty

from adafruit_servokit import ServoKit
from gpiozero import Button

HERE = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.expanduser("~/turret_log.csv")


class Log:
    """Appends one row per event to ~/turret_log.csv."""

    def __init__(self, path):
        new = not os.path.exists(path)
        self.f = open(path, "a", newline="")
        self.w = csv.writer(self.f)
        if new:
            self.w.writerow(["time", "event", "detail"])

    def __call__(self, event, detail=""):
        self.w.writerow(["%.3f" % time.time(), event, detail])
        self.f.flush()


class Turret:
    """Thin wrapper over the PCA9685 servo channels."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.ch = cfg["channels"]
        self.kit = ServoKit(channels=16)
        lo, hi = cfg["pulse_us"]
        for c in self.ch.values():
            self.kit.servo[c].set_pulse_width_range(lo, hi)
        self.pan = cfg["centre"]["pan"]
        self.tilt = cfg["centre"]["tilt"]

    def set(self, name, angle):
        self.kit.servo[self.ch[name]].angle = max(0.0, min(180.0, float(angle)))

    def in_zone(self, pan, tilt):
        z = self.cfg["zone"]
        return z["pan_min"] <= pan <= z["pan_max"] and z["tilt_min"] <= tilt <= z["tilt_max"]

    def aim(self, pan, tilt):
        self.pan, self.tilt = pan, tilt
        self.set("pan", pan)
        self.set("tilt", tilt)

    def safe_pose(self):
        self.set("fire", self.cfg["fire"]["rest"])
        self.set("rev", self.cfg["rev"]["off"])
        self.aim(self.cfg["centre"]["pan"], self.cfg["centre"]["tilt"])


class Controller:
    def __init__(self, cfg, manual):
        self.cfg = cfg
        self.manual = manual
        self.t = Turret(cfg)
        self.key = Button(cfg["key_gpio"], pull_up=True)  # pressed = contacts closed = ARMED position
        self.log = Log(LOG_PATH)
        self.state = None
        self.last_alive = None  # monotonic time of last heartbeat (or keypress in manual mode)
        self.aim_ok = False     # last AIM was accepted (inside the zone)
        self.last_fire = -1e9
        self.release_at = None  # when to let go of the fire trigger
        self.pull_at = None     # when to pull the trigger (after spin-up)
        self.rev_on = False
        self.rev_since = None   # when the rev was pressed
        self.rev_until = None   # when to let go of the rev
        self.bad_lines = 0
        self.buf = b""
        self.ser = None
        if not manual:
            import serial
            self.ser = serial.Serial(cfg["serial_port"], cfg["baud"], timeout=0)
        self.to_safe("startup")

    # ---- output -------------------------------------------------------
    def say(self, msg):
        if self.ser:
            self.ser.write((msg + "\n").encode())
        else:
            print(msg)

    # ---- state changes --------------------------------------------------
    def set_rev(self, on, now):
        if on and not self.rev_on:
            self.t.set("rev", self.cfg["rev"]["on"]); self.rev_on = True; self.rev_since = now
            self.log("REV on")
        elif not on and self.rev_on:
            self.t.set("rev", self.cfg["rev"]["off"]); self.rev_on = False; self.rev_since = None
            self.log("REV off")
        if not on:
            self.rev_until = None

    def to_safe(self, reason):
        self.release_at = None
        self.pull_at = None
        self.rev_on = False
        self.rev_since = None
        self.rev_until = None
        self.aim_ok = False
        self.t.safe_pose()
        if self.state != "SAFE":
            age = -1.0
            if self.last_alive is not None:
                age = (time.monotonic() - self.last_alive) * 1000.0
            self.state = "SAFE"
            self.log("STATE SAFE", "%s last_alive_ms=%.1f" % (reason, age))
            self.say("STATE SAFE")

    def to_armed(self):
        self.state = "ARMED"   # v3: rev stays off until REV ON or FIRE
        self.log("STATE ARMED")
        self.say("STATE ARMED")

    # ---- commands -------------------------------------------------------
    def handle(self, line, now):
        parts = line.split()
        if not parts:
            return
        cmd = parts[0].upper()
        try:
            if cmd == "HB" and len(parts) == 2:
                int(parts[1])
                self.last_alive = now
                return
            if cmd == "AIM" and len(parts) == 3:
                pan, tilt = float(parts[1]), float(parts[2])
                if self.state != "ARMED":
                    return self.say("ERR safe")
                if not self.t.in_zone(pan, tilt):
                    self.aim_ok = False
                    return self.say("ERR out_of_zone")
                self.t.aim(pan, tilt)
                self.aim_ok = True
                return self.say("OK")
            if cmd == "FIRE" and len(parts) == 1:
                return self.fire(now)
            if cmd == "REV" and len(parts) == 2 and parts[1].upper() in ("ON", "OFF"):
                if self.state != "ARMED":
                    return self.say("ERR safe")
                if parts[1].upper() == "ON":
                    self.set_rev(True, now)
                    self.rev_until = now + self.cfg.get("rev_hold_s", 5.0)
                elif self.pull_at is None and self.release_at is None:
                    self.set_rev(False, now)
                return self.say("OK")
        except ValueError:
            pass
        self.bad_lines += 1  # anything unreadable is ignored and counted

    def fire(self, now):
        if self.state != "ARMED":
            return self.say("ERR safe")
        if not self.aim_ok:
            return self.say("ERR no_aim")
        if now - self.last_fire < self.cfg["cooldown_s"]:
            return self.say("ERR cooldown")
        self.last_fire = now
        spin = self.cfg.get("spinup_s", 1.5)
        if not self.rev_on:
            self.set_rev(True, now)
        self.pull_at = max(now, self.rev_since + spin)   # pull now if already spun up
        self.rev_until = None                            # rev stays on until the shot is done
        self.log("FIRE", "pan=%.1f tilt=%.1f pull_in_ms=%.0f" % (self.t.pan, self.t.tilt, (self.pull_at - now) * 1000))
        self.say("OK")

    # ---- input ----------------------------------------------------------
    def read_serial(self, now):
        n = self.ser.in_waiting
        if not n:
            return
        self.buf += self.ser.read(n)
        while b"\n" in self.buf:
            raw, self.buf = self.buf.split(b"\n", 1)
            try:
                self.handle(raw.decode("ascii", "replace").strip(), now)
            except Exception:
                self.bad_lines += 1
        if len(self.buf) > 256:  # garbage with no newline
            self.buf = b""
            self.bad_lines += 1

    def read_keys(self, now):
        while select.select([sys.stdin], [], [], 0)[0]:
            ch = sys.stdin.read(1).lower()
            self.last_alive = now
            if ch != "q" and self.state == "SAFE" and self.key.is_pressed:
                self.to_armed()
            step = self.cfg["manual_step_deg"]
            moves = {"a": (-step, 0), "d": (step, 0), "w": (0, step), "s": (0, -step)}
            if ch == "q":
                raise KeyboardInterrupt
            if ch == "c":
                self.handle("AIM %s %s" % (self.cfg["centre"]["pan"], self.cfg["centre"]["tilt"]), now)
            elif ch in moves:
                dp, dt = moves[ch]
                self.handle("AIM %s %s" % (self.t.pan + dp, self.t.tilt + dt), now)
            elif ch == "f":
                self.handle("FIRE", now)
            print("  [%s] pan=%.0f tilt=%.0f" % (self.state, self.t.pan, self.t.tilt))

    # ---- main loop ------------------------------------------------------
    def tick(self):
        now = time.monotonic()
        if self.ser:
            self.read_serial(now)
            window = self.cfg["heartbeat_timeout_ms"] / 1000.0
        else:
            self.read_keys(now)
            window = self.cfg["manual_keepalive_s"]
        alive = self.last_alive is not None and (now - self.last_alive) <= window
        key_on = self.key.is_pressed

        if self.state == "ARMED":
            if not key_on:
                self.to_safe("key_off")
            elif not alive:
                self.to_safe("heartbeat_lost")
        elif key_on and alive:
            self.to_armed()

        if self.state == "ARMED" and self.pull_at is not None and now >= self.pull_at:
            self.t.set("fire", self.cfg["fire"]["pull"])
            self.release_at = now + self.cfg["fire_pull_ms"] / 1000.0
            self.pull_at = None
            self.log("PULL")

        if self.release_at is not None and now >= self.release_at:
            self.t.set("fire", self.cfg["fire"]["rest"])
            self.release_at = None
            if self.state == "ARMED":   # let go of the rev shortly after the shot
                self.rev_until = now + self.cfg.get("rev_after_s", 0.3)

        if (self.state == "ARMED" and self.rev_on and self.rev_until is not None and now >= self.rev_until
                and self.pull_at is None and self.release_at is None):
            self.set_rev(False, now)


def _stop(*_):
    raise KeyboardInterrupt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manual", action="store_true", help="keyboard control over SSH")
    ap.add_argument("--config", default=os.path.join(HERE, "turret_config.json"))
    args = ap.parse_args()

    with open(args.config) as f:
        cfg = json.load(f)

    signal.signal(signal.SIGTERM, _stop)  # systemd stop -> clean shutdown to SAFE

    old_tty = None
    if args.manual:
        old_tty = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin.fileno())
        print("MANUAL MODE  a/d = pan   w/s = tilt   c = centre   f = fire   q = quit")
        print("Key switch must be ON (green), and keep pressing keys to stay ARMED.")

    c = Controller(cfg, args.manual)
    period = 1.0 / cfg["loop_hz"]
    try:
        while True:
            t0 = time.monotonic()
            c.tick()
            left = period - (time.monotonic() - t0)
            if left > 0:
                time.sleep(left)
    except KeyboardInterrupt:
        pass
    finally:
        c.to_safe("shutdown")
        c.log("EXIT", "bad_lines=%d" % c.bad_lines)
        if old_tty:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_tty)


if __name__ == "__main__":
    main()
