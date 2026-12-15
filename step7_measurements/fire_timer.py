#!/usr/bin/env python3
# fire_timer.py — Step 7A-7D on the Jetson (Python 3.6).
# 1) reads the D435i accelerometer for 2 s  -> gravity direction (7D)
# 2) learns the empty background (depth) for 1 s
# 3) for each shot: press Enter -> sends FIRE, watches the camera for 1.5 s,
#    finds the dart (new near object), reports FIRE->dart-seen delay, dart 3D path, speed, drop.
# Results: ~/balloon/fire_test.json and ~/balloon/fire_shotN.jpg
import os, sys, json, time, threading
import numpy as np
import cv2
import serial
import pyrealsense2 as rs

OUT = os.path.expanduser('~/balloon')
N_SHOTS = int(sys.argv[1]) if len(sys.argv) > 1 else 5
PAN, TILT = 90, 92

# ---------- serial (same messages as jetson_turret_test.py) ----------
ser = serial.Serial('/dev/ttyTHS1', 115200, timeout=0.05)
lock = threading.Lock(); stop = threading.Event(); replies = []
def send(line):
    with lock:
        ser.write((line + '\n').encode())
def hb():
    n = 0; nxt = time.monotonic()
    while not stop.is_set():
        send('HB %d' % n); n += 1; nxt += 0.02
        w = nxt - time.monotonic()
        if w > 0: time.sleep(w)
        else: nxt = time.monotonic()
def reader():
    buf = b''
    while not stop.is_set():
        buf += ser.read(64)
        while b'\n' in buf:
            line, buf = buf.split(b'\n', 1)
            s = line.decode('ascii', 'replace').strip()
            replies.append((time.time(), s))
            if not s.startswith('OK HB'): print('   PI:', s)

# ---------- 1) gravity from the accelerometer ----------
print('Reading accelerometer for 2 s (keep the board still)...')
g = None
try:
    p = rs.pipeline(); c = rs.config(); c.enable_stream(rs.stream.accel)
    p.start(c); acc = []; t_end = time.time() + 2.0
    while time.time() < t_end:
        f = p.wait_for_frames()
        for fr in f:
            if fr.is_motion_frame():
                d = fr.as_motion_frame().get_motion_data(); acc.append([d.x, d.y, d.z])
    p.stop()
    g = np.mean(acc, 0)
    print('  accel mean (camera frame, m/s^2):', np.round(g, 3), '|g| = %.3f' % np.linalg.norm(g))
    # at rest the accelerometer points UP; camera axes x right, y down, z forward
    print('  camera tilt up = %.1f deg, roll = %.1f deg' % (np.degrees(np.arctan2(g[2], -g[1])),
                                                         np.degrees(np.arctan2(g[0], -g[1]))))
except Exception as e:
    print('  accelerometer failed:', e)

# ---------- 2) camera ----------
intr = json.load(open('/mnt/tossdata/intrinsics.json')) if os.path.exists('/mnt/tossdata/intrinsics.json') else None
pipe = rs.pipeline(); cfg = rs.config()
cfg.enable_stream(rs.stream.depth, 848, 480, rs.format.z16, 90)
cfg.enable_stream(rs.stream.infrared, 1, 848, 480, rs.format.y8, 90)
prof = pipe.start(cfg)
scale = prof.get_device().first_depth_sensor().get_depth_scale()
di = prof.get_stream(rs.stream.depth).as_video_stream_profile().get_intrinsics()
FX, FY, PX, PY = di.fx, di.fy, di.ppx, di.ppy
for _ in range(30): pipe.wait_for_frames()
fs = pipe.wait_for_frames()
dom = fs.get_frame_timestamp_domain()
print('Frame timestamp domain:', dom)
GLOBAL = (dom == rs.timestamp_domain.global_time)

def grab():
    fs = pipe.wait_for_frames(); t_host = time.time()
    d = np.asanyarray(fs.get_depth_frame().get_data()).astype(np.float32) * scale
    ir = np.asanyarray(fs.get_infrared_frame(1).get_data()).copy()
    t = fs.get_timestamp() / 1000.0 if GLOBAL else t_host
    return t, d, ir

threading.Thread(target=hb, daemon=True).start()
threading.Thread(target=reader, daemon=True).start()
time.sleep(0.3)
send('AIM %d %d' % (PAN, TILT)); time.sleep(0.5)
armed = any('ARMED' in s for _, s in replies)
print('Armed seen from Pi:', armed, '(key must be GREEN)')

print('Ready. Stay out of view of the camera during each shot.')

NOISY = np.zeros((240, 424), bool)
def half(d): return d[::2, ::2]
def blobs(d, dprev):
    """small new near objects in a half-res depth frame -> list of (u, v, z, area) in FULL-res pixels"""
    near = (d > 0.2) & (d < 3.5) & ((bgh == 0) | (d < bgh - 0.15)) & (~NOISY)
    if dprev is not None:
        near &= (np.abs(d - dprev) > 0.10) | (dprev == 0)
    n, lab, st, cen = cv2.connectedComponentsWithStats(near.astype(np.uint8), 8)
    out = []
    for i in range(1, n):
        a = st[i, cv2.CC_STAT_AREA]
        if 3 <= a <= 600:
            z = float(np.median(d[lab == i]))
            out.append((2 * cen[i][0], 2 * cen[i][1], z, int(a)))
    return out
