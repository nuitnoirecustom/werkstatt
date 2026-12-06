# Changelog

## 2.5 (6 December 2026), first public version

Checked in CAD, not test-printed.

- Grille rebuilt as a thin-wall part: two 1.6 mm slotted walls, a 2.4 mm frame, tie bars and two shelves. About 370 g and 15 hours less.
- Plastic and time now come from slicing every file (PrusaSlicer 2.7.2) instead of a formula: 5.6 kg and 142 hours with the recommended light profile.
- Assembly animation: after its checked path every part moves on to its own place, so nothing overlaps when the booth is taken apart (bounding boxes of all parts checked, 0 overlaps). Frame 1 is the assembled booth, frame 394 is everything apart, frames 412 to 772 put it back together.

## 2.4 (6 December 2026, not published)

- New check: every part is moved along its assembly path with all earlier parts in place, and every bolt is checked for driver access. It found six places where 2.3 could not be assembled (list in docs/VERIFICATION.md).
- Knob and shaft are now one part pushed in from the front. The mitre gear on the shaft is a separate part held by a cross pin.
- Bolts between the side walls and the rear module moved into the main wall cavity (26 mm bolts, thread bosses in the rear sides).
- Ceiling is narrower and goes up between the side liners. The liners are held between the ceiling edge and the wall.
- Switch plate slides in from behind and is locked by a drop-in keeper.
- Added a straight driver that turns inside the hollow walls. The T-key stays for the bolts with room around them.
- Wire passages from the rear module (power jack, fans) into the base.
- The animation in the Blender file follows the checked assembly paths, including the tilt of the grille halves.
- Print set: parts turned to print position, plastic and plate estimate, test coupon.

## 2.3 and earlier (not published)

Concept, layout, gear train, pegboard holders, printed bolts with square drive, printed key caps, roof slots.
