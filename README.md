# Sony VPL-HW40ES to Bluetooth 3D glasses bridge

An ESP32 that lets Bluetooth 3D glasses work with the Sony VPL-HW40ES projector, which only drives infrared ones.

**It works:** 3D Blu-rays play with Samsung SSG-5100GB glasses, tested with two pairs on 26 December 2026. The glasses
sync quickly and stay in step across restarts. Still to be looked at: the final left/right setting.

```
HW40ES 3D SYNC port (RJ-45, pin 4)  ──►  ESP32-WROOM  ──►  Bluetooth 3D broadcast  ──►  any number of glasses
```

**Start with the [build guide](docs/build-guide.md):** parts, wiring, programming, use and how it works.
Pins 1 and 2 of the port carry 12.9 V, so read the wiring section before connecting anything.

## Status

| Step | State |
|---|---|
| Glasses driven by the ESP32 alone | works (SSG-5100GB) |
| Projector sync port | pinout, voltages and 60 Hz waveform measured |
| Bridge | works with a 3D Blu-ray, timing stable across restarts |
| Left/right order | was inside out every time; exchanged on the board, to be confirmed at the projector |
| Two pairs at the same moment, a whole film, Sony TDG-BT500A | not confirmed yet |
| Infrared output for the Sony IR glasses | not started, undecided. More Bluetooth glasses may replace them |

## What is where

- `docs/build-guide.md` the write-up
- `docs/hw40es-3d-sync-port.md` the projector port: pinout, voltages, waveform
- `docs/protocols.md` Bluetooth 3D and Sony infrared protocols
- `docs/test-plan.md` tests and their results
- `docs/hardware.md` parts, and which glasses should work
- `hardware/bridge-pcb/` a factory-made board for the bridge, designed but not built yet
- `docs/captures/` recordings of the projector's sync signal
- `firmware/bridge/` the bridge (PlatformIO). `run_host_test.sh` tests its timing on Linux or WSL
- `firmware/sync_capture_mpy/` MicroPython recorder for the sync pin, and the PC tool that analyses it
- `firmware/sync_capture/` an earlier recorder, never compiled or used
- `tools/glasses_test/` visible test patterns for glasses, without the projector
