# extract_tracks.py  (Step 5, Jetson, Python 3.6)
# For every toss: box centre + median depth (middle 60% of the box) per boxed frame.
# Output: ~/balloon/raw_tracks.npz  (one array per toss, small file)
# Columns: t_ms (camera time from first frame), u, v (box centre px), z_m (median depth),
#          valid_frac (valid depth inside the inner box), w, h (box px)
import os, sys, json, time
import numpy as np

ROOT = '/mnt/tossdata'
SESSIONS = ['s01', 't30', 's02', 's03']
OUT = os.path.expanduser('~/balloon/raw_tracks.npz')

intr = json.load(open(os.path.join(ROOT, 'intrinsics.json')))
scale = intr['depth_scale']

out = {}
t_start = time.time()
tosses = []
for s in SESSIONS:
    d = os.path.join(ROOT, s)
    if not os.path.isdir(d):
        print('STOP: missing session folder', d)
        sys.exit(1)
    for t in sorted(os.listdir(d)):
        if t.startswith('t') and os.path.isfile(os.path.join(d, t, 'boxes.json')):
            tosses.append((s, t))
print('tosses found:', len(tosses), '(expect 168)')
sys.stdout.flush()

for i, (s, t) in enumerate(tosses):
    d = os.path.join(ROOT, s, t)
    meta = json.load(open(os.path.join(d, 'meta.json')))
    boxes = json.load(open(os.path.join(d, 'boxes.json')))
    ts = np.array(meta['camera_ts_ms'], dtype=np.float64)
    depth = np.load(os.path.join(d, 'depth.npy'), mmap_mode='r')
    n = min(len(boxes), depth.shape[0], len(ts))
    rows = []
    for f in range(n):
        b = boxes[f]
        if b is None:
            continue
        x, y, w, h = b
        x0 = int(round(x + 0.2 * w)); x1 = int(round(x + 0.8 * w))
        y0 = int(round(y + 0.2 * h)); y1 = int(round(y + 0.8 * h))
        x0 = max(0, x0); y0 = max(0, y0)
        x1 = min(depth.shape[2], max(x1, x0 + 1)); y1 = min(depth.shape[1], max(y1, y0 + 1))
        patch = np.asarray(depth[f, y0:y1, x0:x1]).astype(np.float64) * scale
        valid = patch[(patch > 0.2) & (patch < 6.0)]
        frac = valid.size / float(patch.size)
        z = float(np.median(valid)) if valid.size >= 5 else np.nan
        rows.append([ts[f] - ts[0], x + w / 2.0, y + h / 2.0, z, frac, w, h])
    out[s + '_' + t] = np.array(rows, dtype=np.float64).reshape(-1, 7)
    ok = int(np.sum(np.isfinite(out[s + '_' + t][:, 3])))
    print('%3d/%d %s/%s boxed=%d depth_ok=%d  (%.0f s)' % (i + 1, len(tosses), s, t,
          len(rows), ok, time.time() - t_start))
    sys.stdout.flush()

np.savez_compressed(OUT, **out)
print('DONE ->', OUT, '| tosses:', len(out), '| size KB:', os.path.getsize(OUT) // 1024)
