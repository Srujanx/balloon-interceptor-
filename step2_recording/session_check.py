import json
import os
import random
import subprocess
import sys

ROOT = '/mnt/tossdata'
s = sys.argv[1]
sd = os.path.join(ROOT, s)
ts = sorted(d for d in os.listdir(sd)
            if d[0] in 'tn')
size = 0
bad = []
for t in ts:
    td = os.path.join(sd, t)
    for f in os.listdir(td):
        size += os.path.getsize(os.path.join(td, f))
    with open(os.path.join(td, 'meta.json')) as fh:
        m = json.load(fh)
    if m['dropped'] > 0:
        bad.append('%s (%d)' % (t, m['dropped']))
st = os.statvfs(ROOT)
free = st.f_bavail * st.f_frsize / 1e9
print('session :', s)
print('tosses  :', len(ts))
print('size    : %.1f GB' % (size / 1e9))
print('dropped :', ', '.join(bad) if bad else 'none')
print('free    : %.0f GB' % free)
here = os.path.dirname(os.path.abspath(__file__))
prev = os.path.join(here, 'preview.py')
for t in random.sample(ts, min(3, len(ts))):
    subprocess.call(['python3', prev, s + '/' + t])
