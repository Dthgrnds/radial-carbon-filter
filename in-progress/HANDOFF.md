# Work in progress — handoff notes (updated 2026-11-30, session 2)

Read this together with CLAUDE.md before continuing.

## Committed (origin/main)
- c6644a5 Initial project setup
- f58ceff Airflow calculation (calc/airflow.py, UNPERFORATED_TOP = 25 mm)
- bfb479b Build pipeline, slotted inner tube, wave-lattice inner tube (WIP)
- 64e7af1 Handoff note

Uncommitted (session 2): CLAUDE.md (bridge exception, STEP policy),
.gitignore (STEP files, full wave STL), inner_tube_wave.py comment,
re-rendered in-progress/inner_tube_wave.png, this file.

## Decisions made (session 2)
1. Bridges ≤ 10 mm allowed in closed-loop lattices — added to CLAUDE.md,
   with "confirm with a test print".
2. STEP policy: STEP only on GitHub Releases, never in git history.
   `exports/step/*.step` is gitignored. STL + PNG stay committed.
3. Slotted vs wave: decide after the wave fix — fix is done (below), so
   this is now ready to decide (comparison below).
4. text-to-cad: look first — done, findings below.

## Wave tube status — all checks pass
`in-progress/inner_tube_wave.stl` rebuilt with `build_mesh()` (1.6 s):
watertight, one shell, no overhangs > 45°, no islands, 2833 bridge regions,
longest 8.6 mm (mean 8.2), thinnest wall 1.17 mm (within WALL_TOL of 1.2).
The double-height top-band fix was already in the committed code; the old
STL just predated it. The 1.12 mm wall sample is gone too.

## Slotted vs wave (for the decision)
| | Slotted | Wave |
|---|---|---|
| Open area | 37.6 % | 37.4 % |
| Max opening | 2.0 mm slot | 2.0 mm gap |
| Volume | 97.4 cm³ | 106.1 cm³ |
| Thinnest wall | 1.62 mm | 1.17–1.2 mm (exactly 3 lines) |
| Bridges | none | 2833, ≤ 8.6 mm |
| Exact B-rep / STEP | yes (16 MB) | mesh only (B-rep fuse too slow) |
| text-to-cad dfm | OK, 0 warnings | OK, 300 warnings: flat bridge ceilings read as overhangs (its FDM guideline: bridges ≤ 5 mm) |
| Print path | many short perimeters around slots | continuous closed loops, no retractions |
Wave still needs a real test print of the bridges before it can be chosen.

## text-to-cad findings
- `cad` 0.11.21 CLI + server (`cad server start`; left running).
- Its Python library is imported as `from cad import model` — this
  COLLIDES with our package `cad/`. Adopting its `@model` workflow means
  renaming our package (e.g. `cad/` → `models/`) or keeping its scripts
  outside our import path.
- Usable now without any change: `cad stl dfm <stl> --technology fdm
  --material petg --build-volume 220x220x250 --nozzle 0.4` as an
  independent second check (~15–20 s per tube). Its live viewer needs
  `@model` scripts.
- Its rules are looser than ours on walls (0.8 mm) and stricter on bridges
  (5 mm); our validate.py stays the rule check.

## Bridge test coupons (made session 2, awaiting the user's test print)
`cad/wave_bridge_test.py` → `exports/test_prints/` (STL + PNG). Four Ø90
rings, 3 mm foot + 4 bands × 2 mm (11 mm tall), same gap/line/amplitude as
the tube; only waves per turn differ. ID = number of notches in the foot.
| # | N | λ mm | longest bridge | mean |
|---|---|---|---|---|
| 1 | 20 | 13.4 | 6.9 | 5.9 |
| 2 | 16 | 16.8 | 8.5 | 7.4 (current tube) |
| 3 | 13 | 20.7 | 10.5 | 8.7 |
| 4 | 11 | 24.4 | 12.4 | 10.4 |
All watertight, one shell, no overhangs, no islands. validate.py's min-wall
check flags 1–11 rays per coupon at band interfaces (0.4–1.15 mm): these
are diagonal chords through the band crossings (exit dot ≈ 0.7), not
walls. Per-layer sections show every strip is 1.16–1.18 mm wide (mesh
chord), same as the full tube. Possible follow-ups: make the min-wall check
ignore crossing chords; consider LINE_WIDTH 1.25 for margin over 1.2.
Bridge span ≈ 0.51 × wavelength (scan N 9–20).

