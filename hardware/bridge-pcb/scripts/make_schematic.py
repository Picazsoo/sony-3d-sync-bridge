# SPDX-License-Identifier: GPL-2.0-or-later
"""Writes ../bridge.kicad_sch from the part list below. Run with KiCad's python; symbols come from KiCad's own libraries.
   python make_schematic.py <kicad share/kicad folder>"""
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

G, V3, V5, VA = 'GND', '+3V3', '+5V', '+3V3A'
R, C = ('Device', 'R'), ('Device', 'C')
FR, FC, FC8 = 'Resistor_SMD:R_0603_1608Metric', 'Capacitor_SMD:C_0603_1608Metric', 'Capacitor_SMD:C_0805_2012Metric'
SW, FSW = ('Switch', 'SW_Push'), 'Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A'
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
  {'2': V3, '3': 'EN', '[1,15,38,39]': G, '25': 'IO0', '35': 'U0TXD', '34': 'U0RXD', '24': 'LED', '26': 'SWAP', '10': 'IO25', '11': 'IO26', '12': 'SYNC', '8': 'IO32', '6': 'IR_RX'}),
 ('C3', C, '100nF', FC, 255, 30, 'YAGEO', 'CC0603KRX7R9BB104', 'C14663', {'1': V3, '2': G}),
 ('C6', C, '22uF', FC8, 268, 30, 'Samsung', 'CL21A226MAQNNNE', 'C45783', {'1': V3, '2': G}),
 ('R7', R, '10k', FR, 150, 120, 'UNI-ROYAL', '0603WAF1002T5E', 'C25804', {'1': V3, '2': 'EN'}),
 ('C4', C, '1uF', FC, 165, 120, 'Samsung', 'CL10A105KB8NNNC', 'C15849', {'1': 'EN', '2': G}),
 ('SW1', SW, 'RESET', FSW, 190, 120, 'XKB Connection', 'TS-1187A-B-A-B', 'C318884', {'1': 'EN', '2': G}),
 ('R8', R, '10k', FR, 150, 145, 'UNI-ROYAL', '0603WAF1002T5E', 'C25804', {'1': V3, '2': 'IO0'}),
 ('SW2', SW, 'BOOT', FSW, 190, 145, 'XKB Connection', 'TS-1187A-B-A-B', 'C318884', {'1': 'IO0', '2': G}),
 ('R9', R, '10k', FR, 150, 170, 'UNI-ROYAL', '0603WAF1002T5E', 'C25804', {'1': V3, '2': 'SWAP'}),
 ('SW3', SW, 'SWAP EYES', FSW, 190, 170, 'XKB Connection', 'TS-1187A-B-A-B', 'C318884', {'1': 'SWAP', '2': G}),
 ('J2', ('Connector', '8P8C_Shielded'), '3D SYNC', 'bridge:RJ45_R-RJ45R08P-B000', 35, 170, 'Ckmtw', 'R-RJ45R08P-B000', 'C386756',
  {'3': 'DET', '4': 'SYNC_IN', '7': G, '8': G, 'SH': G}),
 ('R2', R, '200', FR, 75, 185, 'UNI-ROYAL', '0603WAF2000T5E', 'C8218', {'1': 'DET', '2': G}),
 ('R1', R, '1k', FR, 90, 165, 'UNI-ROYAL', '0603WAF1001T5E', 'C21190', {'1': 'SYNC_IN', '2': 'SYNC'}),
 ('D2', ('Diode', 'BAT54S'), 'BAT54S', S23, 115, 165, 'hongjiacheng', 'BAT54S', 'C7420333', {'1': G, '2': V3, '3': 'SYNC'}),
 ('R10', R, '100', FR, 250, 160, 'UNI-ROYAL', '0603WAF1000T5E', 'C22775', {'1': 'LED', '2': 'LED_A'}),
 ('D3', ('Device', 'LED'), 'LOCK blue', 'LED_SMD:LED_0603_1608Metric', 275, 165, 'XINGLIGHT', 'XL-1608UBC-04', 'C965807', {'2': 'LED_A', '1': G}),
 ('J3', ('Connector_Generic', 'Conn_01x06'), 'EXT', 'Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical', 355, 165, '', '', '',
  {'1': V3, '2': G, '3': 'IO25', '4': 'IO32', '5': 'IO26', '6': V5}),
 # infrared sender: two strings of two LEDs, about 0.2 A each. C7 passes only pulses, so a stuck pin cannot keep the LEDs on
 *[(r, R, '10', 'Resistor_SMD:R_1206_3216Metric', 40 + 14 * i, 228, 'UNI-ROYAL', '1206W4F100JT5E', 'C17903', {'1': V5, '2': n}) for i, (r, n) in enumerate((('R11', 'IR_A1'), ('R12', 'IR_A1'), ('R13', 'IR_A2'), ('R14', 'IR_A2')))],
 *[(r, ('Device', 'LED'), 'SFH 4550', 'LED_THT:LED_D5.0mm', 40 + 25 * i, 250, 'ams OSRAM', 'SFH 4550', 'C2900376', {'2': a, '1': k})
   for i, (r, a, k) in enumerate((('D4', 'IR_A1', 'IR_M1'), ('D5', 'IR_M1', 'IR_K'), ('D6', 'IR_A2', 'IR_M2'), ('D7', 'IR_M2', 'IR_K')))],
 ('Q3', ('Transistor_FET', 'AO3400A'), 'AO3400A', S23, 150, 250, 'Alpha & Omega', 'AO3400A', 'C20917', {'1': 'IR_G', '2': G, '3': 'IR_K'}),
 ('C7', C, '1uF', FC, 110, 228, 'Samsung', 'CL10A105KB8NNNC', 'C15849', {'1': 'IO26', '2': 'IR_G'}),
 ('R15', R, '10k', FR, 125, 228, 'UNI-ROYAL', '0603WAF1002T5E', 'C25804', {'1': 'IR_G', '2': G}),
 ('C8', C, '22uF', FC8, 140, 228, 'Samsung', 'CL21A226MAQNNNE', 'C45783', {'1': V5, '2': G}),
 # infrared receiver: photodiode, 100k current to voltage, then pulses only x48. Rests at 0.3 V, light pulses go up
 ('D8', ('Sensor_Optical', 'BPW34-SMD'), 'BPW34S', 'OptoDevice:Osram_BPW34S-SMD', 190, 250, 'ams OSRAM', 'BPW34S-Z', 'C67891', {'1': 'IR_PD', '2': G}),
 ('U4', ('Amplifier_Operational', 'TLV9061xDBV'), 'TLV9061', 'Package_TO_SOT_SMD:SOT-23-5', 235, 250, 'Texas Instruments', 'TLV9061IDBVR', 'C398358', {'1': 'IR_S1', '2': G, '3': 'IR_REF', '4': 'IR_PD', '5': VA}),
 ('R16', R, '100k', FR, 185, 228, 'UNI-ROYAL', '0603WAF1003T5E', 'C25803', {'1': 'IR_PD', '2': 'IR_S1'}),
 ('C10', C, '10pF', FC, 200, 228, 'Samsung', 'CL10C100JB8NNNC', 'C1634', {'1': 'IR_PD', '2': 'IR_S1'}),
 ('R17', R, '100k', FR, 215, 228, 'UNI-ROYAL', '0603WAF1003T5E', 'C25803', {'1': VA, '2': 'IR_REF'}),
 ('R18', R, '10k', FR, 230, 228, 'UNI-ROYAL', '0603WAF1002T5E', 'C25804', {'1': 'IR_REF', '2': G}),
 ('C11', C, '1uF', FC, 245, 228, 'Samsung', 'CL10A105KB8NNNC', 'C15849', {'1': 'IR_REF', '2': G}),
 ('C12', C, '10nF', FC, 260, 228, 'FH', '0603B103K500NT', 'C57112', {'1': 'IR_S1', '2': 'IR_AC'}),
 ('R19', R, '100k', FR, 275, 228, 'UNI-ROYAL', '0603WAF1003T5E', 'C25803', {'1': 'IR_AC', '2': 'IR_REF'}),
 ('U5', ('Amplifier_Operational', 'TLV9061xDBV'), 'TLV9061', 'Package_TO_SOT_SMD:SOT-23-5', 280, 250, 'Texas Instruments', 'TLV9061IDBVR', 'C398358', {'1': 'IR_RX', '2': G, '3': 'IR_AC', '4': 'IR_FB', '5': VA}),
 ('R20', R, '47k', FR, 290, 228, 'UNI-ROYAL', '0603WAF4702T5E', 'C25819', {'1': 'IR_RX', '2': 'IR_FB'}),
 ('R21', R, '1k', FR, 305, 228, 'UNI-ROYAL', '0603WAF1001T5E', 'C21190', {'1': 'IR_FB', '2': 'IR_C'}),
 ('C13', C, '1uF', FC, 320, 228, 'Samsung', 'CL10A105KB8NNNC', 'C15849', {'1': 'IR_C', '2': G}),
 ('R22', R, '100', FR, 310, 250, 'UNI-ROYAL', '0603WAF1000T5E', 'C22775', {'1': V3, '2': VA}),
 ('C14', C, '10uF', FC, 325, 250, 'Samsung', 'CL10A106KP8NNNC', 'C19702', {'1': VA, '2': G}),
 ('C15', C, '100nF', FC, 340, 250, 'YAGEO', 'CC0603KRX7R9BB104', 'C14663', {'1': VA, '2': G}),
 ('C16', C, '100nF', FC, 355, 250, 'YAGEO', 'CC0603KRX7R9BB104', 'C14663', {'1': VA, '2': G}),
 ('#FLG03', ('power', 'PWR_FLAG'), 'PWR_FLAG', '', 340, 228, '', '', '', {'1': VA}),
 *[('TP%d' % (i + 1), ('Connector', 'TestPoint'), n, 'TestPoint:TestPoint_Pad_D1.5mm', 250 + 15 * i, 200, '', '', '', {'1': n}) for i, n in enumerate(('SYNC', 'EN', 'U0TXD', 'U0RXD', 'IR_RX'))],
 ('#FLG01', ('power', 'PWR_FLAG'), 'PWR_FLAG', '', 25, 90, '', '', '', {'1': V5}),
 ('#FLG02', ('power', 'PWR_FLAG'), 'PWR_FLAG', '', 45, 90, '', '', '', {'1': G}),
]
NOTES = [(20, 20, 'USB-C: power and programming'), (20, 128, '5 V to 3.3 V'), (120, 20, 'USB to serial, automatic reset into the bootloader'),
         (240, 15, 'ESP32'), (140, 105, 'Buttons'), (240, 145, 'Lock LED'), (325, 145, 'Extra pads, not fitted'),
         (20, 215, 'Projector 3D SYNC port, straight network cable. Pins 1 and 2 carry 12.9 V and must stay unconnected'),
         (30, 220, 'Infrared sender, 850 nm'), (175, 220, 'Infrared receiver, about 4.8 V per uA of light pulses'),]

