import numpy as np, json, sys
exec(open('step56.py').read().split('# ---- 2.')[0])      # gravity dirs + segments
from balloon_model import Physics, BalloonKF
ph = json.load(open('physics.json')); PHYS = Physics(ph['g_eff'], ph['k'])
HZ = [0.1, 0.2, 0.3, 0.4, 0.5]
def run(split, q, r, use_phys, minprev=15):
    err = {h: [] for h in HZ}
    for k in A.files:
        if SPLIT.get(k) != split: continue
        for t, p in SEGS[k]:
            w = W(k[:3], p)
            kf = BalloonKF(q, r, PHYS if use_phys else None)
            for i in range(len(t)):
                x = kf.update(t[i], w[i])
                if i + 1 < minprev: continue
                for h in HZ:
                    j = np.searchsorted(t, t[i] + h)
                    if j >= len(t) or abs(t[j] - t[i] - h) > 0.006: continue
                    if use_phys: pp, _ = PHYS.predict(x[:3], x[3:], h)
                    else: pp = x[:3] + x[3:] * h
                    err[h].append(np.linalg.norm(pp - w[j]))
    return err
if __name__ == '__main__':
    for use in (False, True):
        best = None
        for q in (1, 3, 10, 30, 100):
            for r in (0.005, 0.01, 0.02):
                e = run('train', q, r, use)
                score = np.mean(e[0.1]) + np.mean(e[0.3])
                if best is None or score < best[0]: best = (score, q, r)
        print('physics' if use else 'const-vel', 'best on TRAIN: q=%g r=%g' % best[1:])
        e = run('test', best[1], best[2], use)
        print('  TEST mean error (cm):', '  '.join('%dms=%.1f (n=%d)' % (h * 1000, 100 * np.mean(e[h]), len(e[h])) for h in HZ))
        print('  TEST median (cm):    ', '  '.join('%dms=%.1f' % (h * 1000, 100 * np.median(e[h])) for h in HZ))
