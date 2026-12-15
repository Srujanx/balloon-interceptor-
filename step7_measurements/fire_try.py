# fire_try.py — one test shot with exact timing (Pi, stop turret.service first)
# usage: python3 fire_try.py <rev_angle> <spinup_seconds>     e.g.  python3 fire_try.py 70 0.3
import sys, time
from adafruit_servokit import ServoKit
rev = float(sys.argv[1]) if len(sys.argv) > 1 else 70
spin = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
kit = ServoKit(channels=16)
for c in (2, 3):
    kit.servo[c].set_pulse_width_range(500, 2500)
kit.servo[3].angle = 0
kit.servo[2].angle = rev          # rev on
time.sleep(spin)                  # spin-up time
kit.servo[3].angle = 180          # pull trigger
time.sleep(0.8)
kit.servo[3].angle = 0            # release trigger
time.sleep(0.3)
kit.servo[2].angle = 110          # rev off
print('shot: rev=%g spin-up=%.2f s' % (rev, spin))
