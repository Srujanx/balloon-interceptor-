import argparse
import json
import os
import re
import signal
import sys
import time
import numpy as np
import pyrealsense2 as rs

ROOT = '/mnt/tossdata'
FPS = 90
W = 848
H = 480
stop = {'now': False}


def on_ctrl_c(sig, frm):
    if stop['now']:
        sys.exit(1)
    stop['now'] = True
    print('\nCtrl+C: stopping after this toss')


def next_id():
    best = 0
    for root, dirs, files in os.walk(ROOT):
        for d in dirs:
            m = re.match(r'^[tn](\d{4})$', d)
            if m:
                best = max(best, int(m.group(1)))
    return best + 1


def beep(msg):
    sys.stdout.write('\a' + msg + '\n')
    sys.stdout.flush()


def wait(p, secs):
    t_end = time.time() + secs
    while time.time() < t_end:
        if stop['now']:
            return
        p.wait_for_frames()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--session', required=True)
    ap.add_argument('--count', type=int, default=50)
    ap.add_argument('--seconds', type=float, default=4)
    ap.add_argument('--pause', type=float, default=8)
    ap.add_argument('--kind', default='toss',
                    choices=['toss', 'negative'])
    ap.add_argument('--colour', default='green')
    ap.add_argument('--notes', default='')
    a = ap.parse_args()

    if a.kind == 'toss':
        sdir = os.path.join(ROOT, a.session)
        prefix = 't'
    else:
        sdir = os.path.join(ROOT, 'neg')
        prefix = 'n'
    if not os.path.isdir(sdir):
        os.makedirs(sdir)

    csv = os.path.join(ROOT, 'sessions.csv')
    new = not os.path.exists(csv)
    with open(csv, 'a') as fh:
        if new:
            fh.write('session,date,kind,colour,notes\n')
        fh.write('%s,%s,%s,%s,"%s"\n' % (
            a.session, time.strftime('%Y-%m-%d %H:%M'),
            a.kind, a.colour, a.notes))

    os.sync()
    tid = next_id()    
    n = int(round(a.seconds * FPS))
    ir = np.zeros((n, H, W), np.uint8)
    dp = np.zeros((n, H, W), np.uint16)

    p = rs.pipeline()
    c = rs.config()
    c.enable_stream(rs.stream.infrared, 1,
                    W, H, rs.format.y8, FPS)
    c.enable_stream(rs.stream.depth,
                    W, H, rs.format.z16, FPS)
    p.start(c)
    signal.signal(signal.SIGINT, on_ctrl_c)
    saved = 0
    total_drops = 0
    try:
        for k in range(a.count):
            if stop['now']:
                break
            name = '%s%04d' % (prefix, tid)
            print('\n========== %s  (%d of %d) =========='
                  % (name, k + 1, a.count))
            for s in (3, 2, 1):
                beep('   %d' % s)
                wait(p, 1)
            beep('   GO!')
            fnum = []
            cts = []
            hts = []
            for i in range(n):
                f = p.wait_for_frames()
                d = f.get_depth_frame()
                r = f.get_infrared_frame(1)
                ir[i] = np.asanyarray(r.get_data())
                dp[i] = np.asanyarray(d.get_data())
                fnum.append(d.get_frame_number())
                cts.append(d.get_timestamp())
                hts.append(time.time())
            drops = 0
            for j in range(1, n):
                gap = fnum[j] - fnum[j - 1] - 1
                if gap > 0:
                    drops += gap
            t0 = time.time()
            out = os.path.join(sdir, name)
            os.makedirs(out)
            np.save(os.path.join(out, 'ir.npy'), ir)
            np.save(os.path.join(out, 'depth.npy'), dp)
            meta = {
                'id': name,
                'session': a.session,
                'kind': a.kind,
                'colour': a.colour,
                'notes': a.notes,
                'date': time.strftime('%Y-%m-%d %H:%M:%S'),
                'fps': FPS,
                'n_frames': n,
                'dropped': drops,
                'frame_numbers': fnum,
                'camera_ts_ms': cts,
                'host_ts': hts,
            }
            with open(os.path.join(out, 'meta.json'),
                      'w') as fh:
                json.dump(meta, fh)
            os.sync()
            st = time.time() - t0
            saved += 1
            total_drops += drops
            tid += 1
            print('saved %s: %d frames, dropped %d, '
                  'save %.1f s' % (name, n, drops, st))
            if k < a.count - 1:
                print('pick up the balloon...')
                wait(p, a.pause)
    finally:
        p.stop()
        print('\nDONE: %d saved, %d dropped frames total'
              % (saved, total_drops))


if __name__ == '__main__':
    main()