def to3d(u, v, z): return np.array([(u - PX) * z / FX, (v - PY) * z / FY, z])
def find_chain(frames):
    """dart = >= 4 detections in consecutive frames, each 2-30 cm further, moving away (Z up), first Z < 1.5 m"""
    dets = []; prev = None
    for t, d, ir in frames:
        dh = half(d); dets.append((t, blobs(dh, prev))); prev = dh
    for i in range(len(dets)):
        for b0 in dets[i][1]:
            if b0[2] > 1.5: continue
            chain = [(dets[i][0], b0)]; p = to3d(*b0[:3])
            for j in range(i + 1, min(len(dets), i + 40)):
                best = None
                for b in dets[j][1]:
                    q = to3d(*b[:3]); step = np.linalg.norm(q - p)
                    if 0.02 <= step <= 0.30 and q[2] > p[2] - 0.02:
                        if best is None or step < best[0]: best = (step, b, q)
                if best is None: break
                chain.append((dets[j][0], best[1])); p = best[2]
            if len(chain) >= 4:
                return chain
    return None
bgh = np.zeros((240, 424), np.float32)

results = []
for shot in range(1, N_SHOTS + 1):
    try:
        input('\nShot %d/%d: press Enter to FIRE (Ctrl+C to quit) ' % (shot, N_SHOTS))
    except (KeyboardInterrupt, EOFError):
        break
    send('AIM %d %d' % (PAN, TILT)); time.sleep(0.3)
    for _ in range(15): grab()                       # flush old frames
    pre = np.stack([half(grab()[1]) for _ in range(30)])
    bgh[:] = np.median(pre, 0)
    NOISY[:] = (pre.std(0) > 0.05) | (np.mean(pre == 0, 0) > 0.3)
    del pre
    t_send = time.time(); send('FIRE')
    frames = []
    while time.time() - t_send < 1.5:
        frames.append(grab())
    frames = [f for f in frames if f[0] >= t_send - 0.005]
    chain = find_chain(frames)
    det = [] if chain is None else [(t, b[0], b[1], b[2], b[3], [int(b[0]) - 20, int(b[1]) - 20, 40, 40]) for t, b in chain]
    rec = {'shot': shot, 't_send': t_send, 'n_frames': len(frames), 'detections': len(det)}
    if det:
        t0 = det[0][0]
        rec['delay_ms'] = round(1000 * (t0 - t_send), 1)
        pts = []
        for t, u, v, z, a, box in det[:30]:
            pts.append([round(t - t0, 4), round((u - PX) * z / FX, 4), round((v - PY) * z / FY, 4), round(z, 4), a])
        rec['path'] = pts   # t(s), X, Y(down), Z(m) camera frame, area px
        P = np.array([p[:4] for p in pts])
        Q = P[P[:, 0] < 0.15]
        if len(Q) >= 3:
            vel = [np.polyfit(Q[:, 0], Q[:, j], 1)[0] for j in (1, 2, 3)]
            rec['speed_mps_median'] = round(float(np.linalg.norm(vel)), 2)
        rec['first_xyz'] = pts[0][1:4]; rec['first_area_px'] = pts[0][4]
        print('  dart first seen %.0f ms after FIRE at X=%.2f Y=%.2f Z=%.2f m (%d px), %d frames, speed ~ %s m/s'
              % (rec['delay_ms'], pts[0][1], pts[0][2], pts[0][3], pts[0][4], len(det), rec.get('speed_mps_median')))
        # picture: 12 IR frames from 2 before the first detection
        k0 = max(0, [i for i, f in enumerate(frames) if f[0] == t0][0] - 2)
        tiles = []
        for t, d, ir in frames[k0:k0 + 12]:
            im = cv2.cvtColor(cv2.resize(ir, (424, 240)), cv2.COLOR_GRAY2BGR)
            for dt_ in det:
                if dt_[0] == t:
                    cv2.circle(im, (int(dt_[1] / 2), int(dt_[2] / 2)), 10, (0, 0, 255), 1)
            cv2.putText(im, '%+.0f ms' % (1000 * (t - t_send)), (4, 16), 0, 0.5, (0, 255, 0), 1)
            tiles.append(im)
        while len(tiles) < 12: tiles.append(np.zeros_like(tiles[0]))
        sheet = np.vstack([np.hstack(tiles[i:i + 4]) for i in (0, 4, 8)])
        cv2.imwrite(os.path.join(OUT, 'fire_shot%d.jpg' % shot), sheet)
    else:
        print('  NO dart seen in 1.5 s (did it fire?)')
        rec['replies'] = [r for _, r in replies[-5:] if not r.startswith('OK HB')]
    results.append(rec)
    time.sleep(2.2)   # Pi cooldown is 2 s

stop.set(); time.sleep(0.2); pipe.stop()
json.dump({'gravity_cam': None if g is None else np.round(g, 4).tolist(), 'timestamp_global': GLOBAL,
           'shots': results}, open(os.path.join(OUT, 'fire_test.json'), 'w'), indent=1)
ok = [r['delay_ms'] for r in results if 'delay_ms' in r]
print('\nSUMMARY: shots %d, dart seen %d, delay ms median %s' % (len(results), len(ok), np.median(ok) if ok else '-'))
print('Saved ~/balloon/fire_test.json and fire_shotN.jpg.  Turn the key to RED.')
