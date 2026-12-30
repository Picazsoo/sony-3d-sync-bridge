# SPDX-License-Identifier: GPL-2.0-or-later
"""Writes ../bridge.kicad_sch from the part list below. Run with KiCad's python; symbols come from KiCad's own libraries.
   python make_schematic.py <kicad share/kicad folder> [file with another board's parts, such as ../../plug-in-board/scripts/parts.py]"""
import os, re, sys, uuid
SHARE = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, '..')
NS = uuid.UUID('6f1d2c5e-0000-4000-8000-000000000001')
def uid(*a): return str(uuid.uuid5(NS, '/'.join(map(str, a))))
ROOT = uid('root')

def raw(lib, name):
    s = open(os.path.join(SHARE, 'symbols', lib + '.kicad_sym'), encoding='utf-8').read()
    i = s.index('(symbol "%s"' % name); d = 0; j = i
    while True:
        c = s[j]
        if c == '"':
            j = s.index('"', j + 1)
            while s[j - 1] == '\\': j = s.index('"', j + 1)
        elif c == '(': d += 1
        elif c == ')':
            d -= 1
            if d == 0: return s[i:j + 1]
        j += 1

def symbol(lib, name):
    b = raw(lib, name); e = re.search(r'\(extends "([^"]*)"', b)
    if e: b = raw(lib, e.group(1)).replace('(symbol "%s' % e.group(1), '(symbol "%s' % name)
    if name == 'CH340C':                    # run from 3.3 V: the V3 pin is then tied to VCC instead of being an output
        i = b.index('(name "V3"'); k = b.rindex('(pin power_out', 0, i); b = b[:k] + '(pin passive' + b[k + 14:]
    pins = [(num, float(x), float(y), int(float(a))) for x, y, a, _, num in
            re.findall(r'\(pin \w+ \w+\s*\(at (\S+) (\S+) (\S+)\)(.*?)\(number "([^"]*)"', b, re.S)]
    return b.replace('(symbol "%s"' % name, '(symbol "%s:%s"' % (lib, name), 1), pins

