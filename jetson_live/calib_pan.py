#!/usr/bin/env python3
# calib_pan.py — Phase 2 (Jetson, Python 3.6): aim at a still hanging balloon, record points, fit pan, auto-aim.
# Easiest: click the middle of the balloon in the browser (http://192.168.55.1:8080);
# a click from the last 60 s is used instead of the automatic detection.
# Commands (type, then Enter):
#   a / d      pan -1 / +1 degree   (aaa = -3)        p 95   set pan to 95
#   s          show the balloon position (average of the last second)
#   r          record this point (current pan + balloon position)
#   f          FIRE at the current pan
#   fit        fit the pan model from the recorded points -> calib.json
#   auto       aim at the balloon using the fit     af   aim + FIRE
#   q          quit
import os, sys, json, time
import numpy as np
from turret_link import TurretLink
TILT = 92
PTS = os.path.expanduser('~/balloon/calib_points.json')
CAL = os.path.expanduser('~/balloon/calib.json')

link = TurretLink()                     # start before the camera
from bdet import Detector
det = Detector()

pan = 90.0
points = json.load(open(PTS)) if os.path.exists(PTS) else []
cal = json.load(open(CAL)) if os.path.exists(CAL) else None
print('Loaded %d recorded points%s' % (len(points), ', and calib.json' if cal else ''))

def show_replies():
    for t, s in link.replies():
        if not s.startswith('SENT HB'): print('   PI:', s)
def aim(p):
    global pan
    pan = float(p); link.send('AIM %.1f %d' % (pan, TILT)); time.sleep(0.15); show_replies()
    print('   pan = %.1f' % pan)
def balloon():
    if det.click is not None and time.time() - det.click[0] < 60:      # a browser click wins
        return det.click[1], 'click'
    r = det.recent(1.0)
    if len(r) < 10: return None
    W = np.median(np.array([d[1] for d in r]), 0)
    return W, len(r)
def model_pan(cal, x, z):
    return cal['c'] + cal['k'] * np.degrees(np.arctan2(x - cal['Xt'], z - cal['Zt']))
def fit(points):
    P = np.array([[q['pan'], q['x'], q['z']] for q in points])
    best = None
    for Xt in np.arange(-0.6, 0.61, 0.01):
        for Zt in np.arange(-0.4, 0.41, 0.01):
            ang = np.degrees(np.arctan2(P[:, 1] - Xt, P[:, 2] - Zt))
            A = np.stack([np.ones_like(ang), ang], 1)
            sol, res, _, _ = np.linalg.lstsq(A, P[:, 0], rcond=None)
            e = P[:, 0] - A.dot(sol); rms = float(np.sqrt(np.mean(e ** 2)))
            if best is None or rms < best[0]: best = (rms, sol[0], sol[1], Xt, Zt, e)
    rms, c, k, Xt, Zt, e = best
    return {'c': float(c), 'k': float(k), 'Xt': float(Xt), 'Zt': float(Zt), 'rms_deg': rms, 'n': len(points),
            'residuals_deg': [round(float(v), 2) for v in e], 'tilt': TILT}

time.sleep(0.5); aim(pan)
print('\nKey must be GREEN (armed). Commands: a d p<angle> s r f fit auto af q')
try:
    while True:
        cmd = input('> ').strip().lower()
        show_replies()
        if not cmd: continue
        if set(cmd) <= set('ad'):
            aim(pan + cmd.count('d') - cmd.count('a'))
        elif cmd.startswith('p '):
            aim(cmd.split()[1])
        elif cmd == 's':
            b = balloon()
            if b is None: print('   balloon not seen steadily (need 10 detections in the last second)')
            else: print('   balloon: right %+.2f m, height %+.2f m (above camera), forward %.2f m  (from %s)' % (b[0][0], b[0][1], b[0][2], b[1]))
        elif cmd == 'r':
            b = balloon()
            if b is None: print('   balloon not seen steadily — not recorded')
            else:
                points.append({'pan': pan, 'x': float(b[0][0]), 'h': float(b[0][1]), 'z': float(b[0][2])})
                json.dump(points, open(PTS, 'w'), indent=1)
                print('   recorded point %d: pan %.1f  right %+.2f  forward %.2f  height %+.2f  (from %s)' % (len(points), pan, b[0][0], b[0][2], b[0][1], b[1]))
                det.click = None   # next spot needs a new click
        elif cmd == 'f':
            link.send('AIM %.1f %d' % (pan, TILT)); time.sleep(0.1); link.send('FIRE'); time.sleep(0.3); show_replies()
        elif cmd == 'fit':
            if len(points) < 4: print('   need at least 4 points (have %d)' % len(points)); continue
            cal = fit(points); json.dump(cal, open(CAL, 'w'), indent=1)
            print('   fit: pan = %.1f + %.2f * angle(x - %.2f, z - %.2f)   rms %.2f deg' % (cal['c'], cal['k'], cal['Xt'], cal['Zt'], cal['rms_deg']))
            print('   residuals (deg):', cal['residuals_deg'], '-> saved', CAL)
        elif cmd in ('auto', 'af'):
            if cal is None: print('   no fit yet — record points and type fit'); continue
            b = balloon()
            if b is None: print('   balloon not seen steadily'); continue
            p = model_pan(cal, b[0][0], b[0][2]); print('   model says pan %.1f' % p)
            aim(p)
            if cmd == 'af':
                time.sleep(0.3); link.send('FIRE'); time.sleep(0.3); show_replies()
        elif cmd == 'q':
            break
        else:
            print('   commands: a d p<angle> s r f fit auto af q')
except (KeyboardInterrupt, EOFError):
    pass
finally:
    det.stop(); link.close()
    print('\nStopped. Turn the key to RED.')
