import json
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
s = prof.get_stream(rs.stream.infrared, 1)
i = s.as_video_stream_profile().get_intrinsics()
sn = dev.get_info(rs.camera_info.serial_number)
out = {
    'width': i.width,
    'height': i.height,
    'fx': i.fx,
    'fy': i.fy,
    'ppx': i.ppx,
    'ppy': i.ppy,
    'coeffs': list(i.coeffs),
    'depth_scale': sens.get_depth_scale(),
    'serial': sn,
    'camera_height_m': 0.30,
    'camera_tilt_deg': 20,
}
p.stop()
path = '/mnt/tossdata/intrinsics.json'
with open(path, 'w') as fh:
    json.dump(out, fh, indent=2)
print(json.dumps(out, indent=2))
