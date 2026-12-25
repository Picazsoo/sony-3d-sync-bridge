# Sony VPL-HW40ES IR to Bluetooth 3D glasses bridge

Goal: let Bluetooth 3D glasses (Samsung SSG-5100GB, Sony TDG-BT500A) work with the
Sony VPL-HW40ES projector, which only drives IR glasses (TDG-PJ1).

## Plan

```
HW40ES 3D SYNC port (RJ-45, pin 4, 3.3 V)  ──►  ESP32-WROOM  ──►  Bluetooth 3DSP broadcast  ──►  glasses
                                                 (decode sync,      (connectionless slave
                                                  lock to 60 Hz)     broadcast + sync train)
```

The stock ESP32 (original, not C3/S3/C6) Bluetooth controller supports the
Bluetooth 3D Synchronization Profile's connectionless slave broadcast. This is
proven by [MiSTer-3D-Shutter-Glasses](https://github.com/retrorepair/MiSTer-3D-Shutter-Glasses)
with Samsung SSG-4100GB glasses.

## Status

| Step | State |
|---|---|
| Protocol research (Sony IR, Bluetooth 3DSP) | done, see [docs/protocols.md](docs/protocols.md) |
| 3D SYNC RJ-45 pinout | found in service manual, see [docs/hw40es-3d-sync-port.md](docs/hw40es-3d-sync-port.md) |
| Shopping list | [docs/hardware.md](docs/hardware.md) |
| Glasses test (ESP32, no projector) | SSG-5100GB **works** at 32 Hz and 120 Hz (2026-12-25), TDG-BT500A to do, see [docs/test-plan.md](docs/test-plan.md) |
| Measure the sync signal on pin 4 | **done** for 60 Hz content: plain 59.94 Hz square wave, see [docs/hw40es-3d-sync-port.md](docs/hw40es-3d-sync-port.md). 24p waveform not recorded, but the bridge follows a 3D Blu-ray |
| Bridge firmware (sync in, 3DSP out, one ESP32) | **works** with the HW40ES and SSG-5100GB on a 3D Blu-ray (2026-12-26), see [firmware/bridge](firmware/bridge) |

## Repository layout

- `docs/` research notes, pinout, hardware list, test plan
- `docs/images/` schematic crops from the VPL-HW40ES service manual (page 124)
- `firmware/bridge/` PlatformIO project: the bridge itself. `run_host_test.sh` tests its timing logic on Linux/WSL
- `firmware/sync_capture_mpy/` MicroPython capture program for the sync pin, runs standalone, plus the PC tool that analyses it
- `firmware/sync_capture/` older, never compiled PlatformIO project: ESP32 as a pulse-timing logic analyzer for the sync pin
