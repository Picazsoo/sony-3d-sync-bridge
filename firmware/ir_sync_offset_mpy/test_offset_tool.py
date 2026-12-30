# SPDX-License-Identifier: GPL-2.0-or-later
"""Checks the comparison on made-up recordings: python test_offset_tool.py"""
import os
import random
import struct
import offset_tool as t

GAP = {'open L': 220, 'close L': 140, 'open R': 380, 'close R': 300}


def fake(period=16683.52, high=7273, offset=0, swap=False, drift=0.0, lose=0.0, merged=False, jump=0.0, jump_at=5, change=0.0,
         back=False, sneak=0.0, rounds=8, start=(1 << 30) - 20000000, seed=1):
    """A film that keeps its beat while the projector switches. drift in ppm over the recording; from part jump_at on the phase is
    off by `jump` and the cycle longer by `change`; back = the phase jump grows with every switch."""
    rnd = random.Random(seed)
    parts, now = [], start + 123.0
    first, other = ('R', 'L') if swap else ('L', 'R')

    def instant(k, n):
        off = (n * jump if back else jump) if n >= jump_at else 0
        p = period + (change if n >= jump_at else 0)
        base = k * p if n < jump_at or not change else k * p
        return start + base + off + 0.5 * drift * 1e-6 * (k * period) ** 2 / 90e6

    for n in range(2 * rounds + 1):
        now += 1.5e6
        k = int((now - start) / period) + 1
        e = []
        if n % 2 == 0:
            while len(e) < 400:
                a = instant(k, n)
                if rnd.random() >= lose:
                    e += [(a + rnd.uniform(0, 8), 1), (a + high + rnd.uniform(0, 8), 0)]
                k += 1
        else:
            while len(e) < 4000:
                a = instant(k, n) + offset + (sneak if n % 4 == 1 else 0)
                for at, name in ((0, 'open ' + first), (high + 10, 'close ' + first), (period / 2, 'open ' + other),
                                 (period / 2 + high + 10, 'close ' + other)):
                    x = a + at
                    if merged:
                        e += [(x, 1), (x + 104, 0), (x + 100 + GAP[name], 1), (x + 164 + GAP[name], 0)]
                        continue
                    for w in (40, 40, 20 + GAP[name], 40, 0):
                        if rnd.random() >= lose / 10:
                            e += [(x + rnd.uniform(0, 4), 1), (x + 24 + rnd.uniform(0, 4), 0)]
                        x += w
                k += 1
            e = e[:4000]
        now = e[-1][0]
        parts.append(('s' if n % 2 == 0 else 'i', b''.join(struct.pack('<I', (int(x) % (1 << 30)) << 1 | l) for x, l in e)))
    return parts


def good(name, offset, tol=8, first='L', **kw):
    r = t.compare(fake(offset=offset, **kw))
    p = r['period']
    err = abs(t.around(r['open ' + first] - offset, p))
    assert err < tol, '%s: %.1f us instead of %.1f' % (name, r['open ' + first], offset)
    assert abs(r['width L'] - r['width R']) < 6 and abs(r['width L'] - r['high'] - 10) < 8, name
    assert r['spread'] < 20 and r['error'] < 20, name
    if abs(offset) < 3000:
        assert r['first'] == first and r['sure'], name + ': wrong eye'
    print('ok    %-34s off by %.1f us, switches within %.1f us' % (name, err, r['spread']))
    return r


def refused(name, why, parts):
    try:
        r = t.compare(parts)
    except t.Refused as e:
        assert why in str(e), '%s: refused for another reason: %s' % (name, e)
        print('ok    %-34s refused: %s' % (name, e))
        return
    raise AssertionError('%s: gave a result, open L %.0f us' % (name, r['open L']))


