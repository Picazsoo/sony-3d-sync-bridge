# Infrared grabber

Records the infrared signal that a Sony projector sends to its 3D glasses, with an ESP32 and a photodiode, and works out when each lens
opens and closes. It only listens: nothing is connected to the projector. **Used on a VPL-HW40ES on
2026-12-30**, see [the results](../../docs/protocols.md#measured-on-the-hw40es).

## Wiring

| From | To |
|---|---|
| BPW34 **cathode** | ESP32 **3V3** |
| BPW34 **anode** | **GPIO27** and **GPIO32** (one wire each), and **10 kΩ** to **GND** |
| only for the self-test: **GPIO26** | three **470 Ω** in parallel, then the **anode** of an SFH4550. Cathode to **GND** |

To find the anode, set a multimeter to diode test: it shows about 0.5 to 0.7 V when the **red** probe is on the anode and the black one on the cathode.
The other way round shows nothing. Shade the photodiode while you do this.

Check the SFH4550 the same way (it shows a higher voltage, above 1 V). On ours the **short** leg is the anode, the opposite of the usual rule for LEDs.
One 470 Ω alone was too weak: the photodiode reached about 0.85 V, against 3.3 V with three in parallel.

GPIO27 records the pulses. GPIO32 is the same signal as a voltage, for aiming. Leave the 3D SYNC cable off GPIO27 while you use the photodiode.

If the signal is too weak even close up, use 100 kΩ (or several 10 kΩ in series) instead of 10 kΩ and darken the room: it gives more
signal, but room light then counts for more too.

## Prepare

1. Put [MicroPython](https://micropython.org/download/ESP32_GENERIC/) on the ESP32. This erases the bridge firmware; flash that again afterwards.
2. `pip install pyserial`, then `python ir_tool.py COM3 install`
3. Point the SFH4550 straight at the photodiode, 1 to 2 cm apart: `python ir_tool.py COM3 selftest`. It must say `PASSED`.

## Record

1. **Unplug the 3D SYNC cable from the projector**, otherwise its built-in infrared is off. Play something in 3D.
2. Power the ESP32 from a USB charger and hold the photodiode close to the projector's infrared window. The front camera of a phone often shows the
   window flickering. The LED on GPIO2 tells you how it goes:

   | LED | Meaning |
   |---|---|
   | short blink about once a second | no pulses: aim elsewhere |
   | fast flicker | pulses, but too weak: move closer |
   | steady | recording |
   | even blink, one second on and one off | finished, three captures saved |

3. In the projector's menu go to the next **3D Glasses Bri'ness** level, press **EN/RST** on the board, and record again.

## Read it out

```
python ir_tool.py COM3 fetch captures max 3 2 1 min
```

The words after the folder name label the recordings in the order you made them. The last table has one line per recording: the time each
lens is open, the time from one lens to the other, and the time both are dark. `python test_ir_tool.py` checks the analysis itself.
