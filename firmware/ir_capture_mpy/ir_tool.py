# SPDX-License-Identifier: GPL-2.0-or-later
"""PC side of the infrared grabber (needs pyserial).

    python ir_tool.py COM3 install               put main.py on the board and start it
    python ir_tool.py COM3 selftest              GPIO26 sends known codes, GPIO27 must read them back
    python ir_tool.py COM3 meter                 show the photodiode's voltage live, for aiming (Ctrl-C ends)
    python ir_tool.py COM3 fetch DIR [LABEL...]  copy the recordings to DIR and analyse them
    python ir_tool.py COM3 clear                 delete the infrared recordings on the board
    python ir_tool.py - analyse FILE...
    python ir_tool.py - compare DIR [LABEL...]   one line per recording, e.g. labels max 3 2 1 min
"""
import glob
import os
import re
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'sync_capture_mpy'))
from sync_tool import Board, analyse as analyse_sync, groups, unwrap          # noqa: E402

# Sony's codes: 5 pulses of 20 us, the pause between the 3rd and 4th tells which one it is (docs/protocols.md).
# Only the times between rising edges are used: a photodiode stretches pulses, but every pulse alike.
CODES = {220: 'open L', 140: 'close L', 380: 'open R', 300: 'close R'}
STEP = 40
STEP_TOL = 9
GAP_TOL = 35
# Light so strong that the photodiode stays on between pulses turns a code into two long ones: pulses 1-3 and 4-5.
MERGED = (90, 55)       # shortest widths of those two


def decode(edges):
    """-> (codes [(time, name)], other bursts [[rise times]], pulses that belong to codes, codes with merged pulses)"""
    rises, width = [], []
    for k, (t, level) in enumerate(edges):
        if level == 1:
            rises.append(t)
            width.append(edges[k + 1][0] - t if k + 1 < len(edges) else 0)
    codes, rest, i, used, merged = [], [], 0, 0, 0
    while i < len(rises):
        d = [b - a for a, b in zip(rises[i:i + 5], rises[i + 1:i + 5])]
        if len(d) == 4 and all(abs(d[k] - STEP) <= STEP_TOL for k in (0, 1, 3)):
            gap = d[2] - 20
            best = min(CODES, key=lambda g: abs(g - gap))
            if abs(best - gap) <= GAP_TOL:
                codes.append((rises[i], CODES[best]))
                i += 5
                used += 5
                continue
        if d and width[i] >= MERGED[0] and width[i + 1] >= MERGED[1]:
            gap = d[0] - 100
            best = min(CODES, key=lambda g: abs(g - gap))
            if abs(best - gap) <= GAP_TOL:
                codes.append((rises[i], CODES[best]))
                i += 2
                used += 2
                merged += 1
                continue
        rest.append(rises[i])
        i += 1
    bursts = []
    for t in rest:
        if bursts and t - bursts[-1][-1] < 600:
            bursts[-1].append(t)
        else:
            bursts.append([t])
    return codes, bursts, used, merged


def period(ts):
    """Repeat time of instants of which some may be missing, or None."""
    if len(ts) < 5:
        return None
    p = st.median(b - a for a, b in zip(ts, ts[1:]))
    for _ in range(3):
        n = [round((t - ts[0]) / p) for t in ts]
        mn, mt = sum(n) / len(n), sum(ts) / len(ts)
        den = sum((a - mn) ** 2 for a in n)
        if not den:
            return None
        p = sum((a - mn) * (t - mt) for a, t in zip(n, ts)) / den
    return p


def window(codes, eye, p):
    """Median time a lens stays open, from each 'open' to the next 'close' within one period."""
    out = []
    for i, (t, name) in enumerate(codes):
        if name == 'open ' + eye:
            for t2, name2 in codes[i + 1:]:
                if t2 - t > p or name2 == name:
                    break
                if name2 == 'close ' + eye:
                    out.append(t2 - t)
                    break
    return st.median(out) if out else None


def delay(codes, first, second, p):
    """Median time from one code to another, within a period."""
    out, last = [], None
    for t, name in codes:
        if name == first:
            last = t
        elif name == second and last is not None and t - last < p:
            out.append(t - last)
            last = None
    return st.median(out) if out else None


