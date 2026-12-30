# Nuit Noire Custom · Werkstatt

**Real cases from our car customisation studio in Marthalen, Switzerland:** what was not working, how we traced the cause, what we changed and how we tested it.

**Echte Fälle aus unserem Atelier in Marthalen ZH:** was nicht funktionierte, wie wir die Ursache gefunden, was wir geändert und wie wir getestet haben.

On the website / Auf der Website: [nuitnoirecustom.ch/werkstatt](https://nuitnoirecustom.ch/werkstatt) · [English](https://nuitnoirecustom.ch/en/workshop)

## Articles / Artikel

<!-- ARTIKEL:START -->
- **2026-12-30** · Mercedes-Benz Vito (W447), 2024
  [Rückfahrkamera im Mercedes Vito nachgerüstet: Bild auf dem Original-Radio](artikel/2026-12-vito-rueckfahrkamera/de.md) · [Website](https://nuitnoirecustom.ch/werkstatt/rueckfahrkamera-nachruesten-mercedes-vito)  
  EN: [Reversing camera retrofit on a Mercedes Vito: picture on the original radio](artikel/2026-12-vito-rueckfahrkamera/en.md) · [Website](https://nuitnoirecustom.ch/en/workshop/reversing-camera-retrofit-mercedes-vito)
- **2026-12-06** · Cabine Noire · Monolith
  [Cabine Noire: unsere Airbrush-Kabine aus dem 3D-Drucker, kostenlos zum Nachdrucken](artikel/2026-12-cabine-noire/de.md) · [Website](https://nuitnoirecustom.ch/werkstatt/cabine-noire-airbrush-kabine-3d-druck)  
  EN: [Cabine Noire: our 3D-printable airbrush booth, free to print](artikel/2026-12-cabine-noire/en.md) · [Website](https://nuitnoirecustom.ch/en/workshop/cabine-noire-3d-printed-airbrush-booth)
- **2026-11-09** · Mercedes-AMG GT S (C190), 2016
  [CarPlay startet nur manchmal: ein Fall nach dem Retrofit](artikel/2026-11-carplay-retrofit/de.md) · [Website](https://nuitnoirecustom.ch/werkstatt/carplay-startet-nicht-nach-retrofit)  
  EN: [CarPlay only starts sometimes: a case after a retrofit](artikel/2026-11-carplay-retrofit/en.md) · [Website](https://nuitnoirecustom.ch/en/workshop/carplay-not-starting-after-retrofit)
<!-- ARTIKEL:END -->

## Projects / Projekte

- **[Cabine Noire · Monolith](projekte/cabine-noire)** · a 3D-printable airbrush spray booth with a knob-driven turntable and printed bolts. Checked in CAD, not test-printed yet. Free to print, CC BY-NC-SA 4.0.
  DE: 3D-druckbare Airbrush-Absaugkabine mit Drehteller und gedruckten Schrauben. Im CAD geprüft, noch nicht gedruckt. Kostenlos druckbar, CC BY-NC-SA 4.0.

## Our rules / Unsere Regeln

- **Facts only.** What we read out, changed and tested. Nothing invented. A case is marked *solved* only after weeks without a fault.
  **Nur Fakten.** Was wir ausgelesen, geändert und getestet haben. Nichts erfunden. „Gelöst“ steht erst nach Wochen ohne Ausfall.
- **Experience reports, not instructions.** We do not publish coding data, software files, VINs or personal data. Any work on your own car is at your own risk.
  **Erfahrungsberichte, keine Anleitungen.** Codierdaten, Software-Dateien, Fahrgestellnummern und Personendaten veröffentlichen wir nicht. Eingriffe am eigenen Fahrzeug erfolgen auf eigenes Risiko.
- **Photos without brand logos.** / **Fotos ohne Markenlogos.**

## How it works

Every article is a folder in [`artikel/`](artikel) with `de.md` and `en.md`. After each push, [a GitHub Action](.github/workflows/index.yml) checks the articles and rebuilds [`index.json`](index.json); the website reads it and shows new articles on its own. How to write one: [SCHREIBEN.md](SCHREIBEN.md).

## Contact / Kontakt

Nuit Noire Custom · Seebestrass 7, 8460 Marthalen ZH · [info@nuitnoirecustom.ch](mailto:info@nuitnoirecustom.ch) · [nuitnoirecustom.ch](https://nuitnoirecustom.ch)

---

© Nuit Noire Custom. Texts and photos: all rights reserved / alle Rechte vorbehalten. Code in [`scripts/`](scripts) and [`.github/`](.github): MIT. Projects in [`projekte/`](projekte) carry their own licence / Projekte in `projekte/` haben eine eigene Lizenz.
