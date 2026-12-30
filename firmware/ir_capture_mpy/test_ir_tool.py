# SPDX-License-Identifier: GPL-2.0-or-later
"""Checks the analysis on made-up signals: python test_ir_tool.py"""
import os
import random
import struct
import tempfile
import ir_tool as t

random.seed(1)
GAPS = {name: gap for gap, name in t.CODES.items()}


def pack(edges):
    return b''.join(struct.pack('<I', ((int(x) & 0x3FFFFFFF) << 1) | level) for x, level in edges)


def merge(edges):
    """What the board records when stretched pulses touch: only the outer edges of each group."""
    out, on = [], 0
    for x, level in sorted(edges):
        on += 1 if level else -1
        if (level and on == 1) or (not level and on == 0):
            out.append((x, level))
    return out


def signal(plan, period, n, stretch=0, jitter=1.5, lose=0.0, start=(1 << 30) - 500000,      # crosses the time wrap
           overlap=False):
    out = []
    for i in range(n):
        for off, name in plan:
            x = start + i * period + off
            for h, l in ((20, 20), (20, 20), (20, GAPS[name]), (20, 20), (20, 0)):
                if random.random() >= lose:
                    out += [(x + random.uniform(-jitter, jitter), 1), (x + h + stretch + random.uniform(-jitter, jitter), 0)]
                x += h + l
    return pack(merge(out) if overlap else out)


def plan(open_us, shift=2500, half=8341.7):
    return ((shift, 'open L'), (shift + open_us, 'close L'), (shift + half, 'open R'), (shift + half + open_us, 'close R'))


def near(a, b, tol=6):
    assert a is not None and abs(a - b) <= tol, (a, b)


# clean, then with pulses stretched to 32 us and 1 % of them lost
for kw in ({}, {'stretch': 12, 'jitter': 3, 'lose': 0.01}):
    raw = signal(plan(5000), 16683.5, 90, **kw)
    r = t.measure(raw)
    near(r['period'], 16683.5, 1)
    near(r['L'], 5000), near(r['R'], 5000), near(r['L to R'], 8341.7), near(r['dark L-R'], 3341.7)
    assert r['share'] > (0.98 if not kw else 0.9), r['share']
print(t.analyse(raw))

# close and open sent back to back, 100 us apart
r = t.measure(signal(((0, 'close R'), (560, 'open L'), (8341, 'close L'), (8741, 'open R')), 16683.5, 60))
assert r['share'] > 0.98
near(r['L'], 7781), near(r['dark R-L'], 560)

# light so strong that pulses 1-3 and 4-5 run together, as close to the HW40ES
for stretch in (30, 57, 100):
    r = t.measure(signal(plan(7283), 16683.5, 60, stretch=stretch, overlap=True))
    assert r['share'] > 0.98 and r['merged'] == len(r['codes']) > 230, (stretch, r['share'], r['merged'])
    near(r['L'], 7283), near(r['R'], 7283), near(r['dark L-R'], 1058.7)

# pulses 1-2 of a code missing: what is left has the rise distance of a merged code, but must not pass for one
raw = pack([e for i in range(60) for k in (0, 240) for e in ((i * 8341 + k, 1), (i * 8341 + k + 25, 0))])
assert not t.measure(raw)['codes']

# recordings of the projector
caps = os.path.join(t.HERE, '..', '..', 'docs', 'captures', '2026-12-30-hw40es-ir')
for rec, us in enumerate((7283, 5850, 5850, 4680, 3773, 3123), 1):
    for k in (1, 2, 3):
        r = t.measure(open(os.path.join(caps, 'ir%03d_%02d.bin' % (rec, k)), 'rb').read())
        near(r['L'], us), near(r['R'], us), near(r['L to R'], 8341.7)
        assert r['share'] > 0.97, (rec, k, r['share'])

# a code that is not in the table is reported, not forced into it
raw = pack([e for i in range(60) for k in (0, 60, 120, 500) for e in ((i * 8341 + k, 1), (i * 8341 + k + 20, 0))])
text = t.analyse(raw)
print(text)
assert '0 Sony codes' in text and '60 60 380' in text and 'every 8.341 ms' in text

# the self-test's own signal
seq, out, x = t.test_pulses(), [], 0
assert len(seq) == 40 and sum(seq) == t.TEST_PERIOD and max(seq) < 32768
for i in range(40):
    for k, d in enumerate(seq):
        out.append((x, 1 - k % 2))
        x += d
assert t.judge(pack(out)) == (True, '')
assert not t.judge(pack(out[:50]))[0]
assert not t.judge(signal(plan(4000), 16683, 40))[0]

# the table with labels
with tempfile.TemporaryDirectory() as d:
    for rec, us in ((1, 6000), (2, 5000), (3, 4000)):
        for k in (1, 2):
            open(os.path.join(d, 'ir%03d_%02d.bin' % (rec, k)), 'wb').write(signal(plan(us), 16683.5, 60))
    table = t.compare(d, ['max', 'mid', 'min'])
print(table)
assert '6.0' in table.split('\n')[1] and 'max' in table.split('\n')[1] and '4.0' in table.split('\n')[3]

# the 3D SYNC port on GPIO27 instead of the photodiode
raw = pack([e for i in range(200) for e in ((i * 16683, 1), (i * 16683 + 7270, 0))])
assert 'plain square wave' in t.analyse(raw)

# garbage must not crash it
for n in (0, 1, 5, 400):
    x, junk = 0, []
    for k in range(n):
        x += random.randint(1, 900)
        junk.append((x, k % 2))
    t.analyse(pack(junk))
print('OK')
