# Hardware

The parts for the bridge are in the [build guide](build-guide.md#parts).

## ESP32

Ours is a D1 mini style board with an ESP32-D0WD-V3, 4 MB flash and a CH9102 USB chip. Any board with the original
ESP32 should do. Not suitable: ESP32-C3/S3/C6 (no Bluetooth Classic) and Realtek RTL8761 dongles (empty beacons).

## Glasses

They must be Bluetooth glasses of the "Full HD 3D" standard, from about 2011-12 or later.

| Glasses | State |
|---|---|
| Samsung SSG-5100GB | **works** with the bridge |
| Samsung SSG-4100GB | works with the upstream ESP32 project, not tried here |
| Sony TDG-BT500A | owned, not tried yet |
| Panasonic TY-ER3D4 | [forum users](https://www.avsforum.com/threads/rf-bluetooth-3d-glasses-compatibility-thread.1414831/page-3) report it is interchangeable with the SSG-4100GB |
| Epson ELPGS03 | should use the same standard, not verified |
| Unbranded "Bluetooth RF" glasses that list the models above | seller claims only |

These will not work: DLP-Link glasses, infrared glasses, and RF glasses from Optoma, Monster Vision or Bit Cauldron
(a different radio system).
