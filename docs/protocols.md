# Protocols

## Sony IR 3D sync (TDG-PJ1 / TDG-BR100 era)

Measured by Woods & Helliwell on a Sony TV emitter with TDG-BR100 glasses
([2012 paper](https://cmst.curtin.edu.au/wp-content/uploads/sites/4/2016/05/2012-28-woods-helliwell-cross-compatibility_of_shutter_glasses.pdf),
SPIE 8288, fig. 12), and recorded from a VPL-HW40ES on 2026-12-30, see [below](#measured-on-the-hw40es). No glasses have been driven
with these codes by us yet.

- 4-token protocol: left open, left close, right open, right close (the display sets the duty cycle).
- Each token is 5 pulses of 20 µs: `H20 L20 H20 L20 H20 L<gap> H20 L20 H20` microseconds (3 pulses, the command gap, 2 pulses). Tokens can follow each other closely (MiSTer sends close+open pairs with ~100 µs between them).
- The gap selects the command:

| Gap (µs) | Token length (µs) | Command |
|---|---|---|
| 220 | 380 | open left |
| 140 | 300 | close left |
| 380 | 540 | open right |
| 300 | 460 | close right |

**This differs from upstream.** `emitter/rp2040/main.py` in MiSTer-3D-Shutter-Glasses (untested on real glasses there) has 140 = open left,
220 = close right, 300 = open right, 380 = close left, and so did this page until 2026-12-30. Three things speak for the table above:

- Recorded from the brightest to the darkest setting, the lens open times fall from 7.283 to 3.123 ms. With upstream's table they would
  rise from 1.060 to 5.221 ms.
- The paper names the four commands as left open, left closed, right open, right closed, and lists the token lengths as 380, 300, 540, 460 µs.
  It does not say in words that the two lists have the same order.
- The [3D SYNC port](hw40es-3d-sync-port.md#the-3d-sync-signal) is high for the same time less 10 µs, at all five settings.

Which codes belong to the left eye and which to the right is taken from the paper; the recordings cannot show it.

### Measured on the HW40ES

The menu's **3D Glasses Bri'ness** changes only how long each lens is open. 60 Hz content, one left+right pair every 16.683 ms, the right lens
opens 8.344 ms after the left one, both eyes alike:

| Recording | Setting | Lens open | Both closed between the eyes | Open, share of the brightest | 3D SYNC high |
|---|---|---|---|---|---|
| 1 | max | 7.283 ms | 1.060 ms | 100 % | 7.273 ms |
| 2 and 3 | 3 | 5.850 ms | 2.494 ms | 80 % | 5.840 ms |
| 4 | 2 | 4.680 ms | 3.664 ms | 64 % | 4.670 ms |
| 5 | 1 | 3.773 ms | 4.570 ms | 52 % | 3.763 ms |
| 6 | min | 3.123 ms | 5.221 ms | 43 % | 3.113 ms |

The names 3, 2 and 1 are assumed; the order is from the person who recorded it. Recordings 2 and 3 are the same setting. Within a recording the
open time varies by a few µs. Longer closed times leave the last picture more time to fade, so a darker setting may show less ghosting; that has not
been compared. At 24p, max is 9.113 ms open, and the codes start 12 to 15 µs after the 3D SYNC port's edges: see
[the edges are the lens times](hw40es-3d-sync-port.md#the-edges-are-the-lens-times).

Recordings: [captures/2026-12-30-hw40es-ir](captures/2026-12-30-hw40es-ir), made and read with the
[infrared grabber](../firmware/ir_capture_mpy). Same file format as the [SYNC recordings](hw40es-3d-sync-port.md#the-3d-sync-signal). In most of them the light
was so strong that pulses 1 to 3 and 4 to 5 of a code ran together; the time between the two rising edges, gap + 100 µs, still tells which code it is.

The HW40ES sync port runs at one cycle per 16.68 ms (59.94 Hz) with 60 Hz content, see
[hw40es-3d-sync-port.md](hw40es-3d-sync-port.md). If the panel shows L L R R at 240 Hz, that is one
left+right pair per cycle, not the 8.33 ms (120 Hz) first assumed here.

## Bluetooth 3D Synchronization Profile (3DSP)

- Spec: [3DSP 1.0.3](https://www.bluetooth.com/specifications/specs/3d-synchronization-profile-1-0-3), Appendix 12 "Reference Protocol" (used by the 2011–12 Full HD 3D Glasses Initiative glasses).
- Uses Bluetooth Classic (BR/EDR) **Connectionless Slave Broadcast (CSB)** and the **Synchronization Train**, Bluetooth 4.1 features.
- Reference code: BlueZ [`tools/3dsp.c`](https://github.com/bluez/bluez/blob/master/tools/3dsp.c) (display and glasses side).

### Association

1. Glasses inquire (LAP 0x9E8B33). The display answers with class of device `0x08043C` (BlueZ) / `0x00043C` (MiSTer) and an EIR record with 3D information.
2. Glasses page the display once and abort. The display runs the synchronization train (3 DM3 packets on 2402/2426/2480 MHz every 80 ms). It carries the clock, AFH map, next beacon instant and interval.
3. Glasses follow the CSB beacon: LT_ADDR 1, DM1, 17-byte payload, every 80 ms.

### Beacon payload (17 bytes, little endian)

| Bytes | Field |
|---|---|
| 0–3 | Bluetooth clock at the frame sync rising edge. The profile says 28 bits of 312.5 µs ticks; with an ESP32 the glasses need 625 µs slots, see below |
| 4–5 | clock phase, µs (0–312) |
| 6–7 | left open offset, µs from sync (`0xFFFF` = 2D, both lenses open) |
| 8–9 | left close offset |
| 10–11 | right open offset |
| 12–13 | right close offset |
| 14–15 | frame sync period, µs (left+right pair) |
| 16 | period fraction, 1/256 µs |

HCI commands: `Write_Class_of_Device`, `Write_Extended_Inquiry_Response`, `Write_Scan_Enable`,
`Write_Sync_Train_Parameters`, `Set_Reserved_LT_ADDR`, `Set_Connectionless_Slave_Broadcast`,
`Set_Connectionless_Slave_Broadcast_Data`, `Start_Synchronization_Train`, `Read_Clock`.

### Lessons from MiSTer-3D-Shutter-Glasses (`docs/PROTOCOL_NOTES.md`)

- Glasses **free-run** on the announced period. The period must match the real source to a few ppm, otherwise the picture rolls between correct and swapped eyes.
- Pair periods above ~32.7 ms fail (not an issue at 16.68 ms).
- ESP32 `Read_Clock` returns 625 µs units, not 312.5 µs.
- Upstream announces a sync instant that lags real time by whole periods (`slag=0.5`), otherwise the right lens misbehaves.
- Disabling CSB while running asserts the ESP32 controller: reset instead.
- Sync train timeout: 1 hour works, the spec maximum does not.

### The clock field: 625 µs slots

Found here on 2026-12-26 with SSG-5100GB glasses and an ESP32. It explains the `slag=0.5` trick above.

- The profile describes the beacon's clock field in 312.5 µs ticks. The glasses behave as if it counts **625 µs slots**, the
  same unit as the ESP32's `Read_Clock`.
- Filled in ticks, the field grows twice as fast as the glasses expect. A recent instant left both lenses black.
- The half-speed lag makes the field grow at the slot rate, so the lenses run. But the phase it lands on is arbitrary: it was
  different after every interruption of the signal, so the eyes were right, inverted or ghosted at random.
- Filled in slots, no lag is needed. The lens phase was right after every restart and interruption, and the glasses followed a new
  instant while connected.

This is inferred from what the glasses did, seen by eye and with the LED test in [test-plan.md](test-plan.md). Whether it is the glasses or
the ESP32's controller that counts in slots is not known.

## Controllers that do / don't do CSB

| Controller | Result |
|---|---|
| Original ESP32 (ESP32-D0WD, WROOM), stock ESP-IDF controller via VHCI | **works** (MiSTer project) |
| Raspberry Pi Zero W v1.1 (CYW43438) | works ([pi-bt3dsp-firmware](https://github.com/allolive/pi-bt3dsp-firmware), non-commercial licence) |
| Realtek RTL8761 USB dongles | sends empty beacons, no good |
| Broadcom BCM20702B0 (Dynex/Insignia 19ff:0239) | CSB present but buggy |
| ESP32-C3/S3/C6, Nordic nRF | no Bluetooth Classic |

## Other references

- [ESP-SDR](https://github.com/ESPARGOS/esp-sdr): ESP32 as receive-only SDR. Not useful for TX.
- [Tarlogic, Liberating Bluetooth on the ESP32 (39C3)](https://www.tarlogic.com/blog/liberating-bluetooth-on-the-esp32/): ESP32 Bluetooth baseband register docs. Not needed now that the stock controller works.
- [linux-bluetooth 3dsp thread](https://lore.kernel.org/all/CAK7gL6Km8K2rffaRP4Lizmk3vz9t1=cHmZdK=tGrTeoQ=aGNig@mail.gmail.com/T/)
