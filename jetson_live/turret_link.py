# turret_link.py — talks to the Pi in a SEPARATE PROCESS so the heartbeat never starves (Python 3.6).
import time, multiprocessing as mp

def _run(port, baud, cmd_q, rep_q, stop):
    import serial
    ser = serial.Serial(port, baud, timeout=0)
    n = 0; nxt = time.monotonic(); buf = b''
    while not stop.is_set():
        ser.write(('HB %d\n' % n).encode()); n += 1
        while True:
            try: c = cmd_q.get_nowait()
            except Exception: break
            ser.write((c + '\n').encode()); rep_q.put((time.time(), 'SENT ' + c))
        buf += ser.read(256)
        while b'\n' in buf:
            line, buf = buf.split(b'\n', 1)
            s = line.decode('ascii', 'replace').strip()
            if s: rep_q.put((time.time(), s))
        nxt += 0.02; w = nxt - time.monotonic()
        if w > 0: time.sleep(w)
        else: nxt = time.monotonic()

class TurretLink(object):
    """Start this BEFORE the camera. send('AIM 95 92'), send('FIRE'), replies() -> [(time, text)]"""
    def __init__(self, port='/dev/ttyTHS1', baud=115200):
        self.cmd = mp.Queue(); self.rep = mp.Queue(); self.stop_ev = mp.Event()
        self.p = mp.Process(target=_run, args=(port, baud, self.cmd, self.rep, self.stop_ev)); self.p.daemon = True
        self.p.start()
    def send(self, s): self.cmd.put(s)
    def replies(self):
        out = []
        while True:
            try: out.append(self.rep.get_nowait())
            except Exception: break
        return out
    def close(self):
        self.stop_ev.set(); self.p.join(1.0)
