# SPDX-License-Identifier: GPL-2.0-or-later
"""Makes ../order/jlcpcb, the bare board's files, and ../print-1to1.pdf. Run with KiCad's python: python export.py <kicad-cli.exe>"""
import os, shutil, subprocess, sys, tempfile, zipfile
TOP = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); J = os.path.join(TOP, 'order', 'jlcpcb'); PCB = os.path.join(TOP, 'plug-in.kicad_pcb')
os.makedirs(J, exist_ok=True); t = tempfile.mkdtemp()
def cli(*a): subprocess.check_call([sys.argv[1], 'pcb', 'export', *a, '-o', t + '/', PCB], stdout=subprocess.DEVNULL)
cli('gerbers', '--no-x2', '--no-netlist', '--subtract-soldermask', '-l', 'F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts')
cli('drill', '--format', 'excellon', '--excellon-units', 'mm', '--excellon-separate-th')
with zipfile.ZipFile(os.path.join(J, 'gerbers.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
    for f in sorted(f for f in os.listdir(t) if not f.endswith('.gbrjob')): z.write(os.path.join(t, f), f)
shutil.rmtree(t)
subprocess.check_call([sys.argv[1], 'pcb', 'export', 'pdf', '--mode-single', '--black-and-white', '--drill-shape-opt', '2', '-l', 'F.Mask,F.Silkscreen,Edge.Cuts', '-o', os.path.join(TOP, 'print-1to1.pdf'), PCB], stdout=subprocess.DEVNULL)
open(os.path.join(J, 'SETTINGS.txt'), 'w', newline='\r\n').write("""JLCPCB - cart.jlcpcb.com/quote

1. Upload gerbers.zip. Size: 91 x 31.5 mm, 2 layers. Quantity 5 is the smallest.
2. Leave the usual choices: FR-4, 1.6 mm, 1 oz copper, HASL. Lead-free HASL if you prefer. Any colour, green is usually cheapest.
3. Different Design: 2, because the small sensor piece hangs on break-away bridges. This usually costs extra. The page may ask for it by itself.
4. Delivery Format: Single PCB.
5. PCB Remark: "The small part must stay attached. The two tracks across the bridges are intended."
6. PCB Assembly: OFF. Stencil: OFF. All parts are soldered by hand.
7. Look at the preview: one wide board with the small piece on its left, attached at two places.
""")
