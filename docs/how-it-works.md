# How it works

A 3D projector shows one picture for the left eye, then one for the right, about 120 pictures a second in all. The glasses have to darken one lens at a time in the same
rhythm. The VPL-HW40ES tells its glasses that rhythm by infrared. **The bridge picks up the same rhythm and passes it on by Bluetooth.**

Everything in the pictures below was measured on a VPL-HW40ES. More detail: [the port](hw40es-3d-sync-port.md), [the protocols](protocols.md), [how to build it](build-guide.md).

## Two ways to get the timing

The projector sends its timing to one place at a time: the 3D SYNC port or its own infrared LEDs. Pin 3 of the port, **DET**, decides. Pulled low, it means "an
external emitter is attached". A resistor on the bridge does that as soon as the cable is plugged in.

![Cable mode: the projector sends a square wave through the 3D SYNC port to the bridge, which sends Bluetooth. Infrared mode: the projector lights its own LEDs, seen by infrared glasses and by the bridge's photodiode](images/how-modes.svg)

| | Cable mode | Infrared mode |
|---|---|---|
| Network cable | plugged in | unplugged |
| DET, pin 3 | low, 0.5 V | open, 3.2 V |
| Timing reaches the bridge | over the cable | through the photodiode |
| Bluetooth glasses | work | work, with the photodiode |
| Infrared glasses | no signal from the projector | work |

You choose the mode by plugging the network cable in or out. Changing it with the cable left in is being tried in the [mode-switch branch](https://github.com/Picazsoo/sony-3d-sync-bridge/tree/mode-switch).

## The two signals side by side

![The square wave on the cable, the four infrared codes and the times when each lens is open, over one and a third cycles](images/how-signals.svg)

Both signals say the same thing in different ways.

- **The cable carries a plain square wave.** One cycle is one pair of pictures. The rising edge starts it, and the line stays high for as long as a lens may be open. Nothing on the wire
  marks the right eye: its turn comes half a cycle later.
- **Infrared carries four short codes per cycle**: open left, close left, open right, close right. The first two come 12 and 23 µs after the edges of the square wave.
- **Bluetooth glasses are asked to open 1.36 ms later** than infrared ones. That is the setting that looked right with real glasses, not something the projector sends.

The recordings show when the codes come, not which eye they mean. That comes from [a published paper](protocols.md#sony-ir-3d-sync-tdg-pj1--tdg-br100-era).

### The 3D SYNC port

| Pin | Name | What it does |
|:---:|---|---|
| **1, 2** | 12 V | **12.9 V** for Sony's own emitter, switched on while DET is low. ⛔ The bridge never uses it |
| 3 | DET | open = projector's own infrared, pulled to ground through about 200 Ω = port |
| 4 | SYNC | the square wave, 0 to 3.3 V |
| 5 | | not connected |
| 6 | | emitter strength, not used |
| 7, 8 | GND | ground |

The speed follows the film. At the brightest setting the line is high for the same share of the cycle, 43.6 %:

| Content | Cycles per second | One cycle | High |
|---|---|---|---|
| 60 Hz, such as a TV box | 59.94 | 16.68 ms | 7.27 ms |
| 3D Blu-ray, 24 frames per second | 47.95 | 20.85 ms | 9.10 ms |

A Blu-ray's cycle is that short because each film frame is shown twice to each eye.

### The infrared codes

![The four infrared codes: five flashes each, with a gap of 220, 140, 380 or 300 microseconds after the third](images/how-ir-codes.svg)

Every code is three flashes, a gap and two flashes. **Only the length of the gap differs.** There is no 38 kHz carrier as in a TV remote, so the usual remote-control receivers do not suit it; a bare
BPW34 photodiode does. Strong light can smear neighbouring flashes into one. The bridge therefore also accepts codes that arrive as two long flashes, because the time between their starts still gives the gap away.

### Bri'ness

The projector's **3D Glasses Bri'ness** menu changes one thing: how long each lens stays open. The bridge reads that from the signal, so the Bluetooth glasses follow the menu.

![High time at the five Bri'ness settings, from 7.27 ms at max to 3.11 ms at min](images/how-brightness.svg)

The lens is open for the high time plus 0.01 ms. The rising edge moves as well, so the bridge has to notice the jump and follow it. The names 3, 2 and 1 are ours.

## What the bridge does with it

1. **Measure.** The ESP32 notes the time of every rising edge, or works it out from the infrared codes. Single edges wobble by a few µs.
2. **Smooth.** It lays a straight line through the last 512 cycles, about 8.5 seconds. That gives the length of a cycle to better than one part in a million. The first second is enough to start.
3. **Announce.** Every 80 ms it broadcasts one short Bluetooth message: when a cycle starts, when each lens opens and closes, and how long a cycle is.
4. **The glasses run by themselves.** They follow that schedule until the next message, so a lost one does no harm. They never answer, so any number of them can listen.

![The 17 byte message: clock, phase, four lens times and the period](images/how-beacon.svg)

*The numbers are from the bridge's own test signal at 60 Hz. The lens times count from the instant given by clock and phase, which the bridge picks itself, not from the projector's edge.*

The message format is the Bluetooth SIG's [3D Synchronization Profile](protocols.md#bluetooth-3d-synchronization-profile-3dsp), used by "Full HD 3D" glasses. It needs Bluetooth Classic, which is why only the
[original ESP32](build-guide.md#1-choose-the-esp32-board) will do.

### When the signal stops

| What happens | What the bridge does |
|---|---|
| Cable signal gone | goes on for half a second, then opens both lenses |
| Photodiode covered, or 3D ends in infrared mode | goes on for 5 seconds, then opens both lenses |
| Cable unplugged, or plugged in again, with the photodiode in place | keeps the old rhythm until the new signal is locked. Tested on a PC only |
| No 3D for 5 minutes | stops Bluetooth, so that the glasses can switch themselves off |

In [2D mode](build-guide.md#2d-mode) both lenses get the times of the same eye.

## Where the pictures come from

[make_signals.py](images/make_signals.py) draws the signal picture and the codes from [recordings](captures/2026-12-30-hw40es-ir-offset) in which an ESP32 switched DET back and forth, so that the cable and the infrared were timed by the
same clock. The signals are number 001, 60 Hz. The codes are number 007, a 24p film, where the light was weak enough to keep the flashes apart. The Bri'ness bars use the table in
[the port's description](hw40es-3d-sync-port.md#the-3d-sync-signal).
