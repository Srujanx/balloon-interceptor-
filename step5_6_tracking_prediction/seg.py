import numpy as np
from scipy.signal import savgol_filter
def clean_and_segment(t, w, gap=0.06, min_len=12):
    """drop outliers; split at time gaps and at hits (vertical velocity going from down to up).
    In free flight the vertical velocity only ever decreases, so any - to + change is a hand contact."""
    n = len(t)
    keep = np.ones(n, bool)
    for i in range(n):
        lo, hi = max(0, i - 3), min(n, i + 4)
        if np.linalg.norm(w[i] - np.median(w[lo:hi], 0)) > 0.15: keep[i] = False
    t, w = t[keep], w[keep]
    cuts = list(np.where(np.diff(t) > gap)[0] + 1)
    segs = []
    for a, b in zip([0] + cuts, cuts + [len(t)]):
        if b - a < min_len: continue
        tt, yy = t[a:b], w[a:b, 1]
        if b - a >= 9:
            ys = savgol_filter(yy, 9, 2)
            vy = np.gradient(ys, tt)
        else:
            vy = np.zeros(b - a)
        sub = [0]
        i = 0
        while i < len(vy):
            if vy[i] < -0.25:
                j = i + 1
                while j < len(vy) and j < i + 12 and vy[j] < 0.25: j += 1
                if j < len(vy) and j < i + 12 and vy[j] >= 0.25:
                    c = int(np.argmin(ys[i:j + 1])) + i     # lowest point = contact
                    if c - sub[-1] > 4: sub.append(c)
                    i = j
            i += 1
        sub.append(b - a)
        for s0, s1 in zip(sub[:-1], sub[1:]):
            s0b = s0 + (4 if s0 > 0 else 0); s1b = s1 - (4 if s1 < b - a else 0)
            if s1b - s0b >= min_len: segs.append((a + s0b, a + s1b))
    return t, w, segs