## Bridge test RESULT (user, 2026-12-01; PETG, 0.6 mm nozzle, 0.18 mm layers)
- No sagging in any coupon, up to 12.4 mm bridges → bridges are not the
  limit.
- Strength is the limit: rings break at the band contact points. More
  waves = more contacts = stronger (diminishing returns). N16 (0.59
  waves/cm) is the minimum, N20 (0.74/cm) is preferred.
- Better layer adhesion (hotter, less cooling) might allow fewer waves.
- Slicer (user's screenshots), coupon time / filament: N20 15m02s 5.57 g,
  N16 13m46s 5.47 g, N13 13m15s 5.41 g, N11 12m47s 5.37 g. Overhang-wall
  (bridge) time is constant (~2m14s); the extra time is outer-wall time on
  tighter curves. Rough scaling to the 172 mm lattice: N20 ≈ +27 min vs
  N16.
- With a 0.6 mm nozzle the 1.2 mm line prints as 2 walls (both "outer").

## Applied after the test
- New shared parameter `params.WAVES_PER_CM = 0.75` (density along the
  band centreline, so it carries over to the Ø150 outer wall).
  `wave_lattice.waves_for_density()` rounds it to a whole number of waves
  per turn; `WaveSpec.waves_per_cm` gives the actual value.
- Inner tube now N20 (0.74/cm): all checks pass, longest bridge 6.9 mm,
  open area 36.2 %, min edge radius 2.24 mm. The old CREST_RADIUS (print
  speed) target is dropped: strength wins. validate.py took 115 s (1.0 M
  triangles) — fine, but watch it for the outer wall.

## Open questions for the user
- Raise the bridge exception from 10 mm to the tested 12.4 mm? (No longer
  needed by the design, since N20 gives 6.9 mm.)

## Decided (2026-12-01)
- Nozzle: 0.6 mm reference for test prints now (params.NOZZLE), 0.4 mm
  for release (params.NOZZLE_RELEASE). Widths stay multiples of 1.2 mm;
  re-test with 0.4 before a release.

## Slotted comparison rings (made 2026-12-01, awaiting slicing + test print)
`cad/slot_compare_test.py` → `exports/test_prints/slot_compare_*.stl`.
Matched to wave coupon 1 (N20): same foot, 11 mm height, open area 722 mm²
= 31.9 % of the 8 mm zone. One row of 2 mm slots, centred.
The wave's weakest joint (60 mm², 40 patches at a band interface) cannot
be matched by a printable slotted wall (would need 0.44 mm ribs), so:
- A: 1.2 mm wall, 86 slots × 4.70 mm, ribs 1.20–1.29, weakest layer
  128 mm², zone volume 1808 mm³ (wave 2900). 5 notches, inside.
- B: 1.8 mm wall (3 × 0.6), 84 slots × 4.80 mm, ribs 1.23–1.37, weakest
  layer 196 mm², zone volume 2685 mm³ (−7 % vs wave). 6 notches, inside.
User will compare print time in Orca (Flashforge) and strength IRL.

## Comparison set (2026-12-01) — `cad/compare_set.py`
IDs (notches) 1 0.74/cm, 2 0.59/cm, 3 0.48/cm, 4 0.41/cm, 5 slotted A
1.2 mm, 6 slotted B 1.8 mm, 7 0.89/cm. Slotted matched to variant 1's open
area at each size (2 mm slots, ribs ≥ 1.2, staggered rows, ring ≈ 3 mm).
- Test tubes Ø51.5 × 30 (best whole-wave fit near 50: max 2.2 % off; Ø50
  5.6 %), plain 2 mm end rings, notches cut 0.7 mm into the top ring →
  exports/test_prints/tubes_d51.5/. All 7 PASS.
  N per variant: 11, 9 (0.61/cm), 7, 6, –, –, 13. Weakest joint mm²:
  33, 29, 26, 25, 74, 112, 38.
- Full Ø90 × 205 tubes, same ends as inner_tube_wave → in-progress/
  compare_full/ (gitignored, 4–82 MB), for slicer time only. 5 PASS;
  N13 and N24 have layers 1.13–1.15 mm wide (limit 1.15) — cause not
  confirmed (tessellation likely; check timed out). Irrelevant for slicer
  time. Full N20 = the real inner tube, PASS.
Builder changes: cad/lib/wave_mesh.py (shared). Bands now only TOUCH
(manifold3d merges touching solids into one shell); the 0.01 mm overlap
left lips → slivers, extra shells on small tubes. Tall top band = two
stacked normal bands (a 2h extrusion tessellated 0.13 mm narrow at the
spline seam). validate.py: `lattice=True` → per-layer line-width check
(section every 0.1 mm) and sub-layer (< 0.05 mm) overhang slivers ignored
and counted.

## Slicer result, ring coupons (Orca Flashforge, 2026-12-01, user's new
faster/hotter settings — test print with them succeeded; relative only)
Plate: total / filament / zone time (total − foot ≈ 220 s) / travel
- 1 wave 0.74: 10m03s 7.92 g, zone 382 s, travel 34 s
- 2 wave 0.59:  9m49s 7.79 g, zone 368 s, travel 34 s
- 3 wave 0.48:  9m27s 7.71 g, zone 346 s, travel 26 s
- 4 wave 0.41:  9m33s 7.66 g, zone 353 s, travel 35 s
- 5 slotted B 1.8: 13m36s 7.64 g, zone 597 s, travel 2m16s (+41 s gap infill)
- 6 slotted A 1.2: 12m37s 6.60 g, zone 538 s, travel 2m20s
(Plates 5/6 identified by filament weight: B has more material.)
→ Wave zone 29–36 % faster than slotted; slotted loses it to travel
between ~85 separate ribs per layer; wave's own cost is the slow
overhang (bridge) walls, ~1m07s, same for all densities. With the new
settings density costs little: 0.41 → 0.74/cm only +29 s (+8 %).
Full-tube slicing still to do (in-progress/compare_full/).

