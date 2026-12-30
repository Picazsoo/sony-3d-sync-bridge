# SPDX-License-Identifier: GPL-2.0-or-later
"""Places and routes the board: writes ../bridge.kicad_pcb from the netlist. Run with KiCad's python:
   python make_board.py <kicad share/kicad folder> <netlist exported by kicad-cli>"""
import heapq, math, os, re, sys
import numpy as np, pcbnew
from pcbnew import ToMM, VECTOR2I
def MM(v): return pcbnew.FromMM(float(v))
SHARE, NETLIST = sys.argv[1:3]; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
W, H, STRIP, DY = 64.0, 48.0, 57.75, 12.0                 # STRIP: right of this only the antenna, no copper. The main part starts at y = DY
SX, SW, SH = 15.0, 22.0, 10.0                             # the break-away piece: left edge, width, height. A 2 mm slot parts it from the main part
TABS = {'3V3_S': 19.5, 'IR_IN': 32.5}                     # its two bridges, 5 mm wide, and the track that crosses each
BITES = (.7, 1.65, 2.6)                                   # holes left and right of the track, 0.6 mm
PLACE = {  # ref: x, y, rotation
 'J2': (8.0, 13.6, 90), 'J1': (26, 32.55, 0), 'U1': (51.25, 13, 270), 'U2': (25.6, 12.2, 0), 'C5': (30.6, 6.0, 0),
 'R1': (18.9, 10.6, 0), 'D2': (19.5, 7.9, 0), 'R2': (18.9, 13.2, 0),
 'D1': (26, 23.6, 90), 'R3': (21.6, 24.6, 90), 'R4': (30.6, 24.6, 90),
 'U3': (14.6, 26.6, 180), 'C1': (18.3, 26.6, 90), 'C2': (10.6, 26.6, 90),
 'R5': (33.6, 7.6, 0), 'Q1': (33.6, 10.3, 0), 'R6': (33.6, 13.1, 0), 'Q2': (33.6, 15.9, 0),
 'F1': (19.3, 30.9, 90), **{'TP%d' % (i + 1): (2.6 + 3.1 * i, 34, 0) for i in range(5)}, 'J4': (3.4, 29.85, 90),
 'C3': (55.4, 1.7, 180), 'C6': (51.6, 1.7, 180), 'C4': (47.6, 1.7, 0), 'R7': (44.2, 1.7, 0),
 'R8': (39.6, 25.6, 180), 'R9': (43.6, 25.6, 180), 'SW1': (53.2, 31.7, 0), 'SW2': (45.4, 31.7, 0), 'SW3': (37.6, 31.7, 0),
 'R10': (34.6, 20.6, 90), 'D3': (34.6, 24.6, 90),
}
PLACE = {k: (x, y + DY, r) for k, (x, y, r) in PLACE.items()}      # rev 2 layout moved down, infrared in the new strip above it
PLACE.update({'D4': (26.0, 3.4, 0), 'J6': (24.73, 7.5, 90), 'J5': (24.73, 14.9, 90), 'R11': (20.4, 15.6, 180), 'R12': (30.9, 14.6, 0), 'R13': (30.9, 16.2, 0), 'D5': (34.9, 15.4, 0)})
HOLES = [(x, y + DY) for x, y in [(3.4, 25.0), (53.2, 25.75)]] + [(17.8, 4.2), (34.2, 4.2)]
LABELS = [(t, x, y + DY, s) for t, x, y, s in [('RESET', 53.2, 35.3, .8), ('BOOT', 45.4, 35.3, .8), ('EYES / hold: 2D', 37.6, 35.3, .8), ('LOCK', 34.6, 27, .8), ('3D SYNC', 14, 19.7, 1),
          ('HW40ES 3D bridge  rev 4', 10.5, 21.5, 1), ('USB-C', 26, 21, .8), ('BTN', 8.5, 29.85, .8), ('3V3', 22.0, 1.9, .8), ('IR', 27.27, 5.4, .8)]
          + [(t, 2.6 + 3.1 * i, 32.2, .8) for i, t in enumerate(('SYNC', 'EN', 'TX', 'RX', 'IR'))]] + [('3V3', 22.0, 7.5, .8), ('IR', 29.6, 7.5, .8)]
WIDE = {'VBUS': .5, '+5V': .5, '+3V3': .5, '3V3_S': .3, 'IR_IN': .3}; SIG = .2; CLR = .17; VIA, DRILL = .6, .3; G = .1

