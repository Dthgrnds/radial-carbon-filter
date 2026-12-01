# Radial-flow activated carbon filter — project rules

Open-source hardware: a 3D-printable radial-flow activated carbon filter for
resin 3D printing fumes, with an optional VOC sensor that shows when the
carbon is spent.

## Goal
- As simple as possible to build. Anyone who can use a 3D printer and a
  computer should manage.
- All purchased parts must be generic items available on Amazon (list them in
  `docs/bom.md` with generic search terms, never a single-seller link only).

## Repository layout
- `cad/` — build123d Python models. `cad/params.py` holds ALL shared
  parameters (mm). `cad/lib/` holds reusable features (threads, bayonets,
  perforations, seals).
- `calc/` — engineering calculations (airflow, pressure drop, carbon life).
- `firmware/` — ESPHome configs. Never commit real secrets; only
  `secrets.example.yaml`.
- `tools/` — validation and rendering scripts.
- `docs/` — BOM, printing, assembly and design notes.
- `exports/` — STL and PNG previews are committed so builders can print
  without running Python. STEP files are NOT committed (too large for git
  history); they are attached to GitHub Releases instead.

## Environment
- Python 3.12 venv in `.venv/` (`.venv/bin/python`). Dependencies are pinned
  in `requirements.txt`.
- PNG previews are rendered headlessly with VTK offscreen.

## Parametric models
- Every model is parametric. Shared parameters live in `cad/params.py` (mm).
  No magic numbers in part files: derive from params or define a named
  constant at the top of the file.
- Defaults:
  - outer bed diameter 150
  - inner diameter 90
  - bed height 200
  - fan 120 mm (105 mm hole spacing)
  - duct collar for 100 mm flexible duct
  - carbon granules 3–4 mm (retention openings must be smaller than 3 mm)

## Printability (assumed printer)
- Build volume 220 × 220 × 250 mm, PETG.
- Nozzle: 0.6 mm is the reference for now (the only one available for test
  prints). The release target is 0.4 mm, the common default on new
  printers. Make thin walls and lattice lines multiples of 1.2 mm (2 × 0.6
  and 3 × 0.4) so both print as whole lines, and re-test with 0.4 mm
  before a release.
- No supports. Overhangs at most 45° from vertical; otherwise chamfer
  (holes in vertical walls get pointed/teardrop tops).
- Exception: closed-loop perforated lattices (wave lattice) may have flat
  bridges up to 10 mm span at band interfaces, because such a wall cannot
  have openings without them. Checked by `validate.py` (`bridge_allowance`).
  Confirm with a test print before relying on a new lattice.
- Minimum wall 1.2 mm.
- Sliding fits: 0.2–0.3 mm clearance per side.
- Joints: coarse threads with 45° flanks, or bayonets.
- Every part has a defined print orientation, stated in its file and in
  `docs/printing.md`.

## Airflow path
- Air enters through the outer wall, passes the carbon bed radially, enters
  the inner tube and exits through a fan on the lid that pulls.
- No bypass paths are allowed: every joint between parts needs a gasket (TPU
  or foam tape) or a labyrinth seal. Check this explicitly for every new or
  changed joint.

## After every change
1. Run `.venv/bin/python build.py` (exports STEP, STL and PNG previews to
   `exports/`).
2. Check that every solid is valid and every STL is watertight.
3. In the summary, list how each printability rule was checked
   (build volume, overhangs, minimum wall, fits, supports, sealing).

## Language
English for all code, comments and docs.

## Licenses
- Hardware (CAD, exports, docs): CERN-OHL-S-2.0
- Code and firmware: MIT

## Work in progress
Unfinished work and open decisions are recorded in `in-progress/HANDOFF.md`.
Read it at the start of a session and update it before ending one.

## Working style
- Try new geometry at small scale first (a few bands/features), with a time
  limit, before building a full part.
- Run long builds with a time limit so a slow build is stopped, not waited on.
