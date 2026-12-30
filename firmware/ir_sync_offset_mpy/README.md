# Infrared against 3D SYNC

Measures how long after the 3D SYNC port's rising edge the projector's **own infrared** opens the lenses. The bridge needs that number for its
infrared output (`ir shift`). **Used on a VPL-HW40ES on 2026-12-30:** 12 µs at 60 Hz and 15 µs at 24p, see
[the results](../../docs/hw40es-3d-sync-port.md#the-edges-are-the-lens-times).

The projector sends its 3D signal either to the port or to its built-in infrared, depending on pin 3 (DET): pulled low = port, open = infrared.
So the ESP32 switches pin 3 itself while a film keeps playing, records both in turn on one clock, and the PC works out where the cable's pulses
would have been during the infrared parts. The film must not be paused or skipped meanwhile.

## Wiring

| From | To |
|---|---|
| RJ45 pin 4 (SYNC) | **1 kΩ**, then **GPIO27**, as for the bridge |
| RJ45 pins 7 and 8 | **GND**, as for the bridge |
| RJ45 pin 3 (DET) | **200 Ω**, then **GPIO4** instead of GND |
| BPW34 cathode | **3V3** |
| BPW34 anode | **GPIO25**, and **10 kΩ** to **GND** |
| RJ45 pins 1 and 2 (12.9 V) | nothing, insulated |

GPIO4 is only pulled low or let go, never driven high. Pin 3 rests at 3.2 V. The recorder switches GPIO33 in the same way, so the 200 Ω may go there instead.

**Put the 200 Ω back to GND before the bridge firmware goes back on.** The bridge needs pin 3 low all the time, and uses GPIO4 to swap the eyes.

## Use

1. `python offset_tool.py COM3 install`. This needs MicroPython, which replaces the bridge firmware; back up the board first.
2. Power the ESP32 from a USB charger, plug the cable into the projector and play something in 3D.
3. Hold the photodiode close to the projector's infrared window and follow the LED:

   | LED | Meaning |
   |---|---|
   | slow blink, about once a second | no 3D signal on the cable |
   | fast flicker | cable is fine, no infrared: aim the photodiode |
   | steady | recording, about a minute and a half. Keep everything still |
   | even blink, one second on and one off | finished |

   If the signal breaks off, it starts again by itself.
   Holding the photodiode still by hand is hard: rest it on something. A recording that breaks off is not lost, because switches from several
   recordings of the same signal are combined.
4. Press EN/RST for another recording.
5. `python offset_tool.py COM3 fetch DIR` copies and analyses them.

The last line is the `ir shift` to use. If the timing jumped, the cycle changed or the switches disagree, it says `NO RESULT` and why.
A shift that affects only the infrared while it is switched on, the same every time, could not be noticed. `python test_offset_tool.py` checks the analysis.
