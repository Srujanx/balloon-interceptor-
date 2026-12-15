import numpy as np, json
from scipy.signal import savgol_filter
from common import *; from seg import *
A = np.load('raw_tracks.npz')
SP = json.load(open('splits.json'))
SPLIT = {}
for s in ('train', 'val', 'test'):
    for x in SP[s]: SPLIT[x.replace('/', '_')] = s
def segments(key, frame='world', tilt=None):
    t, p = cam_xyz(A[key])
    w = to_world(p, TILT[key[:3]] if tilt is None else tilt)
    t2, w2, S = clean_and_segment(t, w)
    # keep the same rows in camera frame
    _, p2, _ = clean_and_segment(t, p) if frame == 'cam' else (None, None, None)
    out = []
    for a, b in S:
        out.append((t2[a:b], (p2 if frame == 'cam' else w2)[a:b]))
    return out
def deriv(t, x, win=11):
    if len(t) < win + 4: return None
    dt = np.median(np.diff(t))
    v = savgol_filter(x, win, 2, deriv=1, delta=dt, axis=0)
    a = savgol_filter(x, win, 2, deriv=2, delta=dt, axis=0)
    h = win // 2
    return v[h:-h], a[h:-h]