b = pcbnew.CreateEmptyBoard(); ds = b.GetDesignSettings()
ds.m_MinClearance = MM(.15); ds.m_TrackMinWidth = MM(.2); ds.m_ViasMinSize = MM(.6); ds.m_MinThroughDrill = MM(.3); ds.m_CopperEdgeClearance = MM(.3)
nc = ds.m_NetSettings.GetDefaultNetclass(); nc.SetClearance(MM(.15)); nc.SetTrackWidth(MM(SIG)); nc.SetViaDiameter(MM(VIA)); nc.SetViaDrill(MM(DRILL))

s = open(NETLIST, encoding='utf-8').read(); comps, nets, pinnet = {}, {}, {}
for m in re.finditer(r'\(comp\s*\(ref "([^"]*)"\)(.*?)(?=\(comp\s*\(ref|\(libparts)', s, re.S):
    comps[m[1]] = (re.search(r'\(footprint "([^"]*)"', m[2])[1], re.search(r'\(value "([^"]*)"', m[2])[1],
                   re.search(r'\(tstamps "([^"]*)"', m[2])[1], dict(re.findall(r'\(field\s*\(name "([^"]*)"\)\s*"([^"]*)"\)', m[2])))
for m in re.finditer(r'\(net\s*\(code "?\d+"?\)\s*\(name "([^"]*)"\)(.*?)(?=\(net\s*\(code|\Z)', s, re.S):
    n = pcbnew.NETINFO_ITEM(b, m[1]); b.Add(n); nets[m[1]] = n
    for r, p in re.findall(r'\(ref "([^"]*)"\)\s*\(pin "([^"]*)"\)', m[2]): pinnet[r, p] = m[1]
assert set(comps) == set(PLACE), set(comps) ^ set(PLACE)
for ref, (fp, val, ts, fields) in comps.items():
    lib, name = fp.split(':')
    f = pcbnew.FootprintLoad(os.path.join(OUT, 'bridge.pretty') if lib == 'bridge' else os.path.join(SHARE, 'footprints', lib + '.pretty'), name)
    f.SetFPID(pcbnew.LIB_ID(lib, name)); f.SetReference(ref); f.SetValue(val); f.SetPath(pcbnew.KIID_PATH('/' + ts))
    for k in ('Manufacturer', 'MPN', 'LCSC'):
        if fields.get(k): f.SetField(k, fields[k]); f.GetField(k).SetVisible(False)
    x, y, r = PLACE[ref]; b.Add(f); f.SetPosition(VECTOR2I(MM(x), MM(y))); f.SetOrientationDegrees(r)
    f.Reference().SetVisible(False); f.Value().SetVisible(False)
    if ref in ('J4', 'J5', 'J6'): f.SetDNP(True); f.SetExcludedFromBOM(True); f.SetExcludedFromPosFiles(True)
    if ref.startswith('TP'): f.SetExcludedFromBOM(True); f.SetExcludedFromPosFiles(True)
    for p in f.Pads():
        if (ref, p.GetNumber()) in pinnet: p.SetNet(nets[pinnet[ref, p.GetNumber()]])
        if ref == 'U1' and p.GetNumber() == '39' and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH: p.SetDrillSize(VECTOR2I(MM(.3), MM(.3)))   # 0.2 mm holes cost extra
        if ref == 'J2' and p.GetNumber() in ('1', '2'): p.SetLocalClearance(MM(.5))        # 12.9 V from the projector
def line(x1, y1, x2, y2, layer, w):
    l = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT); l.SetStart(VECTOR2I(MM(x1), MM(y1))); l.SetEnd(VECTOR2I(MM(x2), MM(y2))); l.SetLayer(layer); l.SetWidth(MM(w)); b.Add(l)
def outline(*pts):                                # closed; a point with a third value is reached by a half circle that bulges to that x
    for p, q in zip(pts, pts[1:] + pts[:1]):
        if p[:2] == q: continue
        if len(q) == 2: line(*p[:2], *q, pcbnew.Edge_Cuts, .1); continue
        a = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_ARC); a.SetArcGeometry(*(VECTOR2I(MM(x), MM(y)) for x, y in (p[:2], (q[2], (p[1] + q[1]) / 2), q[:2]))); a.SetLayer(pcbnew.Edge_Cuts); a.SetWidth(MM(.1)); b.Add(a)
