#!/usr/bin/env python3
# live_detect.py — Phase 1 (Jetson, Python 3.6): find the balloon live and print its 3D position.
# View on the Mac browser:  http://192.168.55.1:8080
# Start with the throw area EMPTY (it learns the background for ~2 s), then bring the balloon in.
import os, sys, time, json, threading
import numpy as np
import cv2
import pyrealsense2 as rs
try:
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from socketserver import ThreadingMixIn
except ImportError:
    sys.exit('python3 needed')

R_OFF = 0.085          # surface -> balloon centre (20 cm balloon)
BALLOON_D = 0.20       # real diameter (m)
PORT = 8080

# ---------------- 1. "down" from the accelerometer ----------------
print('Reading accelerometer for 2 s (keep the board still)...')
up = None
try:
    p = rs.pipeline(); c = rs.config(); c.enable_stream(rs.stream.accel)
    p.start(c); acc = []; t_end = time.time() + 2.0
    while time.time() < t_end:
        for fr in p.wait_for_frames():
            if fr.is_motion_frame():
                d = fr.as_motion_frame().get_motion_data(); acc.append([d.x, d.y, d.z])
    p.stop()
    a = np.mean(acc, 0); up = a / np.linalg.norm(a)        # at rest the accelerometer points UP
    print('  accel %s  -> camera tilt up %.1f deg, roll %.1f deg' % (np.round(a, 3),
          np.degrees(np.arctan2(a[2], -a[1])), np.degrees(np.arctan2(a[0], -a[1]))))
except Exception as e:
    print('  accelerometer failed (%s) -> heights not available' % e)

# ---------------- 2. camera ----------------
pipe = rs.pipeline(); cfg = rs.config()
cfg.enable_stream(rs.stream.depth, 848, 480, rs.format.z16, 90)
cfg.enable_stream(rs.stream.infrared, 1, 848, 480, rs.format.y8, 90)
prof = pipe.start(cfg)
scale = prof.get_device().first_depth_sensor().get_depth_scale()
ins = prof.get_stream(rs.stream.depth).as_video_stream_profile().get_intrinsics()
FX, FY, PX, PY = ins.fx, ins.fy, ins.ppx, ins.ppy
for _ in range(30): pipe.wait_for_frames()

def grab():
    fs = pipe.wait_for_frames()
    d = np.asanyarray(fs.get_depth_frame().get_data())
    ir = np.asanyarray(fs.get_infrared_frame(1).get_data())
    return fs.get_timestamp() / 1000.0, d, ir

print('Learning the EMPTY background for 2 s — keep the balloon and yourself out of view...')
stack = []
for i in range(180):
    _, d, _ = grab()
    if i % 3 == 0: stack.append(d[::2, ::2].astype(np.float32) * scale)
stack = np.stack(stack); stack[stack == 0] = np.nan
import warnings
with np.errstate(all='ignore'), warnings.catch_warnings():
    warnings.simplefilter('ignore')
    BG = np.nanmedian(stack, 0)
BG = np.nan_to_num(BG, nan=0.0).astype(np.float32); del stack
print('  background ready. Bring the balloon in.')

K3 = np.ones((3, 3), np.uint8); K7 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
fxh, fyh = FX / 2.0, FY / 2.0
last = None   # last box centre (half-res) for tracking