def measure(raw):
    edges = unwrap(raw)[1:]          # the board stamps the very first edge late
    codes, bursts, used, merged = decode(edges)
    pulses = sum(level for _, level in edges)
    r = {'edges': edges, 'codes': codes, 'bursts': bursts, 'pulses': pulses, 'share': used / max(1, pulses),
         'merged': merged}
    names = {n for _, n in codes}
    if names == set(CODES.values()):
        r['period'] = p = period([t for t, n in codes if n == 'open L'])
        if p:
            r['L'], r['R'] = window(codes, 'L', p), window(codes, 'R', p)
            r['L to R'] = delay(codes, 'open L', 'open R', p)
            r['dark L-R'], r['dark R-L'] = delay(codes, 'close L', 'open R', p), delay(codes, 'close R', 'open L', p)
    return r


def ms(us):
    return '   ?  ' if us is None else '%6.3f' % (us / 1000)


def analyse(raw):
    r = measure(raw)
    e = r['edges']
    if len(e) < 10:
        return '  only %d edges, nothing to analyse' % len(e)
    highs = [b[0] - a[0] for a, b in zip(e, e[1:]) if a[1] == 1]
    if st.median(highs) > 1000:         # not infrared: somebody wired the 3D SYNC port to GPIO27 instead
        return analyse_sync(raw)
    out = ['  %d pulses in %.2f s, pulse width: %s' % (r['pulses'], (e[-1][0] - e[0][0]) / 1e6, ', '.join(
        '%.0f us x%d' % g[:2] for g in groups(highs)[:4]))]
    out.append('  %d Sony codes, %.0f %% of all pulses belong to one' % (len(r['codes']), 100 * r['share']))
    if r['merged']:
        out.append('  %d of them with pulses run together: the light is very strong, which does no harm' % r['merged'])
    for name in sorted({n for _, n in r['codes']}):
        ts = [t for t, n in r['codes'] if n == name]
        p = period(ts)
        out.append('    %-8s x%-4d %s' % (name, len(ts), 'every %.3f ms' % (p / 1000) if p else ''))
    if r['codes']:
        t0 = r['codes'][0][0]
        out.append('    order (ms): ' + ', '.join('%s %.2f' % (n, (t - t0) / 1000) for t, n in r['codes'][:9]))
    if r.get('period'):
        p = r['period']
        out.append('  one left+right pair takes %.3f ms (%.3f per second)' % (p / 1000, 1e6 / p))
        out.append('  left lens open %s ms, right lens open %s ms' % (ms(r['L']), ms(r['R'])))
        out.append('  left opens to right opens %s ms, both closed %s ms and %s ms'
                   % (ms(r['L to R']), ms(r['dark L-R']), ms(r['dark R-L'])))
    if r['share'] < 0.95 and r['bursts']:
        shapes = {}
        for b in r['bursts']:
            key = tuple(round((y - x) / 20) * 20 for x, y in zip(b, b[1:]))
            shapes.setdefault(key, []).append(b[0])
        out.append('  bursts that are not in the table (times between pulses in us, rounded to 20):')
        for key, ts in sorted(shapes.items(), key=lambda kv: -len(kv[1]))[:8]:
            p = period(ts)
            out.append('    x%-4d %s%s' % (len(ts), ' '.join(map(str, key)) or 'single pulse',
                                           ', every %.3f ms' % (p / 1000) if p else ''))
    return '\n'.join(out)


def compare(folder, labels=()):
    recs = {}
    for f in sorted(glob.glob(os.path.join(folder, 'ir*_*.bin'))):
        m = re.match(r'ir(\d+)_\d+\.bin$', os.path.basename(f))
        if m:
            recs.setdefault(int(m.group(1)), []).append(measure(open(f, 'rb').read()))
    out = ['%-12s %9s %8s %8s %8s %9s %9s %7s' % ('recording', 'pair ms', 'L open', 'R open', 'L to R', 'dark L-R',
                                                'dark R-L', 'codes')]
    for i, (rec, ms_) in enumerate(sorted(recs.items())):
        def mid(key):
            v = [m[key] for m in ms_ if m.get(key) is not None]
            return ms(st.median(v) if v else None)
        name = '%d %s' % (rec, labels[i] if i < len(labels) else '')
        out.append('%-12s %9s %8s %8s %8s %9s %9s %5.0f %%' % (
            name, mid('period'), mid('L'), mid('R'), mid('L to R'), mid('dark L-R'), mid('dark R-L'),
            100 * st.median(m['share'] for m in ms_)))
    if labels and len(labels) != len(recs):
        out.append('note: %d labels for %d recordings' % (len(labels), len(recs)))
    return '\n'.join(out)


