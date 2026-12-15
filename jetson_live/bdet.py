# bdet.py — balloon detector module (Jetson, Python 3.6). Used by calib_pan.py and live.py.
# Starts the camera, reads "up" from the accelerometer, learns the empty background,
# then finds the balloon in every frame in a background thread.
import sys, time, threading, warnings
import numpy as np
import cv2
import pyrealsense2 as rs
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn

R_OFF = 0.085
BALLOON_D = 0.20

class Detector(object):
    def __init__(self, port=8080, bg_seconds=2.0, gap_min=0.25, gap_frac=0.12, ring_max=0.20):
        self.gap_min, self.gap_frac, self.ring_max = gap_min, gap_frac, ring_max
        self.up = self._read_up()
        self.pipe = rs.pipeline(); cfg = rs.config()
        cfg.enable_stream(rs.stream.depth, 848, 480, rs.format.z16, 90)
        cfg.enable_stream(rs.stream.infrared, 1, 848, 480, rs.format.y8, 90)
        prof = self.pipe.start(cfg)
        self.scale = prof.get_device().first_depth_sensor().get_depth_scale()
        ins = prof.get_stream(rs.stream.depth).as_video_stream_profile().get_intrinsics()
        self.FX, self.FY, self.PX, self.PY = ins.fx, ins.fy, ins.ppx, ins.ppy
        for _ in range(30): self.pipe.wait_for_frames()
        # world axes in camera coordinates: right, up, forward (horizontal)
        z = np.array([0, 0, 1.0]); f = z - z.dot(self.up) * self.up; self.fwd = f / np.linalg.norm(f)
        self.right = np.cross(self.fwd, self.up)
        self._learn_bg(bg_seconds)
        self.K3 = np.ones((3, 3), np.uint8); self.K7 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        self.last = None
        self.lock = threading.Lock()
        self.dets = []            # list of (t, world xyz, cam P)
        self.frames = 0; self.found = 0; self.t0 = time.time()
        self.jpg = None; self.overlay = None   # overlay(img) can be set by the caller
        self.depth = None                      # latest full-res depth (for clicks)
        self.click = None                      # (host time, world xyz, u, v) of the last browser click
        self.running = True
        threading.Thread(target=self._loop, daemon=True).start()
        self._serve(port)

    # ---- set-up ----
    def _read_up(self):
        print('Reading accelerometer for 2 s (keep the board still)...')
        p = rs.pipeline(); c = rs.config(); c.enable_stream(rs.stream.accel)
        p.start(c); acc = []; t_end = time.time() + 2.0
        while time.time() < t_end:
            for fr in p.wait_for_frames():
                if fr.is_motion_frame():
                    d = fr.as_motion_frame().get_motion_data(); acc.append([d.x, d.y, d.z])
        p.stop()
        a = np.mean(acc, 0)
        print('  camera tilt up %.1f deg, roll %.1f deg' % (np.degrees(np.arctan2(a[2], -a[1])), np.degrees(np.arctan2(a[0], -a[1]))))
        return a / np.linalg.norm(a)

    def _learn_bg(self, secs):
        print('Learning the EMPTY background for %.0f s — balloon and people out of view...' % secs)
        st = []; n = int(90 * secs)
        for i in range(n):
            d = np.asanyarray(self.pipe.wait_for_frames().get_depth_frame().get_data())
            if i % 3 == 0: st.append(d[::2, ::2].astype(np.float32) * self.scale)
        st = np.stack(st); st[st == 0] = np.nan
        with np.errstate(all='ignore'), warnings.catch_warnings():
            warnings.simplefilter('ignore'); bg = np.nanmedian(st, 0)
        self.BG = np.nan_to_num(bg, nan=0.0).astype(np.float32)
        print('  background ready.')

    def world(self, P):
        return np.array([P.dot(self.right), P.dot(self.up), P.dot(self.fwd)])

    # ---- detection ----
    def _detect(self, d16):
        sc = self.scale; z = d16[::2, ::2].astype(np.float32) * sc; BG = self.BG
        gap = np.maximum(self.gap_min, self.gap_frac * BG)
        near = (z > 0.2) & (z < 4.0) & ((BG == 0) | (z < BG - gap))
        m = cv2.morphologyEx(near.astype(np.uint8), cv2.MORPH_OPEN, self.K3)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, self.K7)
        n, lab, st, cen = cv2.connectedComponentsWithStats(m, 8)
        fxh = self.FX / 2.0; cands = []
        for i in range(1, n):
            x, y, w, h, area = st[i]
            if area < 20: continue
            if not (0.6 <= w / float(h) <= 1.6): continue
            zm = float(np.median(z[lab == i]))
            if zm > 4.0: continue
            size = max(w, h) * zm / fxh
            if not (BALLOON_D * 0.65 <= size <= BALLOON_D * 1.35): continue
            cnts = cv2.findContours((lab[y:y + h, x:x + w] == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2]
            if not cnts: continue
            per = cv2.arcLength(cnts[0], True)
            if 4 * np.pi * area / (per * per + 1e-9) < 0.6: continue
            x0, y0 = max(0, x - 4), max(0, y - 4); x1, y1 = min(z.shape[1], x + w + 4), min(z.shape[0], y + h + 4)
            ring = z[y0:y1, x0:x1].copy(); ring[(y - y0):(y - y0 + h), (x - x0):(x - x0 + w)] = np.nan
            ring = ring[np.isfinite(ring)]
            if ring.size and float(np.mean(np.abs(ring - zm) < 0.15)) >= self.ring_max: continue
            cands.append((x, y, w, h, zm, cen[i]))
        if not cands: return None
        if self.last is not None:
            cands.sort(key=lambda c: (c[5][0] - self.last[0]) ** 2 + (c[5][1] - self.last[1]) ** 2)
        x, y, w, h, zm, c = cands[0]; self.last = c
        X0, Y0, W, H = 2 * x, 2 * y, 2 * w, 2 * h
        inner = d16[Y0 + int(0.2 * H):Y0 + int(0.8 * H), X0 + int(0.2 * W):X0 + int(0.8 * W)].astype(np.float32) * sc
        inner = inner[(inner > 0.2) & (inner < 6)]
        Zc = (float(np.median(inner)) if inner.size >= 5 else zm) + R_OFF
        u, v = X0 + W / 2.0, Y0 + H / 2.0
        P = np.array([(u - self.PX) * Zc / self.FX, (v - self.PY) * Zc / self.FY, Zc])
        return (X0, Y0, W, H), P

    def _loop(self):
        while self.running:
            fs = self.pipe.wait_for_frames(); t = fs.get_timestamp() / 1000.0
            d = np.asanyarray(fs.get_depth_frame().get_data())
            ir = np.asanyarray(fs.get_infrared_frame(1).get_data())
            r = self._detect(d); self.frames += 1
            if self.frames % 3 == 0: self.depth = d.copy()
            if r is not None:
                box, P = r; self.found += 1
                with self.lock:
                    self.dets.append((t, self.world(P), P, box, time.time()))
                    if len(self.dets) > 400: self.dets = self.dets[-300:]
            if self.frames % 3 == 0:
                im = cv2.cvtColor(ir, cv2.COLOR_GRAY2BGR)
                if r is not None:
                    x, y, w, h = r[0]; cv2.rectangle(im, (x, y), (x + w, y + h), (0, 0, 255), 2)
                if self.click is not None:
                    cu, cv_ = int(self.click[2]), int(self.click[3])
                    cv2.drawMarker(im, (cu, cv_), (0, 255, 0), cv2.MARKER_CROSS, 30, 2)
                    cv2.putText(im, 'click: %.2f m' % self.click[4], (cu + 12, cv_ - 12), 0, 0.6, (0, 255, 0), 2)
                if self.overlay is not None:
                    try: self.overlay(im)
                    except Exception: pass
                self.jpg = cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, 70])[1].tobytes()

    def click_at(self, fx, fy):
        """fx, fy = click position as fractions of the picture; depth = median of an 11x11 patch"""
        d = self.depth
        if d is None: return None
        u = int(round(fx * 848)); v = int(round(fy * 480))
        u = min(max(u, 5), 842); v = min(max(v, 5), 474)
        patch = d[v - 5:v + 6, u - 5:u + 6].astype(np.float32) * self.scale
        patch = patch[(patch > 0.2) & (patch < 6)]
        if patch.size < 10: print('\n   click: no depth there, click again'); return None
        Z = float(np.median(patch)) + R_OFF          # surface -> balloon centre
        P = np.array([(u - self.PX) * Z / self.FX, (v - self.PY) * Z / self.FY, Z])
        W = self.world(P)
        self.click = (time.time(), W, u, v, float(np.linalg.norm(P)))
        print('\n   click: right %+.2f m, height %+.2f m, forward %.2f m (dist %.2f m)' % (W[0], W[1], W[2], self.click[4]))
        return W

    def recent(self, seconds=1.0):
        """detections from the last `seconds` (host time)"""
        now = time.time()
        with self.lock:
            return [d for d in self.dets if now - d[4] <= seconds]

    def stop(self):
        self.running = False; time.sleep(0.1)
        try: self.pipe.stop()
        except Exception: pass

    # ---- browser view ----
    def _serve(self, port):
        det = self
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                if self.path.startswith('/stream'):
                    self.send_response(200)
                    self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=f'); self.end_headers()
                    try:
                        while True:
                            j = det.jpg
                            if j is not None:
                                self.wfile.write(b'--f\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n' % len(j) + j + b'\r\n')
                            time.sleep(0.07)
                    except Exception:
                        return
                if self.path.startswith('/click'):
                    try:
                        q = dict(kv.split('=') for kv in self.path.split('?', 1)[1].split('&'))
                        det.click_at(float(q['x']), float(q['y']))
                    except Exception as e:
                        print('click error', e)
                    self.send_response(204); self.end_headers(); return
                self.send_response(200); self.send_header('Content-Type', 'text/html'); self.end_headers()
                self.wfile.write(b'<html><body style="margin:0;background:#111"><img src="/stream" style="width:100%;cursor:crosshair" '
                                 b'onclick="fetch(\'/click?x=\'+(event.offsetX/this.clientWidth)+\'&y=\'+(event.offsetY/this.clientHeight))">'
                                 b'<p style="color:#ccc;font:16px sans-serif">Click the middle of the balloon.</p></body></html>')
        class S(ThreadingMixIn, HTTPServer): daemon_threads = True
        threading.Thread(target=S(('0.0.0.0', port), H).serve_forever, daemon=True).start()
        print('Live view: http://192.168.55.1:%d' % port)