def detect(d16):
    """v3-style: depth-only balloon finder on a half-res frame. Returns dict or None."""
    global last
    z = d16[::2, ::2].astype(np.float32) * scale
    gap = np.maximum(0.25, 0.12 * BG)
    near = (z > 0.2) & (z < 4.0) & ((BG == 0) | (z < BG - gap))
    m = cv2.morphologyEx(near.astype(np.uint8), cv2.MORPH_OPEN, K3)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, K7)
    n, lab, st, cen = cv2.connectedComponentsWithStats(m, 8)
    cands = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if area < 20: continue
        asp = w / float(h)
        if not (0.6 <= asp <= 1.6): continue
        zz = z[lab == i]; zm = float(np.median(zz))
        if zm > 4.0: continue
        size = max(w, h) * zm / fxh
        if not (BALLOON_D * 0.65 <= size <= BALLOON_D * 1.35): continue
        cnts = cv2.findContours((lab[y:y + h, x:x + w] == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2]  # OpenCV 3 and 4
        if not cnts: continue
        per = cv2.arcLength(cnts[0], True)
        circ = 4 * np.pi * area / (per * per + 1e-9)
        if circ < 0.6: continue
        # ring check: pixels just around the box should NOT be at the balloon's depth
        x0, y0 = max(0, x - 4), max(0, y - 4); x1, y1 = min(z.shape[1], x + w + 4), min(z.shape[0], y + h + 4)
        ring = z[y0:y1, x0:x1].copy(); ring[(y - y0):(y - y0 + h), (x - x0):(x - x0 + w)] = np.nan
        ring = ring[np.isfinite(ring)]
        frac = float(np.mean(np.abs(ring - zm) < 0.15)) if ring.size else 1.0
        if frac >= 0.20: continue
        cands.append((x, y, w, h, zm, cen[i]))
    if not cands:
        return None
    if last is not None:
        cands.sort(key=lambda c: (c[5][0] - last[0]) ** 2 + (c[5][1] - last[1]) ** 2)
    x, y, w, h, zm, c = cands[0]; last = c
    # full-res centre + depth from the inner 60% of the box
    X0, Y0, W, H = 2 * x, 2 * y, 2 * w, 2 * h
    inner = d16[Y0 + int(0.2 * H):Y0 + int(0.8 * H), X0 + int(0.2 * W):X0 + int(0.8 * W)].astype(np.float32) * scale
    inner = inner[(inner > 0.2) & (inner < 6)]
    Zs = float(np.median(inner)) if inner.size >= 5 else zm
    Zc = Zs + R_OFF
    u, v = X0 + W / 2.0, Y0 + H / 2.0
    P = np.array([(u - PX) * Zc / FX, (v - PY) * Zc / FY, Zc])
    out = {'box': (X0, Y0, W, H), 'u': u, 'v': v, 'P': P, 'dist': float(np.linalg.norm(P))}
    if up is not None:
        hgt = float(P.dot(up)); horiz = P - hgt * up
        out['height'] = hgt; out['range'] = float(np.linalg.norm(horiz))
    return out

# ---------------- 3. browser view ----------------
latest = {'jpg': None}
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.startswith('/stream'):
            self.send_response(200)
            self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=f'); self.end_headers()
            try:
                while True:
                    j = latest['jpg']
                    if j is not None:
                        self.wfile.write(b'--f\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n' % len(j) + j + b'\r\n')
                    time.sleep(0.07)
            except Exception:
                return
        else:
            self.send_response(200); self.send_header('Content-Type', 'text/html'); self.end_headers()
            self.wfile.write(b'<html><body style="margin:0;background:#111"><img src="/stream" style="width:100%"></body></html>')
class S(ThreadingMixIn, HTTPServer): daemon_threads = True
threading.Thread(target=S(('0.0.0.0', PORT), H).serve_forever, daemon=True).start()
print('Live view: open  http://192.168.55.1:%d  in the Mac browser' % PORT)

# ---------------- 4. main loop ----------------
n = 0; hits = 0; t0 = time.time(); last_print = 0; log = []
try:
    while True:
        ts, d, ir = grab(); n += 1
        r = detect(d)
        if r is not None: hits += 1
        now = time.time()
        if n % 3 == 0:
            im = cv2.cvtColor(ir, cv2.COLOR_GRAY2BGR)
            if r is not None:
                x, y, w, h = r['box']; cv2.rectangle(im, (x, y), (x + w, y + h), (0, 0, 255), 2)
                txt = 'dist %.2f m' % r['dist'] + ('  height %+.2f m  range %.2f m' % (r['height'], r['range']) if 'height' in r else '')
                cv2.putText(im, txt, (10, 25), 0, 0.7, (0, 255, 0), 2)
            cv2.putText(im, '%.0f fps' % (n / max(1e-3, now - t0)), (10, 470), 0, 0.6, (255, 255, 0), 2)
            latest['jpg'] = cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, 70])[1].tobytes()
        if now - last_print > 0.5:
            last_print = now
            fps = n / max(1e-3, now - t0)
            if r is None:
                print('%5.1f fps | no balloon' % fps)
            else:
                P = r['P']
                print('%5.1f fps | X %+.2f Y %+.2f Z %.2f m | dist %.2f m%s' % (fps, P[0], P[1], P[2], r['dist'],
                      ('  height %+.2f  range %.2f' % (r['height'], r['range'])) if 'height' in r else ''))
            sys.stdout.flush()
except KeyboardInterrupt:
    pass
finally:
    pipe.stop()
    print('\nframes %d, balloon found in %d (%.0f%%)' % (n, hits, 100.0 * hits / max(1, n)))
