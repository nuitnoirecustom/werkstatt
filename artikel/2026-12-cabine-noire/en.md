---
title: "Cabine Noire: our 3D-printable airbrush booth, free to print"
description: "An airbrush spray booth you print yourself: knob-driven turntable, printed bolts, free files. Checked in CAD, not printed yet."
date: 2026-12-06
slug: cabine-noire-3d-printed-airbrush-booth
status: open
vehicle: "Cabine Noire · Monolith"
topic: "3D printing · Airbrush · A tool for the bench"
cover: bilder/titel.jpg
---

> [!NOTE]
> **Status 6 December 2026:** the booth is fully designed and checked in CAD. Not a single part has been printed yet. All files are free to download; every result is in the log below, with the date.

![Cabine Noire from the front](bilder/titel.jpg "Render, not a photo: Cabine Noire in the Monolith shape")

## Why a booth

For airbrush work on small parts we wanted a spray booth that sits on the bench, pulls the overspray out through the back and holds the part on a turntable. Buying one would have been easier. We wanted one that fits our work and that we can print, take apart and repair ourselves.

The idea of printing such a booth and driving the turntable from a knob came from a reel by @odemir_atelier. The shape, the dimensions and every part of Cabine Noire are our own design.

## What it does

- **Outside** 500 × 445 × 388 mm, **working chamber** 440 × 328 × 292 mm.
- **Turntable** 210 mm across. A knob on the front turns it through printed gears: five turns of the knob for one turn of the table.
- **Extraction:** a two-layer grille with no straight line of sight, a filter mat behind it and two 120 mm fans.
- **Light:** three channels in the ceiling for LED strip.
- **Pegboard slots** on both sides and on the roof, with five kinds of printed holders.
- **53 printed bolts** with a 10 mm thread and a square drive. No glue, no magnets, no threaded inserts.
- All 100 parts fit a 340 × 320 mm print bed.

![The booth taken apart](bilder/zerlegt.jpg "Render: 100 printed parts, 53 of them bolts")

## How it was made

The booth is designed as code. Python scripts build every part in Blender and then check the result. We wrote them together with Claude, Anthropic's AI model. The dimensions are parameters at the top of the scripts, so anyone who needs another size can generate the booth again.

![Gears in the base](bilder/getriebe.jpg "Render: gears in the base, key caps on the left, the knob at the front")

## What did not work

Version 2.3 passed our check: no part overlapped another. It still could not be assembled. We had only checked whether the parts run into each other once they are in place. We had not checked whether they can get there.

A second check showed it. It moves every part along its path, in assembly order, with all earlier parts already in place, and it puts a solid in the shape of the driver on every bolt head. It found six places:

1. The knob shaft carried a mitre gear wider than the hole it had to pass through.
2. Six bolts sat in a pocket 11 mm deep behind ribs. The bolt is 23 mm long.
3. The ceiling halves were 4 mm wider on each side than the opening between the side walls.
4. The plate behind the key caps had horizontal pins but slid in vertically.
5. The T-key could not turn inside the hollow walls.
6. There was no wire passage from the fan box into the base.

## What we changed

- Knob and shaft are now one part, pushed in from the front. The mitre gear is a separate part on the shaft, held by a cross pin.
- The six bolts moved into the main wall, where they can be reached.
- The ceiling is narrower and is lifted up between the side walls.
- The switch plate comes in from behind and is locked by a drop-in keeper.
- A straight driver with a round grip fits inside the walls. The T-key stays for the bolts that have room around them.
- Two openings lead the wires from the fan box into the base.

![Mitre gears behind the knob](bilder/antrieb.jpg "Render: knob with shaft, mitre gears and cross pin")

## How we checked

- 275 pairs of neighbouring parts: no overlap.
- 100 parts on their way into place, 1727 positions: no collision.
- The driver on all 53 bolts: room everywhere. The T-key can turn on only 22.
- One full turn of the table in 120 positions: no collision.
- We tested every check on a case that has to fail. A key cap pulled out through the front panel is reported as blocked.

![Disassembly and assembly](bilder/montage.gif "Animation: every part leaves along the checked path and then moves to a place of its own")

## Material and time

We sliced every file (PrusaSlicer 2.7.2, 0.4 mm nozzle, 0.2 mm layers, two walls, 10 % infill, no supports):

- about **5.6 kg of PLA**
- about **142 hours** of printing
- about **19 plates**

With supports everywhere the slicer asks for them it is 6.1 kg and 169 hours. The weight comes from wall area, not from infill: the booth has about 2.3 m² of wall.

> [!IMPORTANT]
> **To be honest:** nothing has been printed yet. We do not know whether the thread clearance is right, how the plastic gears run, or whether two ordinary 120 mm fans pull enough air through grille and filter. The booth is not yet designed to print without supports. If you print it now, you are a tester. A small test coupon is included for that: threads in three clearances, a pin fit and one pegboard slot.

## Free to download

All files are on GitHub: [Cabine Noire · Monolith](https://github.com/nuitnoirecustom/werkstatt/tree/main/projekte/cabine-noire). You will find the print files in print position, the Blender file with the assembly animation, the scripts, the assembly order and the print list with grams and hours per part.

The licence is CC BY-NC-SA 4.0: print and adapt it free of charge, credit Nuit Noire Custom, do not sell the files or prints, and share changes under the same licence.

![Rear with exhaust slots](bilder/rueckseite.jpg "Render: back panel with ten printed bolts and the exhaust slots")

### Log

- **6 December 2026:** version 2.3 passes the overlap check. The new assembly check finds six places where the booth cannot be put together.
- **6 December 2026:** version 2.4 fixes all six. Version 2.5 makes the grille thin-walled: 380 grams instead of 756.
- **6 December 2026:** files and article published. Next we print the test coupon.

## What we take from this

- **No overlap does not mean it can be assembled.** The path of every part has to be checked separately.
- **A check is only worth something once it has failed on a case that must fail.**
- **In 3D printing, weight comes from surface.** Thinner panels save almost nothing; less wall saves a lot.

> [!CAUTION]
> For water-based paints only. The fans, switches and LED strip are ordinary parts and are not protected against ignitable vapour. A filter mat catches overspray; it does not make the air safe to breathe: wear a respirator and ventilate. Building and using it is at your own risk.

*Nuit Noire Custom · studio in Marthalen ZH · [nuitnoirecustom.ch](https://nuitnoirecustom.ch)*
