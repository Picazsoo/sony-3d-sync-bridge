# SPDX-License-Identifier: GPL-2.0-or-later
"""PC side of the sync capture (needs pyserial).

    python sync_tool.py COM3 install    put main.py on the board and start it
    python sync_tool.py COM3 selftest   board generates known signals on GPIO4 and measures them itself
    python sync_tool.py COM3 fetch DIR  copy captures to DIR, analyse them, restart the capture
    python sync_tool.py COM3 clear      delete the captures on the board
    python sync_tool.py - analyse FILE...
"""
import os
import statistics as st
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOKENS = {220: 'open L', 140: 'close L', 380: 'open R', 300: 'close R'}


class Board:
    """MicroPython raw REPL over a serial port."""

    def __init__(self, port):
        import serial
        self.s = serial.Serial()
        self.s.port, self.s.baudrate, self.s.timeout = port, 115200, 0.2
        self.s.dtr = self.s.rts = False
        self.s.open()
        end = time.monotonic() + 15
        seen = b''
        while b'raw REPL; CTRL-B to exit' not in seen:
            if time.monotonic() > end:
                raise SystemExit('no MicroPython prompt on %s, got %r' % (port, seen[-200:]))
            self.s.write(b'\r\x03\x03')
            time.sleep(0.7)
            self.s.write(b'\r\x01')
            time.sleep(0.2)
            seen += self.s.read(4096)
        self.s.reset_input_buffer()

    def run(self, code, timeout=30):
        data = code.encode()
        for i in range(0, len(data), 128):
            self.s.write(data[i:i + 128])
            time.sleep(0.015)
        self.s.write(b'\x04')
        out, end = b'', time.monotonic() + timeout
        while out.count(b'\x04') < 2:
            if time.monotonic() > end:
                raise SystemExit('board timed out: %r' % out[-200:])
            out += self.s.read(max(1, self.s.in_waiting))
        body, err = out.split(b'\x04')[:2]
        body = body[body.index(b'OK') + 2:]
        if err.strip():
            raise SystemExit('board error:\n' + err.decode(errors='replace'))
        return body.decode()

    def put(self, name, data):
        self.run('f=open(%r,"wb")' % name)
        for i in range(0, len(data), 256):
            self.run('f.write(%r)' % data[i:i + 256])
        self.run('f.close()')

    def get(self, name):
        return bytes.fromhex(self.run('import ubinascii\nwith open(%r,"rb") as f:\n while True:\n  b=f.read(256)\n'
                                      '  if not b: break\n  print(ubinascii.hexlify(b).decode())' % name))

    def reboot(self):
        self.s.write(b'\x02')
        time.sleep(0.2)
        self.s.write(b'\x04')
        time.sleep(1.5)
        text = self.s.read(4096).decode(errors='replace')
        self.s.close()
        return text


