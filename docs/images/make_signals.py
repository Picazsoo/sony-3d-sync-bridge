# SPDX-License-Identifier: GPL-2.0-or-later
"""Draws the pictures of docs/how-it-works.md, the signals straight from the recordings in docs/captures:
   python make_signals.py"""
import glob, os, statistics, struct
HERE = os.path.dirname(os.path.abspath(__file__)); REC = os.path.join(HERE, '..', 'captures', '2026-12-30-hw40es-ir-offset')
INK, GREY, PALE, LINE = '#1c2430', '#566072', '#eef1f7', '#c9d2e6'
LEFT, RIGHT, SYNC, IR = '#1f5fd0', '#c2500f', '#5a3fb0', '#b3195a'
CODES = (('open left', 220, LEFT), ('close left', 140, LEFT), ('open right', 380, RIGHT), ('close right', 300, RIGHT))


# ---------------------------------------------------------------- recordings
def recording(n):
    """Edges of the cable and pulses of the infrared, on one clock in us. Files take turns: s = cable, i = infrared"""
    base, prev, sync, light = 0, 0, [], []
    for f in sorted(glob.glob(os.path.join(REC, f'off{n:03d}_*.bin'))):
        raw = open(f, 'rb').read(); e = []
        for w in struct.unpack(f'<{len(raw) // 4}I', raw):
            t = w >> 1
            if t < prev:
                base += 1 << 30
            prev = t; e.append((base + t, w & 1))
        if f.endswith('s.bin'):
            sync.append(e[1:])
        else:
            light += [(a, b - a) for (a, x), (b, y) in zip(e[1:], e[2:]) if x and not y]
    return sync, light


def measure(n):
    sync, light = recording(n)
    rise = [t for e in sync for t, level in e if level]
    period = statistics.mean(b - a for a, b in zip(rise, rise[1:]) if b - a < 30000); first = rise[0]
    for _ in range(20):                                  # a line through all rising edges
        k = [round((t - first) / period) for t in rise]; mk, mt = statistics.mean(k), statistics.mean(rise)
        period = sum((a - mk) * (b - mt) for a, b in zip(k, rise)) / sum((a - mk) ** 2 for a in k); first = mt - period * mk
    high = statistics.median(b - a for e in sync for (a, x), (b, y) in zip(e, e[1:]) if x and not y)
    groups = []
    for p in light:
        if groups and p[0] - groups[-1][-1][0] < 600:
            groups[-1].append(p)
        else:
            groups.append([p])
    codes = {}
    for name, gap, _ in CODES:
        g = [c for c in groups if len(c) == 5 and abs(c[3][0] - c[2][0] - 20 - gap) < 15]
        at = statistics.median((c[0][0] - first) % period for c in g)
        pulses = [(statistics.median(c[i][0] - c[0][0] for c in g), statistics.median(c[i][1] for c in g)) for i in range(5)]
        codes[name] = (at, pulses, len(g))
    return period, high, codes


# ---------------------------------------------------------------- drawing
def text(x, y, s, size=22, fill=INK, anchor='start', weight=500):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>'


def box(x, y, w, h, fill='#fff', stroke=INK, r=12, sw=3):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def path(d, colour=INK, w=4, more=''):
    return f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round" {more}/>'


def arrow(x1, y1, x2, y2, colour=INK, w=4, more=''):
    s = 1 if x2 > x1 else -1
    if y1 == y2:
        head = f'M{x2 - 13 * s} {y2 - 9}L{x2} {y2}L{x2 - 13 * s} {y2 + 9}'
    else:
        s = 1 if y2 > y1 else -1; head = f'M{x2 - 9} {y2 - 13 * s}L{x2} {y2}L{x2 + 9} {y2 - 13 * s}'
    return path(f'M{x1} {y1}L{x2} {y2}', colour, w, more) + path(head, colour, w)


def save(name, w, h, o, label):
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{label}" font-family="Inter,Segoe UI,Arial,sans-serif">'
         f'<rect x="2" y="2" width="{w - 4}" height="{h - 4}" rx="22" fill="#fff" stroke="{LINE}" stroke-width="3"/>{"".join(o)}</svg>\n')
    with open(os.path.join(HERE, name), 'w', encoding='utf-8', newline='\n') as f:
        f.write(s)
    print(name)


