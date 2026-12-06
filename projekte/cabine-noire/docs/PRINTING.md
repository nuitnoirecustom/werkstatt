# Printing

**Status: not test-printed yet.** The numbers below come from slicing every file, not from a real print. Print the test coupon first.

## How much plastic and time

47 STL files, 100 printed pieces (the quantity is in the file name: `_x33` = 33 pieces), about 19 plates on a 340 x 320 mm bed.

All files were sliced with PrusaSlicer 2.7.2: 0.4 mm nozzle, 0.2 mm layers, PLA at 1.24 g/cm3, no supports, no brim. Speeds were set close to a Bambu Lab H2S (outer wall 200 mm/s, inner wall 300 mm/s, infill 270 mm/s, flow limited to 25 mm3/s). Bambu Studio will give somewhat different numbers.

| Profile for body parts | Plastic | Print time |
|---|---|---|
| Standard: 2 walls, 5 top and 3 bottom layers, 15 % grid infill | 6.6 kg | 157 h |
| Light: 2 walls, 4 top and 3 bottom layers, 10 % rectilinear infill | 5.9 kg | 146 h |
| **Recommended: 2 walls, 3 top and 3 bottom layers, 10 % rectilinear infill** | **5.6 kg** | **142 h** |
| Lightest: 2 walls, 3 top and 3 bottom layers, lightning infill | 4.6 kg | 140 h |
| Recommended profile with automatic supports everywhere (organic, 40 degree threshold) | 6.1 kg | 169 h |

Gears, bolts, tools, knob, key caps and the switch plate were always sliced stronger: 4 walls, 30 % infill.

Why it is not lighter: the booth has about 2.3 m2 of wall (outer shell, white liners, the floor over the gears, the rear fan box, the grille). At these settings one square metre of wall costs roughly 2 to 2.5 kg, almost regardless of its thickness. Thick-looking zones are already nine tenths empty inside. Lightning infill removes almost all infill and saves another kilogram, but leaves the zones around the bolt threads hollow, so we do not recommend it for the base, walls, roof and rear module.

Three top layers are enough here because the top side of nearly every body part and liner in its print position is the hidden side.

## Test coupon first

`stl/test_coupon.stl` (100 x 22 x 22 mm, about 25 g) checks the three things that cannot be proven in CAD:

- three threaded holes with radial clearance 0.25 / 0.35 / 0.45 mm (marked with 1, 2, 3 notches). The model uses 0.35. Print one `bolt_18` and try it in all three.
- two pin holes, 4.04 mm (tight fit, as on the knob shaft) and 4.2 mm (sliding fit, as in the gear hub). Print `drive_pin` and try both.
- one 5 x 15 mm slot in a 5 mm tab, same as the walls. Print one `acc_L_hook1` and hang it.

Print the coupon twice, once as it is and once lying on its long side: the booth has threads in both directions.

## Notes on printing

- Bolts print head down. The thread has 45 degree flanks and needs no support.
- Threads in the body parts are held by the walls around the hole. If the coupon thread strips, print the body parts with 3 walls.
- Files are already turned to the print position chosen by the script (least overhang, then largest contact with the bed). Looks were not optimised: check in the slicer where the seam and the layer lines end up on visible faces.
- Bambu Lab lists a maximum overhang of 55 degrees and a maximum bridge of 30 mm for PLA Basic. Several parts go beyond that and need supports, see the column "overhang". Supports are only included in the last row of the table above. Many of the flagged overhangs are short bridges that print without them, so the real figure lies between the two rows.
- The outer shell has rounded edges (R 14). On parts printed with the outer skin on the bed these edges start as a steep overhang. Expect supports or a rougher edge there; this has to be settled on a real print.
- The two grille halves print standing (294 mm tall on a 16 mm footprint) with 1.6 mm walls: use a brim and moderate speed.

## Print list

Size is X x Y x Z in the print position. Plastic and time are per piece with the recommended profile. Overhang is the area of faces that hang more than 45 degrees (bridges included).

