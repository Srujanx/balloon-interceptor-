import time
import numpy as np
import cv2
import pyrealsense2 as rs

p = rs.pipeline()
c = rs.config()
c.enable_stream(rs.stream.infrared, 1,
                848, 480, rs.format.y8, 90)
c.enable_stream(rs.stream.depth,
                848, 480, rs.format.z16, 90)
prof = p.start(c)
dev = prof.get_device()
sens = dev.first_depth_sensor()
scale = sens.get_depth_scale()
for i in range(8, 0, -1):
    print('\a%d...' % i, flush=True)
    time.sleep(1)
for _ in range(10):
    p.wait_for_frames()
irs = []
ds = []
for _ in range(90):
    f = p.wait_for_frames()
    ir = f.get_infrared_frame(1).get_data()
    d = f.get_depth_frame().get_data()
    irs.append(np.asanyarray(ir).copy())
    ds.append(np.asanyarray(d).copy())
p.stop()
np.save('chk_ir.npy', np.array(irs))
np.save('chk_depth.npy', np.array(ds))
np.save('chk_scale.npy', np.array([scale]))
cv2.imwrite('chk.png', irs[45])
print('saved, scale =', scale)
