"""Makes ../order: what PCBWay and JLCPCB need. Run with KiCad's python: python export.py <kicad-cli.exe>"""
import csv, math, os, re, shutil, subprocess, sys, tempfile, zipfile, pcbnew
CLI = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__)); TOP = os.path.normpath(os.path.join(HERE, '..')); O = os.path.join(TOP, 'order'); os.makedirs(O, exist_ok=True)
PCB = os.path.join(TOP, 'bridge.kicad_pcb'); t = tempfile.mkdtemp()
subprocess.check_call([CLI, 'pcb', 'export', 'gerbers', '--no-protel-ext', '-l', 'F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts', '-o', t + '/', PCB], stdout=subprocess.DEVNULL)
subprocess.check_call([CLI, 'pcb', 'export', 'drill', '--excellon-separate-th', '-o', t + '/', PCB], stdout=subprocess.DEVNULL)
with zipfile.ZipFile(os.path.join(O, 'bridge-gerbers.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(t)): z.write(os.path.join(t, f), f)
shutil.rmtree(t)
# JLCPCB draws some parts turned compared with KiCad (published list: github.com/matthewlai/JLCKicadTools). Check their preview all the same.
TURN = [('SOT-23', -90), ('SOIC-', 270), ('USB_C_Receptacle_HRO', 180), ('ESP32-W', 270), ('RJ45_R-RJ45R08P', 180)]
b = pcbnew.LoadBoard(PCB); mm = pcbnew.ToMM; groups, pw, jl = {}, [], []
for f in sorted(b.GetFootprints(), key=lambda f: (re.sub(r'\d', '', f.GetReference()), int(re.sub(r'\D', '', f.GetReference())))):
    if not f.HasField('LCSC') or f.IsDNP(): continue
    ref, name, a = f.GetReference(), str(f.GetFPID().GetLibItemName()), f.GetOrientationDegrees(); x, y = mm(f.GetPosition().x), mm(f.GetPosition().y)
    if ref == 'J2':                               # origin is pin 1; use the middle of the eight pins
        n = [p.GetPosition() for p in f.Pads() if p.GetNumber() in list('12345678')]; x, y = mm(sum(p.x for p in n) / 8), mm(sum(p.y for p in n) / 8)
    groups.setdefault((f.GetFieldText('LCSC'), 'Button' if ref.startswith('SW') else f.GetValue()), []).append((ref, name, f.GetFieldText('Manufacturer'), f.GetFieldText('MPN'), any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in f.Pads()) and ref == 'J2'))
    pw.append([ref, '%.3f' % x, '%.3f' % -y, 'Top', '%g' % (a % 360)])
    jl.append([ref, '%.3fmm' % x, '%.3fmm' % -y, 'Top', '%g' % ((a + next((r for k, r in TURN if name.startswith(k)), 0)) % 360)])
def w(name, head, rows): csv.writer(open(os.path.join(O, name), 'w', newline='', encoding='utf-8')).writerows([head] + rows)
w('pcbway-placement.csv', ['Designator', 'Mid X (mm)', 'Mid Y (mm)', 'Layer', 'Rotation'], pw)
w('jlcpcb-placement.csv', ['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'], jl)
w('jlcpcb-bom.csv', ['Comment', 'Designator', 'Footprint', 'LCSC Part #'], [[v, ','.join(r[0] for r in g), g[0][1], c] for (c, v), g in groups.items()])
w('pcbway-bom.csv', ['Item', 'Designator', 'Qty', 'Manufacturer', 'Mfg Part #', 'Value', 'Package', 'Type', 'LCSC Part #'],
  [[i + 1, ','.join(r[0] for r in g), len(g), g[0][2], g[0][3], v, g[0][1], 'THT' if g[0][4] else 'SMD', c] for i, ((c, v), g) in enumerate(groups.items())])
print(len(pw), 'parts,', len(groups), 'different')