def modes():
    o = []
    for y, title, cable in ((0, 'Cable mode', True), (330, 'Infrared mode', False)):
        o.append(text(36, y + 50, title, 30, weight=700))
        o.append(text(36, y + 80, 'the network cable is plugged in: DET is low' if cable else 'the network cable is unplugged: DET is open', 21, GREY))
        off = '#b9c0cc'
        o += [box(36, y + 105, 400, 190, PALE), text(60, y + 142, 'Projector', 24, weight=700), text(60, y + 208, '3D timing', 22)]
        o += [f'<circle cx="190" cy="{y + 201}" r="7" fill="{INK}"/>', path(f'M190 {y + 201}L252 {y + (168 if cable else 234)}', INK, 6),
              f'<circle cx="258" cy="{y + 165}" r="7" fill="{SYNC if cable else off}"/><circle cx="258" cy="{y + 237}" r="7" fill="{off if cable else IR}"/>',
              text(278, y + 172, '3D SYNC port', 21, SYNC if cable else off, weight=700), text(278, y + 244, 'infrared LEDs', 21, off if cable else IR, weight=700)]
        o += [box(660, y + 105, 180, 110, PALE), text(750, y + 155, 'Bridge', 24, anchor='middle', weight=700), text(750, y + 186, 'ESP32', 21, GREY, 'middle')]
        if cable:
            o += [arrow(440, y + 165, 654, y + 165, SYNC), text(547, y + 150, 'cable: square wave', 20, SYNC, 'middle')]
        else:
            o += [arrow(440, y + 237, 900, y + 237, IR, 4, 'stroke-dasharray="4 11"'), arrow(750, y + 237, 750, y + 221, IR), text(547, y + 268, 'infrared light: codes', 20, IR, 'middle'),
                  text(765, y + 268, 'photodiode', 20, IR)]
        o += [arrow(844, y + 160, 900, y + 160, LEFT, 4, 'stroke-dasharray="4 11"'), text(916, y + 156, 'Bluetooth glasses', 23, weight=700), text(916, y + 184, 'get the timing by radio', 20, GREY)]
        o += [text(916, y + 235, 'Infrared glasses', 23, off if cable else INK, weight=700), text(916, y + 263, 'no signal' if cable else 'straight from the projector', 20, off if cable else GREY)]
    o.append(path('M36 318H1164', LINE, 3))
    save('how-modes.svg', 1200, 650, o, 'Two modes. Cable: the projector sends a square wave through the 3D SYNC port to the bridge, which sends Bluetooth. Infrared: the projector lights its own LEDs, infrared glasses and the photodiode of the bridge both see them.')


