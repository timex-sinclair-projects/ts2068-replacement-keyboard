# Laser-cut faceplate (Ponoko)

`ts2068-kbd-faceplate.svg` and `.dxf` are made from the old faceplate JSON by `../tools/lasercut.py`:

```
python3 -I tools/lasercut.py "old design/PCB_2068-keyboard-panel-copy-copy-copy_2026-10-27.json" lasercut/ts2068-kbd-faceplate
```

- **Size:** 258.75 × 105.50 mm. It fits Ponoko's 596 × 291 mm sheet, with room for a second faceplate.
- **Contours:** two closed contours, the rounded-rectangle outline and the key opening. There is no text, silkscreen or engraving.
- **SVG:** blue (#0000FF) 0.01 mm strokes with no fill. Assign that colour to **Cut** when uploading. Units are mm (`width="258.75mm"`).
- **DXF:** R12 LINE/ARC entities on layer `CUT`, in mm. Upload this one if Ponoko asks for DXF for metal.
- **Same geometry as the FR4 faceplate:**
  - It is a true copy of the old outline, including its slight 0.25 mm out-of-square on the left edge and in two opening edges.
  - The corner arcs are the old 0.93 mm radius.

## Material

**5052-H32 aluminum, 1.0 mm** (0.8 mm also works if 1.0 still sits proud).

- Silver, to match the case and the stock overlay.
- 0.6 mm thinner than the 1.6 mm FR4.
- **Kerf:** the laser removes about 0.1–0.2 mm. The outline ends up about 0.1 mm smaller per side and the opening about 0.1 mm larger. Both are harmless, so no compensation was applied.
- **Finish:**
  - Deburr the bottom edge of the cut.
  - Scuff the face with a maroon or grey Scotch-Brite pad in one direction to get a brushed look.
  - Then wipe it with isopropyl alcohol.
  - A clear coat is optional; put it on after the labels if you use one.

## Labels (UV DTF PermaStickers, Ninja Transfers)

UV DTF transfers only the printed ink. There is no film or background, so bare aluminum shows between the letters.

- **Art:**
  - Build it on top of `ts2068-kbd-faceplate.svg` at 1:1, then hide or delete the blue cut lines before uploading.
  - Export as vector PDF or SVG so small text stays sharp.
- **Small text:** the transfer is a raised, epoxy-like layer. Ninja's instructions warn that small, separated elements need extra squeegee pressure and a slow peel. Keep thin strokes and fine text from getting too small, and test-apply one before committing.
- **Alignment:**
  - One sheet that covers the whole faceplate, trimmed to the outline, is easiest to register: line it up on the outer edge.
  - Several small stickers can be placed separately instead.
- **Surface prep:** apply to clean, scuffed aluminum. Ninja recommends 50/50 isopropyl and water.
