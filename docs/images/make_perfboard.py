# SPDX-License-Identifier: GPL-2.0-or-later
"""Draws the pictures of docs/perfboard.md from one list of connections, and checks that list against the circuit.

    python make_perfboard.py [browser]      writes the PNGs next to this file. The browser is Edge or Chrome, used to turn SVG into PNG
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'

# D1 mini ESP32 seen from above, antenna end first, rows H to Q. Columns 2, 3, 12 and 13
PINS = {2: 'GND NC SVN IO35 IO33 IO34 IO14 NC SD2 CMD', 3: 'RST SVP IO26 IO18 IO19 IO23 IO5 3V3 IO13 SD3',
        12: 'TXD RXD IO22 IO21 IO17 IO16 GND VCC IO15 SD0', 13: 'GND IO27 IO25 IO32 IO12 IO4 IO0 IO2 SD1 CLK'}
ESP = {'HIJKLMNOPQ'[i] + str(c): n for c, names in PINS.items() for i, n in enumerate(names.split())}
RESISTORS = {'R1': ('F14', 'F18', '220 Ω', 'rrn'), 'R2': ('I14', 'I18', '1 kΩ', 'nkr'), 'R3': ('H1', 'L1', '10 kΩ', 'nko')}
JOINTS = ['F14 G14 H14 H13', 'G14 G15', 'H14 H15', 'I13 I14', 'F18 F19', 'I18 I19', 'H1 H2', 'L1 L2']
WIRES = [('L2', 'L20', '#ffd84d'), ('O3', 'N20', '#ff8a80')]          # insulated, solder side
OUTSIDE = {'F19': 'plug 3', 'I19': 'plug 4', 'G15': 'plug 7', 'H15': 'plug 8', 'L20': 'anode', 'N20': 'cathode'}
NETS = [{'plug 3', 'R1b'}, {'plug 4', 'R2b'}, {'plug 7', 'plug 8', 'GND', 'R1a', 'R3a'}, {'IO27', 'R2a'}, {'IO33', 'R3b', 'anode'}, {'3V3', 'cathode'}]


def check():
    up = {}

    def root(h):
        while up.setdefault(h, h) != h:
            h = up[h]
        return h
    for group in [j.split() for j in JOINTS] + [list(w[:2]) for w in WIRES]:
        for h in group[1:]:
            up[root(group[0])] = root(h)
    ground = [h for h, n in ESP.items() if n == 'GND']      # joined on the ESP32 board itself
    for h in ground[1:]:
        up[root(ground[0])] = root(h)
    names = [(h, n) for h, n in ESP.items()] + list(OUTSIDE.items()) + [(v[i], k + 'ab'[i]) for k, v in RESISTORS.items() for i in (0, 1)]
    nets = {}
    for h, n in names:
        nets.setdefault(root(h), set()).add(n)
    got = sorted(sorted(n) for n in nets.values() if len(n) > 1)
    assert got == sorted(sorted(n) for n in NETS), got
    for j in JOINTS:                                     # joints only between neighbours
        j = j.split()
        for a, b in zip(j, j[1:]):
            assert abs(ord(a[0]) - ord(b[0])) + abs(int(a[1:]) - int(b[1:])) == 1, (a, b)
    print('layout matches the circuit')


def text(x, y, s, size=27, fill='#fff', anchor='middle', back=None, weight=600):
    box = ''
    if back:
        w = size * .56 * len(s) + 10
        left = {'middle': x - w / 2, 'start': x - 5, 'end': x - w + 5}[anchor]
        box = f'<rect x="{left}" y="{y - size * .87}" width="{w}" height="{size * 1.2}" rx="6" fill="{back}"/>'
    return box + f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>'


def line(pts, color, w, more=''):
    return f'<polyline points="{" ".join(f"{x},{y}" for x, y in pts)}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round" {more}/>'


def board(flip):
    def at(h):
        c = int(h[1:])
        return 88 + 46 * ((24 - c) if flip else (c - 1)), 96 + 46 * (ord(h[0]) - 65)
    green = '#085a41'
    o = [f'<rect x="48" y="56" width="1138" height="862" rx="14" fill="{green}"/>']
    for c in range(1, 25):
        o.append(text(at(f'A{c}')[0], 40, c, 26, '#111', weight=400))
        o += [f'<circle cx="{at(r + str(c))[0]}" cy="{at(r + str(c))[1]}" r="8" fill="#04271c" stroke="#b08d4b" stroke-width="5.5"/>' for r in 'ABCDEFGHIJKLMNOPQR']
    o += [text(24, at(r + '1')[1] + 9, r, 26, '#111', weight=400) for r in 'ABCDEFGHIJKLMNOPQR']
    return at, green, o


def resistor(a, b, bands):
    (x1, y1), (x2, y2) = a, b
    n = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** .5
    colour = {'r': '#d22', 'n': '#7a4a21', 'k': '#111', 'o': '#f07d00', 'g': '#b8923a'}
    turn = 90 if x1 == x2 else 0
    s = f'<g transform="translate({x1},{y1}) rotate({turn})">' + line([(0, 0), (n, 0)], '#cfd6df', 6)
    s += f'<rect x="{n / 2 - 55}" y="-14" width="110" height="28" rx="13" fill="#e8d0a0"/>'
    for i, k in enumerate(bands + 'g'):
        s += f'<rect x="{n / 2 - 38 + 22 * i}" y="-14" width="10" height="28" fill="{colour[k]}"/>'
    return s + ''.join(f'<circle cx="{x}" cy="0" r="8.5" fill="#eef2f6" stroke="#111" stroke-width="3"/>' for x in (0, n)) + '</g>'


def parts():
    at, green, o = board(False)
    o.append('<rect x="111" y="280" width="552" height="667" rx="13" fill="#161a21"/><rect x="235" y="288" width="304" height="404" rx="6" fill="#2b2f39"/>'
             '<rect x="254" y="388" width="266" height="285" rx="5" fill="#babfc9"/><path d="M258 368V308H304V356H346V308H392V356H434V308H480V356H510" fill="none" stroke="#c8a24b" stroke-width="8"/>'
             '<rect x="318" y="878" width="138" height="82" rx="5" fill="#d5dae2"/>')
    o += [text(387, 555, 'ESP32-WROOM-32', 26, '#161a21'), text(387, 930, 'USB', 29, '#161a21'), text(387, 254, 'antenna end', back=green)]
    used = {'H2', 'H13', 'I13', 'L2', 'O3'}
    for h, n in ESP.items():
        c = int(h[1:])
        if c in (3, 12) and h not in used:
            continue
        x, y = at(h)
        hot = h in used
        o.append(f'<rect x="{x - 10}" y="{y - 10}" width="20" height="20" rx="3" fill="{"#ffd84d" if hot else "#8f96a3"}"/>')
        if c == 13 or hot:
            if h == 'O3':
                o.append(text(x + 18, y + 9, n, 24, '#ffd84d', 'start'))
            elif c == 2:
                o.append(text(x + 18, y + 9, n, 24, '#ffd84d', 'start', back='#161a21'))
            else:
                o.append(text(x - 18, y + 9, n, 24, '#ffd84d' if hot else '#c9ced8', 'end'))
    for h, end, colour in (('F19', 372, '#1e9e55'), ('G15', 388, '#8a5a33'), ('H15', 402, '#5a3318'), ('I19', 418, '#1f55e0')):
        x, y = at(h)
        d = f'M{x} {y}H{max(x + 40, 960)}C1000 {y} 1000 {end} 1050 {end}'
        o.append(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="15"/><path d="{d}" fill="none" stroke="{colour}" stroke-width="10"/><circle cx="{x}" cy="{y}" r="8.5" fill="#eef2f6" stroke="#111" stroke-width="3"/>')
    o.append('<rect x="1045" y="353" width="235" height="84" fill="#7280a8"/>' + line([at('F23'), at('I23')], '#111', 12))
    o += [text(1172, 391, 'network', 25), text(1172, 421, 'cable', 25)]
    for k, (a, b, value, bands) in RESISTORS.items():
        o.append(resistor(at(a), at(b), bands))
    o += [text(778, 278, 'R1 220 Ω', back=green), text(925, 278, 'pin 3', back=green), text(778, 516, 'R2 1 kΩ', back=green), text(925, 516, 'pin 4', back=green),
          text(1100, 516, 'zip tie', back=green)]
    o += [text(80, 391, 'R3', 25, back=green)]
    # terminal and photodiode lead
    (xa, ya), (xk, yk) = at('L20'), at('N20')
    for y, colour in ((ya, '#ffd84d'), (yk, '#ff8a80')):
        o.append(line([(xa, y), (1280, y)], '#fff', 13) + line([(xa, y), (1280, y)], colour, 8))
    o.append(f'<rect x="{xa - 38}" y="{ya - 46}" width="86" height="{yk - ya + 92}" rx="6" fill="#2f6fb5"/>')
    o += [f'<circle cx="{xa}" cy="{y}" r="17" fill="#d5dae2"/><rect x="{xa - 14}" y="{y - 2.5}" width="28" height="5" fill="#555"/>' for y in (ya, yk)]
    o += [text(xa - 50, ya + 9, 'anode, IO33', 25, '#ffd84d', 'end', green), text(xa - 50, yk + 9, 'cathode, 3V3', 25, '#ffb3ab', 'end', green),
          text(1118, ya + 55, 'to BPW34', 25, back=green)]
    o += [text(916, 790, 'Wires 1, 2, 5 and 6 are insulated', 26, '#ffd3cc', back=green), text(916, 828, 'one by one and go nowhere', 26, '#ffd3cc', back=green),
          text(916, 884, 'R3 and terminal: photodiode only', 26, back=green)]
    return svg(o, 1280, 970)


def solder():
    at, green, o = board(True)
    for h in ESP:
        c = int(h[1:])
        if c in (2, 13) or h == 'O3':
            o.append(f'<circle cx="{at(h)[0]}" cy="{at(h)[1]}" r="13" fill="#c3c8d3"/>')
    for a, b, colour in WIRES:
        p, q = at(a), at(b)
        way = [p, q] if a[0] == b[0] else [p, (p[0] - 46, p[1] - 23), (q[0] + 46, p[1] - 23), q]
        o.append(line(way, '#111', 13) + line(way, colour, 8))
    for j in JOINTS:
        o.append(line([at(h) for h in j.split()], '#eef2f6', 20))
    for h in {h for j in JOINTS for h in j.split()} | {h for w in WIRES for h in w[:2]}:
        o.append(f'<circle cx="{at(h)[0]}" cy="{at(h)[1]}" r="15" fill="#eef2f6"/><circle cx="{at(h)[0]}" cy="{at(h)[1]}" r="5" fill="#555b66"/>')
    o += [f'<circle cx="{at(h)[0]}" cy="{at(h)[1]}" r="16" fill="#fff"/>' for h in ('F23', 'I23')]
    o += [text(134, 404, 'zip tie', back=green), text(318, 275, 'F19: pin 3', back=green), text(318, 519, 'I19: pin 4', back=green), text(525, 275, 'ground', back=green),
          text(622, 427, 'ESP32 GND, H13', 26, '#ffd84d', 'start', green), text(622, 473, 'ESP32 IO27, I13', 26, '#ffd84d', 'start', green),
          text(1050, 372, 'GND, H2', 26, '#ffd84d', back=green), text(1040, 562, 'IO33, L2', 26, '#ffd84d', back=green), text(1020, 787, '3V3, O3', 26, '#ffb3ab', back=green),
          text(180, 562, 'L20: anode', 26, '#ffd84d', back=green), text(180, 745, 'N20: cathode', 26, '#ffb3ab', back=green),
          text(790, 655, 'two insulated wires', 26, back=green), text(617, 128, 'R3 (H1, L1), the yellow and the red wire: only for the photodiode', 25, back=green),
          text(617, 174, 'Keep a gap between rows H and I at columns 13 to 15', 25, back=green)]
    return svg(o, 1280, 940)


def circuit():
    ink, o = '#1c2430', ['<rect width="1280" height="720" fill="#fff"/>']

    def t(x, y, s, size=25, anchor='middle', fill=ink, weight=500):
        o.append(text(x, y, s, size, fill, anchor, weight=weight))

    def w(*p, c=ink):
        o.append(line(p, c, 4))

    def r(x, y, name, value, up=False):
        o.append(f'<rect x="{x - 45}" y="{y - 15}" width="90" height="30" fill="#fff" stroke="{ink}" stroke-width="4"/>' if not up else f'<rect x="{x - 15}" y="{y - 45}" width="30" height="90" fill="#fff" stroke="{ink}" stroke-width="4"/>')
        t(x, y - 28, f'{name}  {value}') if not up else t(x + 28, y + 8, f'{name}  {value}', anchor='start')

    def dot(x, y):
        o.append(f'<circle cx="{x}" cy="{y}" r="7" fill="{ink}"/>')

    def gnd(x, y):
        w((x, y), (x, y + 18))
        for i, k in enumerate((24, 15, 6)):
            w((x - k, y + 18 + 9 * i), (x + k, y + 18 + 9 * i))
    o.append(f'<rect x="60" y="80" width="250" height="330" rx="8" fill="#eef1f6" stroke="{ink}" stroke-width="4"/><rect x="890" y="80" width="290" height="560" rx="8" fill="#eef1f6" stroke="{ink}" stroke-width="4"/>')
    t(185, 58, 'Network cable, "3D SYNC"', weight=700); t(1035, 58, 'ESP32', weight=700)
    for y, s in ((130, '4  SYNC'), (190, '3  DET'), (250, '7, 8  GND')):
        t(290, y + 9, s, anchor='end')
    t(185, 320, '1, 2: 12.9 V, insulate!', 22, fill='#c22'); t(185, 360, '5, 6: insulate', 22)
    for y, s in ((130, 'IO27'), (250, 'GND'), (480, 'IO33'), (590, '3V3')):
        t(910, y + 9, s, anchor='start')
    t(1160, 370, 'USB: power', anchor='end')
    w((310, 130), (890, 130)); r(600, 130, 'R2', '1 kΩ')
    w((310, 190), (760, 190), (760, 250)); r(480, 190, 'R1', '220 Ω')
    w((310, 250), (890, 250)); dot(760, 250); gnd(760, 250)
    o.append('<rect x="40" y="440" width="815" height="240" rx="12" fill="#fff8e1" stroke="#c99700" stroke-width="3" stroke-dasharray="10 8"/>')
    t(60, 668, 'optional photodiode', 24, 'start', '#8a6500', 700)
    w((220, 480), (890, 480)); w((220, 590), (890, 590)); w((220, 480), (220, 590))
    o.append(f'<path d="M196 556L244 556L220 518Z" fill="#fff" stroke="{ink}" stroke-width="4"/>' if False else f'<path d="M196 514L244 514L220 554Z" fill="#fff" stroke="{ink}" stroke-width="4"/>')
    w((194, 556), (246, 556))
    for dy in (0, 20):
        o.append(f'<path d="M135 {500 + dy}L178 {520 + dy}M178 {520 + dy}l-14 -1M178 {520 + dy}l-8 -11" stroke="#c22" stroke-width="4" fill="none"/>')
    t(110, 575, 'BPW34'); t(262, 512, 'anode', 21, 'start'); t(262, 578, 'cathode', 21, 'start')
    t(440, 542, 'lead, up to 2 m', 21); w((355, 480), (355, 480))
    dot(620, 480); w((620, 480), (620, 495)); w((620, 480), (620, 540)); gnd(620, 540)
    o.append(f'<rect x="605" y="492" width="30" height="50" fill="#fff" stroke="{ink}" stroke-width="4"/>'); t(652, 527, 'R3  10 kΩ', anchor='start')
    return svg(o, 1280, 720)


def svg(o, w, h):
    return w, h, f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" font-family="Inter,Segoe UI,Arial,sans-serif"><rect width="{w}" height="{h}" fill="#fff"/>{"".join(o)}</svg>'


def save(name, pic, browser):
    w, h, s = pic
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        page = os.path.join(d, 'p.html')
        with open(page, 'w', encoding='utf-8') as f:
            f.write('<!DOCTYPE html><meta charset="utf-8"><style>body{margin:0}svg{display:block}</style>' + s)
        subprocess.run([browser, '--headless', '--disable-gpu', '--hide-scrollbars', '--user-data-dir=' + os.path.join(d, 'u'), f'--window-size={w},{h}',
                        '--screenshot=' + os.path.join(HERE, name), 'file:///' + page.replace('\\', '/')], check=True, capture_output=True, timeout=60)
    print(name)


if __name__ == '__main__':
    check()
    exe = sys.argv[1] if len(sys.argv) > 1 else EDGE
    for n, p in (('perfboard-circuit.png', circuit()), ('perfboard-parts-side.png', parts()), ('perfboard-solder-side.png', solder())):
        save(n, p, exe)