def signals(period, high, codes):
    x0, k = 210, 940 / (period * 1.42)                   # from -0.06 to 1.36 cycles
    X = lambda t: x0 + (t + .06 * period) * k
    end = 1.36 * period; o = [text(36, 52, 'One cycle: a picture for the left eye, then one for the right', 28, weight=700),
                              text(36, 84, f'Drawn from recordings of the VPL-HW40ES. 60 Hz content, Bri\'ness on max, {1e6 / period:.2f} cycles a second', 20, GREY)]
    o.append(f'<rect x="{X(0):.1f}" y="112" width="{period * k:.1f}" height="488" fill="#f6f8fc"/>')
    for t in (0, period):
        o.append(path(f'M{X(t):.1f} 112V600', '#9aa5ba', 2, 'stroke-dasharray="6 8"'))
    # cable
    hi, lo = 140, 205; d = f'M{X(-.06 * period):.1f} {lo}'
    for t in (0, period):
        d += f'H{X(t):.1f}V{hi}H{X(min(t + high, end)):.1f}' + (f'V{lo}' if t + high < end else '')
    d += f'H{X(end):.1f}' if period + high < end else ''
    o += [path(d, SYNC, 5), text(36, 170, 'Cable', 24, SYNC, weight=700), text(36, 196, '3D SYNC, pin 4', 19, GREY)]
    o += [text(X(high / 2), 180, f'high {high / 1000:.2f} ms', 21, SYNC, 'middle'), text(X((high + period) / 2), 180, f'low {(period - high) / 1000:.2f} ms', 21, SYNC, 'middle'),
          text(X(-.06 * period) - 10, hi + 8, '3.3 V', 17, GREY, 'end'), text(X(-.06 * period) - 10, lo + 6, '0 V', 17, GREY, 'end')]
    # infrared: each code is far too short to show its pulses here
    o += [text(36, 290, 'Infrared', 24, IR, weight=700), text(36, 316, 'four short codes', 19, GREY)]
    o.append(path(f'M{X(-.06 * period):.1f} 325H{X(end):.1f}', '#d8b4c6', 3))
    for t in (0, period):
        for name, gap, colour in CODES:
            a, pulses, _ = codes[name]
            if t + a > end:
                continue
            o.append(f'<rect x="{X(t + a):.1f}" y="262" width="{max(7, (pulses[-1][0] + 20) * k):.1f}" height="63" fill="{IR}"/>')
            if not t:
                right = name in ('open left', 'open right')
                o.append(text(X(a) + (28 if right else -8), 284, name, 18, colour, 'start' if right else 'end', 700))
                o.append(text(X(a) + (28 if right else -8), 308, f'{a / 1000:.2f} ms' if a > 100 else f'{a / 1000:.3f} ms', 18, GREY, 'start' if right else 'end'))
    # lenses
    for y, name, colour, a, b in ((375, 'Left lens', LEFT, 'open left', 'close left'), (450, 'Right lens', RIGHT, 'open right', 'close right')):
        o += [text(36, y + 26, name, 24, colour, weight=700), text(36, y + 51, 'infrared glasses', 19, GREY), path(f'M{X(-.06 * period):.1f} {y + 50}H{X(end):.1f}', LINE, 3)]
        for t in (0, period):
            p, q = t + codes[a][0], min(t + codes[b][0], end)
            if p < end:
                o.append(f'<rect x="{X(p):.1f}" y="{y}" width="{(q - p) * k:.1f}" height="50" fill="{colour}"/>')
                if q - p > .3 * period:
                    o.append(text((X(p) + X(q)) / 2, y + 33, f'open {(codes[b][0] - codes[a][0]) / 1000:.2f} ms' if not t else 'open', 21, '#fff', 'middle', 700))
    # what the bridge tells Bluetooth glasses
    y = 530; w = high + 10
    o += [text(36, y + 24, 'Bluetooth', 24, INK, weight=700), text(36, y + 49, 'what we ask for', 19, GREY), path(f'M{X(-.06 * period):.1f} {y + 50}H{X(end):.1f}', LINE, 3)]
    for t in (0, period):
        for off, colour, name in ((1360, LEFT, 'left open'), (1360 + period / 2, RIGHT, 'right open')):
            p = t + off
            if p < end:
                q = min(p + w, end)
                o.append(f'<rect x="{X(p):.1f}" y="{y}" width="{(q - p) * k:.1f}" height="50" fill="{colour}" fill-opacity=".16" stroke="{colour}" stroke-width="3"/>')
                if q - p > .3 * period:
                    o.append(text((X(p) + X(q)) / 2, y + 33, name, 21, colour, 'middle', 700))
    for ms in range(0, int(end / 1000) + 1, 2):
        o += [path(f'M{X(ms * 1000):.1f} 600V608', GREY, 2), text(X(ms * 1000), 630, ms, 18, GREY, 'middle')]
    o.append(text(1164, 652, 'ms after the rising edge', 18, GREY, 'end'))
    save('how-signals.svg', 1200, 668, o, 'The square wave on the cable, the four infrared codes and the times when each lens is open, over one and a third cycles')


