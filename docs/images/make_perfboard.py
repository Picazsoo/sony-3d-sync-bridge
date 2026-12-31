# SPDX-License-Identifier: GPL-2.0-or-later
"""Draws the pictures of docs/perfboard.md and README.md from one list of connections, and checks that list against the circuit.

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
JOINTS = ['G14 H14 H13', 'G14 G15', 'H14 H15', 'I13 I14', 'F18 F19', 'I18 I19', 'M13 M14 M15 M16', 'L16 K16 J16 I16 H16 H15', 'H1 H2', 'L2 L1 M1 N1']
# insulated, solder side: from, to, colour, way in between as column and row in holes
WIRES = [('O3', 'O1', '#e0261a', [(2.45, 14.75), (1.55, 14.75)]), ('F14', 'K3', '#b36bff', [(13.5, 5.5), (3.5, 5.5), (3.5, 9.5)])]
OUTSIDE = {'F19': 'plug 3', 'I19': 'plug 4', 'G15': 'plug 7', 'H15': 'plug 8', 'N1': 'anode', 'O1': 'cathode', 'M16': 'S1a', 'L16': 'S1b'}
NETS = [{'plug 3', 'R1b'}, {'plug 4', 'R2b'}, {'IO18', 'R1a'}, {'plug 7', 'plug 8', 'GND', 'R3a', 'S1b'}, {'IO4', 'S1a'}, {'IO27', 'R2a'}, {'IO33', 'R3b', 'anode'}, {'3V3', 'cathode'}]


T568B = {1: ('white/orange', '#f08a1c'), 2: ('orange', '#f08a1c'), 3: ('white/green', '#1e9e55'), 4: ('blue', '#1f55e0'),
         5: ('white/blue', '#1f55e0'), 6: ('green', '#1e9e55'), 7: ('white/brown', '#7a4522'), 8: ('brown', '#7a4522')}

T568A = {**T568B, 1: T568B[3], 2: T568B[6], 3: T568B[1], 6: T568B[2]}


def cable_wire(d, pin, w=13, colours=T568B):
    """A wire along path d in its colour, striped if it is one of the white ones"""
    name, colour = colours[pin]
    s = f'<path d="{d}" fill="none" stroke="#111" stroke-width="{w + 4}"/><path d="{d}" fill="none" stroke="{"#fff" if "/" in name else colour}" stroke-width="{w}"/>'
    return s + (f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{w}" stroke-dasharray="13 13"/>' if '/' in name else '')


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
        w = size * .56 * len(str(s)) + 10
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


def parts(two=False, colours=T568B, bare=False):
    """two: R2 made of two 2 kΩ next to each other. bare: only what the cable build needs"""
    at, green, o = board(False)
    o.append('<rect x="111" y="280" width="552" height="667" rx="13" fill="#161a21"/><rect x="235" y="288" width="304" height="404" rx="6" fill="#2b2f39"/>'
             '<rect x="254" y="388" width="266" height="285" rx="5" fill="#babfc9"/><path d="M258 368V308H304V356H346V308H392V356H434V308H480V356H510" fill="none" stroke="#c8a24b" stroke-width="8"/>'
             '<rect x="318" y="878" width="138" height="82" rx="5" fill="#d5dae2"/>')
    o += [text(387, 555, 'ESP32-WROOM-32', 26, '#161a21'), text(387, 930, 'USB', 29, '#161a21'), text(387, 254, 'antenna end', back=green)]
    used = {'H13', 'I13'} if bare else {'H2', 'H13', 'I13', 'M13', 'L2', 'O3', 'K3'}
    for h, n in ESP.items():
        c = int(h[1:])
        if c == 12:
            continue
        x, y = at(h)
        hot = h in used
        o.append(f'<rect x="{x - 10}" y="{y - 10}" width="20" height="20" rx="3" fill="{"#ffd84d" if hot else "#8f96a3"}"/>')
        if c == 13 or hot:
            if h in ('O3', 'K3'):
                o.append(text(x + 18, y + 9, n, 24, '#ffd84d', 'start'))
            elif c == 2:
                o.append(text(x + 63, y + 9, n, 22, '#ffd84d', 'start'))
            else:
                o.append(text(x - 18, y + 9, n, 24, '#ffd84d' if hot else '#c9ced8', 'end'))
    o += [line([at(h), (at(h)[0] + 58, at(h)[1])], '#ffd84d', 5) for h in ('H2', 'L2') if h in used]
    for pin, d in ((2, 'M1050 362C1000 350 1030 270 1000 196'), (1, 'M1050 366C1020 340 1064 270 1062 196'),
                   (6, 'M1050 424C1010 450 1040 540 1010 596'), (5, 'M1050 428C1030 460 1070 540 1064 596')):
        o.append(cable_wire(d, pin, colours=colours))                     # cut short, with an insulating cap
        x, y = (float(v) for v in d.split()[-2:])
        o.append(f'<rect x="{x - 13}" y="{y - 14}" width="26" height="30" rx="8" fill="#111" stroke="#fff" stroke-width="2"/>')
    for h, end, pin in (('F19', 372, 3), ('G15', 388, 7), ('H15', 402, 8), ('I19', 418, 4)):
        x, y = at(h)
        o.append(cable_wire(f'M{x} {y}H{max(x + 40, 960)}C1000 {y} 1000 {end} 1050 {end}', pin, colours=colours))
        o.append(f'<circle cx="{x}" cy="{y}" r="8.5" fill="#eef2f6" stroke="#111" stroke-width="3"/>')
    o.append('<rect x="1045" y="353" width="235" height="84" fill="#7280a8"/>' + line([at('F23'), at('I23')], '#111', 12))
    o += [text(1172, 391, 'network', 25), text(1172, 421, 'cable', 25)]
    for k, (a, b, value, bands) in RESISTORS.items():
        if bare and k == 'R3':
            continue
        if k == 'R2' and two:
            (x1, y1), (x2, _) = at(a), at(b)
            o.append(line([(x1, y1), (x1 + 16, y1 + 34), (x2 - 16, y1 + 34), (x2, y1)], '#cfd6df', 6))
            o.append(f'<g transform="translate(0,34)">{resistor((x1 + 16, y1), (x2 - 16, y1), "rkr").split("<circle")[0]}</g></g>')
            bands = 'rkr'
        o.append(resistor(at(a), at(b), bands))
    o += [text(778, 278, 'R1 220 Ω', back=green), text(915, 300, '3 ' + colours[3][0], 20, back=green), text(778, 548 if two else 516, 'R2: two 2 kΩ' if two else 'R2 1 kΩ', back=green), text(920, 500, '4 blue', 20, back=green),
          text(1138, 500, 'zip tie', 20, back=green), text(830, 401, '7 white/brown', 19, back=green), text(850, 443, '8 brown', 19, back=green),
          text(1000, 170, 2, 24, back=green), text(1062, 170, 1, 24, back=green), text(1031, 136, '12.9 V: insulate!', 24, '#ffb3ab', back=green), text(1010, 642, 6, 24, back=green), text(1064, 642, 5, 24, back=green)]
    if bare:
        o += [text(916, 760, 'Two resistors and four wires.', 28, back=green), text(916, 806, 'That is all.', 28, back=green)]
        return svg(o, 1280, 970)
    o += [text(80, 391, 'R3', 25, back=green)]
    # connector and photodiode lead
    (xa, ya), (xk, yk) = at('N1'), at('O1')
    o.append(f'<rect x="{xa - 19}" y="{ya - 22}" width="38" height="{yk - ya + 44}" rx="6" fill="#f4f1e4" stroke="#111" stroke-width="3"/>')
    o += [f'<circle cx="{xa}" cy="{y}" r="9" fill="{c}" stroke="#111" stroke-width="2"/>' for y, c in ((ya, '#ffd84d'), (yk, '#ff8a80'))]
    o += [text(76, 790, 'J1', 25, back=green)]
    # button on a two-wire lead
    (xg, yg), (xs, ys) = at('L16'), at('M16')
    o.append(f'<rect x="{xg - 19}" y="{yg - 22}" width="38" height="{ys - yg + 44}" rx="6" fill="#f4f1e4" stroke="#111" stroke-width="3"/>')
    for y, c in ((yg, '#8f96a3'), (ys, '#ffd84d')):
        o.append(line([(xg, y), (875, y)], '#111', 11) + line([(xg, y), (875, y)], c, 7) + f'<circle cx="{xg}" cy="{y}" r="9" fill="{c}" stroke="#111" stroke-width="2"/>')
    o.append(f'<rect x="868" y="{yg - 21}" width="88" height="88" rx="9" fill="#3a3f4c" stroke="#fff" stroke-width="3"/><circle cx="912" cy="{yg + 23}" r="28" fill="#ffd84d"/>')
    o += [text(912, yg + 32, 'S1', 25, '#111'), text(736, yg + 32, 'J2', 25, back=green), text(850, 706, 'button on two wires', 22, back=green)]
    o += [text(916, 790, 'Wires 1, 2, 5 and 6 are insulated', 26, '#ffd3cc', back=green), text(916, 828, 'one by one and go nowhere', 26, '#ffd3cc', back=green),
          text(916, 884, 'R3 and J1: photodiode, optional', 26, back=green)]
    return svg(o, 1280, 970)


def plug(colours=T568B):
    """The RJ45 plug and where each wire goes"""
    o = ['<rect x="60" y="40" width="560" height="250" rx="16" fill="#cfd8ec" stroke="#1c2430" stroke-width="4"/><rect x="190" y="290" width="300" height="50" fill="#7280a8"/>']
    where = {1: 'nothing! 12.9 V, insulate', 2: 'nothing! 12.9 V, insulate', 3: 'R1 (F19), then IO18', 4: 'R2 (I19), then IO27',
             5: 'nothing, insulate', 6: 'nothing, insulate', 7: 'GND (G15)', 8: 'GND (H15)'}
    for n in range(1, 9):
        x = 95 + 70 * (n - 1)
        o.append(f'<rect x="{x - 17}" y="56" width="34" height="80" rx="4" fill="#e0b64d" stroke="#8a6a1c" stroke-width="2"/>')
        o += [cable_wire(f'M{x} 140V225', n, 20, colours), text(x, 272, n, 30, '#111')]
    o += [text(340, 325, 'T568A cable' if colours is T568A else 'T568B cable', 26), text(340, 385, 'Contacts facing you, clip at the back,', 24, '#1c2430', weight=400), text(340, 418, 'cable at the bottom: pin 1 is on the left', 24, '#1c2430', weight=400)]
    for n, (name, _) in colours.items():
        y = 62 + 47 * (n - 1)
        ink = '#c22' if n < 3 else '#6b7280' if n in (5, 6) else '#111'
        o += [text(690, y + 9, n, 27, ink), cable_wire(f'M715 {y}H795', n, 18, colours), text(815, y + 9, name, 25, ink, 'start'), text(985, y + 9, where[n], 25, ink, 'start')]
    return svg(o, 1330, 450)


def solder():
    at, green, o = board(True)
    for h in ESP:
        c = int(h[1:])
        if c != 12:
            o.append(f'<circle cx="{at(h)[0]}" cy="{at(h)[1]}" r="13" fill="#c3c8d3"/>')
    for a, b, colour, via in WIRES:
        way = [at(a), *((88 + 46 * (24 - c), 96 + 46 * r) for c, r in via), at(b)]
        o.append(line(way, '#111', 13) + line(way, colour, 8))
    for j in JOINTS:
        o.append(line([at(h) for h in j.split()], '#eef2f6', 20))
    for h in {h for j in JOINTS for h in j.split()} | {h for w in WIRES for h in w[:2]}:
        o.append(f'<circle cx="{at(h)[0]}" cy="{at(h)[1]}" r="15" fill="#eef2f6"/><circle cx="{at(h)[0]}" cy="{at(h)[1]}" r="5" fill="#555b66"/>')
    o += [f'<circle cx="{at(h)[0]}" cy="{at(h)[1]}" r="16" fill="#fff"/>' for h in ('F23', 'I23')]
    o += [text(134, 404, 'zip tie', back=green), text(318, 275, 'F19: pin 3', back=green), text(318, 519, 'I19: pin 4', back=green), text(480, 381, 'ground', back=green, anchor='end'), text(548, 275, 'F14: R1', back=green),
          text(622, 427, 'ESP32 GND, H13', 26, '#ffd84d', 'start', green), text(622, 473, 'ESP32 IO27, I13', 26, '#ffd84d', 'start', green),
          text(622, 657, 'ESP32 IO4, M13', 26, '#ffd84d', 'start', green), text(428, 634, 'J2: button', back=green, anchor='end'),
          text(1022, 427, 'GND, H2', 26, '#ffd84d', 'end', green), text(1022, 611, 'IO33, L2', 26, '#ffd84d', 'end', green), text(1022, 749, '3V3, O3', 26, '#ffb3ab', 'end', green), text(1022, 565, 'IO18, K3', 26, '#dcbcff', 'end', green), text(830, 336, 'insulated wire F14 to K3', 26, '#dcbcff', back=green),
          text(830, 795, 'insulated wire O3 to O1', 26, back=green), text(617, 128, 'Joints in column 1 and the red wire: only for the photodiode', 25, back=green),
          text(617, 174, 'Keep a gap between H and I at columns 13 to 15, and between L16 and M16', 25, back=green)]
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
    for y, s in ((130, 'IO27'), (190, 'IO18'), (250, 'GND'), (340, 'IO4'), (480, 'IO33'), (590, '3V3')):
        t(910, y + 9, s, anchor='start')
    t(1160, 420, 'USB: power', anchor='end')
    w((640, 340), (890, 340)); w((560, 340), (430, 340)); gnd(430, 340)          # button, open until pressed
    o.append(f'<circle cx="566" cy="340" r="7" fill="#fff" stroke="{ink}" stroke-width="4"/><circle cx="634" cy="340" r="7" fill="#fff" stroke="{ink}" stroke-width="4"/>')
    w((562, 320), (638, 320)); w((600, 320), (600, 304)); t(600, 392, 'S1  button')
    w((310, 130), (890, 130)); r(600, 130, 'R2', '1 kΩ')
    w((310, 190), (890, 190)); r(480, 190, 'R1', '220 Ω')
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


def simple():
    """The cable build at a glance, for README.md. Not the real pin positions"""
    ink, o = '#1c2430', ['<rect x="3" y="3" width="1194" height="534" rx="26" fill="#f3f6fc" stroke="#c9d2e6" stroke-width="3"/>']

    def t(x, y, s, size=23, fill=ink, anchor='middle', weight=600):
        o.append(text(x, y, s, size, fill, anchor, weight=weight))
    t(600, 58, 'One ESP32, two resistors, one network cable', 36, weight=700)
    # projector and cable
    o.append('<rect x="36" y="172" width="200" height="124" rx="22" fill="#2b303b"/><rect x="60" y="292" width="32" height="14" rx="5" fill="#1c2430"/><rect x="180" y="292" width="32" height="14" rx="5" fill="#1c2430"/>'
             '<circle cx="136" cy="234" r="44" fill="#11151d" stroke="#59606f" stroke-width="7"/><circle cx="136" cy="234" r="25" fill="#33507f"/><circle cx="127" cy="224" r="8" fill="#a9c4f2"/>'
             '<path d="M236 250H310" stroke="#7280a8" stroke-width="30"/><rect x="226" y="231" width="28" height="38" rx="5" fill="#e0b64d" stroke="#8a6a1c" stroke-width="3"/><rect x="298" y="112" width="60" height="262" rx="10" fill="#7280a8"/>')
    t(136, 342, 'Sony projector,'); t(136, 372, '3D SYNC port')
    rows = {4: 150, 3: 225, 7: 290, 8: 335}
    # ground line first, so that the wires end on it
    o.append(line([(560, 150), (724, 150)], ink, 6) + line([(560, 225), (650, 225), (650, 335)], ink, 6) + line([(640, 290), (724, 290)], ink, 6))
    for pin, y in rows.items():
        o.append(cable_wire(f'M358 {y}H{470 if pin in (4, 3) else 650}', pin, 11))
        t(328, y + 10, pin, 28, '#fff')
        t(368, y + 32 if pin == 8 else y - 14, T568B[pin][0], 19, anchor='start')
    for y, bands, value in ((150, 'nkr', '1 kΩ'), (225, 'rrn', '220 Ω')):
        o.append(resistor((464, y), (594, y), bands).split('<circle')[0] + '</g>')
        t(529, y - 23, value, 24, weight=700)
    o += [f'<circle cx="650" cy="{y}" r="10" fill="{ink}"/>' for y in (290, 335)]
    # ESP32
    o.append('<rect x="700" y="100" width="190" height="304" rx="12" fill="#161a21"/><rect x="752" y="112" width="124" height="172" rx="6" fill="#2b2f39"/><rect x="762" y="162" width="104" height="112" rx="5" fill="#babfc9"/>'
             '<path d="M764 150V124H782V146H800V124H818V146H836V124H862" fill="none" stroke="#c8a24b" stroke-width="5"/><rect x="766" y="384" width="58" height="38" rx="5" fill="#d5dae2" stroke="#8f96a3" stroke-width="2"/>')
    o += [f'<rect x="711" y="{y - 11}" width="22" height="22" rx="4" fill="#ffd84d"/>' for y in (150, 290)]
    t(706, 182, 'IO27', 18, '#ffd84d', 'start'); t(728, 320, 'GND', 18, '#ffd84d'); t(814, 226, 'ESP32', 25, '#161a21'); t(795, 409, 'USB', 18, '#161a21'); t(795, 450, 'any USB charger', 22)
    # Bluetooth and glasses
    o.append('<g transform="translate(900,226)" fill="none" stroke="#1f55e0" stroke-width="7" stroke-linecap="round">' + ''.join(f'<path d="M{r * .72} {-r * .69}A{r} {r} 0 0 1 {r * .72} {r * .69}"/>' for r in (26, 48, 70)) + '</g>')
    x, y = 1080, 232
    o.append(f'<path d="M{x - 88} {y - 18}L{x - 68} {y - 60}M{x + 88} {y - 18}L{x + 68} {y - 60}M{x - 8} {y - 8}Q{x} {y - 16} {x + 8} {y - 8}" stroke="{ink}" stroke-width="9" stroke-linecap="round" fill="none"/>'
             + ''.join(f'<rect x="{x + 46 * k - 40}" y="{y - 28}" width="80" height="56" rx="16" fill="#4c5f8c" stroke="{ink}" stroke-width="9"/>' for k in (-1, 1)))
    t(955, 330, 'Bluetooth', 22, '#1f55e0'); t(1080, 306, '3D glasses')
    t(600, 496, 'Not used: pins 5 and 6, and pins 1 and 2, which carry 12.9 V. Insulate them.', 23, '#b3200e')
    return svg(o, 1200, 540)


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
    todo = [('board-simplest.png', parts(bare=True)), ('perfboard-circuit.png', circuit()), ('perfboard-plug.png', plug()), ('perfboard-plug-t568a.png', plug(T568A)), ('perfboard-parts-side.png', parts()),
            ('perfboard-parts-side-t568a.png', parts(colours=T568A)), ('perfboard-solder-side.png', solder())]
    if len(sys.argv) > 2:                                # another folder: the variant with two 2 kΩ for R2
        todo = [(os.path.join(os.path.abspath(sys.argv[2]), 'my-perfboard-parts-side.png'), parts(True))]
    with open(os.path.join(HERE, 'simple-wiring.svg'), 'w', encoding='utf-8', newline='\n') as f:     # this one stays an SVG
        w, h, pic = simple()
        f.write(pic.replace(f'<rect width="{w}" height="{h}" fill="#fff"/>', '').replace(f'width="{w}" height="{h}" font', f'viewBox="0 0 {w} {h}" font', 1) + '\n')
    for n, p in todo:
        save(n, p, exe)
