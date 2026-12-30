# Perfboard build

The simplest way to solder the bridge: one ESP32 board, two resistors and a cut network cable on a 5 × 7 cm perfboard. The circuit is the
one in the [build guide](build-guide.md#3-wiring), which works on the VPL-HW40ES. **This layout itself has not been built yet.**

A [photodiode](build-guide.md#optional-a-photodiode-instead-of-the-cable-or-next-to-it) can be added, now or later: one more resistor, two wires and a
screw terminal. **It has not been tested on hardware yet**, so try it on a breadboard first. Without it, leave those parts out; the firmware is the same.

## Circuit

![Circuit of the bridge with the optional photodiode](images/perfboard-circuit.png)

> [!CAUTION]
> Cable wires 1 and 2 carry **12.9 V**. Insulate each of them separately and connect them to nothing.

## Parts

| Part | What to get |
|---|---|
| ESP32 board | D1 mini ESP32, also sold as MH-ET LIVE MiniKit, with an **ESP32-WROOM-32** |
| Perfboard | 5 × 7 cm, 18 × 24 holes, 2.54 mm, **separate round pads**. Not stripboard: its strips would join the wrong holes |
| R1 | **220 Ω**, ¼ W (not tried yet, but should be fine), or the tested 200 Ω |
| R2 | **1 kΩ**, ¼ W |
| Network cable | any with all 8 wires. Cut one plug off |
| Pin strips | two, 10 pins each. They usually come with the ESP32 |
| *Photodiode:* R3 | **10 kΩ**, ¼ W |
| *Photodiode:* BPW34 | with a two-wire lead, up to about 2 m |
| *Photodiode:* screw terminal | 2 poles, 5.08 mm. Or solder the lead straight into L20 and N20 and tie it to the network cable |
| Small parts | zip tie, heat-shrink tube or tape, USB cable and charger |

Other original-ESP32 boards work with the same wiring, but their pins are in other places, so these hole numbers do not apply.

## Parts side

![Parts side of the perfboard](images/perfboard-parts-side.png)

## Solder side

Flipped left to right, so the column numbers run backwards. Thick silver lines are the pads to join.

![Solder side of the perfboard, mirrored](images/perfboard-solder-side.png)

## Cable wires

Find each wire with a multimeter from the plug's contacts. Colours differ between cables. See [how to find pin 1](build-guide.md#find-pin-1).

| Plug pin | Goes to | T568B colour |
|:---:|---|---|
| **1 and 2** | ⛔ nothing, **12.9 V** | white/orange, orange |
| 3 | hole F19 | white/green |
| 4 | hole I19 | blue |
| 7 | hole G15 | white/brown |
| 8 | hole H15 | brown |
| 5 and 6 | nothing | white/blue, green |

## Assemble

1. [Program the ESP32](build-guide.md#4-program-the-esp32) over USB first.
2. Remove about 5 cm of the cable's jacket. Cut wires 1, 2, 5 and 6 short at different lengths and **insulate each one separately**.
3. Fit R1 in F14 and F18, and R2 in I14 and I18. Either way round is fine.
4. Bend R1's lead at F14 down over G14 and H14, and solder it to all three pads.
5. Solder wires 7 and 8 into G15 and H15, wire 3 into F19 and wire 4 into I19. Join them to their neighbours as drawn.
6. Drill F23 and I23 to about 3 mm and zip-tie the cable's jacket there.
7. Do the first two checks below, **then** fit the ESP32. Solder a pin strip into each of its two outermost rows. They go in columns 2
   and 13, USB at the board's edge. Join H13 to H14 and I13 to I14.

### With the photodiode

Do this before fitting the ESP32 (step 7), or with it unplugged from USB.

1. Fit R3 in H1 and L1, next to the ESP32's edge. Join H1 to H2 and L1 to L2.
2. Fit the screw terminal in L20 and N20, its openings towards the board's edge.
3. On the solder side, run two **insulated** wires: L2 to L20, and O3 to N20. They cross other pads and must not touch them.
4. O3 is the ESP32's 3V3, in the **second** row from the left edge. Besides the two outer strips, that hole needs one pin: snap a single one off a strip.
5. Lead: BPW34 anode to L20, cathode to N20. Insulate both of its legs, and mark the anode wire.

The labels printed on your ESP32 board decide: next to L2 it must say `IO33`, at O3 `3V3` and at H2 `GND`.

## Check

1. **Unplugged, ESP32 not fitted.** Plug pin 3 to pin 7: about 220 Ω. Plug pin 4 to I14: about 1 kΩ. Pin 4 to pin 7: open. Pins 1 and 2:
   open to every pad on the board.
2. **Plugged into the projector, 3D playing.** Black probe on H14, DC volts. F19: about 0.5 to 0.6 V. I14: about 1.4 V, never above 3.3 V.
   If anything differs, stop.

   With the photodiode, before the ESP32 is fitted and with the lead loose: H2 to L20 about 10 kΩ, O3 to N20 beeps, L20 to N20 open, N20 to H2 open.
   Then connect the lead and use the diode test: about 0.6 V or less with red on L20 and black on N20, and in the shade nothing the other way round.
3. **Unplugged again, ESP32 fitted.** H14 to I14 must not beep. Then plug in the cable, connect USB and [start 3D](build-guide.md#5-use-it).

With the photodiode and the ESP32 fitted, N20 to H14 must not beep either: that would short out the 3.3 V.

If the depth looks inside out, touch IO4 (hole M13) to GND once.

## With a socket instead

A bare RJ45 socket does not fit perfboard holes. Use an **RJ45 breakout board** with screw terminals or an 8-pin header, and run four short
wires from its contacts 3, 4, 7 and 8 to the same holes: F19, I19, G15 and H15. Leave 1, 2, 5 and 6 empty. An uncut straight network cable then
goes to the projector. Do the same checks, because the numbers printed on a cheap breakout can be wrong.