def codes_picture(codes):
    x0, k = 330, 780 / 600; o = [text(36, 52, 'The four infrared codes', 28, weight=700), text(36, 84, 'Five flashes of about 20 µs. The gap after the third one says what to do', 20, GREY)]
    for i, (name, gap, colour) in enumerate(CODES):
        y = 190 + 92 * i; _, pulses, _ = codes[name]
        d = f'M{x0 - 20} {y}'
        for a, w in pulses:
            d += f'H{x0 + a * k:.1f}V{y - 48}H{x0 + (a + w) * k:.1f}V{y}'
        o += [text(36, y - 16, name, 25, colour, weight=700), path(d + f'H{x0 + 600 * k:.1f}', IR, 4)]
        a, b = x0 + (pulses[2][0] + pulses[2][1]) * k, x0 + pulses[3][0] * k
        o += [path(f'M{a + 4:.1f} {y - 24}H{b - 4:.1f}', colour, 3), path(f'M{a + 14:.1f} {y - 31}L{a + 4:.1f} {y - 24}L{a + 14:.1f} {y - 17}M{b - 14:.1f} {y - 31}L{b - 4:.1f} {y - 24}L{b - 14:.1f} {y - 17}', colour, 3),
              text((a + b) / 2, y - 34, f'{gap} µs', 21, colour, 'middle', 700)]
    for us in range(0, 601, 100):
        o += [path(f'M{x0 + us * k:.1f} 492V500', GREY, 2), text(x0 + us * k, 522, us, 18, GREY, 'middle')]
    o += [path(f'M{x0 - 20} 492H{x0 + 600 * k:.1f}', GREY, 2), text(x0 - 40, 522, 'µs', 18, GREY, 'end')]
    save('how-ir-codes.svg', 1200, 548, o, 'The four infrared codes: five flashes each, with a gap of 220, 140, 380 or 300 microseconds after the third')


def brightness():
    """Edges from the table in hw40es-3d-sync-port.md: one recording that goes through all five settings"""
    x0, k = 240, 860 / 8.4; o = [text(36, 52, 'The Bri\'ness menu makes the high time shorter', 28, weight=700), text(36, 84, 'High time on the cable at each setting, 60 Hz content. The lens is open just as long', 20, GREY)]
    for i, (name, a, b) in enumerate((('max', 0, 7.273), ('3', 1.302, 7.142), ('2', 1.171, 5.840), ('1', 1.690, 5.453), ('min', 1.690, 4.802))):
        y = 112 + 56 * i
        o += [text(210, y + 30, name, 24, anchor='end', weight=700), f'<rect x="{x0 + a * k:.1f}" y="{y}" width="{(b - a) * k:.1f}" height="42" rx="4" fill="{SYNC}" fill-opacity="{1 - .08 * i:.2f}"/>',
              text(x0 + (a + b) / 2 * k, y + 29, f'{b - a:.2f} ms', 22, '#fff', 'middle', 700)]
    for ms in range(0, 9):
        o += [path(f'M{x0 + ms * k:.1f} 396V404', GREY, 2), text(x0 + ms * k, 426, ms, 18, GREY, 'middle')]
    o += [path(f'M{x0} 396H{x0 + 8.4 * k:.1f}', GREY, 2), text(1164, 452, 'ms after the rising edge at max', 18, GREY, 'end')]
    save('how-brightness.svg', 1200, 470, o, 'High time at the five Bri\'ness settings, from 7.27 ms at max to 3.11 ms at min')


def beacon():
    fields = (('clock', 4, 'when', INK), ('phase', 2, 'when', INK), ('left opens', 2, '531 µs', LEFT), ('left closes', 2, '7813 µs', LEFT), ('right opens', 2, '8873 µs', RIGHT),
              ('right closes', 2, '16155 µs', RIGHT), ('period', 2, '16683 µs', SYNC), ('', 1, '+0.5', SYNC))
    o = [text(36, 52, 'The Bluetooth message: 17 bytes, every 80 ms', 28, weight=700)]; x, k = 36, 1128 / 17
    for name, n, value, colour in fields:
        o += [f'<rect x="{x + 2:.1f}" y="112" width="{n * k - 4:.1f}" height="62" rx="6" fill="{colour}"/>', text(x + n * k / 2, 151, value, 21 if n > 1 else 19, '#fff', 'middle', 700), text(x + n * k / 2, 100, name, 19, colour, 'middle', 700),
              text(x + n * k / 2, 200, f'{n} byte' + 's' * (n > 1), 17, GREY, 'middle')]
        x += n * k
    save('how-beacon.svg', 1200, 224, o, 'The 17 byte message: clock, phase, four lens times and the period')


if __name__ == '__main__':
    for n, what in ((1, '60 Hz'), (7, '24p')):
        period, high, codes = measure(n)
        print(f'{what}: period {period:.3f} us, high {high:.0f} us, ' + ', '.join(f'{c} {v[0]:.1f} us ({v[2]})' for c, v in codes.items()))
        if n == 1:
            signals(period, high, codes)
        else:
            codes_picture(codes)                         # here the flashes were not smeared by too much light
    modes(); brightness(); beacon()
