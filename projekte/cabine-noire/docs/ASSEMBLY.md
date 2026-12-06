# Assembly

**Not built in plastic yet.** This order was worked out in CAD: each part was moved along its path with all earlier parts in place, and each bolt was checked for room to insert it and to turn the driver. See [VERIFICATION.md](VERIFICATION.md). The Blender file plays the same sequence (Space).

## Tools

Both are printed and park inside the base.

- **Straight driver** (`tool_square_driver`, 17 mm round grip): works on all 53 bolts. It is the only tool that fits inside the hollow walls and the roof.
- **T-key** (`tool_square_key`, 40 mm handle): more torque, but it only has room to turn on 22 bolts (rear base to base, ceiling, back panel, gear axle and retainer, and one seam bolt in each of base and rear base).

Bolts are hand-tight. They are plastic: stop when the head sits flat.

## Bolts

| Joint | Qty | File | Where the head is |
|---|---|---|---|
| base half to base half | 2 | `bolt_18` | inside the base, right half |
| rear base half to half | 1 | `bolt_18` | inside the rear base (open underneath) |
| rear base to base | 4 | `bolt_18` | inside the rear base (open underneath) |
| table gear axle | 1 | `axle_18` | in the gear hub, under the turntable disc |
| idler gear retainer | 1 | `retainer_9` | on the idler post |
| side wall to base | 6 | `bolt_26` | inside the side wall, pointing down |
| rear side to rear base | 2 | `bolt_18` | inside the rear side, pointing down |
| side wall to rear side | 6 | `bolt_26` | inside the side wall, pointing back |
| roof half to roof half | 3 | `bolt_18` | inside the roof |
| side wall to roof | 6 | `bolt_26` | inside the side wall, pointing up |
| rear roof half to half | 1 | `bolt_18` | inside the rear roof |
| rear side to rear roof | 2 | `bolt_18` | inside the rear side, pointing up |
| rear roof to roof | 4 | `bolt_18` | inside the rear roof |
| ceiling to roof | 4 | `bolt_18` | sunk into the ceiling, visible from inside |
| back panel | 10 | `bolt_18` | on the back, visible |

In the finished booth only the ten back panel bolts and the four ceiling bolts can be reached directly. All others sit behind the liners, the ceiling, the floor or the turntable. To reach them, undo the steps below in reverse order.

## Order

1. **Base.** Push `base_L` and `base_R` together, two bolts through the seam from the right half.
2. **Rear base.** Join `rear_base_L` and `rear_base_R` (one bolt), then bolt the rear base to the base with four bolts. Work with the base upside down or on its side: the rear base is open underneath and that is where your hand goes.
3. **Buttons.** Push both `button_cap` pieces into the front panel from inside. Fix your switch board to `switch_plate`, slide the plate forward so its eight pins go through the caps, then drop `plate_keeper` into its grooves behind the plate.
4. **Gears.** `table_gear` on the centre post, then `axle_18`. `idler_gear` on its post, then `retainer_9`. `pinion_bevel` on the small post by the knob.
5. **Knob.** Hold `bevel_drive` in place behind the bearing block, push `knob` with its shaft in from the front through the wall, the block and the gear. Push `drive_pin` down through the gear hub and the shaft. Turn the knob: the table gear must follow.
6. **Tools.** Lay the driver and the T-key in their places in the base. You will need the driver again, so do this last if you prefer.
7. **Side walls.** Set `side_L` and `side_R` on the base. Three bolts each, from inside the hollow wall, pointing down.
8. **Floor.** Drop in `floor_L` and `floor_R`.
9. **Rear sides.** Set `rear_side_L` and `rear_side_R` on the rear base, one bolt each pointing down. Then three bolts each from inside the main side wall, pointing back into the rear side.
10. **Filter plate.** Slide `filter_support_L` and `filter_support_R` down into their slots. They cannot be put in after the rear roof.
11. **Roof.** Join `roof_L` and `roof_R` with three seam bolts, set the roof on the walls, three bolts each side from inside the wall, pointing up.
12. **Rear roof.** Join the halves (one bolt), set it on, one bolt each side from the rear side pointing up, four bolts forward into the roof.
13. **Wiring.** LED wires go from the ceiling holes through the roof and down the left wall into the base. Fan and power wires go from the rear module through the two holes into the base.
14. **Side liners.** Lift each `side_liner` 3 mm, bring it to the wall and lower it into the groove. From now on the wall bolts are covered.
15. **Ceiling.** Lift `ceiling_L` and `ceiling_R` straight up between the liners, two bolts each. The ceiling edges now hold the liners. Press the LED strip into the channels.
16. **Filter and grille.** Put the filter mat against the filter plate. Stand each `cassette` half on the floor leaning back, slide its foot towards the rear, lift it over the floor lip and let it drop behind the lip. To take it out, do the reverse: lift 4 mm, pull the foot forward, lower, tilt out.
17. **Turntable.** Drop `turntable_disc` onto the three pins of the gear hub. Lift it off again before you take the grille out.
18. **Back panel.** Screw the fans to `back_panel_L` and `back_panel_R` with their own screws, then ten bolts from behind.
19. **Holders.** Push the teeth of a holder into the slots and let it drop 5 mm. To remove: lift 5 mm, pull.

## What is not bolted, and why

The side liners, the floor, the grille halves, the filter plate and the turntable disc are held by grooves, lips and the parts next to them, not by bolts. They are the parts you take out to clean.