G, V3, V5 = 'GND', '+3V3', '+5V'
R, C = ('Device', 'R'), ('Device', 'C')
FR, FC, FC8 = 'Resistor_SMD:R_0603_1608Metric', 'Capacitor_SMD:C_0603_1608Metric', 'Capacitor_SMD:C_0805_2012Metric'
SW, FSW = ('Switch', 'SW_Push'), 'Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A'
PH2 = 'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical'
NPN = ('Transistor_BJT', 'MMBT3904'); S23 = 'Package_TO_SOT_SMD:SOT-23'
# ref, symbol, value, footprint, x, y, manufacturer, part number, LCSC number, {pin: net}
PARTS = [
 ('J1', ('Connector', 'USB_C_Receptacle_USB2.0_16P'), 'USB-C', 'Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12', 40, 55, 'Korean Hroparts', 'TYPE-C-31-M-12', 'C165948',
  {'A1': G, 'A4': 'VBUS', 'A5': 'CC1', 'B5': 'CC2', 'A6': 'USB_DP', 'B6': 'USB_DP', 'A7': 'USB_DM', 'B7': 'USB_DM', 'SH': G}),
 ('R3', R, '5.1k', FR, 85, 45, 'UNI-ROYAL', '0603WAF5101T5E', 'C23186', {'1': 'CC1', '2': G}),
 ('R4', R, '5.1k', FR, 100, 45, 'UNI-ROYAL', '0603WAF5101T5E', 'C23186', {'1': 'CC2', '2': G}),
 ('D1', ('Power_Protection', 'USBLC6-2SC6'), 'USBLC6-2SC6', 'Package_TO_SOT_SMD:SOT-23-6', 92, 75, 'STMicroelectronics', 'USBLC6-2SC6', 'C7519',
  {'1': 'USB_DP', '6': 'USB_DP', '3': 'USB_DM', '4': 'USB_DM', '5': 'VBUS', '2': G}),
 ('F1', ('Device', 'Polyfuse'), '0.75A', 'Fuse:Fuse_1206_3216Metric', 110, 75, 'PTTC', 'SMD1206B075TF/16', 'C269118', {'1': 'VBUS', '2': V5}),
 ('U3', ('Regulator_Linear', 'AP2112K-3.3'), 'AP2112K-3.3', 'Package_TO_SOT_SMD:SOT-23-5', 50, 110, 'Diodes Incorporated', 'AP2112K-3.3TRG1', 'C51118',
  {'1': V5, '3': V5, '2': G, '5': V3}),
 ('C1', C, '10uF', FC, 25, 112, 'Samsung', 'CL10A106KP8NNNC', 'C19702', {'1': V5, '2': G}),
 ('C2', C, '22uF', FC8, 78, 112, 'Samsung', 'CL21A226MAQNNNE', 'C45783', {'1': V3, '2': G}),
 ('U2', ('Interface_USB', 'CH340C'), 'CH340B', 'Package_SO:SOIC-16_3.9x9.9mm_P1.27mm', 150, 60, 'WCH', 'CH340B', 'C81010',   # same pins as CH340C, which JLCPCB no longer stocks
  {'1': G, '2': 'U0RXD', '3': 'U0TXD', '4': V3, '16': V3, '5': 'USB_DP', '6': 'USB_DM', '13': 'DTR', '14': 'RTS'}),
 ('C5', C, '100nF', FC, 122, 45, 'YAGEO', 'CC0603KRX7R9BB104', 'C14663', {'1': V3, '2': G}),
 ('R5', R, '10k', FR, 195, 45, 'UNI-ROYAL', '0603WAF1002T5E', 'C25804', {'1': 'DTR', '2': 'Q1B'}),
 ('Q1', NPN, 'MMBT3904', S23, 220, 45, 'JSCJ', 'MMBT3904(RANGE:100-300)', 'C20526', {'1': 'Q1B', '2': 'RTS', '3': 'EN'}),
 ('R6', R, '10k', FR, 195, 75, 'UNI-ROYAL', '0603WAF1002T5E', 'C25804', {'1': 'RTS', '2': 'Q2B'}),
 ('Q2', NPN, 'MMBT3904', S23, 220, 75, 'JSCJ', 'MMBT3904(RANGE:100-300)', 'C20526', {'1': 'Q2B', '2': 'DTR', '3': 'IO0'}),
 ('U1', ('RF_Module', 'ESP32-WROOM-32E'), 'ESP32-WROOM-32E-N4', 'RF_Module:ESP32-WROOM-32E', 300, 90, 'Espressif', 'ESP32-WROOM-32E-N4', 'C701341',
  {'2': V3, '3': 'EN', '[1,15,38,39]': G, '25': 'IO0', '35': 'U0TXD', '34': 'U0RXD', '24': 'LED', '26': 'SWAP', '12': 'SYNC', '9': 'IR'}),
 ('C3', C, '100nF', FC, 255, 30, 'YAGEO', 'CC0603KRX7R9BB104', 'C14663', {'1': V3, '2': G}),
 ('C6', C, '22uF', FC8, 268, 30, 'Samsung', 'CL21A226MAQNNNE', 'C45783', {'1': V3, '2': G}),
 ('R7', R, '10k', FR, 150, 120, 'UNI-ROYAL', '0603WAF1002T5E', 'C25804', {'1': V3, '2': 'EN'}),
 ('C4', C, '1uF', FC, 165, 120, 'Samsung', 'CL10A105KB8NNNC', 'C15849', {'1': 'EN', '2': G}),
 ('SW1', SW, 'RESET', FSW, 190, 120, 'XKB Connection', 'TS-1187A-B-A-B', 'C318884', {'1': 'EN', '2': G}),
 ('R8', R, '10k', FR, 150, 145, 'UNI-ROYAL', '0603WAF1002T5E', 'C25804', {'1': V3, '2': 'IO0'}),
 ('SW2', SW, 'BOOT', FSW, 190, 145, 'XKB Connection', 'TS-1187A-B-A-B', 'C318884', {'1': 'IO0', '2': G}),
 ('R9', R, '10k', FR, 150, 170, 'UNI-ROYAL', '0603WAF1002T5E', 'C25804', {'1': V3, '2': 'SWAP'}),
 ('SW3', SW, 'EYES', FSW, 190, 170, 'XKB Connection', 'TS-1187A-B-A-B', 'C318884', {'1': 'SWAP', '2': G}),
 ('J2', ('Connector', '8P8C_Shielded'), '3D SYNC', 'bridge:RJ45_R-RJ45R08P-B000', 35, 170, 'Ckmtw', 'R-RJ45R08P-B000', 'C386756',
  {'3': 'DET', '4': 'SYNC_IN', '7': G, '8': G, 'SH': G}),
 ('R2', R, '200', FR, 75, 185, 'UNI-ROYAL', '0603WAF2000T5E', 'C8218', {'1': 'DET', '2': G}),
 ('R1', R, '1k', FR, 90, 165, 'UNI-ROYAL', '0603WAF1001T5E', 'C21190', {'1': 'SYNC_IN', '2': 'SYNC'}),
 ('D2', ('Diode', 'BAT54S'), 'BAT54S', S23, 115, 165, 'hongjiacheng', 'BAT54S', 'C7420333', {'1': G, '2': V3, '3': 'SYNC'}),
 ('R10', R, '100', FR, 250, 160, 'UNI-ROYAL', '0603WAF1000T5E', 'C22775', {'1': 'LED', '2': 'LED_A'}),
 ('D3', ('Device', 'LED'), 'LOCK blue', 'LED_SMD:LED_0603_1608Metric', 275, 165, 'XINGLIGHT', 'XL-1608UBC-04', 'C965807', {'2': 'LED_A', '1': G}),
 ('J4', ('Connector_Generic', 'Conn_01x02'), 'BUTTON', PH2, 230, 172, '', '', '', {'1': 'SWAP', '2': G}),
 # infrared input: the photodiode sits on a piece that can be broken off. J5 on the main part, J6 on that piece: two wires replace the torn tracks.
 # R11 limits the current if the lead touches ground, R13 and D5 protect the ESP32
 ('R11', R, '200', FR, 40, 240, 'UNI-ROYAL', '0603WAF2000T5E', 'C8218', {'1': V3, '2': '3V3_S'}),
 ('R12', R, '10k', FR, 60, 240, 'UNI-ROYAL', '0603WAF1002T5E', 'C25804', {'1': 'IR_IN', '2': G}),
 ('R13', R, '1k', FR, 80, 240, 'UNI-ROYAL', '0603WAF1001T5E', 'C21190', {'1': 'IR_IN', '2': 'IR'}),
 ('D5', ('Diode', 'BAT54S'), 'BAT54S', S23, 110, 245, 'hongjiacheng', 'BAT54S', 'C7420333', {'1': G, '2': V3, '3': 'IR'}),
 ('J5', ('Connector_Generic', 'Conn_01x02'), 'IR LEAD', PH2, 145, 245, '', '', '', {'1': '3V3_S', '2': 'IR_IN'}),
 ('J6', ('Connector_Generic', 'Conn_01x02'), 'IR LEAD', PH2, 185, 245, '', '', '', {'1': '3V3_S', '2': 'IR_IN'}),
 ('D4', ('Sensor_Optical', 'BPW34-SMD'), 'BPW34S', 'OptoDevice:Osram_BPW34S-SMD', 220, 245, 'ams OSRAM', 'BPW34S-Z', 'C67891', {'1': '3V3_S', '2': 'IR_IN'}),
 *[('TP%d' % (i + 1), ('Connector', 'TestPoint'), n, 'TestPoint:TestPoint_Pad_D1.5mm', 250 + 15 * i, 200, '', '', '', {'1': n}) for i, n in enumerate(('SYNC', 'EN', 'U0TXD', 'U0RXD', 'IR'))],
 ('#FLG01', ('power', 'PWR_FLAG'), 'PWR_FLAG', '', 25, 90, '', '', '', {'1': V5}),
 ('#FLG02', ('power', 'PWR_FLAG'), 'PWR_FLAG', '', 45, 90, '', '', '', {'1': G}),
]
NOTES = [(20, 20, 'USB-C: power and programming'), (20, 128, '5 V to 3.3 V'), (120, 20, 'USB to serial, automatic reset into the bootloader'),
         (240, 15, 'ESP32'), (140, 105, 'Buttons'), (240, 145, 'Lock LED'), (215, 160, 'Holes for a button on wires'),
         (20, 215, 'Projector 3D SYNC port, straight network cable. Pins 1 and 2 carry 12.9 V and must stay unconnected'),
         (30, 230, 'Infrared input'), (175, 230, 'Break-away piece')]