def prop(k, v, x, y, hide=False):
    return '(property "%s" "%s" (at %.2f %.2f 0)%s (effects (font (size 1.27 1.27))))' % (k, v, x, y, ' (hide yes)' if hide else '')
libs, body = {}, []
def snap(v): return round(v / 1.27) * 1.27
for ref, (lib, name), value, fp, x, y, mfr, mpn, lcsc, nets in PARTS:
    if (lib, name) not in libs: libs[lib, name] = symbol(lib, name)
    x, y = snap(x), snap(y); pins = libs[lib, name][1]; seen = {}
    dnp = ref == 'J3'; flag = ref[0] == '#'
    top = max(p[2] for p in pins)
    side = name in ('R', 'C', 'Polyfuse'); nobom = dnp or flag or name == 'TestPoint'
    body.append('(symbol (lib_id "%s:%s") (at %.2f %.2f 0) (unit 1) (exclude_from_sim no) (in_bom %s) (on_board yes) (dnp %s) (uuid "%s")' %
                (lib, name, x, y, 'no' if nobom else 'yes', 'yes' if dnp else 'no', uid(ref)))
    tx, ty = (x + 5, y - 1) if side else (x, y - top - 7 if name not in ('SW_Push', 'LED') else y - 6)
    body += [prop('Reference', ref, tx, ty, flag), prop('Value', value, tx if not side else tx + 1, ty + 2.54), prop('Footprint', fp, x, y, True)]
    if lcsc: body += [prop('Manufacturer', mfr, x, y, True), prop('MPN', mpn, x, y, True), prop('LCSC', lcsc, x, y, True)]
    body.append('(instances (project "bridge" (path "/%s" (reference "%s") (unit 1)))))' % (ROOT, ref))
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
sch = '(kicad_sch (version 20250114) (generator "make_schematic") (generator_version "9.0") (uuid "%s") (paper "A3")\n(title_block (title "HW40ES 3D sync to Bluetooth bridge") (date "2026-12-26") (rev "3"))\n(lib_symbols\n%s)\n%s\n(sheet_instances (path "/" (page "1")))\n(embedded_fonts no))\n' % (
    ROOT, '\n'.join(v[0] for v in libs.values()), '\n'.join(body))
open(os.path.join(OUT, 'bridge.kicad_sch'), 'w', encoding='utf-8', newline='\n').write(sch)
print('parts', sum(p[0][0] != '#' for p in PARTS))