def unwrap(raw):
    words = struct.unpack('<%dI' % (len(raw) // 4), raw[:len(raw) // 4 * 4])
    edges, base, prev = [], 0, None
    for w in words:
        t = (w >> 1) & 0x3FFFFFFF
        if prev is not None and t < prev:
            base += 1 << 30
        prev = t
        edges.append((base + t, w & 1))
    return edges


def fit(ts):
    """Least-squares period of evenly spaced instants -> (period us, rms jitter us, max deviation us)."""
    n = len(ts)
    mx, my = (n - 1) / 2, sum(ts) / n
    p = sum((i - mx) * (t - my) for i, t in enumerate(ts)) / sum((i - mx) ** 2 for i in range(n))
    dev = [t - my - p * (i - mx) for i, t in enumerate(ts)]
    return p, (sum(d * d for d in dev) / n) ** 0.5, max(abs(d) for d in dev)


def groups(values, tol=0.08, floor=6):
    """Cluster widths -> [(median, count, min, max)], most common first."""
    out, cur = [], []
    for v in sorted(values):
        if cur and v - cur[-1] > max(floor, tol * cur[-1]):
            out.append(cur)
            cur = []
        cur.append(v)
    if cur:
        out.append(cur)
    return sorted(((st.median(c), len(c), c[0], c[-1]) for c in out), key=lambda g: -g[1])


def analyse(raw):
    e = unwrap(raw)[1:]          # the board stamps the very first edge about 40 us late
    lines = []
    if len(e) < 10:
        return 'only %d edges' % len(e)
    highs = [b[0] - a[0] for a, b in zip(e, e[1:]) if a[1] == 1]
    lows = [b[0] - a[0] for a, b in zip(e, e[1:]) if a[1] == 0]
    span = e[-1][0] - e[0][0]
    duty = sum(highs) / (sum(highs) + sum(lows))
    lines.append('%d edges in %.3f s, high %.1f %% of the time (average %.2f V if high is 3.3 V)'
                 % (len(e), span / 1e6, 100 * duty, 3.3 * duty))
    for name, w in (('high', highs), ('low', lows)):
        lines.append('  %-4s widths: ' % name + ', '.join('%.0f us x%d (%d..%d)' % g for g in groups(w)[:6]))
    if st.median(highs) > 60 and len(groups(highs)) <= 2:
        rise = [t for t, l in e if l == 1]
        fall = [t for t, l in e if l == 0]
        lines.append('  looks like a plain square wave')
        for name, ts in (('rising', rise), ('falling', fall)):
            p, rms, worst = fit(ts)
            lines.append('  %-7s edges: period %.3f us = %.4f Hz, jitter %.1f us rms, %.0f us worst'
                         % (name, p, 1e6 / p, rms, worst))
    else:
        # Sony tokens: 5 pulses of 20 us, H20 L20 H20 L20 H20 L<gap> H20 L20 H20
        rises = [i for i, (_, l) in enumerate(e) if l == 1]
        toks, i = [], 0
        while i + 9 < len(e):
            w = [e[i + k + 1][0] - e[i + k][0] for k in range(9)]
            if e[i][1] == 1 and all(5 <= x <= 45 for k, x in enumerate(w) if k != 5):
                gap = min(TOKENS, key=lambda g: abs(g - w[5]))
                toks.append((e[i][0], TOKENS[gap] if abs(gap - w[5]) < 35 else 'gap %d' % w[5]))
                i += 10
            else:
                i += 1
        lines.append('  pulsed signal: %d rising edges, %d Sony-style tokens' % (len(rises), len(toks)))
        for kind in sorted({k for _, k in toks}):
            ts = [t for t, k in toks if k == kind]
            if len(ts) > 3:
                p, rms, worst = fit(ts)
                lines.append('    %-8s x%d, period %.3f us = %.4f Hz, jitter %.1f us rms, %.0f us worst'
                             % (kind, len(ts), p, 1e6 / p, rms, worst))
        lines.append('    order: ' + ', '.join('%s +%d' % (k, t - toks[0][0]) for t, k in toks[:9]))
    lines.append('  first edges (us, level): ' + ' '.join('%d:%d' % (t - e[0][0], l) for t, l in e[:24]))
    return '\n'.join(lines)


SELFTEST = '''
import machine, ubinascii
from main import *
from machine import Pin, PWM
def show(tag, buf, got):
    print(tag)
    b = memoryview(buf)
    for i in range(0, got, 64): print(ubinascii.hexlify(bytes(b[i:min(got, i+64)])).decode())
'''
LOOPBACK = 'machine.mem32[0x3FF49048] |= 1 << 9\n'      # GPIO4 pad: input enable, so it reads its own output


def selftest(b):
    b.run(SELFTEST)
    good = True
    for freq, duty in ((120, 448), (240, 448), (25000, 512)):     # the last is 20 us pulses, as in Sony tokens
        out = b.run('p = PWM(Pin(4), freq=%d, duty=%d)\n' % (freq, duty) + LOOPBACK +
                    'buf, got = capture(4, 500)\np.deinit()\nshow("x", buf, got)')
        raw = bytes.fromhex(''.join(out.split()[1:]))
        print('--- generated %d Hz, %.2f %% high' % (freq, duty / 10.24))
        print(analyse(raw))
        e = unwrap(raw)[1:]
        ok = len(e) == 499
        if ok:
            p = fit([t for t, l in e if l == 1])[0]
            hi = st.median(y[0] - x[0] for x, y in zip(e, e[1:]) if x[1] == 1)
            ok = abs(p * freq / 1e6 - 1) < 0.002 and abs(hi - duty / 1024 * 1e6 / freq) < 5
        print('PASS' if ok else 'FAIL')
        good &= ok
    print('SELFTEST', 'PASSED' if good else 'FAILED')
    return good


def main():
    port, cmd = sys.argv[1], sys.argv[2]
    if cmd == 'analyse':
        for f in sys.argv[3:]:
            print(f + '\n' + analyse(open(f, 'rb').read()))
        return 0
    b = Board(port)
    if cmd == 'install':
        src = open(os.path.join(HERE, 'main.py'), 'rb').read().replace(b'\r\n', b'\n')
        b.put('main.py', src)
        assert b.get('main.py') == src, 'read-back differs'
        print('installed; board says:\n' + b.reboot())
    elif cmd == 'selftest':
        good = selftest(b)
        b.reboot()
        return 0 if good else 1
    elif cmd == 'fetch':
        dest = sys.argv[3]
        os.makedirs(dest, exist_ok=True)
        names = b.run('import os\nfor f in sorted(os.listdir()):\n if f.endswith(".bin") or f=="log.txt": print(f)').split()
        for n in names:
            data = b.get(n)
            open(os.path.join(dest, n), 'wb').write(data)
            print('== %s' % n)
            print(data.decode() if n == 'log.txt' else analyse(data))
        b.reboot()
    elif cmd == 'clear':
        print(b.run('import os\nfor f in os.listdir():\n if f.endswith(".bin") or f in ("log.txt","count.txt"): os.remove(f); print("deleted", f)'))
        b.reboot()
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == '__main__':
    sys.exit(main())
