# Printed box for the perfboard

A small box for the [soldered perfboard](../../docs/perfboard.md), with 3D glasses on the lid: air slots in one lens, the button in the other. 75 x 58 x 22 mm. **Printed on 2026-12-31 and working** with the owner's board. The photodiode holder has not been used yet.

![The closed box: 3D glasses on the lid, a red button in the right lens](box-closed.png)

## Does it fit your board?

It is made for the 5 x 7 cm perfboard version, with everything where the [hole-by-hole guide](../../docs/perfboard.md) puts it, except for two things:

- **The button sits on the board.** The guide's drawings have it on two wires at J2. Here it is a 6 x 6 mm push button, about 6 mm tall, soldered into holes **L16, L19, N16 and N19**. L16 is GND. Join N16 to M16 with solder, that is IO4. Do not fit J2.
- **The network cable leaves on the USB side**, at the other end of that side from the USB socket.

Check with a multimeter, unplugged: M16 to L16 beeps only while the button is pressed.

## Print

Open `box-for-the-3d-sync-bridge.3mf`, it has all four parts. Or take them one by one:

| File | Part |
|---|---|
| `base.stl` | Base |
| `lid.stl` | Lid, lies upside down |
| `cap.stl` | Button cap, lies upside down |
| `sensor_holder.stl` | Holder for the photodiode, optional |

No supports. Print them the way the files open.

## Put it together

![The opened box: board in the base, lid and button cap above it](box-open.png)

*The board is a simplified drawing, without most of its wires.*

1. Cover the ends of network wires 1 and 2, with tape for example. If they are soldered to pads of their own, cover those on both sides. They carry **12.9 V**. On a T568B cable these are the white/orange and orange wires.
2. Lay the board in, with the USB socket and the photodiode's pins at their openings, and the network cable in its slot.
3. Put a cable tie tightly round the network cable, just inside the front wall. It stops the cable from being pulled out.
4. Put the loose cap on the button, then click the lid on over it. A press on the cap must click.

To open it, pry at the slit in the back.

The status light shows through the small round hole. The photodiode's plug goes in through the opening on the left.

**Photodiode holder, not tried yet:** tape it next to the projector's infrared window, open side towards the projector.