### Base

| File | Qty | Position | Size, mm | Plastic, g | Time, h | Overhang, cm2 |
|---|---|---|---|---|---|---|
| `base_R.stl` | 1 | as modelled | 272 x 330 x 58 | 412 | 8.1 | 62 |
| `base_L.stl` | 1 | as modelled | 250 x 330 x 58 | 402 | 7.9 | 65 |

### Body

| File | Qty | Position | Size, mm | Plastic, g | Time, h | Overhang, cm2 |
|---|---|---|---|---|---|---|
| `side_L.stl` | 1 | left face down | 300 x 330 x 26 | 313 | 7.4 | 46 |
| `side_R.stl` | 1 | right face down | 300 x 330 x 26 | 313 | 7.4 | 46 |
| `roof_L.stl` | 1 | upside down | 250 x 330 x 30 | 304 | 7.0 | 63 |
| `roof_R.stl` | 1 | upside down | 250 x 330 x 30 | 297 | 6.8 | 63 |

### Rear module

| File | Qty | Position | Size, mm | Plastic, g | Time, h | Overhang, cm2 |
|---|---|---|---|---|---|---|
| `rear_side_L.stl` | 1 | left face down | 300 x 110 x 46 | 235 | 4.7 | 36 |
| `rear_side_R.stl` | 1 | right face down | 300 x 110 x 46 | 235 | 4.7 | 36 |
| `rear_base_L.stl` | 1 | right face down | 79 x 110 x 250 | 200 | 3.8 | 61 |
| `rear_base_R.stl` | 1 | left face down | 79 x 110 x 250 | 197 | 3.8 | 60 |
| `back_panel_R.stl` | 1 | front face down | 224 x 300 x 6 | 151 | 3.5 | 0 |
| `back_panel_L.stl` | 1 | front face down | 224 x 300 x 6 | 151 | 3.5 | 0 |
| `rear_roof_L.stl` | 1 | right face down | 51 x 110 x 250 | 147 | 3.0 | 34 |
| `rear_roof_R.stl` | 1 | left face down | 51 x 110 x 250 | 145 | 2.9 | 33 |

### Liners

| File | Qty | Position | Size, mm | Plastic, g | Time, h | Overhang, cm2 |
|---|---|---|---|---|---|---|
| `side_liner_R.stl` | 1 | right face down | 298 x 324 x 4 | 190 | 4.4 | 0 |
| `side_liner_L.stl` | 1 | left face down | 298 x 324 x 4 | 190 | 4.4 | 0 |
| `ceiling_R.stl` | 1 | upside down | 220 x 328 x 8 | 186 | 3.9 | 0 |
| `ceiling_L.stl` | 1 | upside down | 220 x 328 x 8 | 186 | 4.0 | 0 |
| `floor_R.stl` | 1 | as modelled | 220 x 324 x 7 | 108 | 2.5 | 0 |
| `floor_L.stl` | 1 | as modelled | 220 x 324 x 7 | 108 | 2.5 | 0 |

### Grille and filter

| File | Qty | Position | Size, mm | Plastic, g | Time, h | Overhang, cm2 |
|---|---|---|---|---|---|---|
| `cassette_L.stl` | 1 | as modelled | 220 x 16 x 294 | 191 | 9.9 | 90 |
| `cassette_R.stl` | 1 | as modelled | 220 x 16 x 294 | 191 | 10.0 | 90 |
| `filter_support_L.stl` | 1 | front face down | 224 x 299 x 3 | 47 | 1.3 | 0 |
| `filter_support_R.stl` | 1 | front face down | 224 x 299 x 3 | 46 | 1.3 | 0 |

### Mechanics and buttons

