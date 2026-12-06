---
title: "Cabine Noire: unsere Airbrush-Kabine aus dem 3D-Drucker, kostenlos zum Nachdrucken"
description: "Eine Airbrush-Absaugkabine zum Selberdrucken: Drehteller mit Drehknopf, gedruckte Schrauben, freie Dateien. Im CAD geprüft, noch nicht gedruckt."
date: 2026-12-06
slug: cabine-noire-airbrush-kabine-3d-druck
status: open
vehicle: "Cabine Noire · Monolith"
topic: "3D-Druck · Airbrush · Werkzeug für die Werkbank"
cover: bilder/titel.jpg
---

> [!NOTE]
> **Stand 6. Dezember 2026:** Die Kabine ist fertig konstruiert und im CAD geprüft. Gedruckt ist noch kein einziges Teil. Alle Dateien sind frei verfügbar, alle Ergebnisse stehen unten im Verlauf mit Datum.

![Cabine Noire von vorn](bilder/titel.jpg "Rendering, kein Foto: Cabine Noire in der Form «Monolith»")

## Warum eine Kabine

Für Airbrush-Arbeiten an kleinen Teilen wollten wir eine Absaugkabine, die auf der Werkbank steht, den Farbnebel nach hinten wegzieht und das Teil auf einem Drehteller hält. Eine fertige zu kaufen, wäre einfacher gewesen. Wir wollten aber eine, die zu unserer Arbeit passt und die wir selbst drucken, zerlegen und reparieren können.

Die Idee, eine solche Kabine zu drucken und den Drehteller über einen Drehknopf anzutreiben, stammt aus einem Reel von @odemir_atelier. Form, Masse und alle Teile der Cabine Noire sind unsere eigene Konstruktion.

## Was sie kann

- **Aussen** 500 × 445 × 388 mm, **Arbeitsraum** 440 × 328 × 292 mm.
- **Drehteller** mit 210 mm Durchmesser. Ein Knopf an der Front dreht ihn über gedruckte Zahnräder: fünf Umdrehungen am Knopf, eine am Teller.
- **Absaugung:** zweilagiges Gitter ohne geraden Durchblick, dahinter eine Filtermatte und zwei 120-mm-Lüfter.
- **Licht:** drei Kanäle in der Decke für LED-Streifen.
- **Lochwände** an beiden Seiten und auf dem Dach, dazu fünf Arten gedruckter Halter.
- **53 gedruckte Schrauben** mit 10-mm-Gewinde und Vierkantantrieb. Kein Kleber, keine Magnete, keine Gewindeeinsätze.
- Alle 100 Teile passen auf ein Druckbett von 340 × 320 mm.

![Die Kabine in Einzelteilen](bilder/zerlegt.jpg "Rendering: 100 gedruckte Teile, davon 53 Schrauben")

## Wie sie entstanden ist

Die Kabine ist als Code konstruiert. Python-Skripte bauen jedes Teil in Blender auf und prüfen danach das Ergebnis. Geschrieben haben wir sie zusammen mit Claude, dem KI-Modell von Anthropic. Die Masse stehen als Parameter am Anfang der Skripte, wer eine andere Grösse braucht, kann die Kabine neu erzeugen.

![Zahnräder im Sockel](bilder/getriebe.jpg "Rendering: Zahnräder im Sockel, links die Tasten, vorn der Drehknopf")

## Was nicht funktionierte

Die Version 2.3 bestand unsere Prüfung: Kein Teil überschnitt sich mit einem anderen. Zusammenbauen liess sie sich trotzdem nicht. Geprüft hatten wir nur, ob die Teile an ihrem Platz ineinanderragen. Ob man sie dorthin bekommt, hatten wir nicht geprüft.

Erst eine zweite Prüfung zeigte das. Sie bewegt jedes Teil in der Reihenfolge des Zusammenbaus auf seinem Weg an den Platz, während alle früheren Teile schon stehen, und sie setzt auf jeden Schraubenkopf einen Körper in der Form des Schraubendrehers. Sie fand sechs Stellen:

1. Die Welle des Drehknopfs trug ein Kegelrad, das breiter war als die Bohrung, durch die sie musste.
2. Sechs Schrauben sassen in einer 11 mm tiefen Tasche hinter Rippen. Die Schraube ist 23 mm lang.
3. Die Deckenhälften waren auf jeder Seite 4 mm breiter als die Öffnung zwischen den Seitenwänden.
4. Die Platte hinter den Tasten hatte waagrechte Stifte, wurde aber senkrecht eingeschoben.
5. Der T-Schlüssel liess sich in den hohlen Wänden nicht drehen.
6. Vom Lüftergehäuse führte kein Kabelweg in den Sockel.

## Was wir geändert haben

