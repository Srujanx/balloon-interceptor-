import glob
import json
import os
import random

ROOT = '/mnt/tossdata'
SESSIONS = ['s01', 't30', 's02', 's03']


def split(names):
    names = sorted(names)
    random.Random(42).shuffle(names)
    n = len(names)
    a = int(round(n * 0.70))
    b = int(round(n * 0.85))
    return names[:a], names[a:b], names[b:]


tosses = []
for s in SESSIONS:
    for d in sorted(glob.glob(os.path.join(ROOT, s, 't*'))):
        tosses.append(s + '/' + os.path.basename(d))
negs = ['neg/' + os.path.basename(d) for d in
        sorted(glob.glob(os.path.join(ROOT, 'neg', 'n*')))]

tt, tv, te = split(tosses)
nt, nv, ne = split(negs)
out = {'seed': 42,
       'train': tt, 'val': tv, 'test': te,
       'neg_train': nt, 'neg_val': nv, 'neg_test': ne}
with open(os.path.join(ROOT, 'splits.json'), 'w') as fh:
    json.dump(out, fh, indent=1)
print('tosses train/val/test: %d / %d / %d'
      % (len(tt), len(tv), len(te)))
print('neg    train/val/test: %d / %d / %d'
      % (len(nt), len(nv), len(ne)))
