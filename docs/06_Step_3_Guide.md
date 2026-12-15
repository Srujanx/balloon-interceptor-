# Step 3 Guide — Build the Turret and Safety Controller (condensed)

Written 2026-12-05. A depth camera tracks a tossed balloon, and a toy foam blaster on a pan-tilt turret hits it. Step 3 builds the turret and the **Raspberry Pi safety controller** — the only thing allowed to move the turret or fire.

**Hardware:** pan-tilt bracket, **4 × MG996R servos** (pan, tilt, rev, fire), PCA9685 servo driver, key switch, emergency stop, 6 V supply, safety glasses.

**Decision:** firing uses servos, not wiring inside the blaster: one servo holds the rev trigger (flywheels spin), another pulls the fire trigger with a line. No opening the blaster, no soldering.

**Safety:** glasses on; blaster battery out unless test-firing; never aim at people.

## 3A — Parts

Motorized-flywheel foam blaster with separate rev and fire triggers, light (≲ 600 g), standard darts, no modifications. Plus screwdrivers, zip ties, foam tape, multimeter, barrel-jack → screw-terminal adapter (match the plug size), fishing line, a board/clamp for the base.

## 3B — Wiring and power check

| From | To | Note |
| --- | --- | --- |
| Pi pin 1 (3.3 V) | PCA9685 VCC | Logic power only |
| Pi pin 3 (SDA) | PCA9685 SDA | |
| Pi pin 5 (SCL) | PCA9685 SCL | |
| Pi pin 9 (GND) | PCA9685 GND | |
| Pi pin 11 (GPIO17) | Key switch, one side | Read by software (arm) |
| Pi pin 14 (GND) | Key switch, other side | |
| 6 V supply + | Emergency stop | Pressing it cuts all servo power |
| Emergency stop | PCA9685 V+ terminal | |
| 6 V supply − | PCA9685 GND terminal | |
| Pi pins 8 / 10 / 6 | Jetson | Serial link from Step 1 |

Channels: **0 = pan, 1 = tilt, 2 = rev, 3 = fire.** Never power the servos from the Pi. Check: `i2cdetect -y 1` shows 40; V+ ≈ +6 V, 0 V with the e-stop pressed.

## 3C — Centre the servos

```
sudo apt install -y python3-venv python3-gpiozero
python3 -m venv --system-site-packages ~/turret-env
source ~/turret-env/bin/activate
pip install adafruit-circuitpython-servokit
```

`centre.py`: ServoKit, pulse range 500–2500 µs, channels 0–3 to 90°. Fit the horns at 90°.

## 3D — Build

Pan servo at the bottom, tilt on top; base fixed to a board; blaster balanced over the tilt axis; rev servo presses the rev trigger; fire servo pulls the main trigger with a line (find rest/pull angles with the battery out); zone limits found by hand.

## 3E — Controller software

Messages (Jetson → Pi, one line each, 115200 baud): `HB <n>` every 20 ms, `AIM <pan> <tilt>`, `FIRE`. Pi answers `OK` / `ERR <reason>`, and `STATE <name>` on changes.

`turret_ctrl.py` (Pi): settings in `turret_config.json`; ~100 Hz loop; **SAFE** by default (centred, rev released, fire at rest, ignores AIM/FIRE); **ARMED** only with the key on AND a heartbeat within 80 ms; drops to SAFE immediately otherwise; out-of-zone AIM → `ERR out_of_zone`; FIRE only when armed, after an in-zone AIM, and after the cooldown; logs to `~/turret_log.csv`; manual mode (`--manual`) for testing; runs as a systemd service.

`jetson_turret_test.py` (Jetson): heartbeat every 20 ms + typed AIM/FIRE, prints replies; Ctrl+C stops the heartbeat.

## 3F — Tests

| # | Test | Pass |
| --- | --- | --- |
| 1 | Angles | within ~2° |
| 2 | 15° move | ≤ 80 ms |
| 3 | Key off, FIRE ×10 | 0 shots |
| 4 | Heartbeat loss ×10 | SAFE within 100 ms |
| 5 | E-stop ×10 | servos go limp |
| 6 | Zone ×5 | refused |
| 7 | Firing ×10 | 10/10 darts |
| 8 | Fire delay | measured |
| 9 | Spin-up | measured |
| 10 | Power-up | starts SAFE |
