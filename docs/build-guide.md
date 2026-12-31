# Build guide

How to build the bridge with a common ESP32 board, how to use it, and how it works.

The bridge plugs into the VPL-HW40ES's **3D SYNC** port, reads the left/right timing and broadcasts it over Bluetooth to
"Full HD 3D" glasses. While the cable is plugged in, the projector treats the bridge as Sony's external emitter and
**switches off its built-in infrared**, so infrared glasses stop working. Unplugging the cable brings it back, or a [double press of the button](#changing-between-cable-and-infrared) if DET is wired to the ESP32.

## 1. Choose the ESP32 board

The chip must be the **original ESP32**, because only that one has the Bluetooth Classic the glasses need.

| Board | Suitable? |
|---|---|
| ESP32-DevKitC, NodeMCU-32S and other 38-pin boards with an ESP32-WROOM-32 (also 32D, 32E, 32UE) | yes |
| "ESP32 DevKit V1" (DOIT and copies), 30 or 36 pins | yes |
| D1 mini ESP32 / MH-ET LIVE MiniKit | yes. **This is the type we built and tested** |
| Boards with an ESP32-WROVER module | should work, the pins used here are free on it |
| **ESP32-S2, S3, C2, C3, C5, C6, H2, P4** | **no**, no Bluetooth Classic |
| ESP8266 (the older D1 mini and NodeMCU) | no, no Bluetooth |

Look at the name on the metal can of the module: `ESP32-WROOM-32…` is right, `ESP32-S3-WROOM-1` or `ESP32-C3-…` is not.
Only the D1 mini type has been tried; the others have the same chip and the same pins.

## 2. Parts

| Part | Notes |
|---|---|
| ESP32 board | see above |
| Network cable with an RJ45 plug, all 8 wires connected | cut one end off, or keep it whole and use an RJ45 screw-terminal breakout, which prints the pin numbers |
| **1 kΩ** resistor | in series with SYNC, protects the ESP32 |
| **200 Ω** resistor (220 Ω is more common and should do as well, but is not tried) | from DET to GND, tells the projector that an emitter is attached. **1 kΩ does not work here** |
| Breadboard and jumper wires, or perfboard | the [perfboard page](perfboard.md) shows a soldered layout hole by hole |
| USB charger and data cable | power and programming |
| Multimeter | to check the cable before connecting anything |

## 3. Wiring

### Find pin 1

Hold the plug with the **gold contacts facing you** and the **cable leaving at the bottom**, so the locking clip is at the back. Pin 1 is on the **left**.

```
      contacts facing you
     ┌───────────────────┐
     │ 1 2 3 4 5 6 7 8   │
     │ │ │ │ │ │ │ │ │   │
     │                   │
     └───────┐   ┌───────┘
             │   │  cable
```

### What goes where

**The pin number decides, the colour only helps you find it.** Most ready-made cables follow **T568B**; some follow T568A. The two
differ on pins 1, 2, 3 and 6.

| RJ45 pin | T568B colour | T568A colour | Signal | Connect to |
|:---:|---|---|---|---|
| **1** | white/orange | white/green | **12.9 V** | ⛔ nothing, insulate it on its own |
| **2** | orange | green | **12.9 V** | ⛔ nothing, insulate it on its own |
| **3** | white/green | white/orange | DET (emitter detect) | **200 Ω**, then **GND**. Or then ESP32 **GPIO18**, to [change modes with the button](#changing-between-cable-and-infrared) |
| **4** | blue | blue | SYNC (3.3 V signal) | **1 kΩ**, then ESP32 **GPIO27** |
| **5** | white/blue | white/blue | not connected | nothing, insulate it |
| **6** | green | orange | emitter strength | nothing, insulate it |
| **7** | white/brown | white/brown | GND | ESP32 **GND** |
| **8** | brown | brown | GND | ESP32 **GND** (joined with pin 7) |

> [!CAUTION]
> The 12.9 V pair, pins 1 and 2, is **orange on T568B but green on T568A**. Pin 3 is white/green or white/orange. Mix the two up and 12.9 V
> ends up where pin 3 belongs. Do not trust the colours: beep each wire from its contact in the plug with the multimeter.

```
 projector RJ45                                          ESP32 board
   pin 4  SYNC ───────[ 1 kΩ ]─────────────────────────── GPIO27
   pin 7+8 GND ──────────────┬─────────────────────────── GND
   pin 3  DET ───[ 200 Ω ]───┘
   pin 1, 2  12.9 V   each insulated, connected to nothing
   pin 5, 6           insulated, connected to nothing
                                                          USB ─── charger
```

Power the ESP32 from USB, never from pins 1 and 2.

### ESP32 pins

The number is what counts. Boards print it as `27`, `IO27`, `G27` or `D27`. On a D1 mini type `D1`, `D2` and so on can mean something else, so use the `IO` label there.

| ESP32 pin | Used for | Needed? |
|---|---|---|
| **GPIO27** | SYNC from the projector, through 1 kΩ | yes |
| **GND** | RJ45 pins 7 and 8, and the 200 Ω resistor | yes |
| GPIO2 | status LED. Many DevKit V1 and D1 mini types have one here, the DevKitC does not. You can add an LED with a 1 kΩ resistor to GND | no |
| GPIO4 | touch to GND briefly: swap the eyes. Hold for 2 seconds: [2D](#2d-mode) and back. Twice: [cable or infrared](#changing-between-cable-and-infrared) | no |
| GPIO18 | DET through 200 Ω, instead of GND, for [changing modes](#changing-between-cable-and-infrared). It only pulls down or lets go | no |
| GPIO25 | touch to GND: lenses open later | no |
| GPIO32 | touch to GND: lenses open earlier | no |
| GPIO14 | built-in test signal | leave it unconnected |
| GPIO33 | optional photodiode, see [below](#optional-a-photodiode-instead-of-the-cable-or-next-to-it) | no |
| GPIO26 | infrared codes for Sony's infrared glasses, see [below](#sony-infrared-glasses). Never connect an LED straight to it | no |

GPIO4, 25 and 32 can be bare wires or push buttons to GND. To use other pins, change the numbers near the top of `firmware/bridge/src/main.cpp`.

### Check before connecting the ESP32

1. **Cable unplugged from the projector**, multimeter on continuity: find the wire of each plug pin and compare with the table. The wires of pins 1
   and 2 must not beep to any other wire. From plug pin 4 to the end that goes to GPIO27 it should read about 1 kΩ, from plug pin 3 to GND about 200 Ω.
2. **Cable plugged in, projector on**, multimeter on DC volts, black probe on pins 7/8:

   | Measure | Expected |
   |---|---|
   | pin 3 (DET) | about 0.5 V. Around 1.6 V means the resistor is too large, 3.2 V means it is not connected |
   | pins 1 and 2 | about 12.9 V. This shows the projector has detected the bridge, also in 2D |
   | pin 4 (SYNC), 3D playing | about 1.4 V on average, and **never above 3.3 V** |

3. Only when all of this fits, connect GPIO27 and GND to the ESP32.

## 4. Program the ESP32

Install [PlatformIO](https://platformio.org/), either as the VS Code extension or with `pip install platformio`. Connect the board by USB and run:

```
cd firmware/bridge
pio run -t upload
pio device monitor
```

The first build downloads about 1.5 GB of ESP32 tools. If several serial ports are connected, add `--upload-port COM3` (Windows) or
`--upload-port /dev/ttyUSB0` (Linux). If the upload waits at `Connecting...`, hold the board's **BOOT** button until it starts.

The settings are for the generic `esp32dev` board with 4 MB of flash, which fits all the boards above. The platform version is pinned on purpose: its Bluetooth
controller is the one known to work.

In the monitor, a line with `BT ok` appears every 5 seconds. `no lock` is normal without the projector. You can now test the glasses at the
desk: see [check the timing without the projector](#check-the-timing-without-the-projector).

## 5. Use it

1. With the projector off, plug in the cable, then power the ESP32 from USB.
2. Turn on the projector, leave "3D SYNC Output" on **Standard** and start 3D.
3. Wait until the LED on GPIO2 stays on (or `status` says `LOCKED`), then press the glasses' button briefly near the board. The first time, hold
   it until their LED flashes.
4. After restarting the ESP32, press the glasses' button briefly again. If they turn clear and do not flicker, that press
   switched them off: press once more. Pauses and menus need no press, unless they last longer than 5 minutes.

If the board has an LED on GPIO2: on = locked to the projector, slow blink = no 3D signal, one short flash
every 5 seconds = asleep. Without a signal both lenses stay open.

More glasses can join the same way. The timing is a broadcast, not a connection, so the ESP32 sets no limit on
their number. Two pairs have been used; whether both were on at the same moment is not recorded.

### Saving the glasses' batteries

> [!NOTE]
> New. On the ESP32 it goes silent after the set time, a PC's Bluetooth then no longer finds it, and a serial command wakes it. Not yet tried: real glasses, and
> waking by a 3D signal or a touch.

The ESP32 used to tell the glasses "2D, both lenses open" for as long as it had power, and that can keep them switched on. After **5 minutes without a 3D
signal** it now stops all Bluetooth, so that the glasses can switch themselves off. Samsung's manual for the SSG-5100GB says that they do so after several seconds
without a signal, and gives 150 hours of use per battery. For the TDG-BT400A no such statement was found that is surely about this model.

- Asleep, the LED on GPIO2 gives **one short flash every 5 seconds**.
- When 3D returns, by cable or photodiode, the ESP32 starts Bluetooth again by itself. That should take about 4 seconds. **Then press the glasses' button briefly**, as after a restart.
- Touching GPIO4, 25 or 32 to GND also wakes it and starts the 5 minutes again. That touch does nothing else, however long it lasts. Any serial command except `status`
  wakes it too, and is then carried out.
- `sleep 10` changes the time to 10 minutes, `sleep 0` turns it off, `sleep now` tries it at once. It never sleeps while 3D runs, during a test or with Wi-Fi on.

### Adjusting

The default timing needed no tuning. If another setup does:

| What you see | Touch to GND with a jumper wire | Serial command (115200 baud) |
|---|---|---|
| depth is inside out | GPIO4, briefly | `swap` |
| double image | GPIO25 = later, GPIO32 = earlier, hold to repeat | `shift 1360` (µs after the sync edge; `follow off` has its own, 2500) |
| too dark, or ghosting | | the projector's **3D Glasses Bri'ness** menu. Or `follow off` and `width 5000` (µs each lens is open) |

Changes are saved after 3 seconds. `status` shows the measured rate and lock, `sim` uses a built-in 60 Hz test signal
instead of the projector, `real` goes back. `wifi on` opens a tuning page, but that page has not been tried yet.

A swap setting saved on a board wins over the default in the code, which is `swap 0`: left eye first.

### 2D mode

> [!NOTE]
> Tried with real glasses on 2026-12-30 and reported to work perfectly. Which glasses, and with which film, was not noted.

For anyone who does not want depth, while the film still plays in 3D: both lenses open for the same eye's picture and stay closed for the other. It works with the
cable and with the photodiode, and the open time follows the Bri'ness menu as in 3D.

- **Hold GPIO4 to GND for 2 seconds** to turn it on, and again to go back to 3D. The LED on GPIO2 answers: two quick flashes = 2D, one long flash = 3D. A touch of less than 1.5
  seconds swaps the eyes, about a third of a second after you let go; anything in between does nothing.
- A push button between GPIO4 and GND is handier than a loose wire. It needs no resistor. On a breadboard, put its two legs in different rows that only connect while it is
  pressed, one wired to GPIO4 and the other to GND. The [perfboard](perfboard.md) drawings show it as S1.
- Over serial: `2d on` and `2d off`. The tuning page has a button.
- In 2D, a short touch or `swap` chooses the other eye's picture. The order for 3D stays as it is.
- It is not saved: after a restart, and after sleeping, the bridge is in 3D.
- It applies to all Bluetooth glasses at once. Infrared glasses stay in 3D, whether the projector or the [bridge's own LEDs](#sony-infrared-glasses) drive them.
- It may flicker more than 3D, above all with films: both eyes are dark at the same time, 48 times a second.

To try it without a projector: `lamp48`, then `2d on`. Through synced glasses both eyes should see the LED flash; after `swap`, neither should.

### Changing between cable and infrared

> [!NOTE]
> New, tested on a PC only. The principle was measured: on 2026-12-30 an ESP32 switched DET in this way while a film played, and the port and the projector's own infrared
> took turns without disturbing the picture.

The network cable can stay plugged in. For this the 200 Ω resistor goes to **GPIO18 instead of GND**, see [the perfboard](perfboard.md#change-an-existing-board). Then **press the button twice**
(touch GPIO4 to GND twice, the second time within a third of a second) to change over:

| Mode | LED answers | Infrared glasses | Bluetooth glasses |
|---|---|---|---|
| **Cable**, the one it starts with | two long flashes | off, unless you built [your own LEDs](#sony-infrared-glasses) | yes, timed by the cable |
| **Infrared** | four quick flashes | yes, from the projector itself | only with the [photodiode](#optional-a-photodiode-instead-of-the-cable-or-next-to-it) in place. Without it their lenses stay open |

- The mode is kept, also without power. Give it 3 seconds before you pull the plug.
- It has to run the firmware that has `emitter` in its command list. Older firmware leaves GPIO18 alone, and then nothing comes over the cable.
- With the resistor on GND everything works as before. A double press then only flashes the LED.
- Asleep, a double press wakes the bridge and changes the mode. In infrared mode without a photodiode nothing can wake it but a touch or a command.
- Without power the ESP32 should let go of DET, so that the projector uses its own infrared. Not measured yet: the unpowered chip may still pull DET part of the way down. If infrared glasses
  fail while the bridge has no power, unplug the network cable.
- Over serial: `emitter cable` and `emitter projector`. `status` shows the mode.

### Check the timing without the projector

Needs an LED on GPIO2. Send `lamp48` (or `lamp` for 60 Hz) over serial. The LED then flashes only while the left lens should be open. Through
synced glasses, one eye at a time, **the left eye sees it and the right eye does not**. `gap` interrupts the signal for
3 seconds, as a pause would; the result must not change. `real` or a restart ends the test. The glasses never report back,
so looking through them is the only way to check.

## Optional: a photodiode instead of the cable, or next to it

**Tried on the HW40ES on 2026-12-30 without the cable: 3D worked on both pairs of glasses, Bluetooth and infrared, at the same time.** Changing between
cable and photodiode during a film has only been tested on a PC, with recordings of the projector's own infrared among the tests.

With the cable unplugged, the projector sends its own infrared to Sony's infrared glasses. A photodiode in front of it gives the bridge the same
timing, so **the projector's infrared stays on at full strength and Bluetooth glasses work at the same time**. It is the same firmware with no
settings to change: leave out whichever part you do not want.

| Build | Fit | Infrared glasses | Bluetooth glasses |
|---|---|---|---|
| Cable only (the build above) | network cable, 1 kΩ, 200 Ω | only with [LEDs of your own](#sony-infrared-glasses) | yes |
| Photodiode only | BPW34, 10 kΩ | yes, from the projector itself | yes |
| Both | all of it | cable unplugged: from the projector. Plugged in: only with LEDs of your own | yes, either way |

With both, the bridge uses the cable while it carries a sync, and the photodiode otherwise. Plugging in or out during a film should not show; that has not been tried at the projector.

**Parts:** one BPW34 photodiode, one 10 kΩ resistor, two wires up to about 2 m long (a guess, longer ones have not been tried).

```
 BPW34 cathode (−) ─────── wire ─────────── 3V3
 BPW34 anode   (+) ─────── wire ─────┬───── GPIO33
                                     │
                                  [ 10 kΩ ]      the resistor sits at the ESP32
                                     │
                                    GND
```

- Find the legs with a multimeter's diode test: it shows about 0.6 V or less when the red probe is on the anode. Shade the photodiode while measuring.
- Fix the photodiode at the **edge** of the projector's infrared window, facing it and close to it. It must not move, and it should cover as little of the window as possible.
- For the photodiode-only build, and for "both" when you want the projector's own infrared, unplug the network cable at the projector, or [change the mode with the button](#changing-between-cable-and-infrared).
- To check the photodiode without the projector, send `light`. For 20 minutes the LED then lights up with every flash of a TV remote pointed at it. `real` ends it sooner.
- Send `status` with a 3D picture running. `photodiode ok: 98 % received` is good. Move it until the number is above about 90 %; below half, the lens time can no
  longer be read reliably. `never heard` means that no code has ever arrived.

The LED: on = locked, **fast flicker = no light at the moment, going on without it**, slow blink = no 3D signal. If someone walks through the beam or
sunlight blinds the photodiode, the bridge goes on for 5 seconds, then locks again about a second after the light returns. For the same reason the glasses go on for 5 seconds when 3D ends; with the cable it is half a second.

`source auto` (the default), `source cable` and `source ir` choose the input by hand. While the photodiode is in use, the bridge's own infrared output on GPIO26 stays off.
`ir loop` tests decoding without any wiring, by feeding the bridge's own codes back in through the chip; `real` ends it. With auto and a photodiode fitted, a sync on the cable
counts only if it is high for more than 2 ms and less than 47 % of the cycle, as on the HW40ES, so that a loose cable cannot pass for a signal. `source cable` takes any.

The [factory-made board](../hardware/bridge-pcb) has the photodiode on a piece that can be cut off and wired back. It has not been built yet.

## How it works

For a gentler introduction with pictures of the signals, see [how it works](how-it-works.md).

1. **Sync in.** The port carries a plain square wave, one cycle per left+right pair: 59.94 Hz with 60 Hz content, 47.95 Hz with a film. At 60 Hz it is
   high for 7.27 ms and low for 9.41 ms on Standard. The firmware timestamps rising edges and fits a line through the
   last 512 of them. That averages out the projector's jitter and gives the period to well under 1 ppm.
2. **Lens timing.** Each lens is open as long as the projector's **3D Glasses Bri'ness** menu says: the sync's high time plus 10 us, 7.28 ms at
   max and 3.12 ms at min. One lens opens 1.36 ms after the rising edge and the other half a cycle later. A menu change moves the edges once; the
   lock follows that within four cycles. Tried on the HW40ES on 2026-12-30 with about 30 minutes of
   a 3D Blu-ray, with Samsung SSG-5100GB and Sony TDG-BT400A glasses, it was reported to work perfectly with no adjustment. With `follow off`, or
   when the high time makes no sense, it is the earlier fixed timing: open 2.5 ms after the edge, for 5 ms. Swapping the eyes moves both by half a cycle.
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

- [Stopping Bluetooth](#saving-the-glasses-batteries) after 5 minutes without 3D: waking by a 3D signal or a touch, whether the glasses then switch off, and whether they need a press afterwards
- [Changing between cable and infrared](#changing-between-cable-and-infrared) with a double press, and what the projector does while the ESP32 has no power
- The cable with the newest firmware, the one with the photodiode input. The cable results are from the version before; on a PC both behave the same
- Plugging the cable in and out during a film with the [photodiode](#optional-a-photodiode-instead-of-the-cable-or-next-to-it) fitted, using a remote control during a film, and how
  long a lead the photodiode can have
- The final left/right order at the projector. If the depth is inside out, touch GPIO4 to GND once
- A whole film, to see that the picture stays steady (30 minutes watched, one hour simulated)
- Two pairs at the same moment, and the Sony TDG-BT500A
- The port's waveform with film content below the brightest Bri'ness setting. At max it was recorded: 9.10 ms high
- The Wi-Fi tuning page

## Sony infrared glasses

> [!NOTE]
> Optional and experimental. For infrared and Bluetooth glasses together, the [photodiode](#optional-a-photodiode-instead-of-the-cable-or-next-to-it) is the better way.

The built-in infrared stops while the bridge is plugged in, so for infrared glasses the bridge sends Sony's coded pulses itself, on GPIO26, at the
same time as Bluetooth. **It worked at the projector on 2026-12-30**, but the range was too short: about 2 m straight
ahead with four SFH4550 and two TSHG6400. A stronger LED driver has only been
calculated, not built. On a PC the codes match recordings of the
projector's own infrared to within 3 us at every Bri'ness setting. The codes are in [protocols.md](protocols.md).

- High means LEDs on. The pin cannot drive infrared LEDs itself: use a transistor, with a 10 kΩ resistor from its base to GND, because the pin floats
  for a moment while the ESP32 starts. Circuit: GPIO26, 470 Ω, base of a BC337-40; emitter to GND; 5 V, two LEDs in series, 22 Ω, collector. Further
  pairs of LEDs go next to the first, each with its own 22 Ω. Three pairs were lit at once.
- **Check every LED with the multimeter's diode test before fitting it.** The leg lengths differ between types: it shows a voltage, above 1 V, when the red
  probe is on plus. Measured on ours:

  | LED | Plus (anode, towards 5 V) | Beam |
  |---|---|---|
  | Osram SFH4550 | **short** leg | narrow, ±3°: aim it at the glasses |
  | Vishay TSHG6400 | **long** leg | wide, ±22° to ±27° depending on the datasheet's edition |

- It follows the Bri'ness menu and `swap` like Bluetooth does. Without a lock nothing is sent, and it stops half a second after the signal ends.
- `ir on`, `ir off`; `ir shift 13` moves only the infrared, in µs, negative = earlier. The default, 13, is
  [measured](hw40es-3d-sync-port.md#the-edges-are-the-lens-times): the projector's own infrared opens the first lens 12 to 15 µs after the sync's rising edge.
- `lamp` tests both kinds of glasses without a projector: the blue LED is lit only while the left lens is open. `real` ends it.
- `ir test` sends only the infrared codes, at 59.94 Hz, until `ir on` or `ir off`. Bluetooth glasses get no timing from it. `status` shows whether infrared is being sent.

The
[factory-made board](../hardware/bridge-pcb) has no infrared sender, only the photodiode. Buying more Bluetooth glasses
needs no further work: see [which glasses to buy](hardware.md#glasses).

## Credits

The Bluetooth part follows [MiSTer-3D-Shutter-Glasses](https://github.com/retrorepair/MiSTer-3D-Shutter-Glasses) by retrorepair
(GPL-2.0-or-later). The [README](../README.md#credits) lists what comes from there.