def main():
    r = good('60 Hz', 0)
    assert 'RESULT: ir shift' in t.report(r)
    good('60 Hz, later', 1360)
    good('60 Hz, earlier', -875)
    good('60 Hz, half a cycle, wraps', 8341)
    good('film', 420, period=20854.2, high=9083)
    good('film, darkest, right eye first', -300, first='R', swap=True, period=20854.2, high=3900)
    good('strong light, pulses merged', 700, merged=True)
    good('missed pulses, 3 %', 250, lose=0.03, period=20854.2, high=9083)
    good('clock drifting 5 ppm', 250, drift=5)
    good('clock drifting 5 ppm, film', 250, drift=5, period=20854.2, high=9083)
    for seed in range(5):
        good('random %d' % seed, random.Random(seed).uniform(-2500, 2500), seed=seed)
    refused('phase jump at one switch', 'jumped', fake(jump=400))
    refused('small phase jump', 'jumped', fake(jump=-90, jump_at=6))
    refused('phase jump at every switch', 'jumped', fake(jump=500, back=True, jump_at=1))
    refused('jump by half a cycle', 'jumped', fake(jump=8341))
    refused('infrared alone moves', 'disagree', fake(sneak=300))
    refused('another video mode', 'cycle changed', fake(change=4170.7))
    refused('slightly longer cycle', 'cycle changed', fake(change=2.0))
    refused('too few switches', 'usable switches', fake(rounds=2))
    noise = fake()
    rnd = random.Random(2)
    x, junk = 0, []
    for i in range(4000):
        x += rnd.randrange(20, 900)
        junk.append(x << 1 | i & 1)
    base = struct.unpack('<I', noise[2][1][-4:])[0] >> 1
    noise[3] = ('i', struct.pack('<4000I', *[((base + (w >> 1)) % (1 << 30)) << 1 | w & 1 for w in junk]))
    r = t.compare(noise)
    assert r['gaps'] == 7 and abs(r['open L']) < 8 and 'part 4 left out' in r['notes'][0], r
    print('ok    one part with light noise is left out')
    refused('light noise in most parts', 'usable switches', [noise[3] if k == 'i' and n < 12 else (k, raw) for n, (k, raw) in enumerate(noise)])
    cut = fake(offset=300)[:8]
    cut[7] = ('i', b'')
    r = t.compare(cut)
    assert r['gaps'] == 3 and abs(r['open L'] - 300) < 8
    print('ok    recording broken off after part 7')
    a, b = t.switches(fake(offset=300, rounds=2)), t.switches(fake(offset=302, rounds=1, seed=4))
    r = t.combine(a[0] + b[0], a[1] + b[1])
    assert r['gaps'] == 3 and abs(r['open L'] - 300) < 8
    c = t.switches(fake(offset=600, rounds=1, seed=4))
    try:
        t.combine(a[0] + c[0], a[1] + c[1])
        raise AssertionError('recordings that disagree were combined')
    except t.Refused as e:
        print('ok    recordings together; refused if they disagree: %s' % e)
    dead = fake()
    dead[4] = ('s', dead[4][1][:40])
    refused('cable signal breaks off', 'only', dead)
    recs = t.recordings(os.path.join(t.HERE, '..', '..', 'docs', 'captures', '2026-12-30-hw40es-ir-offset'))
    r = t.compare(recs[1])
    assert r['gaps'] == 4 and abs(r['open L'] - 12) < 3 and r['spread'] < 3 and r['first'] == 'L' and abs(r['high'] - 7273) < 3
    film = [t.switches(recs[n]) for n in (7, 11, 12)]
    f = t.combine(sum((s[0] for s in film), []), sum((s[1] for s in film), []))
    assert f['gaps'] == 4 and abs(f['open L'] - 15) < 3 and f['spread'] < 3 and f['first'] == 'L' and abs(f['high'] - 9102) < 3
    print('ok    recorded from the HW40ES: 60 Hz %+.0f us, film %+.0f us' % (r['open L'], f['open L']))
    print('OK')


if __name__ == '__main__':
    main()
