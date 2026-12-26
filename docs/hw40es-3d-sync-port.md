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

So pulling **pin 3 low sends the sync to the port**. The measurements below fit this, and the built-in IR emitter was
seen to stop while the cable is plugged in.

## Measured on the projector (2026-12-25, multimeter, black probe on pins 7/8)

| What | Reading |
|---|---|
| DET (pin 3) open | 3.245 V |
| DET through 1 kΩ to GND | about 1.6 V, so the projector pulls it up through about 1 kΩ. Not low enough |
| DET through about 200 Ω to GND | 0.5 V. The projector sees an emitter |
| Pins 1 and 2 with DET at 0.5 V | 12.9 V, also in 2D |
| SYNC (pin 4), 3D playing, "3D SYNC Output" = Standard | 1.441 V average (DC range) |
| SYNC (pin 4), 3D playing, "3D SYNC Output" = Option | 1.312 V average (DC range) |

## Captured waveform (2026-12-25, ESP32, about 60 Hz 3D content)

SYNC is a **plain square wave, one cycle per 16.68 ms, with no Sony tokens on the wire** in either menu
setting. The emitter makes the coded IR itself.

| Setting | High | Low | Period | Frequency |
|---|---|---|---|---|
| Standard | 7.274 ms | 9.414 ms | 16.6835 ms | 59.939 Hz |
| Option | 6.623 ms | 10.065 ms | 16.6835 ms | 59.939 Hz |

- Switching Standard to Option (caught live in one capture) moves the rising edge about 0.77 ms later and the
  falling edge about 0.12 ms later.
- Each edge moves by up to about 15 us from cycle to cycle (steps of 7 to 8 us, 3.8 us rms). The average period
  is steady to about 1 ppm between recordings, so a bridge should average many cycles.
- The period is in ESP32 crystal time, which is also the Bluetooth clock's, so no conversion is needed.
- The last Option capture ends with six missing pulses and then drifting edges, probably 3D being stopped.
- Lens timing, from the bridge test on 2026-12-26: opening the lenses 2.5 ms after the rising edge and half a cycle later,
  5 ms each, looked perfect with a 3D Blu-ray (Standard) with the glasses worn back to front. The **left** eye
  comes first: with the timing fixed, right first was inside out every time, see [test-plan.md](test-plan.md).
- Not known: the exact limits of each eye's picture, and the port's waveform and rate with 24p films.

Raw recordings are in [captures/2026-12-25-hw40es](captures/2026-12-25-hw40es): 002 and 003 are Standard, 004 is
Option. 003_03 contains the switch. The content was a Google TV home screen shown as side-by-side 3D.

## "3D SYNC Output" menu

The projector's menu can switch the port's signal ([manual, page 42](https://www.manualsdir.com/manuals/444487/sony-vpl-hw40es.html?page=42)):
**Standard** (default) suits the built-in transmitter and the TMR-PJ2, **Option** is for other transmitters.
Both send a plain square wave with slightly different edge positions (see above).

## Measuring safely

1. Use an RJ-45 screw-terminal breakout and a LAN cable. Never plug a network device into this port.
2. Confirm pin numbering: pins 1 and 2 read 12 V against 7/8 when the projector is on.
3. With nothing attached, pin 3 should read ~3.3 V (expected).
4. Tie pin 3 to GND through about 200 Ω (1 kΩ is too weak). Pins 1/2 then go live at 12.9 V. Play 3D content. Check pin 4 with the multimeter (DC): it must stay below 3.3 V.
5. Then connect pin 4 to the ESP32 (see [../firmware/sync_capture_mpy](../firmware/sync_capture_mpy)).

The 12 V supply is current-sensed, so power the ESP32 from USB, not from pins 1/2, at least at first.

Colours of the cable in use, which is **not** T568B: 1 orange-white, 2 orange, 3 blue-white, 4 blue,
5 green-white, 6 green, 7 brown-white, 8 brown. (T568B has green-white on 3 and blue-white on 5.)
