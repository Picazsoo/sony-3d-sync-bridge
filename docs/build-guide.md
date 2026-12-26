# Build guide: HW40ES to Bluetooth 3D glasses bridge

What we built, how it works, and how to build it again. Built and tested on 25 and 26 December 2026.

## What it does

The VPL-HW40ES only drives infrared 3D glasses. The bridge plugs into the projector's **3D SYNC** port, reads the
left/right timing and broadcasts it over Bluetooth to standard "Full HD 3D" glasses. The projector is not modified.

Tested: a 3D Blu-ray with Samsung SSG-5100GB glasses looked perfect with the default lens timing,
except that the eyes could be exchanged from one start to the next. That is fixed and passed the desk test; the
projector test is still due, see [test-plan.md](test-plan.md).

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
3. Hold the glasses near the board and press their power button briefly. The first time, hold it until the LED flashes.

If the board has an LED on GPIO2: on = locked to the projector, slow blink = no 3D signal. Without a signal both
lenses stay open.

More glasses can join the same way. The timing is a broadcast, not a connection, so the ESP32 sets no limit on
their number. We have only run one pair so far.

### Adjusting

The default timing needed no tuning. If another setup does:

| What you see | Touch to GND with a jumper wire | Serial command (115200 baud) |
|---|---|---|
| depth is inside out | GPIO4, once | `swap` |
| double image | GPIO25 = later, GPIO32 = earlier, hold to repeat | `shift 2500` (µs after the sync edge) |
| too dark, or ghosting | | `width 5000` (µs each lens is open) |

Changes are saved after 3 seconds. `status` shows the measured rate and lock, `sim` uses a built-in 60 Hz test signal
instead of the projector, `real` goes back. `wifi on` opens a tuning page, but that page has not been tried yet.

## How it works

1. **Sync in.** The port carries a plain square wave, one cycle per left+right pair: 59.94 Hz with 60 Hz content,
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

The port's details are in [hw40es-3d-sync-port.md](hw40es-3d-sync-port.md), the Bluetooth and Sony IR protocols in
[protocols.md](protocols.md), and the test log in [test-plan.md](test-plan.md).

## How we got here

1. Drove the glasses from the ESP32 alone, with upstream's ready-made firmware. A pattern that darkened one lens at a
   time made it easy to see that they followed.
2. Measured the port with a multimeter. This showed that DET needs about 200 Ω instead of the planned 1 kΩ.
3. Recorded the sync signal with the ESP32 itself. It turned out to be a simple 60 Hz square wave, not the coded
   pulses or 120 Hz we expected.
4. Wrote the bridge, tested its timing on those recordings, and tried it on the projector. Only the eye order was
   wrong: the picture was right with the glasses worn back to front.

## Not tested yet

- The timing fix on the projector, and with it which eye the projector shows first
- A whole film, to see that the picture stays steady (simulated for one hour)
- Two pairs at once, and the Sony TDG-BT500A
- The port's waveform with film content. The recordings are from a 60 Hz side-by-side picture
- The Wi-Fi tuning page

## Next: Sony infrared glasses at the same time

The built-in infrared stops while the bridge is plugged in, so the bridge has to send Sony's coded pulses itself. GPIO26
is reserved for an IR LED driver. The codes are in [protocols.md](protocols.md).

## Credits

[MiSTer-3D-Shutter-Glasses](https://github.com/retrorepair/MiSTer-3D-Shutter-Glasses) (GPL-2.0-or-later) proved that an
ESP32 can do this and documented how real glasses behave. The bridge follows its Bluetooth start-up sequence and
findings, so check its licence before publishing this project.
