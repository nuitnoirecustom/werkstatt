# Cabine Noire · Monolith

**A 3D-printable airbrush spray booth with a knob-driven turntable, printed bolts and a hidden mechanism. Free to print.**

By [Nuit Noire Custom](https://nuitnoirecustom.ch), a car customisation studio in Marthalen, Switzerland. We designed it for our own airbrush work on small parts and are sharing it.

![Cabine Noire Monolith, front view](images/01_front.jpg)

> [!IMPORTANT]
> **Status: v2.5, checked in CAD, not test-printed yet.**
> Every part has been checked by code for fit, assembly path and tool access (see [docs/VERIFICATION.md](docs/VERIFICATION.md)). No part has been printed so far. Thread clearance, gear mesh in plastic and airflow are unproven. If you print it now, you are an early tester: start with the [test coupon](docs/PRINTING.md#test-coupon-first), not with five kilograms of filament.

## What it is

- **Outside:** 500 x 445 x 388 mm. **Working chamber:** 440 x 328 x 292 mm.
- **Turntable:** 210 mm disc in the floor. A knob on the front turns it through printed gears (mitre pair, then 16 : 64 : 80 spur gears, 5 knob turns per table turn). The disc lifts off without tools.
- **Extraction:** a two-layer grille with no straight line of sight (two thin slotted walls in one printed part), a filter mat behind it, then two 120 mm fans in the rear module.
- **Light:** three channels in the ceiling for 10 mm LED strip.
- **Pegboard:** 5 x 15 mm through-slots on both side walls (84 each) and on the roof (114). Five kinds of printed holders are included, from a single hook to a five-point tray.
- **Buttons:** two printed key caps on guide pins. They press tactile switches on a small board that you supply.
- **Fasteners:** 53 printed bolts, 10 mm thread, square drive. No glue, no magnets, no threaded inserts. Printed driver and key included.
- **Printer:** every part fits a 340 x 320 x 340 mm bed (designed around the Bambu Lab H2S). 100 printed pieces in 47 files.

![Exploded view](images/03_exploded.jpg)

| | |
|---|---|
| ![Rear module with exhaust slots](images/02_rear.jpg) | ![Side wall with holders](images/08_accessories.jpg) |
| ![Gear train in the base](images/04_mechanics.jpg) | ![Mitre gears behind the knob](images/05_drive.jpg) |

![Switch plate with its keeper, and the straight driver parked in the base](images/06_buttons.jpg)

### Assembly sequence

![Disassembly and assembly](images/assembly.gif)

The same sequence is inside the Blender file: press Space. Every part moves along the path that was checked for collisions.

## What you need to buy

| Part | What the model expects |
|---|---|
| 2 fans | 120 x 120 x 25 mm, 105 mm hole spacing, fixed to the back panel with their own screws |
| Filter mat | fills a space of 432 x 300 x 20 mm, cut to size |
| LED strip | up to 10 mm wide, three channels of 428 mm each (10.6 x 6 mm) |
| 2 tactile switches on a strip of perfboard | switches 28 mm apart, board no taller than 15 mm, 6.5 mm from board back to switch top |
| DC panel jack | 8.2 mm hole in the rear base |
| Power supply, wire | to match your fans and LED strip |

The printed parts carry the wires: from the ceiling down the left wall into the base, and from the rear module forward into the base.

## Printing

Short version: about **5.6 kg of PLA** with the recommended light settings (2 walls, 10 % infill), about **19 plates**, about **142 hours**. With lightning infill it is 4.6 kg. These figures come from slicing every file, without supports, not from a real print. With supports everywhere the slicer asks for them it is 6.1 kg and 169 hours. Full list with quantities, print positions, settings and the test coupon: [docs/PRINTING.md](docs/PRINTING.md).

## Assembly

The order matters: many bolts sit inside the hollow side walls and are covered later by the white liners. Step by step: [docs/ASSEMBLY.md](docs/ASSEMBLY.md).

## Safety

- Made for **water-based acrylic paints**. Do not spray solvent-based or other flammable paints in it: the fans, switches and LED strip are ordinary parts and are not protected against igniting vapour.
- A filter mat catches overspray. It does not make the air safe to breathe. Wear a respirator suited to your paint and ventilate the room.
- PLA softens in heat. Keep the booth away from heaters and out of a hot car.
- You wire it yourself. Use a low-voltage supply and fuse it. If you are unsure, ask an electrician.
- No warranty of any kind. You build and use it at your own risk.

## Files

| Folder | Content |
|---|---|
| `stl/` | all printed parts in print position, millimetres, plus `test_coupon.stl` |
| `model/` | `NN_monolith_v2_5.blend` (with fans, filter and LED as reference bodies; untick the collection "7 Bought parts" to hide them) and `NN_monolith_v2_5_print.blend` (printed parts only). Both contain the assembly animation (frame 1 assembled, frame 394 everything apart with no part overlapping another, back together by frame 772) and a working gear rig: turn the knob and the table follows |
| `source/` | the Python scripts that build the whole model in Blender and run the checks |
| `docs/` | printing, assembly, verification |
| `images/` | renders |

## How it was made

The booth is modelled as code: Python scripts build every part in Blender, then check the result. We wrote them together with Claude, Anthropic's AI model. Dimensions are parameters at the top of the scripts, so you can rebuild it in another size. See [source/README.md](source/README.md).

The idea of a printed booth with a knob-driven turntable came from a reel by @odemir_atelier. Cabine Noire is an independent design with its own shape, dimensions and parts. None of their files or measurements were used.

## Licence

[CC BY-NC-SA 4.0](LICENSE). In short:

- print it, change it and share it, free of charge;
- credit **Nuit Noire Custom** and link to this repository;
- do not sell the files or prints of them;
- share your changed version under the same licence.

Want a printed booth, or a commercial licence? Write to [info@nuitnoirecustom.ch](mailto:info@nuitnoirecustom.ch).

## Feedback

Printed the coupon or a part? Open an issue and tell us what fitted and what did not, with your printer, material and settings. That is exactly the information this version is missing.

---

### Kurz auf Deutsch

Cabine Noire ist eine 3D-druckbare Airbrush-Absaugkabine von Nuit Noire Custom (Marthalen ZH): Drehteller mit Drehknopf, zweilagiges Gitter, Filter und zwei 120-mm-Lüfter, LED-Kanäle, Lochwände für Halter, 53 gedruckte Schrauben mit Vierkantantrieb. Alle Teile passen auf ein Druckbett von 340 x 320 mm. **Stand v2.5: im CAD geprüft, noch nicht gedruckt.** Zuerst den Testkörper drucken. Nur für Farben auf Wasserbasis. Lizenz CC BY-NC-SA 4.0: kostenlos drucken und anpassen, Namensnennung, kein Verkauf.
