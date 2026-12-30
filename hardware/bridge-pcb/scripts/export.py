# SPDX-License-Identifier: GPL-2.0-or-later
"""Makes ../order: what PCBWay and JLCPCB need. Run with KiCad's python: python export.py <kicad-cli.exe>"""
import csv, math, os, re, shutil, subprocess, sys, tempfile, zipfile, pcbnew
CLI = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__)); TOP = os.path.normpath(os.path.join(HERE, '..')); O = os.path.join(TOP, 'order'); J, W = os.path.join(O, 'jlcpcb'), os.path.join(O, 'pcbway')
for d in (J, W): os.makedirs(d, exist_ok=True)
PCB = os.path.join(TOP, 'bridge.kicad_pcb'); t = tempfile.mkdtemp()
subprocess.check_call([CLI, 'pcb', 'export', 'gerbers', '--no-x2', '--no-netlist', '--subtract-soldermask', '-l', 'F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts', '-o', t + '/', PCB], stdout=subprocess.DEVNULL)
subprocess.check_call([CLI, 'pcb', 'export', 'drill', '--format', 'excellon', '--excellon-units', 'mm', '--excellon-separate-th', '-o', t + '/', PCB], stdout=subprocess.DEVNULL)
with zipfile.ZipFile(os.path.join(J, '1-gerbers.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
    for f in sorted(f for f in os.listdir(t) if not f.endswith('.gbrjob')): z.write(os.path.join(t, f), f)
shutil.rmtree(t); shutil.copy(os.path.join(J, '1-gerbers.zip'), W)
for d in (J, W): shutil.copy(os.path.join(TOP, 'board.png'), os.path.join(d, 'board-picture.png'))
# JLCPCB draws some parts turned or with another reference point than KiCad: (footprint, turn, shift x, shift y in the footprint's own unrotated frame).
# Measured from their 3D preview on 2026-12-26; anything not listed sat right on its pads.
TURN = [('SOT-23-', -90, 0, 0), ('SOT-23', 180, 0, 0), ('SOIC-', 270, 0, 0), ('USB_C_Receptacle_HRO', 0, 0, -1.40), ('ESP32-W', 270, 0, 3.74), ('RJ45_R-RJ45R08P', 180, 0, 0),
        ('Osram_BPW34S', 180, 0, 0)]                      # seen in their preview of rev 4 on 2026-12-30: anode and cathode were swapped
b = pcbnew.LoadBoard(PCB); mm = pcbnew.ToMM; groups, pw, jl = {}, [], []
for f in sorted(b.GetFootprints(), key=lambda f: (re.sub(r'\d', '', f.GetReference()), int(re.sub(r'\D', '', f.GetReference()) or 0))):
    if not f.HasField('LCSC') or f.IsDNP(): continue
    ref, name, a = f.GetReference(), str(f.GetFPID().GetLibItemName()), f.GetOrientationDegrees(); x, y = mm(f.GetPosition().x), mm(f.GetPosition().y)
    if ref == 'J2':                               # origin is pin 1; use the middle of the eight pins
        n = [p.GetPosition() for p in f.Pads() if p.GetNumber() in list('12345678')]; x, y = mm(sum(p.x for p in n) / 8), mm(sum(p.y for p in n) / 8)
    groups.setdefault((f.GetFieldText('LCSC'), 'Button' if ref.startswith('SW') else f.GetValue()), []).append((ref, name, f.GetFieldText('Manufacturer'), f.GetFieldText('MPN'), ref == 'J2'))
    pw.append([ref, '%.3f' % x, '%.3f' % -y, 'Top', '%g' % (a % 360)])
    turn, sx, sy = next((r[1:] for r in TURN if name.startswith(r[0])), (0, 0, 0)); c, d = math.cos(math.radians(a)), math.sin(math.radians(a))
    jl.append([ref, '%.3fmm' % (x + sx * c + sy * d), '%.3fmm' % -(y - sx * d + sy * c), 'Top', '%g' % ((a + turn) % 360)])
def w(name, head, rows, sep=','): csv.writer(open(os.path.join(O, name), 'w', newline='', encoding='utf-8'), delimiter=sep).writerows([head] + rows)
w('pcbway/3-placement.txt', ['Designator', 'Mid X (mm)', 'Mid Y (mm)', 'Layer', 'Rotation'], pw, '\t')
w('jlcpcb/3-placement.csv', ['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'], jl)
w('jlcpcb/2-bom.csv', ['Comment', 'Designator', 'Footprint', 'JLCPCB Part #'], [[v, ','.join(r[0] for r in g), g[0][1], c] for (c, v), g in groups.items()])
w('pcbway/2-bom.csv', ['Item', 'Designator', 'Qty', 'Manufacturer', 'Mfg Part #', 'Value', 'Package', 'Type', 'LCSC Part #'],
  [[i + 1, ','.join(r[0] for r in g), len(g), g[0][2], g[0][3], v, g[0][1], 'THT' if g[0][4] else 'SMD', c] for i, ((c, v), g) in enumerate(groups.items())])
THT = sum(r[4] for g in groups.values() for r in g); SMD = len(pw) - THT
print(len(pw), 'parts,', len(groups), 'different')

COMMON = """Board: 64 x 48 mm over all, 2 layers, FR-4, 1.6 mm thick, 1 oz copper, any colour (green is usually cheapest).
Finish: lead-free HASL (or ENIG). Smallest hole 0.3 mm, smallest track 0.2 mm, smallest gap 0.15 mm.
Delivery format: single pieces. Vias: tented.
Different designs in the file: 2. The small piece at the top (22 x 10 mm) hangs on two bridges with break-away holes, and JLCPCB counts such a
piece as a second design. Tell both factories: "The small part must stay attached. The two tracks across the bridges are intended."
"""
def note(d, text): open(os.path.join(d, 'SETTINGS.txt'), 'w', newline='\r\n').write(text)
BOARD = COMMON.replace('\n', '\n   ').rstrip()
note(J, "JLCPCB - cart.jlcpcb.com/quote\n\n1. Upload 1-gerbers.zip.\n2. " + BOARD + """
3. Switch on PCB Assembly: top side, quantity 2. Pick Standard: the ESP32 module is left out with Economic. Confirm Parts Placement: Yes.
4. Upload 2-bom.csv and 3-placement.csv.
5. Every part must be found (%d parts, %d different). J4, J5, J6 and TP1-TP5 are left empty on purpose.
6. Compare the preview with board-picture.png, above all U1 (antenna at the bare end), U2, U3, D1, D2, D3, Q1, Q2, D5, J1, J2, and D4 on the small piece: its wide lead\n   (cathode) belongs on the larger pad, on the left. The preview marks it C for cathode: C must be on the left, A on the right.
""" % (len(pw), len(groups)))
note(W, "PCBWay - pcbway.com, PCB Assembly quote\n\n1. " + BOARD + """
2. Assembly: turnkey (PCBWay buys the parts), top side, quantity 5. Different parts: %d. SMD parts per board: %d. Through-hole parts per board: %d.
3. Upload 1-gerbers.zip, 2-bom.csv and 3-placement.txt. Add board-picture.png if there is room for another file.
4. Paste this as the note to the factory:

   J4, J5, J6 and TP1-TP5 are intentionally not fitted. Placement angles are KiCad angles, coordinates in mm.
   Please follow the pin 1 marks on the silkscreen. D3: the cathode is pad 1, connected to GND, at the closed end of the outline.
   D4 (BPW34S): the wide lead is the cathode. It belongs on the larger pad, pad 1. The light-sensitive side faces up.
   The small part with D4 must stay attached to the board. The two tracks across the break-away bridges are intended.
   The U1 antenna points to the board edge without copper. Do not replace U1 with an S3, C3 or C6 module.
   Please ask before replacing any part and send photos of the first assembled board for approval.
""" % (len(groups), SMD, THT))
