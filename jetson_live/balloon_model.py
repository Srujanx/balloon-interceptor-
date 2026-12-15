# balloon_model.py — Kalman filter + drag-physics predictor (Python 3.6 / numpy 1.19 compatible)
import numpy as np

class Physics(object):
    def __init__(self, g_eff, k):
        self.g, self.k = float(g_eff), float(k)
    def acc(self, v):
        a = -self.k * np.linalg.norm(v) * v
        a[1] -= self.g            # world Y is up
        return a
    def predict(self, p, v, horizon, step=0.005):
        """position after `horizon` seconds; returns (p, v)."""
        p = np.array(p, float); v = np.array(v, float)
        n = max(1, int(round(horizon / step))); h = horizon / n
        for _ in range(n):
            a = self.acc(v)
            v = v + a * h
            p = p + v * h
        return p, v
    def path(self, p, v, horizon, step=0.01):
        p = np.array(p, float); v = np.array(v, float); out = [p.copy()]
        for _ in range(int(round(horizon / step))):
            p, v = self.predict(p, v, step, step / 2.0); out.append(p.copy())
        return np.array(out)

class BalloonKF(object):
    """Tuned on train tosses (Dec 13): physics KF q=0.3 r=0.03; const-vel KF q=10 r=0.02.
    state [x y z vx vy vz] in the world frame (Y up). physics=None -> constant velocity."""
    def __init__(self, q, r, physics=None):
        self.q, self.r, self.phys = float(q), float(r), physics
        self.x = None; self.P = None; self.t = None; self.n = 0
    def reset(self):
        self.x = None; self.n = 0
    def update(self, t, z):
        z = np.asarray(z, float)
        if self.x is None:
            self.x = np.concatenate([z, np.zeros(3)])
            self.P = np.diag([self.r ** 2] * 3 + [4.0] * 3)
            self.t = t; self.n = 1
            return self.x
        dt = max(1e-4, t - self.t); self.t = t
        p, v = self.x[:3], self.x[3:]
        a = self.phys.acc(v) if self.phys is not None else np.zeros(3)
        self.x = np.concatenate([p + v * dt + 0.5 * a * dt * dt, v + a * dt])
        F = np.eye(6); F[:3, 3:] = np.eye(3) * dt
        Q = np.zeros((6, 6)); q = self.q
        Q[:3, :3] = np.eye(3) * q * dt ** 3 / 3; Q[:3, 3:] = Q[3:, :3] = np.eye(3) * q * dt ** 2 / 2
        Q[3:, 3:] = np.eye(3) * q * dt
        self.P = F.dot(self.P).dot(F.T) + Q
        S = self.P[:3, :3] + np.eye(3) * self.r ** 2
        K = self.P[:, :3].dot(np.linalg.inv(S))
        self.x = self.x + K.dot(z - self.x[:3])
        self.P = self.P - K.dot(self.P[:3, :])
        self.n += 1
        return self.x
    def cov_trace(self):
        return float(np.trace(self.P[:3, :3]))
