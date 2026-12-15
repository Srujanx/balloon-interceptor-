#!/usr/bin/env python3
# live.py — Phase 3 (Jetson, Python 3.6): track a tossed balloon, predict, aim (pan) and FIRE at the right time.
#   python3 live.py dry     -> aims and prints WOULD FIRE, never fires (do this first)
#   python3 live.py         -> real
# Keys (type, then Enter):  (empty Enter) = READY: flywheels spin for ~5 s, toss within 3 s
#                           h = last shot HIT    m = MISS (dart flew)   j = JAM (no dart)   q = quit
# Browser view: http://192.168.55.1:8080  (box, predicted path, aim point)
import os, sys, json, time, threading
import numpy as np
import cv2
from turret_link import TurretLink

DRY = 'dry' in sys.argv
LEAD = 0.0                                   # extra seconds to fire EARLIER, e.g.  python3 live.py lead=0.05
for a in sys.argv[1:]:
    if a.startswith('lead='): LEAD = float(a.split('=')[1])
HERE = os.path.expanduser('~/balloon')
TILT = 92
FIRE_DELAY = 0.75        # s, FIRE sent -> dart out (measured by sound, Dec 14)
V_DART = 18.0            # m/s  ESTIMATE (not measured yet)
H_TOL = 0.08             # m, balloon must be within this of the dart's height
PAN_MIN, PAN_MAX = 60.0, 120.0
HORIZON = 1.6            # s, how far ahead to look
MIN_DETS = 5             # detections before a track counts
GAP_RESET = 0.30         # s without detections -> track ends

link = TurretLink()                                   # before the camera
from bdet import Detector
from balloon_model import Physics, BalloonKF
ph = json.load(open(os.path.join(HERE, 'physics.json')))
PH = Physics(ph['g_eff'], ph['k'])
CAL = json.load(open(os.path.join(HERE, 'calib.json')))
pts = json.load(open(os.path.join(HERE, 'calib_points.json')))
MUZZLE_H = float(np.mean([q['h'] for q in pts]))      # muzzle height above the camera (from calibration)
MUZZLE = np.array([0.0, MUZZLE_H, 0.0])               # turret ~ beside the camera (flight-time only)
def model_pan(x, z):
    return CAL['c'] + CAL['k'] * np.degrees(np.arctan2(x - CAL['Xt'], z - CAL['Zt']))

det = Detector()
print('Muzzle height above camera: %+.2f m | fire delay %.2f s | lead %+.2f s | dart speed %.0f m/s (estimate) | %s'
      % (MUZZLE_H, FIRE_DELAY, LEAD, V_DART, 'DRY RUN (no firing)' if DRY else 'LIVE'))

# ---------------- shared state for the picture ----------------
view = {'path': None, 'aim': None, 'state': 'idle', 'msg': ''}
def project(W):
    P = W[0] * det.right + W[1] * det.up + W[2] * det.fwd
    if P[2] <= 0.1: return None
    return int(det.FX * P[0] / P[2] + det.PX), int(det.FY * P[1] / P[2] + det.PY)
def overlay(im):
    if view['path'] is not None:
        prev = None
        for W in view['path']:
            q = project(W)
            if q is not None and prev is not None: cv2.line(im, prev, q, (255, 200, 0), 2)
            prev = q
    if view['aim'] is not None:
        q = project(view['aim'])
        if q is not None: cv2.drawMarker(im, q, (0, 0, 255), cv2.MARKER_TILTED_CROSS, 28, 3)
    cv2.putText(im, '%s %s' % (view['state'], view['msg']), (10, 28), 0, 0.8, (0, 255, 255), 2)
det.overlay = overlay

# ---------------- keyboard ----------------
keys = []
def kb():
    while True:
        try: keys.append(input())
        except EOFError: break
threading.Thread(target=kb, daemon=True).start()

def solve(x, age):
    """earliest future time T (from the frame time) where the dart can meet the balloon.
    age = how old the newest frame already is; it is subtracted so we don't fire late."""
    p, v = x[:3].copy(), x[3:].copy(); T = 0.0; dt = 0.01
    while T < HORIZON:
        p, v = PH.predict(p, v, dt, dt / 2); T += dt
        if T < FIRE_DELAY + age + 0.05: continue
        flight = np.linalg.norm(p - MUZZLE) / V_DART
        tf = T - flight - FIRE_DELAY - age - LEAD
        if tf < 0: continue
        if not (0.8 <= p[2] <= 3.0): continue                     # only inside the throw zone
        if abs(p[1] - (MUZZLE_H - 0.5 * 9.81 * flight ** 2)) > H_TOL: continue
        pan = model_pan(p[0], p[2])
        if not (PAN_MIN <= pan <= PAN_MAX): continue
        return T, tf, pan, p.copy()
    return None