(L, Rt), E = sorted(TABS.values()), 3.5                   # a bridge is 7 mm wide at its ends and 5 mm in the middle: the 2 mm cutter leaves half circles
outline((0, DY), (L - E, DY), (L - E, SH, L - E + 1), (SX, SH), (SX, 0), (SX + SW, 0), (SX + SW, SH), (Rt + E, SH), (Rt + E, DY, Rt + E - 1), (W, DY), (W, H), (0, H))
outline((L + E, SH), (Rt - E, SH), (Rt - E, DY, Rt - E + 1), (L + E, DY), (L + E, SH, L + E - 1))
bites = [(x + k * o, y) for x in TABS.values() for y in (SH - .3, DY + .3) for o in BITES for k in (-1, 1)]
f = pcbnew.FOOTPRINT(b); f.SetReference('BITES'); f.Reference().SetVisible(False); f.Value().SetVisible(False); f.SetBoardOnly(True); f.SetExcludedFromBOM(True); f.SetExcludedFromPosFiles(True); b.Add(f)
for x, y in bites:
    p = pcbnew.PAD(f); p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); p.SetShape(pcbnew.PAD_SHAPE_CIRCLE); p.SetSize(VECTOR2I(MM(.6), MM(.6))); p.SetDrillSize(VECTOR2I(MM(.6), MM(.6)))
    p.SetLayerSet(pcbnew.PAD.UnplatedHoleMask()); f.Add(p); p.SetPosition(VECTOR2I(MM(x), MM(y)))
for i, (x, y) in enumerate(HOLES):
    f = pcbnew.FootprintLoad(os.path.join(SHARE, 'footprints', 'MountingHole.pretty'), 'MountingHole_2.7mm_M2.5')
    f.SetFPID(pcbnew.LIB_ID('MountingHole', 'MountingHole_2.7mm_M2.5')); f.SetReference('H%d' % (i + 1)); b.Add(f); f.SetPosition(VECTOR2I(MM(x), MM(y)))
    f.Reference().SetVisible(False); f.Value().SetVisible(False); f.SetBoardOnly(True); f.SetExcludedFromBOM(True); f.SetExcludedFromPosFiles(True)
def text(t, x, y, sz, layer=pcbnew.F_SilkS, just=None):
    q = pcbnew.PCB_TEXT(b); q.SetText(t); q.SetPosition(VECTOR2I(MM(x), MM(y))); q.SetTextSize(VECTOR2I(MM(sz), MM(sz))); q.SetTextThickness(MM(sz * .15)); q.SetLayer(layer)
    if layer == pcbnew.B_SilkS: q.SetMirrored(True)
    b.Add(q)
for l in LABELS: text(*l)
text('RJ45 pins 1+2: 12.9 V, not connected', 27, 19.5 + DY, 1, pcbnew.B_SilkS)
text('Can be cut off. Then wire', 26, 1.1, .8, pcbnew.B_SilkS); text('3V3 to 3V3', 26, 2.6, .8, pcbnew.B_SilkS); text('and IR to IR', 26, 4.1, .8, pcbnew.B_SilkS)

# ---- router: shortest path on a 0.1 mm grid, two layers
nx, ny = int(W / G) + 1, int(H / G) + 1
X, Y = np.meshgrid(np.arange(nx) * G, np.arange(ny) * G)
def rect_dist(p):                                 # distance of every grid point to a pad (as its true, rotated rectangle)
    c, sz = p.GetPosition(), p.GetSize(); a = math.radians(p.GetOrientationDegrees())
    dx, dy = X - ToMM(c.x), Y - ToMM(c.y); u = dx * math.cos(a) - dy * math.sin(a); v = dx * math.sin(a) + dy * math.cos(a)
    if p.GetShape() == pcbnew.PAD_SHAPE_CIRCLE: return np.hypot(dx, dy) - ToMM(sz.x) / 2
    ex, ey = np.abs(u) - ToMM(sz.x) / 2, np.abs(v) - ToMM(sz.y) / 2
    return np.hypot(np.maximum(ex, 0), np.maximum(ey, 0)) + np.minimum(np.maximum(ex, ey), 0)
items = []                                        # (net or None, layers, distance field, extra clearance)
pads = []
for f in b.GetFootprints():
    for p in f.Pads():
        d = rect_dist(p); th = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
        if not th and not p.IsOnLayer(pcbnew.F_Cu): continue
        lay = (0, 1) if th else (0,); net = p.GetNetname() if p.GetNumber() else None
        extra = .35 if (f.GetReference() == 'J2' and p.GetNumber() in ('1', '2')) else .35 if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else 0
        items.append((net or object(), lay, d, extra)); pads.append((net, lay, d, f.GetReference() + '.' + p.GetNumber(), p))
