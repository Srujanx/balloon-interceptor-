import numpy as np, json
from fitlib import A, SPLIT, deriv
from common import cam_xyz
from seg import clean_and_segment
from robfit import irls, fit_cam
SESS = ['s01', 't30', 's02', 's03']
# ---- 1. gravity direction per session from TRAIN free flight (camera frame) ----
def cam_segments(key):
    t, p = cam_xyz(A[key])
    # segment using a rough world frame (only the vertical matters for hit detection)
    th = np.radians(25.0); up = np.array([0, -np.cos(th), np.sin(th)])
    w = np.stack([p[:, 0], p @ up, p[:, 2]], 1)
    n = len(t); keep = np.ones(n, bool)
    for i in range(n):
        lo, hi = max(0, i - 3), min(n, i + 4)
        if np.linalg.norm(p[i] - np.median(p[lo:hi], 0)) > 0.15: keep[i] = False
    t, p, w = t[keep], p[keep], w[keep]
    _, _, S = clean_and_segment(t, w)
    return [(t[a:b], p[a:b]) for a, b in S]
SEGS = {k: cam_segments(k) for k in A.files}
gdir = {}
for s in SESS:
    V, Ac = [], []
    for k in A.files:
        if k[:3] != s or SPLIT.get(k) != 'train': continue
        for t, p in SEGS[k]:
            d = deriv(t, p, 15)
            if d is not None: V.append(d[0]); Ac.append(d[1])
    sol, _ = fit_cam(np.concatenate(V), np.concatenate(Ac))
    g = sol[:3]; gdir[s] = g / np.linalg.norm(g)
def basis(s):
    up = -gdir[s]
    zc = np.array([0, 0, 1.0]); fwd = zc - (zc @ up) * up; fwd /= np.linalg.norm(fwd)
    right = np.cross(up, fwd)
    return np.stack([right, up, fwd])        # rows: world X(right), Y(up), Z(fwd) in camera coords
def W(s, p): return p @ basis(s).T
# ---- 2. fit g_eff and k in the world frame on TRAIN ----
V, Ac = [], []
for k in A.files:
    if SPLIT.get(k) != 'train': continue
    for t, p in SEGS[k]:
        d = deriv(t, W(k[:3], p), 15)
        if d is not None: V.append(d[0]); Ac.append(d[1])
V = np.concatenate(V); Ac = np.concatenate(Ac); sp = np.linalg.norm(V, axis=1)
# a = -g_eff * Yhat - k |v| v
M = np.zeros((3 * len(V), 2)); y = Ac.reshape(-1)
M[1::3, 0] = -1
for j in range(3): M[j::3, 1] = -(sp * V[:, j])
(g_eff, kdrag), resid = irls(M, y)
print('TRAIN fit: g_eff=%.3f m/s^2  k=%.3f 1/m  (n=%d samples, robust resid %.2f m/s^2)' % (g_eff, kdrag, len(V), resid))
for s in SESS:
    g = gdir[s]; print('  %s gravity dir (cam) %s  tilt=%.1f deg  roll=%.1f deg' % (s, g.round(3),
          np.degrees(np.arctan2(-g[2], g[1])), np.degrees(np.arctan2(g[0], g[1]))))
json.dump({'g_eff': float(g_eff), 'k': float(kdrag), 'n_train_samples': int(len(V)),
           'gravity_dir_cam': {s: gdir[s].round(5).tolist() for s in SESS},
           'note': 'a = g_eff*down - k*|v|*v (world frame, metres, seconds). Fitted on train tosses, Savitzky-Golay window 15. Balloon centre = surface median + 0.085 m.'},
          open('physics.json', 'w'), indent=1)
