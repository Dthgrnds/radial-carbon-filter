# Wave Tube Generator

A stand-alone browser tool that generates wave-lattice tubes (perforated walls
that print as closed loops) of any size and exports STL.

**Use it:** open `wave-tube-generator.html` in any modern browser. It is one
self-contained file (≈1.5 MB): no install, no internet connection needed.

Parameters: outer diameter, height, line width, max gap, waves per cm, band
height, closed bottom/top walls, floor, top-ring inset, mesh resolution. It
reports wave count, bridge length, open area, contact per band joint, volume
and warnings based on the project's PETG test prints.

Also:
- **Lids** that plug into the top wall (plate as wide as the tube): screw-on
  (thread groove cut into the top wall, ridge on the plug), snap-on (groove in
  the top wall, bead and relief slots on the plug) or glue-on. Downloaded as a
  separate STL, plate down. All slopes ≥ 45° from horizontal.
- **Lid fit test**: a short ring of the top wall plus one lid per clearance,
  each engraved with its fit, as one zip.
- **Slits** in the floor and the lid plate (width, rib, max length).
- **Calibration tower**: sections of falling waves per cm, separated by
  engraved label rings, thin rings or nothing, with a per-section table.

## Files
- `wavetube.js` — geometry core (MIT). Same construction as
  `cad/lib/wave_lattice.py` + `cad/lib/wave_mesh.py`, on manifold-3d.
- `src/index.html` — page (UI, viewer, export).
- `vendor/` — three.js r128 (MIT) and manifold-3d 3.5.5 (Apache-2.0), with
  their licenses.
- `build.py` — inlines everything into `wave-tube-generator.html`:
  `.venv/bin/python tools/wave_tube_generator/build.py`

Checked: Ø90 × 205 and Ø51.5 × 30 tubes from `wavetube.js` pass
`tools/validate.py` (lattice mode): one closed shell, no overhangs, lines
1.20 mm per layer, bridges as reported.
