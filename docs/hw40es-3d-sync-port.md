# VPL-HW40ES 3D SYNC port (RJ-45)

Source: VPL-HW40ES Service Manual, page 124 (sheet 5-26, board QA, BOARD NO. 1-887-116-12),
connector **CN1000** (8P, black). The manual itself is not in this repo (copyright).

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

## The 3D sync signal

SYNC (pin 4) is a **plain square wave of 3.3 V logic. One cycle is one pair of pictures, left then right**, and the
rising edge marks the start. There is no code on the wire: Sony's IR tokens are made in the emitter, not in the projector's
sync output. Recorded on 2026-12-25 with an ESP32, 60 Hz content.

```
 60 Hz content, Standard, times in ms after the rising edge

        0            7.27                16.68           23.96
        ┌─────────────┐                    ┌─────────────┐
 SYNC   │    high     │        low         │             │
     ───┘             └────────────────────┘             └────

 left       ┌────────┐                         ┌────────┐
 lens   ────┘        └─────────────────────────┘        └─────
           2.5      7.5
 right                     ┌────────┐
 lens   ───────────────────┘        └─────────────────────────
                         10.84    15.84
```

The lens times are the bridge's fixed timing (`follow off`). By default it now takes them from the signal, see below.

| Setting | High | Low | Period | Pairs per second | 3.3 V x high share | Multimeter |
|---|---|---|---|---|---|---|
| Standard | 7.274 ms | 9.414 ms | 16.6835 ms | 59.939 | 1.44 V | 1.441 V |
| Option | 6.623 ms | 10.065 ms | 16.6835 ms | 59.939 | 1.31 V | 1.312 V |

High and low are the most common single values, the period is the long-term average. The multimeter readings fit a high
level of 3.3 V, so the waveform and the voltages agree.

**The high time is the lens open time.** It follows the projector's **3D Glasses Bri'ness** menu. At every setting it is 0.010 ms shorter than the time
the projector's [own infrared](protocols.md#measured-on-the-hw40es) keeps each lens open. Recorded on 2026-12-30, Standard, 60 Hz content:

| Bri'ness | SYNC high | Lens open, infrared | Difference |
|---|---|---|---|
| max | 7.273 ms | 7.283 ms | 0.010 ms |
| 3 | 5.840 ms | 5.850 ms | 0.010 ms |
| 2 | 4.670 ms | 4.680 ms | 0.010 ms |
| 1 | 3.763 ms | 3.773 ms | 0.010 ms |
| min | 3.113 ms | 3.123 ms | 0.010 ms |

The names 3, 2 and 1 are assumed. Within a recording of 1000 cycles the high time stays within 0.006 ms of its usual value, and the period is the same at
every setting.

**Both edges move when the setting changes**, each time within a single cycle and with no pulse missing. One recording went through all the settings from max
to min; edge positions are relative to the rising edge at max:

| Bri'ness | Rising edge | Falling edge | Middle |
|---|---|---|---|
| max | 0 | 7.273 ms | 3.637 ms |
| 3 | 1.302 ms | 7.142 ms | 4.222 ms |
| 2 | 1.171 ms | 5.840 ms | 3.506 ms |
| 1 | 1.690 ms | 5.453 ms | 3.571 ms |
| min | 1.690 ms | 4.802 ms | 3.246 ms |

So neither edge stays put, nor does the middle, but every window lies within the brightest one. A receiver has to follow the rising edge when it jumps
and take the open time from the high time. In the change from max to 3 the falling edge moved first, by one cycle.

### The edges are the lens times

Recorded on 2026-12-30 with the ESP32 switching DET back and forth, so the port and the built-in infrared took turns on one clock while the picture kept
playing ([how](../firmware/ir_sync_offset_mpy)). Bri'ness on max, going by the high time:

| Content | Period | High | Lens open (infrared) | Left opens after the rising edge | Left closes after the falling edge | Right opens after left |
|---|---|---|---|---|---|---|
| 60 Hz | 16.684 ms | 7.273 ms | 7.284 ms | 12 us | 23 us | 8.344 ms |
| 24p | 20.854 ms | 9.102 ms | 9.113 ms | 15 us | 26 us | 10.428 ms |

Each row is from four switches, which agree within 1 us; the photodiode adds a few us. The cable signal came back within 6 us of its place every time, so
switching does not disturb the timing. A shift that only the infrared has, the same every time, could not be seen this way. So the port is high while the
left lens is open. Which codes are the left eye's is taken from a paper, see [protocols.md](protocols.md), and fits the "which eye" note below. The other
Bri'ness settings were not compared like this. Recordings: [captures/2026-12-30-hw40es-ir-offset](captures/2026-12-30-hw40es-ir-offset).