LOG = open(os.path.join(HERE, 'live_log.jsonl'), 'a')
kf = None; track = None; last_det_t = 0.0; last_det_host = 0.0; last_fire = 0.0; seen = 0; last_aim = 0.0; ready_until = 0.0; last_rev = 0.0
shots = []
print('\nKey GREEN. Press Enter = READY (flywheels spin), then toss within 3 s.  h = hit, m = miss, j = jam, q = quit')
try:
    while True:
        now = time.time()
        # keys
        while keys:
            k = keys.pop(0).strip().lower()
            if k == 'q': raise KeyboardInterrupt
            if k in ('h', 'm', 'j') and shots:
                shots[-1]['result'] = {'h': 'hit', 'm': 'miss', 'j': 'jam'}[k]
                LOG.write(json.dumps({'type': 'result', 'shot': len(shots), 'result': shots[-1]['result']}) + '\n'); LOG.flush()
                print('   shot %d marked %s   (hits so far %d / %d shots)' % (len(shots), shots[-1]['result'],
                      sum(1 for s in shots if s.get('result') == 'hit'), len(shots)))
            elif k == '':
                ready_until = now + 5.0
                if not DRY: link.send('REV ON'); last_rev = now
                print('   READY — toss now')
        if not DRY and now < ready_until and now - last_rev > 1.0:
            link.send('REV ON'); last_rev = now                        # keep the flywheels spinning
        view['state'] = 'READY' if now < ready_until else 'idle'
        for t, s in link.replies():
            if s.startswith('STATE') or s.startswith('ERR'): print('   PI:', s)
        # new detections -> Kalman
        new = [d for d in det.recent(0.5) if d[0] > last_det_t]
        for (t_cam, W, P, box, t_host) in new:
            if kf is None or t_cam - last_det_t > GAP_RESET:
                kf = BalloonKF(0.3, 0.03, PH); seen = 0
                track = {'start_host': t_host, 'dets': [], 'fired': False}
            x = kf.update(t_cam, W); seen += 1; last_det_t = t_cam; last_det_host = t_host
            if not np.all(np.isfinite(x)):            # bad jump -> start the track again
                kf = BalloonKF(0.3, 0.03, PH); kf.update(t_cam, W); seen = 1
            track['dets'].append([round(t_cam, 4), [round(float(v), 3) for v in W], round(t_host - t_cam, 4)])
        if kf is not None and time.time() - last_det_host > GAP_RESET:
            # track ended -> log it
            LOG.write(json.dumps({'type': 'track', 'n': len(track['dets']), 'fired': track['fired'],
                                  'fire': track.get('fire'), 'dets': track['dets']}) + '\n'); LOG.flush()
            kf = None; track = None; seen = 0; view['path'] = None; view['aim'] = None; view['msg'] = ''
            continue
        if (kf is not None and seen >= MIN_DETS and not track['fired'] and now - last_fire > 2.2
                and (DRY or now < ready_until) and np.all(np.isfinite(kf.x))):   # only after Enter (READY)
            x = kf.x.copy()
            # predicted path for the picture
            pp, vv = x[:3].copy(), x[3:].copy(); path = [pp.copy()]
            for _ in range(15):
                pp, vv = PH.predict(pp, vv, 0.1, 0.01); path.append(pp.copy())
            view['path'] = path
            age = time.time() - last_det_t
            sol = solve(x, age)
            if sol is None:
                view['msg'] = 'no solution'; view['aim'] = None
            else:
                T, tf, pan, pt = sol
                view['aim'] = pt; view['msg'] = 'pan %.0f  fire in %.0f ms' % (pan, tf * 1000)
                if now - last_aim > 0.05:
                    link.send('AIM %.1f %d' % (pan, TILT)); last_aim = now
                if tf <= 0.03:
                    frame_age = time.time() - last_det_t                   # frame-to-decision delay
                    shot = {'type': 'fire', 'time': time.time(), 'lead': LEAD, 'pan': round(pan, 1), 'T_ahead': round(T, 3),
                            'point': [round(float(v), 3) for v in pt], 'frame_to_decision_s': round(frame_age, 4),
                            'dets_before': seen, 'dry': DRY}
                    if DRY: print('   WOULD FIRE: pan %.1f, meets balloon %.2f s ahead at %s  (frame->decision %.0f ms)'
                                  % (pan, T, np.round(pt, 2), frame_age * 1000))
                    else:
                        link.send('FIRE'); print('   FIRE: pan %.1f, meets balloon %.2f s ahead  (frame->decision %.0f ms)  -> type h, m or j'
                                                 % (pan, T, frame_age * 1000))
                    track['fired'] = True; track['fire'] = shot; shots.append(shot); last_fire = time.time(); ready_until = 0.0
                    LOG.write(json.dumps(shot) + '\n'); LOG.flush()
                    view['state'] = 'FIRE'
        time.sleep(0.005)
except KeyboardInterrupt:
    pass
finally:
    det.stop(); link.close(); LOG.close()
    n = len(shots); h = sum(1 for s in shots if s.get('result') == 'hit'); j = sum(1 for s in shots if s.get('result') == 'jam')
    print('\nFIRE decisions %d: hits %d, jams %d, misses %d. Log: ~/balloon/live_log.jsonl. Turn the key to RED.'
          % (n, h, j, sum(1 for s in shots if s.get('result') == 'miss')))
