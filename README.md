# TS2068 replacement keyboard

A full-travel mechanical replacement keyboard for the Timex/Sinclair 2068, using Gateron KS-33 Low Profile 2.0 switches. It is a three-layer stack: a circuit board, a switch plate and a faceplate that takes the place of the computer's overlay sticker.

![Circuit board, rendered from the Gerber files](review/circuit-board-composite.png)

**Status:** the KS-33 version has passed net and clearance checks in software, but a finished keyboard hasn't been confirmed working yet. The earlier Cherry MX design it is based on is in `old design/`.

## What you need

| Part | Notes |
|---|---|
| Circuit board | 1.6 mm FR-4, `gerbers/ts2068-kbd-circuit-board.zip` |
| Switch plate | FR-4, **must be 1.2 mm thick**, `gerbers/ts2068-kbd-plate.zip` |
| Faceplate | 1.0 mm: FR-4 (`gerbers/ts2068-kbd-faceplate.zip`) or laser-cut aluminum (`lasercut/`) |
| 42 switches | Gateron KS-33 Low Profile 2.0, soldered directly |
| Space bar stabilizer | Gateron low-profile, plate-mounted, 6.25U |
| Keycaps | MX-style stem, 6.25U space bar. Try one on a switch before buying a set. Legends and designs: [TS2068-keycaps](https://github.com/timex-sinclair-projects/TS2068-keycaps) |
| Connector | 14 positions, for the flat cable to the motherboard |

## Ordering

- [gerbers/ORDERING.md](gerbers/ORDERING.md): JLCPCB settings for the boards
- [lasercut/PONOKO.md](lasercut/PONOKO.md): aluminum faceplate and labels

## What's here

| Folder | Contents |
|---|---|
| `new design/` | KS-33 circuit board, plate, faceplate and schematic (EasyEDA Standard JSON), with [design notes](new%20design/NOTES.md) |
| `old design/` | Original Cherry MX boards, schematic and faceplate |
| `gerbers/` | Files ready to order |
| `lasercut/` | Faceplate as SVG and DXF |
| `review/` | Preview images |
| `tools/` | Python scripts that made the new design and its output files |

SW31 is set slightly lower than its neighbours on purpose, so its keycap clears the edge of the case recess.

## Rebuilding the files

The scripts need `shapely`; `render_gerbers.py` also needs `pygerber` and `pillow` (Python 3.13 works).

```
python3 tools/convert.py "old design" "new design"
python3 tools/verify.py "new design" review
python3 tools/gerbers.py "new design/PCB_2068-keyboard-KS33.json" gerbers/circuit-board --pour
python3 tools/gerbers.py "new design/PCB_2068-keyboard-KS33-plate.json" gerbers/plate
python3 tools/gerbers.py "new design/PCB_2068-keyboard-KS33-faceplate.json" gerbers/faceplate
```

`convert.py` overwrites the JSON files in `new design/`. The zips in `gerbers/` have to be rebuilt by hand from the matching folders.

## Datasheet

[Gateron KS-33 Low Profile 2.0 (PDF)](https://github.com/wang-edward/ledaw/blob/main/hardware/board/pdfs/GATERONKS-33LowProfileRed20SwitchWhiteBottomHousingKS-33H10B050NN-Y31.pdf)

## License

Copyright © 2023–2026 David Anderson. Licensed under the [CERN Open Hardware Licence Version 2 – Strongly Reciprocal](LICENSE) (CERN-OHL-S-2.0). You can make, change and sell this design; if you distribute it or boards made from it, you must share the source, including your changes, under the same license.

Source location: https://github.com/timex-sinclair-projects/ts2068-replacement-keyboard. The address and license name are printed on the underside of each FR-4 board.
