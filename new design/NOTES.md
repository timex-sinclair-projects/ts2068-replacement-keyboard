# TS2068 keyboard – Gateron KS-33 Low Profile 2.0 version

Made from the Cherry MX design in `../old design` by `../tools/convert.py`.

## Files

| File | Board |
|---|---|
| `PCB_2068-keyboard-KS33.json` | Circuit board (EasyEDA Standard) |
| `PCB_2068-keyboard-KS33-plate.json` | Switch plate (the old "switch carrier") |
| `PCB_2068-keyboard-KS33-faceplate.json` | FR-4 faceplate |
| `SCH_2068-keyboard-KS33.json` | Schematic |

The faceplate is the old one (`PCB_2068-keyboard-panel-…`) with only the silkscreen notice below added. Its outline and opening are also exported as Ponoko laser-cut files (1.0 mm aluminum) in `../lasercut/`; see `../lasercut/PONOKO.md`.

## What changed

- **Switch footprint**: Gateron KS-33 LP 2.0 from the [KS-33 datasheet](https://github.com/wang-edward/ledaw/blob/main/hardware/board/pdfs/GATERONKS-33LowProfileRed20SwitchWhiteBottomHousingKS-33H10B050NN-Y31.pdf). It has a 5.25 mm centre hole and two plated slots (2.0 × 1.0 mm; the datasheet suggests 0.9 mm wide). The pins sit on the north side, with the vertical slot on the right and the horizontal slot on the left, seen from the switch side. The first version had them mirrored; the user checked against a real switch.
- **Routing**: the matrix is completely re-routed, because the MX traces ran through the larger KS-33 centre hole. Rows are mostly on the top layer and columns on the bottom. Nets are unchanged, all nets are continuous, and there are no clearance violations at the board's own 6 mil rule.
- **Space bar**: the springless "support switches" are replaced by a Gateron low-profile plate-mount 6.25U stabilizer, with stems 50 mm either side of SW42.
  - Plate: two 6.0 × 12.5 mm housing cutouts with the 1.7 mm notch.
  - Circuit board: two 6.6 mm wide openings, because the housings hang below the plate further than the 1.3 mm gap allows. They run out through the bottom edge as notches; a closed opening left only a 1.45 mm strip, and JLCPCB asks for at least 2 mm.
- **Enter key**: the Cherry PCB-mount stabilizer holes are gone. Enter takes a 1.25U keycap, which doesn't need a stabilizer. (The old footprint was drawn for 2.25U and the old schematic's file name says 1.5U, but the faceplate opening is too narrow for either.)
- **Plate**: holds only the outline, mounting holes, 14.0 mm square switch cutouts and the stabilizer cutouts. The copied copper, switch footprints and headers from the old carrier board are removed. The cutout positions now come from the circuit board; the old carrier's Enter cutout was 0.47 mm off.
- **Silkscreen**: the repository address and license are on the underside of all three boards. The lettering comes from `../tools/silktext.py`. If you distribute a modified version, change the address to where your source is.
- **Schematic**: switches use footprint `GATERON-KS33-LP2`, and a 14th connector pin (GND) has been added, matching the GND pad that was already on the PCB.

## Before ordering

Ready-to-upload Gerbers are in `../gerbers/`, and `../gerbers/ORDERING.md` has the order settings. They were generated directly from these files by `../tools/gerbers.py`, which also computes the ground pour, so you don't need to open EasyEDA.

1. **Order the plate 1.2 mm thick.** KS-33 clips only fit a 1.2 mm plate, while the default is 1.6 mm. The plate top ends up 2.5 mm above the circuit board, where MX was 5 mm.
2. If you ever do edit the files in EasyEDA:
   - Rebuild the copper pour (Shift+B), because the stored fill was stripped.
   - Save one switch footprint to your library as `GATERON-KS33-LP2` before using "Update PCB" from the schematic.
3. Keycaps: the schematic notes XDA caps. KS-33 has an MX-style cross stem, but full-height keycaps can hit the housing before full travel. Try one keycap on a switch before ordering a set.
4. The keys sit lower than before, so check the recess and faceplate fit, especially the SW31 clearance.