def inside(x1, y1, x2, y2): return np.minimum(np.minimum(X - x1, x2 - X), np.minimum(Y - y1, y2 - Y))
CUT = 1.3                                         # all copper but the two crossing tracks stays this far from the slot
edge = np.max([inside(0, DY + CUT - .3, STRIP, H), inside(SX + SW + 1, DY, STRIP, H), inside(SX, 0, SX + SW, SH - CUT + .3)], axis=0)
smd = np.min([p[2] for p in pads], axis=0)
def blocked(net, half):
    m = [edge < half + .32, edge < half + .32]
    for n, lay, d, ex in items:
        if n == net: continue
        q = d < half + CLR + ex - 1e-6
        for l in lay: m[l] = m[l] | q
    return m
def seg_dist(x1, y1, x2, y2):
    L = (x2 - x1) ** 2 + (y2 - y1) ** 2; t = np.clip(((X - x1) * (x2 - x1) + (Y - y1) * (y2 - y1)) / L, 0, 1) if L else 0
    return np.hypot(X - x1 - t * (x2 - x1), Y - y1 - t * (y2 - y1))
class Spot:                                       # the track across a bridge counts as a pad on both sides of it
    def __init__(s, x, y): s.p = VECTOR2I(MM(x), MM(y))
    def GetPosition(s): return s.p
for n, x in TABS.items():
    y1, y2 = SH - CUT - .2, DY + CUT + .2; t = pcbnew.PCB_TRACK(b); t.SetStart(VECTOR2I(MM(x), MM(y1))); t.SetEnd(VECTOR2I(MM(x), MM(y2))); t.SetWidth(MM(.3)); t.SetLayer(pcbnew.F_Cu); t.SetNet(nets[n]); b.Add(t)
    d = seg_dist(x, y1, x, y2) - .15; items.append((n, (0,), d, 0)); pads.append((n, (0,), d, 'bridge ' + n, Spot(x, y1)))
