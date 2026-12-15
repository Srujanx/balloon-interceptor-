# shots.py — run on the Mac.  Step 1: python3 shots.py      Step 2: python3 shots.py x0 y0 x1 y1
# Finds the 5 shots in the slow-motion video and saves small pictures for Claude.
import sys, os
try:
    import cv2, numpy as np
except ImportError:
    print("MISSING: run   pip3 install opencv-python numpy   then try again"); sys.exit(1)

import glob
VID = os.environ.get('VID') or max([p for p in glob.glob(os.path.expanduser('~/Desktop/*.MOV')) + glob.glob(os.path.expanduser('~/Desktop/*.mov'))
                                    if 'fire_small' not in p], key=os.path.getmtime)
print('video:', VID)
OUT = os.path.expanduser('~/Desktop/shots')
os.makedirs(OUT, exist_ok=True)
cap = cv2.VideoCapture(VID)
fps = cap.get(cv2.CAP_PROP_FPS); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
print('fps=%.2f frames=%d seconds=%.1f' % (fps, n, n / max(fps, 1)))

if len(sys.argv) > 1 and sys.argv[1] == 'roi':
    # flicker-proof motion inside a region (full-res pixels)
    x0, y0, x1, y1 = [int(v) for v in sys.argv[2:6]]
    prev = None; mot = []
    for i in range(n):
        ok, f = cap.read()
        if not ok: break
        g = cv2.cvtColor(f[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
        g = cv2.resize(g, (max(8, (x1 - x0) // 4), max(8, (y1 - y0) // 4))).astype(np.float32)
        g = (g - g.mean()) / (g.std() + 1e-6)
        mot.append(0.0 if prev is None else float(np.mean(np.abs(g - prev))))
        prev = g
    np.save(os.path.join(OUT, 'motion_roi.npy'), np.array(mot))
    print('saved motion_roi.npy in', OUT)
    sys.exit(0)

if len(sys.argv) == 1:
    # pass 1: motion per frame + an overview picture
    prev = None; mot = []; mid = None
    for i in range(n):
        ok, f = cap.read()
        if not ok: break
        if i == n // 2: mid = f.copy()
        g = cv2.cvtColor(cv2.resize(f, (160, 90)), cv2.COLOR_BGR2GRAY).astype(np.int16)
        mot.append(0 if prev is None else float(np.mean(np.abs(g - prev))))
        prev = g
    mot = np.array(mot); np.save(os.path.join(OUT, 'motion.npy'), mot)
    h, w = mid.shape[:2]
    ov = cv2.resize(mid, (960, int(960 * h / w)))
    for x in range(0, 960, 80):
        cv2.line(ov, (x, 0), (x, ov.shape[0]), (0, 255, 255), 1)
        cv2.putText(ov, str(int(x * w / 960)), (x + 2, 12), 0, 0.35, (0, 255, 255), 1)
    for y in range(0, ov.shape[0], 60):
        cv2.line(ov, (0, y), (960, y), (0, 255, 255), 1)
        cv2.putText(ov, str(int(y * w / 960)), (2, y + 12), 0, 0.35, (0, 255, 255), 1)
    cv2.imwrite(os.path.join(OUT, 'overview.jpg'), ov, [cv2.IMWRITE_JPEG_QUALITY, 80])
    # motion plot as a picture
    W, H = 1200, 300; pl = np.full((H, W, 3), 255, np.uint8)
    m = mot / (mot.max() + 1e-9)
    pts = np.stack([np.linspace(0, W - 1, len(m)), H - 10 - m * (H - 20)], 1).astype(np.int32)
    cv2.polylines(pl, [pts], False, (200, 0, 0), 1)
    for s in range(0, int(len(m) / fps) + 1):
        x = int(s * fps / len(m) * W); cv2.line(pl, (x, 0), (x, 8), (0, 0, 0), 1)
        cv2.putText(pl, str(s), (x + 1, 20), 0, 0.35, (0, 0, 0), 1)
    cv2.imwrite(os.path.join(OUT, 'motion.png'), pl)
    print('saved overview.jpg, motion.png, motion.npy in', OUT)
else:
    # pass 2: crop sheets around each frame list given in shots.txt (written by Claude) or around peaks
    x0, y0, x1, y1 = [int(v) for v in sys.argv[1:5]]
    starts = [int(v) for v in open(os.path.join(OUT, 'starts.txt')).read().split()]
    span = int(sys.argv[5]) if len(sys.argv) > 5 else 120
    step = int(sys.argv[6]) if len(sys.argv) > 6 else 2
    for si, s0 in enumerate(starts):
        tiles = []
        cap.set(cv2.CAP_PROP_POS_FRAMES, s0)
        for k in range(span):
            ok, f = cap.read()
            if not ok: break
            if k % step: continue
            c = f[y0:y1, x0:x1]
            sc = (float(sys.argv[7]) if len(sys.argv) > 7 else 200.0) / max(c.shape[:2])
            c = cv2.resize(c, (int(c.shape[1] * sc), int(c.shape[0] * sc)))
            cv2.putText(c, str(s0 + k), (3, 14), 0, 0.45, (0, 0, 255), 1)
            tiles.append(c)
        cols = 10; th, tw = tiles[0].shape[:2]
        rows = (len(tiles) + cols - 1) // cols
        sheet = np.zeros((rows * th, cols * tw, 3), np.uint8)
        for i, t in enumerate(tiles):
            r, c_ = divmod(i, cols); sheet[r * th:(r + 1) * th, c_ * tw:(c_ + 1) * tw] = t[:th, :tw]
        cv2.imwrite(os.path.join(OUT, 'shot%d.jpg' % (si + 1)), sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])
    print('saved', len(starts), 'sheets in', OUT)
