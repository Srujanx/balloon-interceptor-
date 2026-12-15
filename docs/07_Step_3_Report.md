# Step 3 Report — Build the Turret and Safety Controller

Filled in with Srujan on 2026-12-13. Step 3 ran Dec 5–13.

```
STEP 3 REPORT — date: 2026-12-13

3A PARTS
Blaster model, weight, battery type: Adventure Force Tactical Strike Maxim Pro (motorized flywheel). Not weighed. 6 × AA.
Has separate rev and fire triggers: yes. Rev = lever on the back of the grip ("B"). Fire = main trigger ("A").
Tools/parts bought: Mastercraft pocket multimeter, Insignia 53 W universal adapter (set to 6 V, 3 A), axGear 5.5×2.5 mm barrel→screw adapter, Baomain e-stop (1NO+1NC), Gorilla mounting tape, zip ties, Maxima 30 lb fishing leader, one 4" Mastercraft C-clamp, bamboo cutting board. No drill.

3B WIRING
6 V supply plug size / polarity checked: yes. 5.5×2.5 mm; +6.25 V with the adapter's +/− labels correct.
i2cdetect shows 40: yes (also 70)
V+ with e-stop released / pressed (V): 6.25 / 0 (Insignia adapter). Earlier 6.5 / 0 with the lantern battery.
Key switch "armed" position: green (GPIO17 reads lo). Red = SAFE (hi).
E-stop wiring: NC contacts, terminals 1–2. Popped out = power on, pushed in = power off.

3C SERVOS
All 4 centred at 90° before fitting horns: yes
Pulse range used (µs): 500–2500

3D BUILD
Pan servo / tilt servo / rev servo / fire servo channels: 0 / 1 / 2 / 3
Rev on / off angles: 70 / 110
Fire rest / pull angles: 0 / 180 (held 800 ms)
Zone limits: pan min/max 60/120, tilt min/max 50/100 (later locked to 90–94, see Steps 4–10)
Turret position relative to camera: next to the camera
Build notes:
- Blaster mounted on its side on the long U-bracket (glued + zip tie).
- Rev: fishing-line loop around the grip over the rev lever, pulled by the ch2 servo.
- Fire: fishing line from the main trigger to the outer hole of the ch3 servo arm. Needs the full 0→180 swing and a snug line.
- Pan servo in the spare multi-function bracket (flat base).

3E SOFTWARE
Pi: ~/turret_ctrl.py, ~/turret_config.json, ~/centre.py, ~/move.py, ~/wiggle.py, /etc/systemd/system/turret.service, log ~/turret_log.csv
Jetson: ~/jetson_turret_test.py
turret_config.json:
{"channels": {"pan": 0, "tilt": 1, "rev": 2, "fire": 3},
 "pulse_us": [500, 2500],
 "centre": {"pan": 90, "tilt": 90},
 "rev": {"off": 110, "on": 70},
 "fire": {"rest": 0, "pull": 180},
 "zone": {"pan_min": 60, "pan_max": 120, "tilt_min": 50, "tilt_max": 100},
 "key_gpio": 17, "serial_port": "/dev/serial0", "baud": 115200,
 "heartbeat_timeout_ms": 80, "fire_pull_ms": 800, "cooldown_s": 2.0,
 "loop_hz": 100, "manual_keepalive_s": 10.0, "manual_step_deg": 2}
Starts at boot as a service: yes
Jetson ↔ Pi check: key green + heartbeat → STATE ARMED; AIM → OK; FIRE → OK; Ctrl+C → STATE SAFE.

3F TESTS
3 Key off: 0 shots of 10 ("ERR safe", battery out)
4 Heartbeat loss: Ctrl+C → SAFE seen; mock check 81.6 ms
6 Zone refusals: 5/5
7 Firing: real darts fire when the blaster is level; NOT when tilted
1, 2, 5, 8, 9, 10: not run (time)

PROBLEMS / WORKAROUNDS / OPEN QUESTIONS:
- Fire only works with the blaster level → lock tilt level and aim with pan only.
- Turret top-heavy; pan base needed fixing; tilt servo "hunts" after a move.
- Rev servo arm couldn't reach the lever → fishing-line loop.
- One AA was in backwards once. Lantern battery drained → switched to the 6 V adapter.
- While turret.service runs it owns the servos; stop it before using move.py.
- Servos only move with the e-stop popped OUT.
```
