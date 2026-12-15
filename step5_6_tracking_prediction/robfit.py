import numpy as np
def irls(M, y, it=20, c=1.5):
    w = np.ones(len(y))
    for _ in range(it):
        sw = np.sqrt(w)
        sol = np.linalg.lstsq(M * sw[:, None], y * sw, rcond=None)[0]
        r = y - M @ sol
        s = 1.4826 * np.median(np.abs(r)) + 1e-9
        u = np.abs(r) / (c * s)
        w = np.where(u <= 1, 1.0, 1.0 / u)
    return sol, s
def fit_cam(V, Acc):
    sp = np.linalg.norm(V, axis=1)
    M = np.zeros((3 * len(V), 4)); y = Acc.reshape(-1)
    for j in range(3): M[j::3, j] = 1; M[j::3, 3] = -(sp * V[:, j])
    return irls(M, y)