- Knopf und Welle sind jetzt ein Teil und werden von vorn eingeschoben. Das Kegelrad sitzt als eigenes Teil auf der Welle, gehalten von einem Querstift.
- Die sechs Schrauben liegen in der Hauptwand, wo man sie erreicht.
- Die Decke ist schmaler und wird zwischen den Seitenwänden nach oben gehoben.
- Die Tastenplatte kommt von hinten und wird mit einem Einsteckriegel gesichert.
- Ein gerader Schraubendreher mit rundem Griff passt in die Wände. Der T-Schlüssel bleibt für die Schrauben mit Platz.
- Zwei Durchgänge führen die Kabel vom Lüftergehäuse in den Sockel.

![Kegelräder hinter dem Drehknopf](bilder/antrieb.jpg "Rendering: Knopf mit Welle, Kegelräder und Querstift")

## So haben wir geprüft

- 275 Paare benachbarter Teile: keine Überschneidung.
- 100 Teile auf ihrem Weg an den Platz, 1727 Positionen: keine Kollision.
- Schraubendreher auf allen 53 Schrauben: überall Platz. Der T-Schlüssel lässt sich nur auf 22 drehen.
- Eine volle Umdrehung des Tellers in 120 Positionen: keine Kollision.
- Jede Prüfung haben wir an einem Fall getestet, der scheitern muss. Eine Taste, die durch die Frontplatte gezogen wird, meldet die Prüfung als blockiert.

![Zerlegen und Zusammenbauen](bilder/montage.gif "Animation: jedes Teil fährt auf dem geprüften Weg heraus und danach an einen eigenen Platz")

## Material und Zeit

Wir haben alle Dateien in einem Slicer geschnitten (PrusaSlicer 2.7.2, Düse 0,4 mm, Schichthöhe 0,2 mm, zwei Wände, 10 % Füllung, ohne Stützen):

- rund **5,6 kg PLA**
- rund **142 Stunden** Druckzeit
- etwa **19 Druckplatten**

Mit Stützen überall, wo der Slicer sie verlangt, sind es 6,1 kg und 169 Stunden. Das Gewicht kommt von der Wandfläche, nicht von der Füllung: Die Kabine hat rund 2,3 m² Wand.

> [!IMPORTANT]
> **Ehrlich gesagt:** Gedruckt ist noch nichts. Ob das Gewindespiel stimmt, wie die Zahnräder aus Kunststoff laufen und ob zwei gewöhnliche 120-mm-Lüfter durch Gitter und Filter genug Luft ziehen, wissen wir nicht. Für den Druck ohne Stützen ist die Kabine noch nicht ausgelegt. Wer jetzt druckt, ist Tester. Dafür liegt ein kleiner Prüfkörper bei: Gewinde in drei Spielen, Stiftpassung, ein Schlitz der Lochwand.

## Kostenlos herunterladen

Alle Dateien liegen auf GitHub: [Cabine Noire · Monolith](https://github.com/nuitnoirecustom/werkstatt/tree/main/projekte/cabine-noire). Dort finden Sie die Druckdateien in Druckposition, die Blender-Datei mit der Montage-Animation, die Skripte, die Reihenfolge des Zusammenbaus und die Druckliste mit Gramm und Stunden pro Teil.

Die Lizenz ist CC BY-NC-SA 4.0: kostenlos drucken und anpassen, Nuit Noire Custom nennen, die Dateien und Drucke nicht verkaufen, Änderungen unter derselben Lizenz weitergeben.

![Rückseite mit Abluftschlitzen](bilder/rueckseite.jpg "Rendering: Rückwand mit zehn gedruckten Schrauben und den Abluftschlitzen")

### Verlauf

- **6. Dezember 2026:** Version 2.3 besteht die Überschneidungsprüfung. Die neue Montageprüfung findet sechs Stellen, an denen sich die Kabine nicht zusammenbauen lässt.
- **6. Dezember 2026:** Version 2.4 behebt alle sechs. Version 2.5 macht das Gitter dünnwandig: 380 statt 756 Gramm.
- **6. Dezember 2026:** Dateien und Artikel veröffentlicht. Als Nächstes drucken wir den Prüfkörper.

## Was wir daraus mitnehmen

- **Dass nichts ineinanderragt, heisst nicht, dass es sich zusammenbauen lässt.** Den Weg jedes Teils muss man eigens prüfen.
- **Eine Prüfung ist erst etwas wert, wenn sie an einem Fall scheitert, der scheitern muss.**
- **Gewicht entsteht beim 3D-Druck an der Fläche.** Dünnere Platten sparen fast nichts, weniger Wand spart viel.

> [!CAUTION]
> Nur für Farben auf Wasserbasis. Lüfter, Taster und LED-Streifen sind gewöhnliche Bauteile und nicht gegen zündfähige Dämpfe geschützt. Eine Filtermatte hält Farbnebel zurück, sie macht die Luft nicht unbedenklich: Atemschutz tragen und lüften. Nachbau und Betrieb auf eigenes Risiko.

*Nuit Noire Custom · Atelier in Marthalen ZH · [nuitnoirecustom.ch](https://nuitnoirecustom.ch)*
