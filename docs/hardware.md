# Hardware

The parts for the bridge are in the [build guide](build-guide.md#2-parts).

## ESP32

Any board with the original ESP32: see [choosing a board](build-guide.md#1-choose-the-esp32-board). Ours is a D1 mini style board with an
ESP32-D0WD-V3, 4 MB flash and a CH9102 USB chip. Realtek RTL8761 Bluetooth dongles do not work either: upstream found that they send empty beacons.

## Glasses

They must be Bluetooth glasses of the "Full HD 3D" standard, from about 2011-12 or later.

| Glasses | State |
|---|---|
| Samsung SSG-5100GB | **works** with the bridge, two pairs tried. The safe choice for more |
| Samsung SSG-4100GB | works with the upstream ESP32 project, not tried here |
| Sony TDG-BT500A | owned, not tried yet |
| Sony TDG-BT400A | **works** with the bridge, tried on 2026-12-30. Shares [a manual](https://www.sony.com/electronics/support/res/manuals/4588/45887731M.pdf) with the BT500A |
| Samsung SSG-3100GB | better avoided: a 2011 model that [sellers list](https://www.amazon.com/Samsung-SSG-3100GB-Active-Glasses-Compatible/dp/B004PYEBY8) for 2011 Samsung TVs only, probably an older signal |
| Panasonic TY-ER3D4 | [forum users](https://www.avsforum.com/threads/rf-bluetooth-3d-glasses-compatibility-thread.1414831/page-3) report it is interchangeable with the SSG-4100GB |
| Epson ELPGS03 | should use the same standard, not verified |
| Unbranded "Bluetooth RF" glasses that list the models above | seller claims only |

These will not work: DLP-Link glasses, infrared glasses (Sony TDG-BR250 and TDG-PJ1 among them), and RF glasses from Optoma, Monster Vision or Bit Cauldron
(a different radio system).

Prices seen in December 2026: SSG-5100GB about $42 for four on eBay, before shipping; TDG-BT400A about $20-25 a pair.
Buy one pair first of any model that is not marked as working.
