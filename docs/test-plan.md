# Tests and results

For building and using the bridge see the [build guide](build-guide.md).

## 1. Glasses test (no projector)

Proves the ESP32 + 3DSP chain with your glasses.

1. Clone [MiSTer-3D-Shutter-Glasses](https://github.com/retrorepair/MiSTer-3D-Shutter-Glasses).
2. Flash `esp32/hci_bridge` to the ESP32-WROOM: `pio run -t upload` in that folder.
3. Put the glasses in pairing mode, close to the board.
4. Run `python emitter/bt3dd.py beacon --dev <serial port> --rate 60 --seconds 120`
   (e.g. `COM8` on Windows, `/dev/ttyUSB0` on the Pi). `--rate` is the left+right pair rate.
5. Lenses alternating = success. Then try `--rate 120`.

Do SSG-5100GB first, then TDG-BT500A.

### Result: SSG-5100GB works (2026-12-25)

ESP32-D0WD-V3 (4 MB, COM3) with the prebuilt `esp32_hci_bridge_merged.bin` from upstream release
`sms-v1.1.0`. PlatformIO is not needed for this step:
`python -m esptool --chip esp32 --port COM3 write-flash 0x0 esp32_hci_bridge_merged.bin`.
`bt3dd.py check` accepted every command.

A plain alternation is hard to judge by eye, so the test swapped which lens is open almost all the
time, every 2 s (offsets in us):

| Pair rate | Left clear (L open/close, R open/close) | Right clear | Seen by eye |
|---|---|---|---|
| 32 Hz | 600/29400, 30000/30500 | 600/1100, 1700/30500 | one lens dark, the other flickers, then swapped |
| 120 Hz | 300/7200, 7500/7800 | 300/600, 900/7800 | "it works" (then 4 s of normal alternation) |

So the glasses accept pair rates from 32 to 120 Hz and follow window changes while running. (The projector later
turned out to run at 60 Hz pairs, not the 120 Hz expected at this point.) Not measured: lens timing against the beacon, and long-term period drift.

The scripts are in [../tools/glasses_test](../tools/glasses_test). They need a clone of the upstream project next to this
repository, or its `emitter` folder in the environment variable `BT3DD_DIR`.

## 2. Find the pins (multimeter)

See [hw40es-3d-sync-port.md](hw40es-3d-sync-port.md), section "Measuring safely".

## 3. Capture the sync signal

1. Put MicroPython on the ESP32 and run `python sync_tool.py COM3 install`, then `selftest`
   (`firmware/sync_capture_mpy`).
2. Wire: pin 4 → 1 kΩ → GPIO27, pin 7 → ESP32 GND, pin 3 → about 200 Ω → GND.
3. Power the ESP32 from any USB charger and play 3D content for a minute. It saves captures to its own flash.
   Do this once with the projector's "3D SYNC Output" menu on Standard and once on Option, pressing the board's
   EN (reset) button after switching. Each start of the board is a separate, numbered recording.
4. Back at the PC: `python sync_tool.py COM3 fetch <folder>` copies and analyses them (widths, period,
   jitter, Sony token decode).

**Result (2026-12-25):** a plain 59.94 Hz square wave, see [hw40es-3d-sync-port.md](hw40es-3d-sync-port.md).

What Sony IR tokens would have looked like: bursts of 5 × 20 µs pulses, gaps of
140/220/300/380 µs, four tokens per cycle.

## 4. Bridge firmware

`firmware/bridge`: locks to the rising edge on GPIO27 and broadcasts the shutter beacon. Same wiring as step 3.
Since 2026-12-30 the lens open time follows the projector's 3D Glasses Bri'ness menu, see the last result below. With `follow off`: one lens
opens 2.5 ms after the rising edge, the other half a cycle later, each open for 5 ms. The results of 2026-12-26 are with that fixed timing.

**Result (2026-12-26):** works with a 3D Blu-ray and the SSG-5100GB. The first try had the left lens first and the eyes
were flipped; wearing the glasses back to front gave a perfect picture.

**Random eye order, found and fixed 2026-12-26.** On the projector five sessions gave right, right, probably inverted, heavy
crosstalk, probably inverted. The desk test `lamp48` (the LED flashes only while the left lens should be open; see the top
of `firmware/bridge/src/main.cpp`) showed the same without a projector: each interruption of the signal moved the phase,
and reconnecting the glasses did not help. Cause: the beacon's clock field was filled in 312.5 us ticks, but the glasses
behave as if it counts 625 us slots. That also explains why both lenses went black when the announced instant was recent.

Desk results with the slots, SSG-5100GB, "left eye sees the LED, right eye does not" every time:

| Firmware | Steps |
|---|---|
| one grid kept for good | connected; after interruption 1; after interruption 2 |
| new grid after each interruption (in use, no dimming) | connected; after interruption 1; after interruption 2; after changing 48 to 60 Hz |

**On the projector, 2026-12-26:** with the 3D Blu-ray and two pairs of SSG-5100GB the depth was inside out every time, the
same after several restarts, and the glasses synced quickly after each. So the phase is stable and the left eye comes
first; the default is now `swap 0` and it is saved on our board. Not looked at on the projector since. A board that has a swap setting saved keeps it: use GPIO4 or `swap` once.

**Following the Bri'ness menu, 2026-12-30:** the firmware with `follow on` was tried on the HW40ES and reported to work perfectly, with no timing
adjustment, with about 30 minutes of a 3D Blu-ray. Samsung SSG-5100GB and Sony TDG-BT400A were both tried. Changing
3D Glasses Bri'ness from max to min during the Blu-ray made the picture clearly darker, so the bridge follows the menu with films too, and there was no
noticeable crosstalk even at max. All by eye. Compared by eye with standard infrared glasses on the
projector's own emitter, with the bridge unplugged, the picture looked identical; nothing was measured.

**The projector's own infrared as the source, 2026-12-30:** a BPW34 on GPIO33 at the projector's infrared window, network cable out. 3D worked on both
pairs, Bluetooth and infrared, at the same time. By eye; nothing was measured, and the change between cable and photodiode was not tried.

- On a PC: played through the recordings of the projector's infrared, the timing is within 2.2 us of the cable's, for 60 Hz and film at the brightest
  Bri'ness setting. The lens open time agrees at all five settings at 60 Hz.
- On the ESP32: `ir loop` feeds the bridge's own codes back in. All were read, 3 to 4 us late.
- A TV remote at the photodiode first restarted the ESP32: its long bursts filled the receiver's memory, and the error interrupt came without end.
  After the fix 466 flashes with 9858 pulses were counted without a restart. `light self` repeats that test without a remote.

**Sleep, 2D and Bluetooth searches, on the ESP32 at the desk, 2026-12-30:** no glasses, no projector.

- With `sleep 1` it slept after a minute, a PC's Bluetooth search no longer found it, and a command brought Bluetooth back in 0.4 s. `2d on` and `2d off` work.
- A PC searching for Bluetooth devices restarted the ESP32 a few seconds later: the controller crashes when it is asked for a name it does not have.
  Every version before had this. It now has the name "HW40ES 3D", and five searches, four awake and one asleep, passed without a restart.

**2D mode with real glasses, 2026-12-30:** reported to work perfectly. By eye; which glasses and what content was not noted.

1. Power the ESP32, play 3D, sync the glasses with a short press. LED on = locked.
2. Depth inside out: touch GPIO4 to GND once (swaps the eyes).
3. Double image: hold GPIO25 (later) or GPIO32 (earlier) to GND, 0.25 ms per step.

The settings are saved. Over serial (115200): `follow on|off`, `shift`, `width`, `swap`, `status`, `sim` (built-in 60 Hz test signal),
and `wifi on` for a tuning page (not tried with glasses yet).

Build commands are in the [build guide](build-guide.md#4-program-the-esp32).