| File | Qty | Position | Size, mm | Plastic, g | Time, h | Overhang, cm2 |
|---|---|---|---|---|---|---|
| `table_gear.stl` | 1 | as modelled | 164 x 164 x 49 | 86 | 2.3 | 2 |
| `turntable_disc.stl` | 1 | upside down | 210 x 210 x 10 | 77 | 1.7 | 2 |
| `idler_gear.stl` | 1 | as modelled | 132 x 132 x 6 | 44 | 1.2 | 0 |
| `knob.stl` | 1 | front face down | 36 x 36 x 60 | 14 | 0.5 | 1 |
| `switch_plate.stl` | 1 | rear face down | 56 x 35 x 20 | 8 | 0.4 | 0 |
| `pinion_bevel.stl` | 1 | as modelled | 36 x 36 x 13 | 6 | 0.3 | 3 |
| `bevel_drive.stl` | 1 | front face down | 27 x 27 x 24 | 4 | 0.2 | 2 |
| `button_cap_x2.stl` | 2 | as modelled | 26 x 15 x 26 | 4 | 0.2 | 2 |
| `plate_keeper.stl` | 1 | front face down | 65 x 36 x 3 | 3 | 0.1 | 0 |
| `drive_pin.stl` | 1 | as modelled | 4 x 4 x 16 | 0 | 0.0 | 0 |

### Fasteners and tools

| File | Qty | Position | Size, mm | Plastic, g | Time, h | Overhang, cm2 |
|---|---|---|---|---|---|---|
| `tool_square_driver.stl` | 1 | left face down | 17 x 17 x 70 | 8 | 0.5 | 0 |
| `tool_square_key.stl` | 1 | as modelled | 78 x 40 x 8 | 5 | 0.1 | 0 |
| `bolt_26_x18.stl` | 18 | upside down | 16 x 16 x 31 | 3 | 0.2 | 0 |
| `bolt_18_x33.stl` | 33 | upside down | 16 x 16 x 23 | 3 | 0.2 | 0 |
| `axle_18.stl` | 1 | upside down | 16 x 16 x 23 | 3 | 0.2 | 0 |
| `retainer_9.stl` | 1 | upside down | 22 x 22 x 12 | 2 | 0.1 | 0 |

### Holders

| File | Qty | Position | Size, mm | Plastic, g | Time, h | Overhang, cm2 |
|---|---|---|---|---|---|---|
| `acc_L_bottles4.stl` | 1 | front face down | 58 x 62 x 136 | 63 | 1.7 | 25 |
| `acc_L_shelf5.stl` | 1 | front face down | 74 x 42 x 176 | 60 | 1.5 | 20 |
| `acc_R_shelf5.stl` | 1 | front face down | 74 x 42 x 176 | 60 | 1.5 | 20 |
| `acc_L_tools3.stl` | 1 | front face down | 44 x 42 x 96 | 24 | 0.8 | 7 |
| `acc_R_airbrush2_x2.stl` | 2 | upside down | 64 x 56 x 42 | 11 | 0.4 | 9 |
| `acc_R_hook1.stl` | 1 | front face down | 48 x 60 x 18 | 6 | 0.2 | 4 |
| `acc_L_hook1_x3.stl` | 3 | front face down | 48 x 60 x 18 | 6 | 0.2 | 4 |

## Plates (one possible split)

1. side_L, drive_pin
2. side_R
3. side_liner_L
4. side_liner_R
5. base_R, cassette_L, button_cap, bolt_26
6. base_L, rear_roof_L, rear_roof_R, tool_square_key, tool_square_driver
7. roof_L, cassette_R, plate_keeper, switch_plate, bevel_drive, retainer_9, bolt_26
8. roof_R, acc_R_airbrush2, acc_L_shelf5, acc_R_shelf5, bolt_26
9. ceiling_L, rear_base_L, rear_base_R, acc_L_bottles4, bolt_26
10. ceiling_R, acc_L_hook1, acc_R_hook1, acc_L_tools3, bolt_26, bolt_18
11. floor_L, pinion_bevel, knob, bolt_18, axle_18
12. floor_R
13. back_panel_L
14. back_panel_R
15. filter_support_L
16. filter_support_R
17. turntable_disc
18. rear_side_L, rear_side_R
19. table_gear, idler_gear