## Wave Tube Generator (2026-12-01) — tools/wave_tube_generator/
Stand-alone browser tool: one self-contained HTML (1.47 MB, three.js r128 +
manifold-3d 3.5.5 WASM inlined), any tube size/parameters, STL export.
Private hosted copy: https://claude.ai/artifact/HpZFD7qMeP4FaK59zvWQr9
(downloads capability; saves a .zip with STL + settings JSON because the
host does not allow .stl). Geometry core wavetube.js built directly from 2D
polygons: Ø90 tube in 1.3 s, passes validate.py, line width exactly
1.20 mm (the Python/OCC route gives 1.16) with half the triangles —
consider switching the Python mesh path to the same polygon approach.
Not yet checked in a real browser by me (only a browser-like Node sandbox).

## Next steps
- User slices the full tubes (time) and prints the test tubes (strength).
- Choose slotted vs wave (wave tube now tested for printability).
- Decide whether to add `cad stl dfm` to build.py as an extra report line.
- Next parts: outer wall (reuse perforation/wave lib), base, lid with fan
  mount and gasket, duct collar, gaskets, then firmware and docs.

## Fix: stretched band heights split the lattice into shells (2026-12-05)
Found while building the Carbon Filter Designer
(github.com/Dthgrnds/DIY-activated-charcoal-tool, which reuses wavetube.js).
When the zone height is not a whole number of bands, the stretched band
height (e.g. 1.9907) left band k's top and band k+1's bottom ~1e-15 mm
apart: manifold did not merge them. JS: 18 touching shells in a Ø159 × 249
tube. Python `lattice_mesh`: 1311 shells, not watertight. The real inner
tube was not affected (172 mm zone = 86 × 2.0 mm exactly).
- `wavetube.js`: band height and z positions snapped to 1/1024 mm (exact
  in floats and float32 STL); top ring starts at the snapped zone end.
- `cad/lib/wave_mesh.py`: `band_layout` snaps the height; the last band
  takes up the remainder so the lattice still ends exactly at z1; z0/z1
  must be multiples of 1/1024 mm (asserted).
Checked: stretched 1.95 mm → 1 shell, watertight; exact 2.0 mm unchanged;
build.py PASS. Wave Tube Generator rebuilt and pushed to wave-wall-tool.
The SolidCraft plugin builds a B-rep (kernel tolerance) and is not
affected. Branch shapes-wip still has the old code.
