# Test plan

## 1. Glasses test (no projector)

Proves the ESP32 + 3DSP chain with your glasses.

1. Clone [MiSTer-3D-Shutter-Glasses](https://github.com/retrorepair/MiSTer-3D-Shutter-Glasses).
2. Flash `esp32/hci_bridge` to the ESP32-WROOM: `pio run -t upload` in that folder.
3. Put the glasses in pairing mode, close to the board.
4. Run `python emitter/bt3dd.py beacon --dev <serial port> --rate 60 --seconds 120`
   (e.g. `COM8` on Windows, `/dev/ttyUSB0` on the Pi). `--rate` is the left+right pair rate.
5. Lenses alternating = success. Then try `--rate 120` (HW40ES: 240 Hz frames = 120 Hz pairs).

Do SSG-5100GB first, then TDG-BT500A.

## 2. Find the pins (multimeter)

See [hw40es-3d-sync-port.md](hw40es-3d-sync-port.md), section "Measuring safely".

## 3. Capture the sync signal

1. Flash `firmware/sync_capture` to the ESP32.
2. Wire: pin 4 → 1 kΩ → GPIO27, pin 7 → ESP32 GND, pin 3 → 1 kΩ → GND.
3. Play 3D content, open the serial monitor (115200).
4. The summary shows pulse widths, burst rate and a Sony token decode. `r` dumps raw edges.

Expected if the port carries Sony IR tokens: bursts of 5 × 20 µs pulses, gaps of
140/220/300/380 µs, tokens at 240 Hz. If it is a plain square wave instead, there will be
edges but no bursts.

## 4. Bridge firmware (next)

One ESP32: capture sync on GPIO27, estimate the period to a few ppm, run the 3DSP display
role on the internal controller (VHCI), broadcast the beacon. Port the logic from
`emitter/bt3dd.py` / `mister_bt3d.py`.