Raw recordings: [captures/2026-12-30-hw40es-sync-levels](captures/2026-12-30-hw40es-sync-levels), 003 to 007 are max to min, 010 goes through all of them.

**Rate follows the content:**

| Content | Pairs per second | Period | Pictures per second, both eyes |
|---|---|---|---|
| 60 Hz, side by side (Google TV) | 59.94 | 16.68 ms | 119.9 |
| 3D Blu-ray, 24p | 47.95 | 20.85 ms | 95.9, so each film frame is shown twice per eye |

Both rows come from recordings. At max the high time is the same share of the period, 43.6 %; the other Bri'ness settings were only recorded at 60 Hz.

**Which eye:** the left eye's picture belongs to the first half of the cycle. Opening the right lens first was inside out
every time on the projector, see [test-plan.md](test-plan.md). Left first has not been looked at there since.

**Jitter:** single edges come in steps of 7 to 8 us and move by up to about 15 us (3.8 us rms). The average period is
steady to about 1 ppm between recordings, so a receiver should average many cycles instead of following single edges. The
period is in ESP32 crystal time.

**Changes and gaps:**
- Switching Standard to Option (caught live in one recording) moves the rising edge about 0.77 ms later and the falling
  edge about 0.12 ms later. The lens timing was found on Standard, so stay on it.
- The last Option recording ends with six missing pulses and then drifting edges, probably 3D being stopped. A
  receiver must expect the signal to stop and to come back at any point of the cycle.

**To use it in another project:** pull DET low through about 200 Ω, read pin 4 through 1 kΩ, trigger on rising edges only,
fit a line through the last few hundred, open the left lens 1.36 ms after the fitted edge and the right lens half a period
after that, each for the high time plus 10 us. Move the fitted line when several edges in a row are off by the same amount: that is a menu change. Not known: the exact limits of each eye's picture.

Raw recordings are in [captures/2026-12-25-hw40es](captures/2026-12-25-hw40es): 002 and 003 are Standard, 004 is
Option. 003_03 contains the switch. The content was a Google TV home screen shown as side-by-side 3D. Each file is a row
of little-endian 32-bit words, one per edge: the lowest bit is the new level (1 = high), the other bits are the time in us.

## "3D SYNC Output" menu

The projector's menu can switch the port's signal ([manual, page 42](https://www.manualsdir.com/manuals/444487/sony-vpl-hw40es.html?page=42)):
**Standard** (default) suits the built-in transmitter and the TMR-PJ2, **Option** is for other transmitters.
Both send a plain square wave with slightly different edge positions, see [the signal](#the-3d-sync-signal).

## Measuring safely

1. Use an RJ-45 screw-terminal breakout and a LAN cable. Never plug a network device into this port.
2. Confirm pin numbering: pins 1 and 2 read 12 V against 7/8 when the projector is on.
3. With nothing attached, pin 3 should read ~3.3 V (expected).
4. Tie pin 3 to GND through about 200 Ω (1 kΩ is too weak). Pins 1/2 then go live at 12.9 V. Play 3D content. Check pin 4 with the multimeter (DC): it must stay below 3.3 V.
5. Then connect pin 4 to the ESP32 (see [../firmware/sync_capture_mpy](../firmware/sync_capture_mpy)).

The 12 V supply is current-sensed, so power the ESP32 from USB, not from pins 1/2, at least at first.

Wire colours for T568B and T568A cables are in the [build guide](build-guide.md#what-goes-where). Our own cable followed neither, so go by pin number.

## Compared with the VPL-HW30ES

Read from the VPL-HW30ES / HW30AES Service Manual (board QA, sheets 5-21 and 5-25, and board C). **Nobody has measured or tried it.**

| | VPL-HW40ES | VPL-HW30ES / HW30AES |
|---|---|---|
| Connector and pinout | CN1000, table at the top of this page | the same, down to the part number of the jack |
| DET (pin 3) | 1 kΩ pull-up to 3.3 V, low switches the 12 V on | the same circuit, so about 200 Ω to GND should work |
| 12 V on pins 1 and 2 | switched, current-sensed | the same circuit |
| Source of SYNC (pin 4) | output `GLS_CTRL` of the CXD4730GB on board C | the same chip and pin, the same sheet |
| Path of SYNC to the port | through 100 Ω and the switch that selects the built-in or the external emitter | direct. There is no built-in emitter and no switch |

The pinout and voltages should therefore match. The waveform is made by the chip and its software, so it can still differ: check pin 4
with the multimeter and set the lens timing and eye order by eye. The HW30ES
[user manual](https://www.manualsdir.com/manuals/441617/sony-vpl-hw30es-vpl-hw30aes.html?page=28) says to connect the emitter before
switching the projector on, or it will not be recognised.
