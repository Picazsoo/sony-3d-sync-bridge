# SPDX-License-Identifier: GPL-2.0-or-later
"""Places and routes the plug-in board: writes ../plug-in.kicad_pcb from the netlist. Run with KiCad's python:
   python make_board.py <kicad share/kicad folder> <netlist exported by kicad-cli>"""
import json, os, re, sys, pcbnew
from pcbnew import VECTOR2I, F_Cu, B_Cu, F_SilkS, B_SilkS, Edge_Cuts
def MM(v): return pcbnew.FromMM(float(v))
def P(x, y): return VECTOR2I(MM(x), MM(y))
SHARE, NETLIST = sys.argv[1:3]; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
W, H = 90.0, 31.5                                         # right and lower edge. The break-away piece is on the left
S0, SW, X0, SY, SH = -1.0, 10.0, 12.0, 4.75, 22.0         # break-away piece: left and right edge, where the main part starts, top, height
TABS = {'IO33': 9.25, '+3V3': 22.25}                      # the bridges, 5 mm wide, and the track that crosses each
AX, AY = 23.5, 2.0                                        # the ESP32 board's outer left pin next to the antenna. The antenna itself sticks out over the edge
CY = 20.5                                                 # middle of the network socket
PLACE = {'J1': (AX, AY, 0), 'J2': (AX + 25.4, AY, 0), 'J3': (W - 8, CY - 3.556, 270), 'J4': (71, CY - 8.89, 0),
         'R1': (56, 4.5, 0), 'R2': (56, 9.2, 0), 'R4': (56, 13.0, 0), 'S1': (57.5, 17.3, 0), 'J5': (63.54, 27.6, 270),
         'R3': (19.2, 4.0, 270), 'J6': (15.2, 17.02, 180), 'J7': (7.4, 17.02, 180), 'D1': (2.9, 18.29, 90)}
SCREWS, TIES = [(16.6, 27.9), (56.6, 27.9), (85.5, 4.0)], [(3.5, 7.6), (3.5, 23.9), (W - 2.5, CY - 3.9), (W - 2.5, CY + 3.9)]
TRACKS = [  # net, layer, width, points
 ('IO33', F_Cu, .3, [(2.9, 13.21), (4.17, 14.48), (7.4, 14.48)]), ('IO33', F_Cu, .3, [(7.4, 14.48), (7.4, 10.4), (8.55, 9.25), (13.6, 9.25), (15.2, 10.85), (15.2, 14.48), (18.88, 14.48), (19.2, 14.16), (21.2, 12.16), (23.5, 12.16)]),
 ('+3V3', F_Cu, .3, [(2.9, 18.29), (4.17, 17.02), (7.4, 17.02), (7.4, 21.1), (8.55, 22.25), (13.6, 22.25), (15.2, 20.65), (15.2, 17.02)]),
 ('+3V3', B_Cu, .3, [(15.2, 17.02), (19.23, 21.05), (24.77, 21.05), (26.04, 19.78)]),
 ('IO18', B_Cu, .3, [(26.04, 9.62), (27.31, 8.35), (52.15, 8.35), (56, 4.5)]),
 ('IO27', F_Cu, .3, [(51.44, 4.54), (56, 9.1), (56, 9.2), (56, 13.0)]),
 ('SYNC_IN', F_Cu, .3, [(66.16, 9.2), (67.6, 10.64), (67.6, 15.83), (71, 19.23)]), ('SYNC_IN', F_Cu, .3, [(66.16, 13.0), (67.6, 14.44)]), ('SYNC_IN', F_Cu, .3, [(71, 19.23), (71.762, 19.992), (80.22, 19.992)]),
 ('DET', B_Cu, .3, [(66.16, 4.5), (68.3, 6.64), (68.3, 13.99), (71, 16.69), (77.6, 16.69), (78.4, 17.49), (78.4, 24.6), (79.2, 25.4), (82.6, 25.4), (83.5, 24.5), (83.5, 20.472), (82, 18.972)]),
 ('IO4', F_Cu, .3, [(51.44, 14.7), (54.04, 17.3), (57.5, 17.3), (64, 17.3), (66.3, 19.6), (66.3, 24.84), (63.54, 27.6)]),
]
T = [  # text, x, y, size
 ('^ ANTENNA ^', 37.5, 2.2, 1), ('sticks out over the edge', 37.5, 7.1, .8), ('D1 mini ESP32', 39.4, 9.4, 1.3), ('pin names must', 37.5, 14.2, .9), ('match your board', 37.5, 15.9, .9), ('USB this end', 37.5, 29.6, 1),
 ('GND', 29.3, AY, .9), ('IO18', 29.7, 9.62, .9), ('IO33', 29.7, 12.16, .9), ('3V3', 29.3, 19.78, .9), ('GND', 45.6, AY, .9), ('IO27', 45.2, 4.54, .9), ('IO4', 45.6, 14.7, .9),
 ('R1  220', 61.1, 2.3, .9), ('R2  1k', 61.1, 7.0, .9), ('R4: only for 2 x 2k', 61.1, 15.2, .8), ('EYES / hold: 2D', 60.7, 24.2, .8), ('2x: cable or IR', 60.7, 25.5, .8), ('BTN', 62.3, 30.2, .8),
 ('3D SYNC', 76, 30.2, .9), ('1 and 2: 12.9 V!', 77, 7.4, 1.1), ('cover, join to nothing', 77.4, 9.2, .8), ('HW40ES 3D bridge', 76, 2.6, 1), ('plug-in rev 2', 76, 4.5, 1),
 ('R3 10k', 18.4, 1.9, .8), ('IR', 15.2, 12.3, .8), ('3V3', 15.2, 19.2, .8), ('IR', 7.4, 12.3, .8), ('3V3', 7.4, 19.2, .8), ('K', -.1, 18.29, .9), ('A', -.1, 13.21, .9)]
