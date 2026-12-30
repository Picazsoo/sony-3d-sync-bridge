# SPDX-License-Identifier: GPL-2.0-or-later
"""PC side of the infrared-to-SYNC comparison (needs pyserial).

    python offset_tool.py COM3 install      put main.py on the board and start it
    python offset_tool.py COM3 fetch DIR    copy the recordings to DIR and analyse them
    python offset_tool.py COM3 clear        delete these recordings on the board
    python offset_tool.py - analyse DIR
"""
import glob
import os
import re
import statistics as st
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for d in ('sync_capture_mpy', 'ir_capture_mpy'):
    sys.path.insert(0, os.path.join(HERE, '..', d))
from sync_tool import Board                      # noqa: E402
from ir_tool import decode                       # noqa: E402

WRAP = 1 << 30
JUMP = 60           # us by which the cable's signal may miss its place after a switch
PERIOD_TOL = 0.5    # us by which the cycle may differ between parts
NOISE = 60          # us rms within one part
AGREE = 40          # us between the results of single switches
MIN_GAPS = 3


class Refused(Exception):
    pass


def times(parts):
    """[(kind, raw)] in recorded order -> [(kind, [(us, level)])] on one clock, without its wraps and the first, late stamp."""
    out, base, prev = [], 0, None
    for kind, raw in parts:
        e = []
        for w in struct.unpack('<%dI' % (len(raw) // 4), raw[:len(raw) // 4 * 4]):
            t = w >> 1
            if prev is not None and t < prev:
                base += WRAP
            prev = t
            e.append((base + t, w & 1))
        out.append((kind, e[1:]))
    return out


def line(points):
    """Least squares through (number, time) -> (period, time of number 0, rms)"""
    n = len(points)
    mi, mt = sum(i for i, _ in points) / n, sum(t for _, t in points) / n
    den = sum((i - mi) ** 2 for i, _ in points)
    p = sum((i - mi) * (t - mt) for i, t in points) / den
    a = mt - p * mi
    return p, a, (sum((t - a - p * i) ** 2 for i, t in points) / n) ** 0.5


def grid(ts, what):
    """Numbers evenly spaced instants, of which some may be missing or false. -> [(number, time)]"""
    if len(ts) < 20:
        raise Refused('%s: only %d cycles' % (what, len(ts)))
    p = st.median(b - a for a, b in zip(ts, ts[1:]))
    if not 7000 < p < 45000:
        raise Refused('%s: no regular signal' % what)
    origin = min(ts[:10], key=lambda t: sum(abs((u - t) / p - round((u - t) / p)) for u in ts[:30]))
    pts, last, near = [], origin, 0
    for t in ts:                                 # step by step, so a rough period is good enough
        k = near + round((t - last) / p)
        if abs(t - last - (k - near) * p) < 200:
            pts.append((k, t))
            last, near = t, k
    for limit in (100, 40):
        p, a, _ = line(pts)
        pts = [(i, t) for i, t in pts if abs(t - a - p * i) < limit]
        if len(pts) < 0.7 * len(ts):
            raise Refused('%s: the signal is irregular or jumps' % what)
    if line(pts)[2] > NOISE:
        raise Refused('%s: too much jitter' % what)
    return pts


def around(x, p):
    """x moved by whole cycles into -p/2 .. p/2"""
    return x - p * round(x / p)


def switches(parts):
    """One set of offsets for each infrared part between two cable parts -> (sets, misses, notes). An infrared part that cannot be
    read (badly aimed, broken off) is left out with a note; anything wrong with the timing raises Refused."""
    parts = times(parts)
    sync, ir, notes = {}, {}, []
    for n, (kind, e) in enumerate(parts):
        if kind == 's':
            pts = grid([t for t, level in e if level], 'part %d, cable' % (n + 1))
            highs = [b[0] - a[0] for a, b in zip(e, e[1:]) if a[1]]
            sync[n] = (pts, st.median(highs))
        else:
            codes, _, used, _ = decode(e)
            share = used / max(1, sum(level for _, level in e))
            if share < 0.9:
                notes.append('part %d left out: %s' % (n + 1, 'only %.0f %% of the infrared pulses are readable' % (100 * share) if e else 'no infrared'))
                continue
            by = {name: [t for t, c in codes if c == name] for name in ('open L', 'close L', 'open R', 'close R')}
            if min(len(ts) for ts in by.values()) < 20:
                notes.append('part %d left out: the infrared broke off' % (n + 1))
                continue
            ir[n] = {name: grid(ts, 'part %d, infrared %s' % (n + 1, name)) for name, ts in by.items()}
    gaps, misses = [], []
    for n in sorted(ir):
        if n - 1 not in sync or n + 1 not in sync:
            continue
        before, after = sync[n - 1][0], sync[n + 1][0]
        p1, a1, _ = line(before)
        p2 = line(after)[0]
        mid = line(ir[n]['open L'])[0]
        if abs(p1 - p2) > PERIOD_TOL or abs(mid - (p1 + p2) / 2) > PERIOD_TOL:
            raise Refused('the cycle changed around part %d: %.2f, %.2f and %.2f us' % (n + 1, p1, mid, p2))
        # carry the numbering across the gap; the first fit is good to about a us there
        shift = round((after[0][1] - a1) / p1) - after[0][0]
        miss = st.median(t - a1 - p1 * (i + shift) for i, t in after)
        misses.append(miss)
        if abs(miss) > JUMP:
            raise Refused('the cable signal came back %.0f us off after part %d: its timing jumped' % (miss, n + 1))
        p, a, _ = line(before + [(i + shift, t) for i, t in after])
        res = {'period': p, 'high': (sync[n - 1][1] + sync[n + 1][1]) / 2}
        for name, pts in ir[n].items():
            # the median of values near the end of the cycle must not mix both ends
            first = around(pts[0][1] - a, p)
            res[name] = first + st.median(around(t - a - first, p) for _, t in pts)
        gaps.append(res)
    return gaps, misses, notes


def compare(parts):
    """Offsets of the infrared codes from the cable's rising edge. Raises Refused if the two cannot be tied together safely."""
    return combine(*switches(parts))


def combine(gaps, misses, notes=()):
    if len(gaps) < MIN_GAPS:
        raise Refused('only %d usable switches, %d are needed' % (len(gaps), MIN_GAPS))
    p, out = st.median(g['period'] for g in gaps), {'gaps': len(gaps), 'miss': max(misses, key=abs)}
    spread = 0
    for name in ('open L', 'close L', 'open R', 'close R'):
        ref = gaps[0][name]
        v = [ref + around(g[name] - ref, p) for g in gaps]
        spread = max(spread, max(v) - min(v))
        out[name] = around(st.median(v), p)
    if spread > AGREE:
        raise Refused('the switches disagree by %.0f us: the timing does not survive switching' % spread)
    out['notes'] = list(notes)
    out.update(period=p, high=st.median(g['high'] for g in gaps), spread=spread)
    for eye in 'LR':
        out['width ' + eye] = (out['close ' + eye] - out['open ' + eye]) % p
        out['centre ' + eye] = abs(around(out['open ' + eye] + out['width ' + eye] / 2 - out['high'] / 2, p))
    out['first'] = 'L' if out['centre L'] < out['centre R'] else 'R'
    out['sure'] = abs(out['centre L'] - out['centre R']) > p / 8
    out['error'] = max(5.0, spread / 2 + abs(out['miss']) / 2)
    return out


def report(r):
    first, other = r['first'], 'R' if r['first'] == 'L' else 'L'
    start = r['open ' + first]
    close = around(r['close ' + first] - r['high'], r['period'])
    return '\n'.join([
        '  one left+right pair takes %.3f ms (%.3f per second), the cable is high for %.3f ms' % (r['period'] / 1000, 1e6 / r['period'], r['high'] / 1000),
        '  open L %+.0f us and open R %+.0f us from the cable\'s rising edge' % (r['open L'], r['open R']),
        '  lens open: L %.3f ms, R %.3f ms' % (r['width L'] / 1000, r['width R'] / 1000),
        '  the high half belongs to the %s eye%s' % ({'L': 'left', 'R': 'right'}[first], '' if r['sure'] else ' (NOT CERTAIN: both are about as near)'),
        '  its close code comes %+.0f us from the falling edge; the %s eye opens %.0f us after it' % (close, {'L': 'left', 'R': 'right'}[other], (r['open ' + other] - start) % r['period']),
        '  %d switches agree within %.0f us, the cable signal came back within %.0f us of its place' % (r['gaps'], r['spread'], abs(r['miss'])),
    ] + ['  ' + n for n in r['notes']] + [
        '  RESULT: ir shift %+.0f, give or take about %.0f us plus a few us of delay in the photodiode' % (start, r['error']),
    ])


def recordings(folder):
    recs = {}
    for f in sorted(glob.glob(os.path.join(folder, 'off*.bin'))):
        m = re.match(r'off(\d+)_(\d+)([si])\.bin$', os.path.basename(f))
        if m:
            recs.setdefault(int(m.group(1)), []).append((int(m.group(2)), m.group(3), open(f, 'rb').read()))
    return {rec: [(k, raw) for _, k, raw in sorted(v)] for rec, v in recs.items()}


def analyse(folder):
    recs = recordings(folder)
    if not recs:
        print('no recordings in ' + folder)
    same = []                                    # [[recordings, sets, misses]] of the same cycle and high time
    for rec, parts in sorted(recs.items()):
        print('recording %d, %d parts' % (rec, len(parts)))
        try:
            gaps, misses, notes = switches(parts)
        except Refused as e:
            print('  NO RESULT: %s' % e)
            continue
        for g, m in zip(gaps, misses):
            for s in same:
                if abs(s[1][0]['period'] - g['period']) <= PERIOD_TOL and abs(s[1][0]['high'] - g['high']) <= 20:
                    break
            else:
                s = [[], [], []]
                same.append(s)
            s[0].append(rec)
            s[1].append(g)
            s[2].append(m)
        try:
            print(report(combine(gaps, misses, notes)))
        except Refused as e:
            print('\n'.join(['  ' + n for n in notes] + ['  NO RESULT on its own: %s' % e]))
    for numbers, gaps, misses in same:
        if len(set(numbers)) > 1:
            print('recordings %s together, same signal' % ', '.join(map(str, sorted(set(numbers)))))
            try:
                print(report(combine(gaps, misses)))
            except Refused as e:
                print('  NO RESULT: %s' % e)


def main():
    if len(sys.argv) < 3 or (sys.argv[2] in ('fetch', 'analyse') and len(sys.argv) < 4) or sys.argv[2] not in ('install', 'fetch', 'clear', 'analyse'):
        raise SystemExit(__doc__)
    port, cmd = sys.argv[1], sys.argv[2]
    if cmd == 'analyse':
        return analyse(sys.argv[3])
    b = Board(port)
    if cmd == 'install':
        src = open(os.path.join(HERE, 'main.py'), 'rb').read().replace(b'\r\n', b'\n')
        b.put('main.py', src)
        assert b.get('main.py') == src, 'read-back differs'
        print('installed; board says:\n' + b.reboot())
        return
    ours = '(f == "offlog.txt" or (f.startswith("off") and f.endswith(".bin")))'
    if cmd == 'clear':
        print(b.run('import os\nfor f in os.listdir():\n if %s: os.remove(f); print("deleted", f)' % ours))
        b.reboot()
        return
    folder = sys.argv[3]
    os.makedirs(folder, exist_ok=True)
    for n in b.run('import os\nfor f in sorted(os.listdir()):\n if %s: print(f)' % ours).split():
        with open(os.path.join(folder, n), 'wb') as f:
            f.write(b.get(n))
        print('copied ' + n, flush=True)
    b.reboot()
    analyse(folder)


if __name__ == '__main__':
    main()