NAME, TITLE, DATE, REV, PAPER, DNP = 'bridge', 'HW40ES 3D sync to Bluetooth bridge', '2026-12-30', '4', 'A3', ('J4', 'J5', 'J6')
if len(sys.argv) > 2: exec(open(sys.argv[2], encoding='utf-8').read())

def prop(k, v, x, y, hide=False):
    return '(property "%s" "%s" (at %.2f %.2f 0)%s (effects (font (size 1.27 1.27))))' % (k, v, x, y, ' (hide yes)' if hide else '')
libs, body = {}, []
def snap(v): return round(v / 1.27) * 1.27
for ref, (lib, name), value, fp, x, y, mfr, mpn, lcsc, nets in PARTS:
    if (lib, name) not in libs: libs[lib, name] = symbol(lib, name)
    x, y = snap(x), snap(y); pins = libs[lib, name][1]; seen = {}
    dnp = ref in DNP; flag = ref[0] == '#'
    top = max(p[2] for p in pins)
    side = name in ('R', 'C', 'Polyfuse'); nobom = dnp or flag or name == 'TestPoint'
    body.append('(symbol (lib_id "%s:%s") (at %.2f %.2f 0) (unit 1) (exclude_from_sim no) (in_bom %s) (on_board yes) (dnp %s) (uuid "%s")' %
                (lib, name, x, y, 'no' if nobom else 'yes', 'yes' if dnp else 'no', uid(ref)))
    tx, ty = (x + 5, y - 1) if side else (x, y - top - 7 if name not in ('SW_Push', 'LED') else y - 6)
    body += [prop('Reference', ref, tx, ty, flag), prop('Value', value, tx if not side else tx + 1, ty + 2.54), prop('Footprint', fp, x, y, True)]
    if lcsc: body += [prop('Manufacturer', mfr, x, y, True), prop('MPN', mpn, x, y, True), prop('LCSC', lcsc, x, y, True)]
    body.append('(instances (project "%s" (path "/%s" (reference "%s") (unit 1)))))' % (NAME, ROOT, ref))
    used = set()
    for num, px, py, ang in pins:
        at = (round(x + px, 3), round(y - py, 3))
        if num in nets: seen[at] = nets[num]; used.add(num)
    assert used == set(nets), (ref, set(nets) - used)
    done = set()
    for num, px, py, ang in pins:
        at = (round(x + px, 3), round(y - py, 3))
        if at in done: continue
        done.add(at)
        if at not in seen:
            body.append('(no_connect (at %.3f %.3f) (uuid "%s"))' % (*at, uid(ref, num, 'nc'))); continue
        dx, dy = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[ang]
        if flag: dx, dy = 0, 1
        end = (at[0] + dx * 2.54, at[1] + dy * 2.54); rot = {(-1, 0): 180, (1, 0): 0, (0, 1): 270, (0, -1): 90}[dx, dy]
        body.append('(wire (pts (xy %.3f %.3f) (xy %.3f %.3f)) (stroke (width 0) (type default)) (uuid "%s"))' % (*at, *end, uid(ref, num, 'w')))
        body.append('(global_label "%s" (shape passive) (at %.3f %.3f %d) (effects (font (size 1.27 1.27)) (justify %s)) (uuid "%s"))' %
                    (seen[at], *end, rot, 'right' if rot in (180, 270) else 'left', uid(ref, num, 'l')))
for i, (x, y, t) in enumerate(NOTES):
    body.append('(text "%s" (exclude_from_sim no) (at %d %d 0) (effects (font (size 2 2) bold) (justify left)) (uuid "%s"))' % (t, x, y, uid('note', i)))
sch = '(kicad_sch (version 20250114) (generator "make_schematic") (generator_version "9.0") (uuid "%s") (paper "%s")\n(title_block (title "%s") (date "%s") (rev "%s"))\n(lib_symbols\n%s)\n%s\n(sheet_instances (path "/" (page "1")))\n(embedded_fonts no))\n' % (
    ROOT, PAPER, TITLE, DATE, REV, '\n'.join(v[0] for v in libs.values()), '\n'.join(body))
open(os.path.join(OUT, NAME + '.kicad_sch'), 'w', encoding='utf-8', newline='\n').write(sch)
print('parts', sum(p[0][0] != '#' for p in PARTS))
