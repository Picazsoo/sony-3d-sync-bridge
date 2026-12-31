# Perfboard build

The simplest way to solder the bridge: one ESP32 board, two resistors and a cut network cable on a 5 × 7 cm perfboard. The circuit is the
one in the [build guide](build-guide.md#3-wiring), which works on the VPL-HW40ES. The owner has built this layout, see the photo. That the soldered board works at the projector is not confirmed yet.

A [photodiode](build-guide.md#optional-a-photodiode-instead-of-the-cable-or-next-to-it) can be added, now or later: one more resistor, a short wire and a
2-pin connector. That circuit worked at the projector on 2026-12-30. Without it, leave those parts out; the firmware is the same.

A [push button](build-guide.md#2d-mode), S1, swaps the eyes with a short press and changes between 3D and 2D when held for 2 seconds. Pressed twice, it [changes between the cable and the projector's own infrared](build-guide.md#changing-between-cable-and-infrared), with
the cable left in. That last part is new and **not tried yet**; it needs the wire from F14 to K3. It can be left out as well; touching M16 to L16 with a
wire does the same.

![Labelled photo of the finished board: ESP32, R1, R2, R3, photodiode, button wires and the eight cable wires by plug pin](images/board-photo-labels.jpg)

*Built on 2026-12-30 with the photodiode and the button, and with R1 still going to ground. The numbers are the pins of the network plug, yellow labels mark optional parts. R2 is two 2 kΩ resistors side by side. The four unused wires are soldered to empty pads of their own at the edge. Two of them
carry **12.9 V**, so those pads must touch nothing and be covered on both sides. Insulating the wires as described below is safer.*

The same circuit is also drawn as a [factory-made plug-in board](../hardware/plug-in-board) that you solder the parts onto. It has not been built yet.

## Circuit

![Circuit of the bridge with the button and the optional photodiode](images/perfboard-circuit.png)

> [!CAUTION]
> Cable wires 1 and 2 carry **12.9 V**. Insulate each of them separately and connect them to nothing.

## Parts

| Part | What to get |
|---|---|
| ESP32 board | D1 mini ESP32, also sold as MH-ET LIVE MiniKit, with an **ESP32-WROOM-32** |
| Perfboard | 5 × 7 cm, 18 × 24 holes, 2.54 mm, **separate round pads**. Not stripboard: its strips would join the wrong holes |
| R1 | **220 Ω**, ¼ W (not tried yet, but should be fine), or the tested 200 Ω |
| R2 | **1 kΩ**, ¼ W. Two 2 kΩ side by side in the same holes are the same |
| Network cable | any with all 8 wires. Cut one plug off |
| Pin strips | two, 10 pins each. They usually come with the ESP32. A third one with the photodiode or the violet wire |
| *Photodiode:* R3 | **10 kΩ**, ¼ W |
| *Photodiode:* D1 | BPW34 on a twisted pair, up to about 2 m, such as one pair from a network cable |
| *Photodiode:* J1 | 2-pin connector, 2.54 mm. Or solder the lead straight in. Space next to the ESP32 is tight, so an angled one that points off the board fits best |
| *Button:* S1 | any push button that closes while pressed, on two wires. No resistor |
| *Button:* J2 | 2-pin connector, 2.54 mm. Or solder the two wires straight in |
| Small parts | zip tie, heat-shrink tube or tape, USB cable and charger |

Other original-ESP32 boards work with the same wiring, but their pins are in other places, so these hole numbers do not apply.

## Parts side

With a **T568B** cable, the usual kind:

![Parts side of the perfboard, T568B cable](images/perfboard-parts-side.png)

With a **T568A** cable. Only the colours of pins 1, 2, 3 and 6 differ, the holes are the same:

![Parts side of the perfboard, T568A cable](images/perfboard-parts-side-t568a.png)

## Solder side

The same for both kinds of cable. Flipped left to right, so the column numbers run backwards. Thick silver lines are the pads to join. The red and violet lines are **insulated** wires.

![Solder side of the perfboard, mirrored](images/perfboard-solder-side.png)

## Cable wires

Go by the pin number. Beep each wire from its contact in the plug with a multimeter: colours alone are not safe. See [how to find pin 1](build-guide.md#find-pin-1).

> [!CAUTION]
> The 12.9 V pair, pins 1 and 2, is **orange on T568B but green on T568A**. Pin 3 is white/green or white/orange. Mix the two up and 12.9 V
> ends up where pin 3 belongs.

| Plug pin | T568B colour | T568A colour | Goes to |
|:---:|---|---|---|
| **1** | white/orange | white/green | ⛔ nothing, **12.9 V** |
| **2** | orange | green | ⛔ nothing, **12.9 V** |
| 3 | white/green | white/orange | hole F19 |
| 4 | blue | blue | hole I19 |
| 5 | white/blue | white/blue | nothing |
| 6 | green | orange | nothing |
| 7 | white/brown | white/brown | hole G15 |
| 8 | brown | brown | hole H15 |

![Plug pins, T568B wire colours and where each wire goes](images/perfboard-plug.png)

![Plug pins, T568A wire colours and where each wire goes](images/perfboard-plug-t568a.png)

## Assemble

1. [Program the ESP32](build-guide.md#4-program-the-esp32) over USB first.
2. Remove about 5 cm of the cable's jacket. Cut wires 1, 2, 5 and 6 short at different lengths and **insulate each one separately**.
3. Fit R1 in F14 and F18, and R2 in I14 and I18. Either way round is fine.
4. Solder R1's lead at F14 to that pad only. Join G14 to H14 with a bit of cut-off lead.
   *Without the change of modes:* bend R1's lead over G14 and H14 and solder it to all three pads. Then leave out the wire in step 9.
5. Solder wires 7 and 8 into G15 and H15, wire 3 into F19 and wire 4 into I19. Join them to their neighbours as drawn.
6. For the button, fit J2 in L16 and M16. Join L16 to H15 along K16, J16, I16 and H16, and M16 to M14 along M15. Keep L16 and M16 apart, and do not touch I14 or I18.
   The button's two wires can go either way round.
7. Drill F23 and I23 to about 3 mm and zip-tie the cable's jacket there.
8. Do the first two checks below, **then** fit the ESP32. Solder a pin strip into each of its two outermost rows. They go in columns 2
   and 13, USB at the board's edge. Join H13 to H14 and I13 to I14, and with the button M13 to M14.
9. For the change of modes, the left **inner** row has to be fitted along with the other two, in column 3. Then solder an insulated wire from **F14 to K3**, which is IO18. It must not touch J3 (IO26) or L3 (IO19).

### With the photodiode

1. Before the ESP32: fit R3 in H1 and L1, and J1 in N1 and O1. Join L1, M1 and N1. Keep N1 and O1 apart.
2. The left **inner** row in column 3 is needed here as well. Its 3V3 pin is O3.
3. Join H1 to H2 and L1 to L2. Add the insulated wire from O3 to O1. It passes over O2 and must not touch it.
4. Lead: **O1 (3V3)** to the BPW34's cathode, **N1** to its anode. Insulate both legs. If the two are swapped, nothing breaks, it just does not work.

### Change an existing board

For a board where R1 still goes to ground. Everything is on the **solder side**: one joint to open and one wire to add.

1. Load the new firmware first. It works with the old wiring too.
2. Unplug USB, the network cable and the photodiode.
3. **Open the joint between F14 and G14.** If R1's lead was bent down over G14 and H14, cut it between F14 and G14 and leave a clear gap. Leave G14, H14, H13, G15, H15 and the line to L16 as
   they are: they are the ground of cable wires 7 and 8 and of the button.
4. Solder an insulated wire, about 4 cm, from **F14** to **K3**. K3 is `IO18`, the fourth pin from the antenna end of the left inner row. Seen from the solder side that row is on the right: column 1 at the edge
   has the photodiode's joints, 2 is the outer row, 3 the inner one.
5. Measure before you plug anything in: F14 to G14 must **not** beep. F14 to K3 beeps. K3 to J3, L3 and K2 must not beep. Plug pin 3 to K3: about 220 Ω. Plug pins 7 and 8 to H13, and L16 to H13, still beep.

To go back, take the wire off and join F14 to G14 again.

## Check

1. **Unplugged, ESP32 not fitted.** Plug pin 3 to F14: about 220 Ω, and F14 to G14 open (pin 3 to pin 7 about 220 Ω if R1 goes to ground). Plug pin 4 to I14: about 1 kΩ. Pin 4 to pin 7: open. Pins 1 and 2:
   open to every pad on the board. I14 to H15 must not beep. L16 to M16 beeps only while the button is pressed. With the photodiode part: H1 to N1 about 10 kΩ, and N1 to O1 open while nothing is on J1.
2. **Plugged into the projector, 3D playing.** With the wire to K3, touch F14 to G14 with a jumper wire for this check. Black probe on H14, DC volts. F19: about 0.5 to 0.6 V. I14: about 1.4 V, never above 3.3 V.
   If anything differs, stop.
3. **Unplugged again, ESP32 fitted.** H14 to I14 must not beep. Then plug in the cable, connect USB and [start 3D](build-guide.md#5-use-it).

With the photodiode part and the ESP32 fitted, O1 must not beep to H1 or N1. Then with USB only, O1 to H1 is 3.3 V. If not, the pins of your ESP32 board are in
another order than drawn: its labels must say `IO33` at L2, `3V3` at O3 and `GND` at H2.

If the depth looks inside out, press the button briefly, or touch IO4 (hole M13) to GND.

## With a socket instead

A bare RJ45 socket does not fit perfboard holes. Use an **RJ45 breakout board** with screw terminals or an 8-pin header, and run four short
wires from its contacts 3, 4, 7 and 8 to the same holes: F19, I19, G15 and H15. Leave 1, 2, 5 and 6 empty. An uncut straight network cable then
goes to the projector. Do the same checks, because the numbers printed on a cheap breakout can be wrong.