T += [(str(i + 1), 68.7, CY - 8.89 + 2.54 * i, .9) for i in range(8)]
BACK = [('1+2 of the 3D SYNC', 37.5, 10, .9), ('port carry 12.9 V.', 37.5, 11.7, .9), ('Not connected here.', 37.5, 13.4, .9), ('Not built or tested', 37.5, 17, .9), ('Sensor:', 4.3, 10.0, .8), ('cut off,', 4.3, 11.2, .8), ('join 3V3', 4.3, 20.4, .8), ('and IR', 4.3, 21.6, .8)]

b = pcbnew.CreateEmptyBoard(); ds = b.GetDesignSettings()
ds.m_MinClearance = MM(.2); ds.m_TrackMinWidth = MM(.25); ds.m_CopperEdgeClearance = MM(.3)
s = open(NETLIST, encoding='utf-8').read(); comps, nets, pinnet = {}, {}, {}
for m in re.finditer(r'\(comp\s*\(ref "([^"]*)"\)(.*?)(?=\(comp\s*\(ref|\(libparts)', s, re.S):
    comps[m[1]] = [re.search(r'\(%s "([^"]*)"' % k, m[2])[1] for k in ('footprint', 'value', 'tstamps')]
for m in re.finditer(r'\(net\s*\(code "?\d+"?\)\s*\(name "([^"]*)"\)(.*?)(?=\(net\s*\(code|\Z)', s, re.S):
    n = pcbnew.NETINFO_ITEM(b, m[1]); b.Add(n); nets[m[1]] = n
    for r, p in re.findall(r'\(ref "([^"]*)"\)\s*\(pin "([^"]*)"\)', m[2]): pinnet[r, p] = m[1]
assert set(comps) == set(PLACE), set(comps) ^ set(PLACE)
def hide(f): f.Reference().SetVisible(False); f.Value().SetVisible(False)
for ref, (fp, val, ts) in comps.items():
    lib, name = fp.split(':'); f = pcbnew.FootprintLoad(os.path.join(OUT, 'bridge.pretty') if lib == 'bridge' else os.path.join(SHARE, 'footprints', lib + '.pretty'), name)
    f.SetFPID(pcbnew.LIB_ID(lib, name)); f.SetReference(ref); f.SetValue(val); f.SetPath(pcbnew.KIID_PATH('/' + ts)); b.Add(f)
    f.SetPosition(P(*PLACE[ref][:2])); f.SetOrientationDegrees(PLACE[ref][2]); hide(f)
    for p in f.Pads():
        if (ref, p.GetNumber()) in pinnet: p.SetNet(nets[pinnet[ref, p.GetNumber()]])
        if ref in ('J3', 'J4') and p.GetNumber() in ('1', '2'): p.SetLocalClearance(MM(.5 if ref == 'J3' else .75))      # 12.9 V from the projector
def shape(kind, layer, w, *pts):
    q = pcbnew.PCB_SHAPE(b, kind); q.SetLayer(layer); q.SetWidth(MM(w)); b.Add(q)
    if kind == pcbnew.SHAPE_T_ARC: q.SetArcGeometry(*(P(*a) for a in pts))
    else: q.SetStart(P(*pts[0])); q.SetEnd(P(*pts[1]))
def outline(*pts):                                        # a point with a third value is reached by a half circle that bulges to that y
    for p, q in zip(pts, pts[1:] + pts[:1]):
        if p[:2] == q[:2]: continue
        if len(q) == 2: shape(pcbnew.SHAPE_T_SEGMENT, Edge_Cuts, .1, p[:2], q)
        else: shape(pcbnew.SHAPE_T_ARC, Edge_Cuts, .1, p[:2], ((p[0] + q[0]) / 2, q[2]), q[:2])
