# Sony 3D sync bridge

A cheap ESP32 board that lets **Bluetooth 3D glasses** work with the **Sony VPL-HW40ES** projector, which on its own only
drives infrared ones. It plugs into the projector's 3D SYNC port. The projector is not modified.

Other Sony projectors with an RJ45 3D SYNC port may work the same way, but only the HW40ES has been measured and tested. On another
model, do the [multimeter checks](docs/build-guide.md#check-before-connecting-the-esp32) before you connect an ESP32.

```
HW40ES 3D SYNC port (RJ45, pin 4)  ──►  ESP32  ──►  Bluetooth 3D broadcast  ──►  any number of glasses
```

**It works:** 3D Blu-rays play with Samsung SSG-5100GB glasses. They sync quickly and stay in step across restarts.

**To build one, follow the [build guide](docs/build-guide.md):** two resistors, a network cable and an ESP32 board.

> [!WARNING]
> The 3D SYNC port looks like a network socket but is not one. **Pins 1 and 2 carry about 12.9 V**, which destroys an
> ESP32. Read the wiring section before you connect anything, and never plug network equipment into this port.

## Which ESP32

Any board with the **original ESP32** chip, such as an ESP32-DevKitC, a "DevKit V1" or a D1 mini ESP32. The ESP32-S2, S3, C3,
C6 and the other newer chips have no Bluetooth Classic and **cannot work**. See [choosing a board](docs/build-guide.md#1-choose-the-esp32-board).

## Status

| Part | State |
|---|---|
| Bluetooth glasses with a 3D Blu-ray | works. Tested with two pairs of SSG-5100GB on one D1 mini style ESP32 board (ESP32-D0WD-V3) |
| Projector sync port | pinout, voltages and waveform measured on one HW40ES |
| Left/right order | was inside out every time, so the default was exchanged. The new default has not been looked at on the projector yet; one touch of a wire swaps it |
| Watchdog that restarts a hung board | compiles, not tried on a board yet |
| Two pairs at the same moment, a whole film, other glasses, other projectors | not confirmed |
| Wi-Fi tuning page | written, not tried |
| [Factory-made board](hardware/bridge-pcb) | designed, **not built or tested** |
| Infrared output for Sony's own glasses | no firmware for it |

## What is where

- `docs/build-guide.md` how to build, program and use it, and how it works
- `docs/hw40es-3d-sync-port.md` the projector port: pinout, voltages, waveform
- `docs/protocols.md` Bluetooth 3D and Sony infrared protocols
- `docs/hardware.md` which glasses should work
- `docs/test-plan.md` tests and their results
- `docs/captures/` recordings of the projector's sync signal
- `firmware/bridge/` the bridge (PlatformIO). `run_host_test.sh` tests its timing on Linux or WSL
- `firmware/sync_capture_mpy/` MicroPython recorder for the sync pin, and the PC tool that analyses it
- `firmware/sync_capture/` an earlier recorder, never compiled or used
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
- the Sony infrared code table in `docs/protocols.md`, from its `emitter/rp2040`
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
