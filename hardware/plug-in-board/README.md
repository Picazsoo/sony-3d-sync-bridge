# Plug-in board (rev 2)

A bare factory-made board for the **D1 mini ESP32** you already have. You solder on a few ordinary parts yourself, there is no factory assembly. It is the circuit of the [perfboard version](../../docs/perfboard.md) with the wiring already on the board. 91 x 31.5 mm. **Not built or tested yet.**

Rev 2 replaces rev 1: R1 now goes to IO18 instead of ground, so that a double press of the button [changes between the cable and the projector's own infrared](../../docs/build-guide.md#changing-between-cable-and-infrared). It **needs the firmware from the same version of this repository**: with an older one nothing comes over the cable.

![Board from above](board.png)

*KiCad's drawing shows pin strips in the ESP32 holes, all optional parts, and no bodies for the network socket (right) and the photodiode (left).*

## Before ordering: lay your ESP32 on it

It fits the D1 mini ESP32, also sold as MH-ET LIVE MiniKit, with **four rows of 10 pins**. Other ESP32 boards do not fit.

1. Print [print-1to1.pdf](print-1to1.pdf) at **100 %**, not "fit to page". The board must be 91 mm wide on paper.
2. Lay the ESP32 on it, antenna at `ANTENNA`, USB at `USB this end`. All 40 pins must sit on their holes.
3. The names on your ESP32 must match the printed ones: `GND`, `IO18`, `IO33`, `3V3` on the left, `GND`, `IO27`, `IO4` on the right.

The rows are 27.94 mm (outer) and 22.86 mm (inner) apart, as on the perfboard that was soldered with this module. The pin order was compared with the [pinout in the RIOT documentation](https://doc.riot-os.org/group__boards__esp32__mh-et-live-minikit.html).

## Parts to solder

| On the board | Part | LCSC example |
|---|---|---|
| ESP32 | the pin strips that came with it, soldered straight in. Or two 2 x 10 sockets, 2.54 mm, to keep it removable | C42431860 (socket) |
| R1 | 220 Ohm, 1/4 W. 200 Ohm is fine too | C172985 |
| R2 | 1 kOhm, 1/4 W. Or two 2 kOhm, one in R2 and one in **R4**. Otherwise leave R4 empty | C172978 |
| 3D SYNC | through-hole RJ45 socket, exactly this one: Ckmtw R-RJ45R08P-B000. **Or** a cut network cable in holes 3, 4, 7, 8 | C386756 |
| *Button:* EYES | 6 x 6 mm push button with four legs. Or any button on two wires at BTN | C2837516 |
| *Photodiode:* R3 | 10 kOhm, 1/4 W | C172967 |
| *Photodiode:* on the small piece | BPW34 **with legs** | C85128 |

Lines in italics are optional. For the cable alone, leave out R3 and the photodiode.

## Soldering order

1. [Program the ESP32](../../docs/build-guide.md#4-program-the-esp32) first.
2. If the sensor should go on a wire, cut its piece off now, see below.
3. Resistors, either way round. Then the button.
4. The network socket, or the cable:
   - Thread the cable's jacket over the space of the socket and tie it down through the two holes at the right edge.
   - Go by the plug's **pin number**, not the colour, and beep each wire with a multimeter. Pins 1, 2, 5 and 6 are unused.

     | Hole | T568B colour | T568A colour |
     |:---:|---|---|
     | 3 | white/green | white/orange |
     | 4 | blue | blue |
     | 7 | white/brown | white/brown |
     | 8 | brown | brown |
   - Wires **1 and 2 carry 12.9 V** (T568B: white/orange and orange, T568A: white/green and green). Insulate each one separately. Holes 1 and 2 lead nowhere, so you may park the wires there, but then cover both sides.
5. Photodiode: its **cathode goes to K**, its anode to A. Multimeter on diode test: it shows a voltage when the red probe is on the anode. The clear face looks up, away from the board.
6. Do the first check below, then fit the ESP32. Its antenna sticks out over the edge on purpose.

## First check

Unplugged from everything, before fitting the ESP32, with the multimeter on the network plug's contacts:

- **Pins 1 and 2 must not beep to anything on the board**, nor to each other.
- Pin 3 to hole IO18: about 220 Ohm. Pin 3 to pin 7: open. Pin 4 to hole IO27: about 1 kOhm. Pin 4 to pin 7: open. Pins 7 and 8 beep.
- With the photodiode part: the IR hole to GND about 10 kOhm. 3V3 must not beep to GND or IR.
- BTN's two holes beep only while the button is pressed.

Then follow [the perfboard checks](../../docs/perfboard.md#check) 2 and 3 at the projector; for check 2, join hole IO18 to GND with a jumper wire while the ESP32 is not fitted. With USB plugged in, 3V3 must have 3.3 V.

## The break-away sensor

The small piece on the left can stay on, or be cut off and put in front of the projector's infrared window on a wire.

- Unplug everything. Cut both bridges with side cutters along the rows of holes, do not bend them. File the edges and wear eye protection.
- Join the two pairs of holes with a two-wire lead: **3V3 to 3V3, IR to IR**. Up to about 2 m is a guess. Swapped wires do no damage, it just does not work.
- Its two holes take M2.5 screws or cable ties.
- You can also ignore the piece and solder the lead straight to a BPW34, as on the perfboard.

![Board from below](board-back.png)

## Ordering

`order/jlcpcb/` has `gerbers.zip` and `SETTINGS.txt` with what to choose at JLCPCB: board only, 5 pieces, no assembly, **Different Design 2**. JLCPCB [counts a piece on break-off holes as a second design](https://jlcpcb.com/help/article/pcb-panelization) and usually charges more; the quote shows how much. The parts are bought separately, for example at LCSC.

## Changing it

Open `plug-in.kicad_pro` in KiCad 10. The files are generated, so changes made by hand are lost if the scripts run again. With KiCad's own Python: `../bridge-pcb/scripts/make_schematic.py <kicad share> scripts/parts.py`, `kicad-cli sch export netlist`, `scripts/make_board.py`, `scripts/export.py`.

KiCad's checks report no errors. The warnings left: the socket's outline touches the board edge, the socket lacks a maker's name field, and the two cable-tie holes lie under the socket. They are only for a cut cable, which takes the socket's place.
