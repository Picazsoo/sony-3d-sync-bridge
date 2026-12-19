# VPL-HW40ES 3D SYNC port (RJ-45)

Source: VPL-HW40ES Service Manual, page 124 (sheet 5-26, board QA, BOARD NO. 1-887-116-12),
connector **CN1000** (8P, black). The manual itself is not in this repo (copyright).

![CN1000 connector](images/cn1000-3d-sync-connector.png)

| Pin | Signal | Notes |
|---|---|---|
| 1 | EMIT_12V | switched 12 V, current-sensed (INA200). TMR-PJ2 is rated 12 V / 45 mA |
| 2 | EMIT_12V | |
| 3 | EMIT_DET | emitter detect, selects internal vs external sync path |
| 4 | **EMIT_SYNC** | sync to the external emitter, 3.3 V logic |
| 5 | N.C. | |
| 6 | EMIT_STR | emitter strength |
| 7 | GND | |
| 8 | GND | |

All signal pins have varistor (VDR95x) protection to GND.

## How the sync is routed

![EMIT_SYNC switches](images/emit-sync-switches.png)

`EMIT_SYNC` from the main chip goes through IC1002, a **74LVC1G3157** analog switch powered
from 3.3 V. `EMIT_DET` drives its select input S:

- S high: sync goes to `INT_EMIT_SYNC` (built-in IR emitter)
- S low: sync goes to `EXT_EMIT_SYNC`, which is RJ-45 pin 4 (through R1003, 0 Ω)

So pulling **pin 3 low should send the sync to the port**. This is read from the schematic
and the 3157 truth table, not yet tested. Where the pull-up on EMIT_DET is (if any) is not
on this page.

## Measuring safely

1. Use an RJ-45 screw-terminal breakout and a LAN cable. Never plug a network device into this port.
2. Confirm pin numbering: pins 1 and 2 read 12 V against 7/8 when the projector is on.
3. With nothing attached, pin 3 should read ~3.3 V (expected).
4. Tie pin 3 to GND through 1 kΩ. Play 3D content. Check pin 4 with the multimeter (DC): it must stay below 3.3 V.
5. Then connect pin 4 to the ESP32 (see [../firmware/sync_capture](../firmware/sync_capture)).

The 12 V supply is current-limited, so power the ESP32 from USB, not from pins 1/2, at least at first.

T568B colours (verify with the meter): 1 orange-white, 2 orange, 3 green-white, 4 blue,
5 blue-white, 6 green, 7 brown-white, 8 brown.