(A, B), E = sorted(TABS.values()), 3.5
outline((X0, 0), (W, 0), (W, H), (X0, H), (X0, B + E), (SW, B + E, B + E - 1), (SW, SY + SH), (S0, SY + SH), (S0, SY), (SW, SY), (SW, A - E), (X0, A - E, A - E + 1))
outline((SW, A + E), (X0, A + E, A + E - 1), (X0, B - E), (SW, B - E, B - E + 1))
def holes(name, pts, d):
    f = pcbnew.FOOTPRINT(b); f.SetReference(name); hide(f); f.SetBoardOnly(True); f.SetExcludedFromBOM(True); f.SetExcludedFromPosFiles(True); b.Add(f)
    for x, y in pts:
        p = pcbnew.PAD(f); p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); p.SetShape(pcbnew.PAD_SHAPE_CIRCLE); p.SetSize(P(d, d)); p.SetDrillSize(P(d, d)); p.SetLayerSet(pcbnew.PAD.UnplatedHoleMask()); f.Add(p); p.SetPosition(P(x, y))
holes('BITES', [(x, y + k * o) for y in TABS.values() for x in (SW - .3, X0 + .3) for o in (.7, 1.65, 2.6) for k in (-1, 1)], .6)
holes('SCREWS', SCREWS, 2.7); holes('TIES', TIES, 2.7)       # the right pair lies under the socket: a cut cable takes the socket's place
for t, x, y, z in T + BACK:
    back = (t, x, y, z) in BACK; q = pcbnew.PCB_TEXT(b); q.SetText(t); q.SetPosition(P(x, y)); q.SetTextSize(P(z, z)); q.SetTextThickness(MM(z * .15)); q.SetLayer(B_SilkS if back else F_SilkS); q.SetMirrored(back); b.Add(q)
for x1, y1, x2, y2 in ((AX - 1.9, .3, AX + 29.84, H - .3),):                               # the ESP32 board
    for p, q in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))): shape(pcbnew.SHAPE_T_SEGMENT, F_SilkS, .15, p, q)
for net, layer, w, pts in TRACKS:
    for p, q in zip(pts, pts[1:]): t = pcbnew.PCB_TRACK(b); t.SetStart(P(*p)); t.SetEnd(P(*q)); t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(nets[net]); b.Add(t)
for layer in (F_Cu, B_Cu):                                # ground on both sides, not near the slot and not near the antenna
    z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(nets['GND']); z.SetLocalClearance(MM(.3)); z.SetMinThickness(MM(.25)); z.SetThermalReliefGap(MM(.4)); z.SetThermalReliefSpokeWidth(MM(.6))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); o = z.Outline(); o.NewOutline()
    for x, y in ((X0 + 1.3, .5), (28, .5), (28, 7), (47, 7), (47, .5), (W - .5, .5), (W - .5, H - .5), (X0 + 1.3, H - .5)): o.Append(MM(x), MM(y))
    b.Add(z)
for i in [*b.GetFootprints(), *b.GetTracks(), *b.GetDrawings(), *b.Zones()]: i.Move(P(60, 60))              # away from the sheet's corner, for the 1:1 print
b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.GetTitleBlock().SetTitle('HW40ES 3D bridge, plug-in board for the D1 mini ESP32'); b.GetTitleBlock().SetRevision('2')
pcbnew.SaveBoard(os.path.join(OUT, 'plug-in.kicad_pcb'), b)
rules = {'min_clearance': .2, 'min_track_width': .25, 'min_through_hole_diameter': .3, 'min_copper_edge_clearance': .3, 'min_hole_to_hole': .5, 'min_hole_clearance': .2, 'min_resolved_spokes': 1}
json.dump({'meta': {'filename': 'plug-in.kicad_pro', 'version': 3}, 'board': {'design_settings': {'rules': rules, 'rule_severities': {'npth_inside_courtyard': 'warning'}, 'meta': {'version': 2}}},
           'net_settings': {'classes': [{'name': 'Default', 'clearance': .2, 'track_width': .3, 'via_diameter': .6, 'via_drill': .3, 'priority': 2147483647}], 'meta': {'version': 4}}}, open(os.path.join(OUT, 'plug-in.kicad_pro'), 'w', newline='\n'), indent=2)
open(os.path.join(OUT, 'plug-in.kicad_dru'), 'w', newline='\n').write('''(version 1)
# the holes of the break-away bridges are meant to be close: 0.35 mm, as JLCPCB asks for
(rule "break-away holes" (condition "A.Reference == 'BITES' && B.Reference == 'BITES'") (constraint hole_to_hole (min 0.34mm)))
''')
