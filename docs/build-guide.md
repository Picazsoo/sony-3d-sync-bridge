# Build guide: HW40ES to Bluetooth 3D glasses bridge

What we built, how it works, and how to build it again. Built and tested on 25 and 26 December 2026.

## What it does

The VPL-HW40ES only drives infrared 3D glasses. The bridge plugs into the projector's **3D SYNC** port, reads the
left/right timing and broadcasts it over Bluetooth to standard "Full HD 3D" glasses. The projector is not modified.

Tested with a 3D Blu-ray (47.95 Hz) and two pairs of Samsung SSG-5100GB. The default lens timing needed no tuning, and
the glasses synced quickly and behaved the same after several restarts of the ESP32. The left/right order was inside
out in that test. It has been exchanged since, on the board and in the code, but not looked at on the projector yet.

While the cable is plugged in, the projector treats the bridge as Sony's external emitter and **switches off its
built-in infrared**. Unplugging the cable brings it back.

## Parts

| Part | Notes |
|---|---|
| ESP32 with the original ESP32-WROOM chip | ours is a D1 mini style board. C3, S3 and C6 have no Bluetooth Classic and will not work |
| LAN cable with an RJ-45 plug, other end cut open | a couple of metres is fine |
| Perfboard, 3 header pins | the cable's wires are soldered here |
| 1 kΩ resistor | in series with SYNC, protects the ESP32 (ours measured 0.990 kΩ) |
| about 200 Ω resistor | from DET to GND, tells the projector an emitter is attached |
| USB charger and data cable | powers the ESP32 |
| Multimeter | to check the cable before connecting anything |

## Wiring

**Go by pin number, not by colour.** Our cable is not standard T568B. Pin 1 is on the left when the plug's contacts
face you and the cable leaves at the bottom.

| RJ-45 pin | Our cable | T568B colour | Signal | Goes to |
|---|---|---|---|---|
| 1, 2 | orange-white, orange | same | **12.9 V, live** | nothing: each on its own isolated pad |
| 3 | blue-white | green-white | DET | about 200 Ω, then GND |
| 4 | blue | blue | SYNC | 1 kΩ, then ESP32 **GPIO27** |
| 5, 6 | green-white, green | blue-white, green | not used | nothing: insulate |
| 7, 8 | brown-white, brown | same | GND | ESP32 **GND** |

```
 projector RJ-45                                         ESP32
   4 SYNC ────────[ 1 kΩ ]─────────────────────────────── GPIO27
   7/8 GND ───────────────────┬────────────────────────── GND
   3 DET ─────────[ ~200 Ω ]──┘
   1/2 12.9 V ──  isolated pads, connected to nothing     USB ── charger
```

As built, DET, SYNC and GND leave the perfboard on header pins. The 1 kΩ is on the perfboard and the 200 Ω is on
the breadboard.

- **12.9 V would destroy the ESP32.** Pins 1 and 2 are live as soon as DET is pulled low, in 2D too.
- DET needs about 200 Ω. The projector pulls it up through about 1 kΩ, so a 1 kΩ resistor leaves it at 1.6 V, which
  is not low enough. About 200 Ω gives 0.5 V, which works. Ours was identified from its colour bands and that
  voltage, not measured by itself.
- Never plug a network device into the 3D SYNC port, or this cable into a network port.

### Check before connecting the ESP32

1. Cable unplugged, continuity mode: no connection from pins 1/2 to any other pad. Pin 4 to its header reads about 1 kΩ.
2. Projector on, DC volts, black probe on pins 7/8: DET about 0.5 V, pins 1/2 about 12.9 V.
3. 3D playing: SYNC averages about 1.4 V.

## Program the ESP32

