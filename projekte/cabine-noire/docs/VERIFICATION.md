# What has been checked, and what has not

Version 2.5, 6 December 2026. All checks run in code on the same meshes that are exported as STL (`source/nn_mono4.py`, function `run_checks4`). Volumes are intersection volumes in mm3. A check counts as failed above 1 mm3.

## Checked in CAD

| Check | How | Result |
|---|---|---|
| Parts fit the printer | bounding box of each of the 100 printed pieces against 340 x 320 x 340 mm with a 5 mm margin | 0 fail |
| Meshes are closed solids | every part converted to a manifold solid | 0 fail |
| Parts do not overlap when assembled | 275 pairs of neighbouring parts intersected | 0 overlaps |
| The overlap test itself works | two cubes overlapping by a known 500 mm3 | reports 500.0 |
| Bolts are in the thread | each of 53 bolts pulled 0.8 mm along its axis must hit the nut thread | 53 of 53 engaged |
| Every part can be put in | 100 parts, each moved along its path in assembly order with all earlier parts in place, 1727 positions | 0 collisions |
| The path test itself works | a key cap pulled out through the front panel and the knob pushed in through the wall | both reported as blocked |
| Every bolt can be driven | a solid in the shape of the straight driver placed on each bolt head, against all parts already in place | 53 of 53 free |
| T-key | the same with a 40 mm handle swept round | free on 22 bolts, blocked on 31 |
| Gears mesh without collision | knob turned through two tooth pitches in 2.5 degree steps | 0 on all three meshes |
| Full turn of the table | 120 positions over five knob turns, every moving part against every fixed part and each other | 0 collisions |
| The mesh test itself works | pinion turned the wrong way | reports 28.3 mm3 |
| Gears cannot come off | idler and table gear lifted 2 mm hit their retainers; pinion lifted 3 mm hits the shaft | blocked |
| Knob cannot be pulled out or pushed in | 2 mm either way | blocked by gear hub, pin and wall |
| Buttons | 1.5 mm travel free, cap cannot leave through the front, switch plate held by stops and keeper | pass |
| Grille comes out without tools | 16 positions of the lift-and-tilt path; straight pull must be blocked | path free, straight pull blocked |
| Holders | seated without overlap, straight pull blocked, lift 5 mm then pull is free | 10 of 10 pass |
| Files slice | all 48 STL files sliced in PrusaSlicer 2.7.2 with four profiles | 0 errors |
| Wire paths | 4 x 4 mm probe from LED channel to switch plate, from power jack to switch plate, from fans into the rear base | clear (the LED probe starts inside the strip it comes from) |

## Not checked

- **Nothing has been printed.** Real prints shrink, sag and string. Clearances in the model are nominal.
- **Thread fit.** The nut thread has 0.35 mm radial clearance. Whether that is right for your printer is what the test coupon is for.
- **Gears in plastic.** The mitre gears are a geometric approximation (Tredgold). They mesh in CAD; how smoothly they run printed is unknown.
- **Airflow.** Not calculated. Grille, filter and exhaust slots sit in series and ordinary 120 mm case fans have little static pressure. It may need stronger fans or a thinner filter.
- **Printing without supports.** Not designed for it yet. Several parts have bridges longer than 30 mm and the rounded outer edges are awkward on the bed side. See [PRINTING.md](PRINTING.md).
- **Weight.** 5.6 kg of plastic with light settings. The grille was lightened in 2.5; the rest of the weight is wall area and can only come down with a smaller or simpler booth.
- **Pegboard pitch.** The slots are 5 x 15 mm. Our own holders fit in CAD. Holders made for commercial pegboards have not been tried.
- **Alignment.** The halves are located by their bolts only. There are no dowels or tongues at the seams.
- **Hands.** The checks know the size of the driver, not the size of your hand.
- **Strength, heat, long-term use.** Unknown.

## History of what the checks found

Version 2.3 passed the overlap test and still could not be assembled. The assembly-path check, added for 2.4, found:

1. the knob shaft carried a mitre gear wider than the hole it had to pass through;
2. six bolts sat in an 11 mm pocket behind ribs, too short for a 23 mm bolt;
3. the ceiling halves were 4 mm wider on each side than the opening between the liners;
4. the switch plate had horizontal pins but slid in vertically;
5. the T-key handle could not turn inside the hollow walls;
6. there was no wire passage from the rear module to the base.

All six were redesigned in 2.4. We keep this list here on purpose: a model that only passes a static overlap test is not proven to assemble.
