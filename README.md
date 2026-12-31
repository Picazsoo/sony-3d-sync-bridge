# Sony 3D sync bridge

**Watch 3D on a Sony VPL-HW40ES projector with Bluetooth 3D glasses.** The projector itself only drives infrared ones. The projector is not modified.

![Wiring: pin 4 of the network cable goes through a 1 kΩ resistor to IO27 of the ESP32, pin 3 through 220 Ω to GND, pins 7 and 8 straight to GND. Pins 1 and 2 carry 12.9 V and stay unused](docs/images/simple-wiring.svg)

*Wiring picture, not the real pin positions. The colours are T568B: check your cable with a multimeter.*

- **Works with** Samsung SSG-5100GB and Sony TDG-BT400A glasses, tried with 3D Blu-rays.
- **Infrared glasses at the same time**, with an optional photodiode instead of the cable.
- **Follows the projector's 3D Glasses Bri'ness menu**, as infrared glasses do.
- **One button for both kinds of glasses**: with one more wire, a double press changes between the cable and the projector's own infrared. New, not yet tried at the projector.
- **2D mode** for anyone who does not want depth, while the film plays in 3D.
- **Goes to sleep** after 5 minutes without 3D, so that the glasses can switch off. Not yet confirmed with glasses.

## What you need

- an ESP32 board ([which one](#which-esp32))
- two resistors: 1 kΩ, and 200 or 220 Ω
- an old network cable with one plug cut off
- a breadboard or a small perfboard, and a USB charger

Then wire it, program the ESP32 over USB, plug the cable into the projector and start 3D.

**➡️ [Build guide](docs/build-guide.md)**, from the parts to the first film  
**➡️ [Perfboard version](docs/perfboard.md)**, hole by hole  
**➡️ [How it works](docs/how-it-works.md)**, with pictures of both signals

> [!WARNING]
> The 3D SYNC port looks like a network socket but is not one. **Pins 1 and 2 carry about 12.9 V**, which destroys an
> ESP32. Read the wiring section before you connect anything, and never plug network equipment into this port.

## The real thing

<img src="docs/images/bridge-photo-labels.jpg" width="640" alt="Photo of the finished bridge with labels: 3D SYNC cable to the projector, ESP32 with USB power, resistors, an optional push button and an optional infrared photodiode">

*The finished bridge. Yellow labels mark optional parts. [A labelled close-up of the board](docs/perfboard.md) is on the perfboard page.*

<img src="hardware/perfboard-box/box-closed.png" width="480" alt="Drawing of the closed box: 3D glasses on the lid, with air slots in the left lens and a red button in the right one">

*A [3D-printed box](hardware/perfboard-box) for it, with the files to print.*

<img src="docs/images/board-simplest.png" width="640" alt="Drawing of the simplest board: an ESP32, two resistors and a cut network cable">

*Without the optional parts it is even less: the same layout as a drawing.*

## Three ways to build it

The same firmware for all, with no settings to change:

| Build | Parts besides the ESP32 board | Works with |
|---|---|---|
| **Cable only**, the main one | network cable, 1 kΩ and 200 Ω resistors | Bluetooth glasses |
| Photodiode only | BPW34 photodiode, 10 kΩ resistor, two wires | Bluetooth and infrared glasses together |
| Both | all of the above | cable plugged in: Bluetooth. Unplugged: both kinds. The bridge changes over by itself |

The photodiode sits at the projector's infrared window, see [the optional part of the build guide](docs/build-guide.md#optional-a-photodiode-instead-of-the-cable-or-next-to-it).

## Which projectors

**Only the VPL-HW40ES has been measured and tested.** The others are listed because Sony's specifications or manuals, or an accessory
maker, show the same kind of port. Except for the HW30ES, the pinout has not been compared, and none of their signals has been measured.

The VPL-HW30ES, HW35ES, HW50ES, HW55ES, HW58ES, VW95ES, VW1000ES, VW1100ES and GT100 should work too. Models from the HW45ES on mostly drive Bluetooth glasses themselves.

<details>
<summary><b>All models, with sources</b></summary>

| Projector | RJ45 3D sync port | Expectation |
|---|---|---|
| **VPL-HW40ES** | yes | **works** |
| VPL-HW30ES, HW30AES | [yes](https://www.sony.co.uk/electronics/support/projectors-vpl-series/vpl-hw30es/specifications) | should work: by its service manual the [port circuit is the same](docs/hw40es-3d-sync-port.md#compared-with-the-vpl-hw30es). It has no built-in emitter, so 3D always needs an external one |
| VPL-HW35ES | yes: [a 3D sync port](https://www.sony.jp/video-projector/products/archive/VPL-HW35ES/spec.html). Sony doesn't name the connector, but the emitter it takes plugs into RJ45 on the other models | should work: takes [the same TMR-PJ2 emitter](https://www.sony.jp/video-projector/products/archive/VPL-HW35ES/compatible.html) |
| VPL-HW50ES | [yes](https://www.sony.co.uk/electronics/support/projectors-vpl-series/vpl-hw50es/specifications) | should work: takes the same Sony TMR-PJ2 emitter as the HW40ES |
| VPL-HW55ES | [yes](https://pro.sony/s3/cms-static-content/file/24/1237492923024.pdf) | should work, same emitter |
| VPL-HW58ES (China) | [yes](https://www.av269.com/2014/0924/443.shtml), RJ45, according to a Chinese dealer's spec sheet | should work: a sister model of the HW55ES with the same kind of built-in infrared emitter |
| VPL-VW95ES | [yes](https://www.sony.co.uk/electronics/support/televisions-projectors-projectors/vpl-vw95es/specifications) | should work, [same emitter](https://www.sony.jp/video-projector/products/TMR-PJ2/compatible.html) |
| VPL-VW1000ES | [yes](https://www.sony.co.uk/electronics/support/televisions-projectors-projectors/vpl-vw1000es/specifications) | should work, [same emitter](https://www.sony.jp/video-projector/products/TMR-PJ2/compatible.html) |
| VPL-VW1100ES | yes: [a 3D SYNC port](https://www.projectorcentral.com/pdf/projector_manual_7843.pdf), RJ45 going by a [third-party cable](https://www.hi-shock.de/en/rj45/3-pin-cable-for-sony-hw40-hw55-vw1100) | should work: same emitter and the same "3D SYNC Output" menu |
| VPL-GT100 | [yes](https://pdf.myprojectorlamps.com/projector-manuals/pdf/SONY/VPL-GT100.pdf) | should work, [same emitter](https://www.sony.jp/video-projector/products/TMR-PJ2/compatible.html) |
| VPL-HW45ES, HW65ES, VW300ES and most later models | not needed | **no bridge needed**: they drive Bluetooth glasses such as the Sony TDG-BT500A themselves. See [Sony's list](https://www.sony.com/electronics/support/articles/00276204) |
| VPL-XW6000ES, XW7000ES | no, a 3.5 mm "3D SYNC OUT" jack | may work with other wiring: the leaflet of Hi-Shock's 3D RF Pro emitter lists cables for these and for the HW40ES, so the sync signal is probably similar. A home-made cable for that emitter uses a mono plug, apparently with sync on the tip and ground on the sleeve. Whether the signal is 3.3 V or 5 V is unknown, so measure first |

</details>

The bridge is for Sony projectors that only drive infrared glasses (TDG-PJ1 in Sony's list).

On an untested model, do the [multimeter checks](docs/build-guide.md#check-before-connecting-the-esp32) before you connect an ESP32, and stop
if a reading differs. The lens timing or eye order may also need adjusting. If you try one, please open an issue and say how it went.

## Which ESP32

Any board with the **original ESP32** chip, such as an ESP32-DevKitC, a "DevKit V1" or a D1 mini ESP32. The ESP32-S2, S3, C3,
C6 and the other newer chips have no Bluetooth Classic and **cannot work**. See [choosing a board](docs/build-guide.md#1-choose-the-esp32-board).

## What it costs

The breadboard version is the cheapest way to add an emitter. Prices are from December 2026 and do not include glasses.

| Option | Price | Glasses it needs |
|---|---|---|
| This bridge on a breadboard: ESP32 board, two resistors, breadboard, jumper wires, an old network cable | about €10-20, an estimate | Bluetooth "Full HD 3D", such as the Samsung SSG-5100GB or Sony TDG-BT400A |
| Hi-Shock 3D-RF PRO emitter with its Sony RJ45 cable | [€49.90](https://www.hi-shock.de/en/rf-emitter-for-jvc/sony-projectors) plus shipping at the maker, more at some shops | Hi-Shock's own RF glasses |
| Sony TMR-PJ2 | [no longer sold](https://www.bhphotovideo.com/c/product/979917-REG/sony_tmr_pj2_3d_sync_transmitter.html) at B&H, so probably second-hand | infrared, such as the Sony TDG-PJ1 |

The HW40ES already has an infrared emitter built in, so the TMR-PJ2 is only worth it there if the built-in one does not reach your seats.
Count the glasses too: they can cost more than the emitter. See [which glasses should work](docs/hardware.md#glasses).

## Status

| Part | State |
|---|---|
| Bluetooth glasses with a 3D Blu-ray | works. Tested with Samsung SSG-5100GB (two pairs) and Sony TDG-BT400A, on one D1 mini style ESP32 board (ESP32-D0WD-V3) |
| Following the projector's 3D Glasses Bri'ness menu | tried on the HW40ES on 2026-12-30 with about 30 minutes of a 3D Blu-ray, reported to work perfectly with no timing adjustment. `follow off` gives the earlier fixed 5 ms |
| Projector sync port | pinout, voltages and waveform measured on one HW40ES, at all five Bri'ness settings with 60 Hz content |
| Left/right order | was inside out every time, so the default was exchanged. The new default has not been looked at on the projector yet; one touch of a wire swaps it |
| Watchdog that restarts a hung board | compiles, not tried on a board yet |
| 2D mode: both eyes see the same picture while the film plays in 3D | works. Tried with real glasses on 2026-12-30, reported to work perfectly |
| Bluetooth off after 5 minutes without 3D, to save the glasses' batteries | goes silent and wakes on the ESP32, not tried with glasses |
| Two pairs at the same moment, a whole film, other glasses, other projectors | not confirmed |
| Wi-Fi tuning page | written, not tried |
| [Plug-in board](hardware/plug-in-board) for the D1 mini ESP32, parts soldered by hand | designed, **not built or tested** |
| [Factory-made board](hardware/bridge-pcb), with the photodiode on a break-away piece | designed, **not built or tested** |
| Photodiode at the projector's infrared window, no cable | works. Tried on the HW40ES on 2026-12-30: 3D on both pairs, Bluetooth and infrared, at the same time |
| Changing between cable and photodiode during a film, a remote control used during a film | tested on a PC only |
| Cable with the newest firmware, the one with the photodiode input | tested on a PC only; the cable results above are from the version before |
| Long photodiode leads | not measured. Up to about 2 m is a guess |
| Infrared output for Sony's own glasses, together with Bluetooth | worked at the projector on 2026-12-30, with a breadboard circuit. The range was too short, about 2 m with six LEDs. The photodiode makes it unnecessary |

## What is where

- `docs/build-guide.md` how to build, program and use it, and how it works
- `docs/perfboard.md` a simple soldered version, hole by hole
- `docs/hw40es-3d-sync-port.md` the projector port: pinout, voltages, waveform
- `docs/protocols.md` Bluetooth 3D and Sony infrared protocols
- `docs/hardware.md` which glasses should work
- `docs/test-plan.md` tests and their results
- `docs/captures/` recordings of the projector's sync signal
- `firmware/bridge/` the bridge (PlatformIO). `run_host_test.sh` tests its timing on Linux or WSL
- `firmware/sync_capture_mpy/` MicroPython recorder for the sync pin, and the PC tool that analyses it
- `firmware/ir_capture_mpy/` MicroPython recorder for the projector's own infrared signal, with a photodiode, and its PC tool
- `firmware/ir_sync_offset_mpy/` compares the projector's own infrared with the sync pin, to time the bridge's infrared output
- `firmware/sync_capture/` an earlier recorder, never compiled or used
- `hardware/perfboard-box/` a 3D-printable box for the perfboard
- `hardware/plug-in-board/` a bare board for the D1 mini ESP32, to solder by hand
- `hardware/bridge-pcb/` the factory-made board
- `tools/glasses_test/` visible test patterns for glasses, without the projector

## Credits

This project stands on **[MiSTer-3D-Shutter-Glasses](https://github.com/retrorepair/MiSTer-3D-Shutter-Glasses) by
[retrorepair](https://github.com/retrorepair)** (GPL-2.0-or-later), which drives Samsung Bluetooth glasses from a MiSTer
FPGA console. It showed that an ordinary ESP32 can act as a Bluetooth 3D display, and documented how real glasses behave.
From it come:

- the Bluetooth start-up sequence in `firmware/bridge/src/main.cpp`: the commands, their order and their parameters,
  rewritten in C++ from its `emitter/bt3dd.py`
- the ESP32 set-up for direct controller access, including the pinned platform version, from its `esp32/hci_bridge`
- the limits of the glasses and of the ESP32 controller that the firmware works around, from its `docs/PROTOCOL_NOTES.md`
- the first Sony infrared code table, from its `emitter/rp2040`. Recordings here showed that open and close are the other way round, see `docs/protocols.md`
- `bt3dd.py` itself, which the scripts in `tools/glasses_test/` load from a copy you download. It is not included here

New here are the measurements of the HW40ES port, the lock to the projector's signal, the bridge running on the ESP32 alone, the
[timing of the beacon](docs/protocols.md#the-clock-field-625-µs-slots) and the board.

Also used:

- the Bluetooth SIG's [3D Synchronization Profile](https://www.bluetooth.com/specifications/specs/3d-synchronization-profile-1-0-3/)
  and BlueZ's [`tools/3dsp.c`](https://github.com/bluez/bluez/blob/master/tools/3dsp.c) as references for the protocol
- Woods & Helliwell's 2012 paper on the cross-compatibility of shutter glasses (SPIE 8288), for the Sony infrared timing, linked in `docs/protocols.md`
- KiCad's symbol and footprint libraries, for the board

## Licence

[GPL-2.0-or-later](LICENSE), the same as MiSTer-3D-Shutter-Glasses. Copyright (C) 2026 Jachym Metlicka. The parts taken over from
MiSTer-3D-Shutter-Glasses, listed above, are copyright (C) 2026 retrorepair.

Not affiliated with Sony or Samsung. You build and connect this at your own risk.
