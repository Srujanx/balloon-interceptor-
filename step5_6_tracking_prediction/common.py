import numpy as np, json
I = json.load(open('intrinsics.json'))
FX, FY, PX, PY = I['fx'], I['fy'], I['ppx'], I['ppy']
R_OFF = 0.085   # surface median -> balloon centre (20 cm balloon, inner 60% of box)
TILT = {'s01': 20.0, 't30': 30.0, 's02': 30.0, 's03': 30.0}
def cam_xyz(r):
    t = r[:, 0] / 1000.0
    z = r[:, 3] + R_OFF
    x = (r[:, 1] - PX) * z / FX
    y = (r[:, 2] - PY) * z / FY
    return t, np.stack([x, y, z], 1)
def to_world(p, tilt_deg):
    # camera: x right, y down, z forward; camera pitched UP by tilt.
    # world: X right, Y UP, Z forward (horizontal)
    th = np.radians(tilt_deg)
    up_c = np.array([0, -np.cos(th), np.sin(th)])     # world up in camera coords
    fwd_c = np.array([0, np.sin(th), np.cos(th)])     # world horizontal-forward in camera coords
    return np.stack([p[:, 0], p @ up_c, p @ fwd_c], 1)
