# Ordering at JLCPCB

Upload each zip as its own order: **PCB Prototype → Add Gerber file**.

| Zip | Board | Size | Layers | **Thickness** | Colour |
|---|---|---|---|---|---|
| `ts2068-kbd-circuit-board.zip` | Circuit board | 240.0 × 99.0 mm | 2 | 1.6 mm | any |
| `ts2068-kbd-plate.zip` | Switch plate | 240.0 × 99.0 mm | 2 (no copper) | **1.2 mm** | any |
| `ts2068-kbd-faceplate.zip` | Faceplate | 258.75 × 105.51 mm | 2 (no copper) | 1.0 mm | black |

The faceplate can instead be laser-cut in 1.0 mm aluminum: see `../lasercut/PONOKO.md`.

Settings for all three:

- Material: FR-4.
- Different designs: 1.
- Delivery format: single PCB.
- Surface finish: HASL is fine. Choose ENIG if you want the faceplate's edges and exposed areas to look nicer.
- **Remove order number → "Specify a location".** Each board has a `JLCJLCJLCJLC` marker on the bottom silkscreen for this.

Notes:

- **Plate:** the 1.2 mm thickness is required; KS-33 switches don't clip into 1.6 mm. JLC may warn that the plate has no copper. That's expected, so confirm and carry on.
- **Circuit board:**
  - Hole counts: 84 plated slots (1.0 × 2.0 mm, for the switch pins), 14 header holes (0.89 mm), 32 vias (0.3 mm), 42 switch centre holes (5.25 mm, non-plated) and 6 mounting holes.
  - Two 6.6 mm wide notches for the space bar stabilizer housings open through the bottom edge. They used to be closed openings, but JLCPCB rejected the 1.45 mm strip of board left below them.
  - The bottom layer is a solid ground pour tied to the connector's GND pin.
- **Faceplate:** an earlier 1.6 mm FR-4 faceplate sat slightly too tall, so 1.0 mm is suggested.
- **Corners:** JLC mills inside corners with a round cutter, so the square cutouts get small rounded corners. That's normal for plates.
- **Not needed:** no assembly, BOM or pick-and-place files; the switches and connector are hand-soldered.

Check the gerber viewer after uploading; it should match the previews in `../review/`: `*-composite.png` from the front and `*-bottom.png` from behind.