Needs [PlatformIO](https://platformio.org/). It downloads about 1.5 GB of ESP32 tools the first time.

```
cd firmware/bridge
pio run -t upload
```

On the PC used for this project, PlatformIO is not installed system-wide. Everything is in
`projekty\bt3d-glasses-test`, so in PowerShell the full commands are:

```powershell
cd "C:/projects\sony hw40es\firmware\bridge"
$env:PLATFORMIO_CORE_DIR = "C:/projects\bt3d-glasses-test\platformio"
$env:PLATFORMIO_BUILD_DIR = "C:/projects\bt3d-glasses-test\build-bridge"
& "C:/projects\bt3d-glasses-test\venv\Scripts\python.exe" -m platformio run -t upload --upload-port COM3
```

## Use it

1. With the projector off, plug in the cable, then power the ESP32 from USB.
2. Turn on the projector, leave "3D SYNC Output" on **Standard** and start 3D.
3. Wait until the board's blue LED stays on, then press the glasses' button briefly near the board. The first time, hold
   it until their LED flashes.
4. After restarting the ESP32, press the glasses' button briefly again. If they turn clear and do not flicker, that press
   switched them off: press once more. Pauses and menus need no press.

If the board has an LED on GPIO2: on = locked to the projector, slow blink = no 3D signal. Without a signal both
lenses stay open.

More glasses can join the same way. The timing is a broadcast, not a connection, so the ESP32 sets no limit on
their number. Two pairs have been used; whether both were on at the same moment is not recorded.

### Adjusting

The default timing needed no tuning. If another setup does:

| What you see | Touch to GND with a jumper wire | Serial command (115200 baud) |
|---|---|---|
| depth is inside out | GPIO4, once | `swap` |
| double image | GPIO25 = later, GPIO32 = earlier, hold to repeat | `shift 2500` (µs after the sync edge) |
| too dark, or ghosting | | `width 5000` (µs each lens is open) |

Changes are saved after 3 seconds. `status` shows the measured rate and lock, `sim` uses a built-in 60 Hz test signal
instead of the projector, `real` goes back. `wifi on` opens a tuning page, but that page has not been tried yet.

A swap setting saved on a board wins over the default in the code. Ours has `swap 0` saved, left eye first.

### Check the timing without the projector

Send `lamp48` (or `lamp` for 60 Hz) over serial. The blue LED then flashes only while the left lens should be open. Through
synced glasses, one eye at a time, **the left eye sees it and the right eye does not**. `gap` interrupts the signal for
3 seconds, as a pause would; the result must not change. `real` or a restart ends the test. The glasses never report back,
so looking through them is the only way to check.

## How it works

1. **Sync in.** The port carries a plain square wave, one cycle per left+right pair: 59.94 Hz with 60 Hz content, 47.95 Hz with a film. At 60 Hz it is
   high for 7.27 ms and low for 9.41 ms on Standard. The firmware timestamps rising edges and fits a line through the
   last 512 of them. That averages out the projector's jitter and gives the period to well under 1 ppm.
2. **Lens timing.** One lens opens 2.5 ms after the rising edge and the other half a cycle later, each for 5 ms. Swapping the
   eyes moves both by half a cycle.
3. **Bluetooth out.** The ESP32 poses as a 3D display (Bluetooth 3D Synchronization Profile). Every 80 ms it
   broadcasts a 17-byte beacon: a reference instant on the Bluetooth clock, the four lens times and the period. The
   glasses run on that schedule by themselves between beacons.
4. **Staying in step.** Within one run of the signal the reference stays on a fixed grid and only the lens times track
   the projector. After an interruption or a new video mode a new grid starts. The reference's clock field counts 625 us
   slots; with 312.5 us ticks, as the profile describes it, the lenses ran at a random phase.
5. **Slow content.** Glasses fail above about 32.7 ms per pair, so slower sync is announced at a multiple of its rate.

The port and [its sync signal](hw40es-3d-sync-port.md#the-3d-sync-signal) are described in [hw40es-3d-sync-port.md](hw40es-3d-sync-port.md), the Bluetooth and Sony IR protocols in
[protocols.md](protocols.md), and the test log in [test-plan.md](test-plan.md).

## How we got here

1. Drove the glasses from the ESP32 alone, with upstream's ready-made firmware. A pattern that darkened one lens at a
   time made it easy to see that they followed.
2. Measured the port with a multimeter. This showed that DET needs about 200 Ω instead of the planned 1 kΩ.
3. Recorded the sync signal with the ESP32 itself. It turned out to be a simple 60 Hz square wave, not the coded
   pulses or 120 Hz we expected.
4. Wrote the bridge, tested its timing on those recordings, and tried it on the projector. The picture was right with
   the glasses worn back to front, so it looked like a simple left/right mix-up.
5. It was not: over several sessions the eyes were right, inverted or badly ghosted at random. The LED test above showed
   that every restart of the signal moved the lens timing, and that reconnecting the glasses did not help.
6. Found the cause: the beacon's reference instant was counted in 312.5 us ticks, as the profile describes it, but the
   glasses behave as if it counts 625 us slots. With that changed, the LED test was right 7 times out of 7, and the
   projector gave the same result after every restart.

## Not tested yet

- The final left/right order at the projector. If the depth is inside out, touch GPIO4 to GND once
- A whole film, to see that the picture stays steady (simulated for one hour)
- Two pairs at the same moment, and the Sony TDG-BT500A
- The port's waveform with film content. The bridge measured its rate, 47.95 Hz, but the recordings are from a 60 Hz
  side-by-side picture
- The Wi-Fi tuning page

## Undecided: Sony infrared glasses

The built-in infrared stops while the bridge is plugged in, so for the Sony IR glasses the bridge would have to send
Sony's coded pulses itself. GPIO26 is reserved for an IR LED driver and the codes are in [protocols.md](protocols.md).
Board rev 3 has an infrared sender and receiver, but it has not been built and the firmware has no infrared code. The alternative is to buy more Bluetooth glasses and stop using the infrared ones, which needs no
further work on the bridge: see [which glasses to buy](hardware.md#glasses).

## Credits

[MiSTer-3D-Shutter-Glasses](https://github.com/retrorepair/MiSTer-3D-Shutter-Glasses) (GPL-2.0-or-later) proved that an
ESP32 can do this and documented how real glasses behave. The bridge follows its Bluetooth start-up sequence and
findings, so check its licence before publishing this project.
