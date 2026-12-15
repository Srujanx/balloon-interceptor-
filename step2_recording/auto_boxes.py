import glob
import json
import os
import sys
import time
import numpy as np
import cv2

ROOT = '/mnt/tossdata'
BALLOON_M = 0.20
TOL = 0.35
SEP = 0.25
SEP_REL = 0.12
Z_MAX = 4.0
MIN_CIRC = 0.6
RING_MAX = 0.2

with open(os.path.join(ROOT, 'intrinsics.json')) as fh:
    K = json.load(fh)
FXH = K['fx'] / 2.0
DS = K['depth_scale']
K3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
K7 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))


def ring_same(d, x, y, w, h, z):
    m = max(w, h) // 2 + 2
    y0 = max(0, y - m)
    x0 = max(0, x - m)
    reg = d[y0:y + h + m, x0:x + w + m].astype(np.float32)
    keep = np.ones(reg.shape, bool)
    keep[y - y0:y - y0 + h, x - x0:x - x0 + w] = False
    r = reg[keep]
    r = r[r > 0]
    if r.size < 10:
        return 1.0
    return float(np.mean(np.abs(r - z / DS) < 0.15 / DS))


def find(d, lim, okd, prev, gap):
    near = okd & (d > 0) & (d < lim)
    m3 = cv2.morphologyEx(near.astype(np.uint8) * 255,
                          cv2.MORPH_OPEN, K3)
    m7 = cv2.morphologyEx(m3, cv2.MORPH_OPEN, K7)
    cands = []
    for m in (m3, m7):
        res = cv2.findContours(m, cv2.RETR_EXTERNAL,
                               cv2.CHAIN_APPROX_SIMPLE)
        for c in res[-2]:
            a = cv2.contourArea(c)
            if a < 8:
                continue
            per = cv2.arcLength(c, True)
            if 4 * np.pi * a / (per * per) < MIN_CIRC:
                continue
            x, y, w, h = cv2.boundingRect(c)
            if not 0.6 < w / float(h) < 1.6:
                continue
            mask = np.zeros(d.shape, np.uint8)
            cv2.drawContours(mask, [c], -1, 1, -1)
            vals = d[(mask > 0) & (d > 0)]
            if vals.size < 5:
                continue
            z = np.median(vals) * DS
            if z > Z_MAX:
                continue
            (ex, ey), r = cv2.minEnclosingCircle(c)
            size = 2 * r * z / FXH
            if abs(size - BALLOON_M) > TOL * BALLOON_M:
                continue
            if ring_same(d, x, y, w, h, z) > RING_MAX:
                continue
            cands.append((x, y, w, h, ex, ey))
    if not cands:
        return None
    if prev is not None:
        px = prev[0] + prev[2] / 2.0
        py = prev[1] + prev[3] / 2.0

        def dist(b):
            return (b[4] - px) ** 2 + (b[5] - py) ** 2
        if gap <= 5:
            lim2 = (10 + 8 * gap) ** 2
            cands = [b for b in cands if dist(b) <= lim2]
            if not cands:
                return None
        cands.sort(key=dist)
    else:
        cands.sort(key=lambda b: -b[2] * b[3])
    return [int(v) for v in cands[0][:4]]


def run(tdir):
    dp = np.load(os.path.join(tdir, 'depth.npy'),
                 mmap_mode='r')
    n = dp.shape[0]
    dsm = np.empty((n, dp.shape[1] // 2, dp.shape[2] // 2),
                   np.uint16)
    for i in range(n):
        dsm[i] = np.asarray(dp[i])[::2, ::2]
    tmp = dsm[::4].copy()
    tmp[tmp == 0] = 65535
    bgd = np.median(tmp, axis=0).astype(np.float32)
    okd = bgd < 65535
    lim = bgd - np.maximum(SEP / DS, SEP_REL * bgd)
    boxes = []
    prev = None
    last = -999
    for i in range(n):
        gap = i - last
        p = prev if gap <= 30 else None
        b = find(dsm[i], lim, okd, p, gap)
        if b is not None:
            prev = b
            last = i
            b = [2 * v for v in b]
        boxes.append(b)
    with open(os.path.join(tdir, 'boxes.json'), 'w') as fh:
        json.dump(boxes, fh)
    return sum(1 for b in boxes if b)


def main():
    args = sys.argv[1:]
    if args == ['--all']:
        dirs = sorted(glob.glob(ROOT + '/s*/t*'))
        dirs += sorted(glob.glob(ROOT + '/t30/t*'))
        dirs += sorted(glob.glob(ROOT + '/neg/n*'))
    else:
        dirs = []
        for a in args:
            p = os.path.join(ROOT, a)
            if os.path.exists(os.path.join(p, 'depth.npy')):
                dirs.append(p)
            else:
                dirs += sorted(glob.glob(p + '/[tn]*'))
    flag = []
    t0 = time.time()
    for d in dirs:
        k = run(d)
        name = os.path.relpath(d, ROOT)
        print('%-12s boxed %3d frames' % (name, k),
              flush=True)
        if not name.startswith('neg') and k < 30:
            flag.append(name)
    print('done %d in %.0f s' % (len(dirs), time.time() - t0))
    print('flagged (<30 boxed):',
          ' '.join(flag) if flag else 'none')


if __name__ == '__main__':
    main()
