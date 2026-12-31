# SPDX-License-Identifier: GPL-2.0-or-later
# The plug-in board's parts, for ../../bridge-pcb/scripts/make_schematic.py. The circuit is the one of docs/perfboard.md.
NAME, TITLE, DATE, REV, PAPER, DNP = 'plug-in', 'HW40ES 3D bridge, plug-in board for the D1 mini ESP32', '2026-12-31', '2', 'A4', ()
OUT = os.path.join(os.path.dirname(os.path.abspath(sys.argv[2])), '..')
NS = uuid.UUID('6f1d2c5e-0000-4000-8000-000000000002'); ROOT = uid('root')
RT = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal'; HD = 'Connector_PinHeader_2.54mm:PinHeader_'
ROWS = ('Connector_Generic', 'Conn_02x10_Odd_Even'); C2 = ('Connector_Generic', 'Conn_01x02')
PARTS = [
 # the ESP32 board, seen from above with its antenna up. Odd numbers are the left row of each pair, 1 at the antenna end
 ('J1', ROWS, 'ESP32 left', HD + '2x10_P2.54mm_Vertical', 70, 60, '', '', '', {'1': G, '8': 'IO18', '9': 'IO33', '16': V3}),
 ('J2', ROWS, 'ESP32 right', HD + '2x10_P2.54mm_Vertical', 125, 60, '', '', '', {'2': G, '4': 'IO27', '12': 'IO4', '13': G}),
 ('J3', ('Connector', '8P8C_Shielded'), '3D SYNC', 'bridge:RJ45_R-RJ45R08P-B000', 230, 60, 'Ckmtw', 'R-RJ45R08P-B000', 'C386756', {'3': 'DET', '4': 'SYNC_IN', '7': G, '8': G, 'SH': G}),
 ('J4', ('Connector_Generic', 'Conn_01x08'), 'CABLE', HD + '1x08_P2.54mm_Vertical', 265, 60, '', '', '', {'3': 'DET', '4': 'SYNC_IN', '7': G, '8': G}),
 ('R1', R, '220', RT, 170, 40, '', '', '', {'1': 'IO18', '2': 'DET'}),
 ('R2', R, '1k', RT, 170, 65, '', '', '', {'1': 'IO27', '2': 'SYNC_IN'}),
 ('R4', R, '(2k)', RT, 185, 65, '', '', '', {'1': 'IO27', '2': 'SYNC_IN'}),
 ('S1', ('Switch', 'SW_Push'), 'EYES', 'Button_Switch_THT:SW_PUSH_6mm', 180, 100, '', '', '', {'1': 'IO4', '2': G}),
 ('J5', C2, 'BTN', HD + '1x02_P2.54mm_Vertical', 215, 100, '', '', '', {'1': 'IO4', '2': G}),
 ('R3', R, '10k', RT, 60, 120, '', '', '', {'1': G, '2': 'IO33'}),
 ('J6', C2, 'IR LEAD', HD + '1x02_P2.54mm_Vertical', 90, 125, '', '', '', {'1': V3, '2': 'IO33'}),
 ('J7', C2, 'IR LEAD', HD + '1x02_P2.54mm_Vertical', 130, 125, '', '', '', {'1': V3, '2': 'IO33'}),
 ('D1', ('Sensor_Optical', 'BPW34'), 'BPW34', 'OptoDevice:Osram_DIL2_4.3x4.65mm_P5.08mm', 165, 125, '', '', '', {'1': V3, '2': 'IO33'}),
 ('#FLG01', ('power', 'PWR_FLAG'), 'PWR_FLAG', '', 25, 40, '', '', '', {'1': G}),
 ('#FLG02', ('power', 'PWR_FLAG'), 'PWR_FLAG', '', 25, 60, '', '', '', {'1': V3}),
]
NOTES = [(50, 25, 'D1 mini ESP32 (MH-ET LIVE MiniKit), plugged or soldered in'), (155, 25, 'Sync: R4 is only for 2 x 2k instead of 1k'), (155, 32, 'IO18 low: sync by cable. Let go: own infrared'), (215, 25, 'Socket J3 or a cut cable at J4'), (170, 82, 'Button, or one on wires at J5'),
         (50, 105, 'Photodiode, optional'), (120, 105, 'Break-away piece'), (160, 140, 'Pins 1 and 2 of the 3D SYNC port carry 12.9 V and connect to nothing')]
