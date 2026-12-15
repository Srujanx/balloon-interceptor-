import json
import os
import sys
import numpy as np
import cv2

ROOT = '/mnt/tossdata'
name = sys.argv[1]
d = os.path.join(ROOT, name)
ir = np.load(os.path.join(d, 'ir.npy'), mmap_mode='r')
dp = np.load(os.path.join(d, 'depth.npy'), mmap_mode='r')
boxes = None
bp = os.path.join(d, 'boxes.json')
if os.path.exists(bp):
    with open(bp) as fh:
        boxes = json.load(fh)
tag = name.replace('/', '_')
home = os.path.expanduser('~/balloon')
out = os.path.join(home, 'prev_%s.mp4' % tag)
fourcc = cv2.VideoWriter_fourcc(*'mp4v')
vw = cv2.VideoWriter(out, fourcc, 30, (848, 240))
for i in range(len(ir)):
    g = np.array(ir[i])
    a = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
    z = np.array(dp[i])
    s = np.clip(z, 0, 4000) / 4000.0 * 255
    b = cv2.applyColorMap(s.astype(np.uint8),
                          cv2.COLORMAP_JET)
    b[z == 0] = 0
    if boxes and boxes[i]:
        x, y, w, h = boxes[i]
        for im in (a, b):
            cv2.rectangle(im, (x, y), (x + w, y + h),
                          (0, 255, 0), 2)
    f = cv2.resize(np.hstack([a, b]), (848, 240))
    cv2.putText(f, '%s  frame %03d' % (name, i),
                (5, 15), cv2.FONT_HERSHEY_SIMPLEX,
                0.45, (255, 255, 255), 1)
    vw.write(f)
vw.release()
print('wrote', out)