# Known codes for the self-test: left open 0-5 ms, right open 8.341-13.341 ms, 16.683 ms in all
TEST = ((0, 220), (5000, 140), (8341, 380), (13341, 300))
TEST_PERIOD = 16683


def test_pulses():
    out = []
    for i, (t, gap) in enumerate(TEST):
        token = [20, 20, 20, 20, 20, gap, 20, 20, 20]
        end = TEST[i + 1][0] if i + 1 < len(TEST) else TEST_PERIOD
        out += token + [end - t - sum(token)]
    return out


def selftest(b):
    b.run('from main import *\nimport ubinascii, esp32\nPin(SIGNAL, Pin.IN)')
    out = b.run('r = esp32.RMT(0, pin=Pin(26), clock_div=80)\nr.loop(True)\nr.write_pulses(%r, 1)\n' % (tuple(test_pulses()),) +
                'print("%.2f %.2f" % meter())\nbuf, got = capture(SIGNAL, 2000)\nr.loop(False)\nr.deinit()\n'
                'b = memoryview(buf)\n'
                'for i in range(0, got, 64): print(ubinascii.hexlify(bytes(b[i:min(got, i+64)])).decode())', 60).split()
    rest, high = float(out[0]), float(out[1])
    print('photodiode: rest %.2f V, peak %.2f V' % (rest, high))
    raw = bytes.fromhex(''.join(out[2:]))
    print(analyse(raw))
    good, why = judge(raw)
    if rest > 1.5:
        good, why = False, 'GPIO27 is high all the time. Photodiode the wrong way round, or too much light'
    print('SELFTEST PASSED' if good else 'SELFTEST FAILED: ' + why)
    return good


def judge(raw):
    r = measure(raw)
    if len(r['edges']) < 200:
        return False, 'no pulses arrived. Check which way round the photodiode and the LED are, and point the LED at it'
    if not r.get('period') or r['share'] < 0.9:
        return False, 'pulses arrive but the codes do not. Change the distance a little, too close is bad too'
    for key, want in (('period', TEST_PERIOD), ('L', 5000), ('R', 5000), ('L to R', 8341)):
        if r[key] is None or abs(r[key] - want) > 25:
            return False, '%s is %s us instead of %d' % (key, r[key], want)
    return True, ''


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    port, cmd, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    if cmd == 'analyse':
        for f in args:
            print(f + '\n' + analyse(open(f, 'rb').read()))
        return 0
    if cmd == 'compare':
        print(compare(args[0], args[1:]))
        return 0
    if cmd not in ('install', 'selftest', 'meter', 'fetch', 'clear') or (cmd == 'fetch' and not args):
        raise SystemExit(__doc__)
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
    elif cmd == 'meter':
        b.run('from main import *')
        try:
            while True:
                rest, high = map(float, b.run('print("%.2f %.2f" % meter(300))').split())
                print('rest %.2f V  peak %.2f V  %s' % (rest, high, '#' * int(high * 15)), flush=True)
        except KeyboardInterrupt:
            pass
        b.reboot()
    elif cmd == 'fetch':
        folder = args[0]
        os.makedirs(folder, exist_ok=True)
        names = b.run('import os\nfor f in sorted(os.listdir()):\n'
                      ' if f == "irlog.txt" or (f.startswith("ir") and f.endswith(".bin")): print(f)').split()
        for n in names:
            data = b.get(n)
            with open(os.path.join(folder, n), 'wb') as f:
                f.write(data)
            print('== ' + n)
            print(data.decode() if n.endswith('.txt') else analyse(data))
        print()
        print(compare(folder, args[1:]))
        b.reboot()
    else:
        print(b.run('import os\nfor f in os.listdir():\n'
                    ' if f in ("irlog.txt", "ircount.txt") or (f.startswith("ir") and f.endswith(".bin")): os.remove(f); print("deleted", f)'))
        b.reboot()
    return 0


if __name__ == '__main__':
    sys.exit(main())