DIRS = [(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (-1, -1), (1, -1)]
def route(net, width):
    tgt = list({(q.GetPosition().x, q.GetPosition().y): (lay, d, name) for n, lay, d, name, q in pads if n == net}.values())
    if len(tgt) < 2: return True
    bl = blocked(net, width / 2); bv = blocked(net, VIA / 2); novia = bv[0] | bv[1] | (smd < VIA / 2 + .05)
    for t in b.GetTracks():                        # drilled holes stay 0.5 mm apart
        if t.GetClass() == 'PCB_VIA': novia |= np.hypot(X - ToMM(t.GetPosition().x), Y - ToMM(t.GetPosition().y)) < .82
    fine = blocked(net, .1)
    inside = [[(l, np.argwhere(d < -.02)) for l in lay] for lay, d, _ in tgt]
    free = [bl[0].copy(), bl[1].copy()]
    for lay, d, _ in tgt:                          # near its own pads a wide track may narrow down to 0.2 mm
        for l in lay: free[l] &= ~((d < .5) & ~fine[l])
    tree = {(l, y, x) for l, pts in inside[0] for y, x in pts.tolist()}; left = set(range(1, len(tgt)))
    owner = {}
    for i in left:
        for l, pts in inside[i]:
            for y, x in pts.tolist(): owner[l, y, x] = i
    while left:
        dist = {c: 0 for c in tree}; prev = {}; q = [(0, c, -1) for c in tree if not free[c[0]][c[1], c[2]]]; heapq.heapify(q); hit = None
        while q:
            g, c, di = heapq.heappop(q)
            if g > dist.get(c, 1e9): continue
            if owner.get(c) in left: hit = c; break
            l, y, x = c
            for k, (ax, ay) in enumerate(DIRS):
                yy, xx = y + ay, x + ax
                if not (0 <= yy < ny and 0 <= xx < nx) or free[l][yy, xx]: continue
                ng = g + (1 if k < 4 else 1.414) + (0 if di in (-1, k) else .6) + (.15 if l == 1 else 0)
                if ng < dist.get((l, yy, xx), 1e9): dist[l, yy, xx] = ng; prev[l, yy, xx] = c; heapq.heappush(q, (ng, (l, yy, xx), k))
            if not novia[y, x]:
                n2 = (1 - l, y, x); ng = g + 14
                if not free[1 - l][y, x] and ng < dist.get(n2, 1e9): dist[n2] = ng; prev[n2] = c; heapq.heappush(q, (ng, n2, -1))
        if hit is None: return [tgt[i][2] for i in left]
        path = [hit]
        while path[-1] in prev and path[-1] not in tree: path.append(prev[path[-1]])
        path.reverse(); i = 0
        while i < len(path) - 1:
            a, c = path[i], path[i + 1]
            if a[0] != c[0]:
                v = pcbnew.PCB_VIA(b); v.SetPosition(VECTOR2I(MM(a[2] * G), MM(a[1] * G))); v.SetWidth(MM(VIA)); v.SetDrill(MM(DRILL)); v.SetNet(nets[net]); b.Add(v)
                items.append((net, (0, 1), np.hypot(X - a[2] * G, Y - a[1] * G) - VIA / 2, 0)); i += 1; continue
            thin = bool(bl[a[0]][a[1], a[2]] or bl[c[0]][c[1], c[2]]); st = (c[1] - a[1], c[2] - a[2]); j = i + 1
            while j < len(path) - 1 and path[j + 1][0] == a[0] and (path[j + 1][1] - path[j][1], path[j + 1][2] - path[j][2]) == st and bool(bl[a[0]][path[j + 1][1], path[j + 1][2]]) == thin: j += 1
            e = path[j]; w = .2 if thin else width
            t = pcbnew.PCB_TRACK(b); t.SetStart(VECTOR2I(MM(a[2] * G), MM(a[1] * G))); t.SetEnd(VECTOR2I(MM(e[2] * G), MM(e[1] * G)))
            t.SetWidth(MM(w)); t.SetLayer(pcbnew.F_Cu if a[0] == 0 else pcbnew.B_Cu); t.SetNet(nets[net]); b.Add(t)
            items.append((net, (a[0],), seg_dist(a[2] * G, a[1] * G, e[2] * G, e[1] * G) - w / 2, 0)); i = j
        k = owner[hit]; left.discard(k); tree |= set(path) | {(l, y, x) for l, pts in inside[k] for y, x in pts.tolist()}
    return True
def ground_stub(d0, name):                        # short track from a ground pad to its own via
    f = blocked('GND', .15)[0]; bv = blocked('GND', VIA / 2); novia = bv[0] | bv[1] | (smd < VIA / 2 + .08)
    for u, w in placed: novia |= np.hypot(X - u, Y - w) < .85
    start = [tuple(c) for c in np.argwhere(d0 < -.02).tolist()]; dist = {c: 0 for c in start}; prev = {}; q = [(0, c) for c in start]; heapq.heapify(q)
    while q:
        g, c = heapq.heappop(q)
        if g > dist[c]: continue
        if not novia[c]:
            path = [c]
            while path[-1] in prev: path.append(prev[path[-1]])
            for a, e in zip(path, path[1:]):
                t = pcbnew.PCB_TRACK(b); t.SetStart(VECTOR2I(MM(a[1] * G), MM(a[0] * G))); t.SetEnd(VECTOR2I(MM(e[1] * G), MM(e[0] * G))); t.SetWidth(MM(.3)); t.SetLayer(pcbnew.F_Cu); t.SetNet(nets['GND']); b.Add(t)
                items.append(('GND', (0,), seg_dist(a[1] * G, a[0] * G, e[1] * G, e[0] * G) - .15, 0))
            v = pcbnew.PCB_VIA(b); v.SetPosition(VECTOR2I(MM(c[1] * G), MM(c[0] * G))); v.SetWidth(MM(VIA)); v.SetDrill(MM(DRILL)); v.SetNet(nets['GND']); b.Add(v)
            items.append(('GND', (0, 1), np.hypot(X - c[1] * G, Y - c[0] * G) - VIA / 2, 0)); placed.append((c[1] * G, c[0] * G)); return
        for ax, ay in DIRS:
            n = (c[0] + ay, c[1] + ax)
            if 0 <= n[0] < ny and 0 <= n[1] < nx and not f[n] and g + math.hypot(ax, ay) < dist.get(n, 60): dist[n] = g + math.hypot(ax, ay); prev[n] = c; heapq.heappush(q, (dist[n], n))
    print('no ground via for', name)
placed = []; done = set()
for n, lay, d, name, p in pads:
    k = (p.GetPosition().x, p.GetPosition().y)
    if n == 'GND' and lay == (0,) and not name.startswith('U1.39') and k not in done: done.add(k); ground_stub(d, name)
ORDER = ['3V3_S', 'IR_IN', 'USB_DM', 'USB_DP', 'VBUS', '+5V', 'CC1', 'CC2', 'DET', 'SYNC_IN', 'Q1B', 'Q2B', 'DTR', 'RTS', 'LED_A', 'LED', 'U0RXD', 'U0TXD', 'EN', 'IO0', 'SWAP', 'SYNC', '+3V3', 'IR']
if len(sys.argv) > 3: OUT = sys.argv[3]; ORDER = sys.argv[4].split(',') + [n for n in ORDER if n not in sys.argv[4].split(',')]
bad = []
for n in ORDER:
    r = route(n, WIDE.get(n, SIG)); print(n, 'ok' if r is True else 'NOT ROUTED to %s' % r, flush=True)
    if r is not True: bad.append(n)

# ---- ground: both sides filled, stitched together
def ok_via(x, y):
    i, j = int(round(y / G)), int(round(x / G)); return not nov[i, j]
nov = np.logical_or(*blocked('GND', VIA / 2)) | (smd < VIA / 2 + .1); nv = 0
drilled = [(ToMM(t.GetPosition().x), ToMM(t.GetPosition().y)) for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
cand = [(x, y) for y in np.arange(DY + 1.2, H, 1.2) for x in np.arange(1.2, STRIP, 1.2)]
for x, y in cand:
    if ok_via(x, y) and all(math.hypot(x - u, y - w) > 2.3 for u, w in placed) and all(math.hypot(x - u, y - w) > .82 for u, w in drilled):
        v = pcbnew.PCB_VIA(b); v.SetPosition(VECTOR2I(MM(float(x)), MM(float(y)))); v.SetWidth(MM(VIA)); v.SetDrill(MM(DRILL)); v.SetNet(nets['GND']); b.Add(v); placed.append((x, y))
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(nets['GND']); z.SetLocalClearance(MM(.2)); z.SetMinThickness(MM(.2)); z.SetThermalReliefGap(MM(.25)); z.SetThermalReliefSpokeWidth(MM(.3))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); o = z.Outline(); o.NewOutline()
    for x, y in ((.5, DY + CUT), (SX + SW + 1, DY + CUT), (SX + SW + 1, DY + .5), (STRIP - .1, DY + .5), (STRIP - .1, H - .5), (.5, H - .5)): o.Append(MM(x), MM(y))
    b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.GetTitleBlock().SetTitle('HW40ES 3D sync to Bluetooth bridge'); b.GetTitleBlock().SetRevision('4')
pcbnew.SaveBoard(os.path.join(OUT, 'bridge.kicad_pcb'), b)
print('ground vias', len(placed), 'not routed', bad)

import json                                       # the rules the design is checked against: both factories' normal, no-surcharge limits or stricter
pro = {'meta': {'filename': 'bridge.kicad_pro', 'version': 3},
       'board': {'design_settings': {'rules': {'min_clearance': .15, 'min_track_width': .2, 'min_via_diameter': .6, 'min_through_hole_diameter': .3, 'min_copper_edge_clearance': .3,
                 'min_hole_to_hole': .5, 'min_hole_clearance': .2, 'min_via_annular_width': .13, 'min_resolved_spokes': 1}, 'meta': {'version': 2}}},
       'net_settings': {'classes': [{'name': 'Default', 'clearance': .15, 'track_width': .2, 'via_diameter': .6, 'via_drill': .3, 'diff_pair_gap': .2, 'diff_pair_width': .2,
                 'microvia_diameter': .3, 'microvia_drill': .1, 'priority': 2147483647, 'pcb_color': 'rgba(0, 0, 0, 0.000)', 'schematic_color': 'rgba(0, 0, 0, 0.000)', 'line_style': 0, 'wire_width': 6, 'bus_width': 12}], 'meta': {'version': 4}}}
json.dump(pro, open(os.path.join(OUT, 'bridge.kicad_pro'), 'w', newline='\n'), indent=2)
open(os.path.join(OUT, 'bridge.kicad_dru'), 'w', newline='\n').write('''(version 1)
# the holes of the break-away bridges are meant to be close: 0.35 mm, as both factories ask for
(rule "break-away holes" (condition "A.Reference == 'BITES' && B.Reference == 'BITES'") (constraint hole_to_hole (min 0.34mm)))
''')
