import sys
import numpy as np
import pyrealsense2 as rs

a = [int(v) for v in sys.argv[1:6]]
x0, y0, x1, y1, dpx = a
ds = np.load('chk_depth.npy')
scale = float(np.load('chk_scale.npy')[0])
valid = []
meds = []
for d in ds:
    roi = d[y0:y1, x0:x1]
    nz = roi[roi > 0]
    valid.append(nz.size / float(roi.size))
    if nz.size:
        meds.append(np.median(nz) * scale)
z = np.median(meds)
p = rs.pipeline()
c = rs.config()
c.enable_stream(rs.stream.infrared, 1,
                848, 480, rs.format.y8, 90)
prof = p.start(c)
s = prof.get_stream(rs.stream.infrared, 1)
vs = s.as_video_stream_profile()
fx = vs.get_intrinsics().fx
p.stop()
print('valid  = %.1f %%' % (100 * np.mean(valid)))
print('depth  = %.3f m' % z)
print('jitter = %.1f cm' % (100 * np.std(meds)))
print('fx     = %.1f px' % fx)
print('width  = %.1f cm' % (100 * dpx * z / fx))
