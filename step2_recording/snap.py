import time
import numpy as np
import cv2
import pyrealsense2 as rs

p = rs.pipeline()
c = rs.config()
c.enable_stream(rs.stream.infrared, 1,
                848, 480, rs.format.y8, 90)
p.start(c)
for i in range(8, 0, -1):
    print('\a%d...' % i, flush=True)
    time.sleep(1)
for _ in range(10):
    f = p.wait_for_frames()
ir = f.get_infrared_frame(1).get_data()
cv2.imwrite('view.png', np.asanyarray(ir))
p.stop()
print('saved view.png')

