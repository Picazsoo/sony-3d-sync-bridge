# Hardware

Cheapest setup, about €25–35 in total.

## Buy

| Item | Approx. price | Why |
|---|---|---|
| Digital multimeter (UNI-T UT33 / UT89 class) | €15–25 | find 12 V/GND, check pin levels |
| RJ-45 screw-terminal breakout | €2–4 | access the 3D SYNC pins with a normal LAN cable |
| Dupont jumper wires, 1 kΩ and 10 kΩ resistors | €3 | wiring |
| *Optional:* 24 MHz 8-channel USB logic analyzer + PulseView | €6–10 | see the waveform directly |

## Already have

- **ESP32-WROOM** (original ESP32): the bridge itself, and a pulse-timing analyzer (`firmware/sync_capture`).
- **Raspberry Pi**: host for PlatformIO and `bt3dd.py` during the glasses test.
- **Samsung SSG-5100GB** glasses: first test target (same generation as the proven SSG-4100GB).
- **Sony TDG-BT500A** glasses: second test target (untested with any DIY emitter so far).

Not suitable: ESP32-C3/S3/C6 (no Bluetooth Classic), Realtek RTL8761 dongles (empty beacons).
