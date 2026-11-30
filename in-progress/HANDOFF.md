# Work in progress — handoff notes (2026-11-30)

Read this together with CLAUDE.md before continuing.

## Committed (origin/main)
- c6644a5 Initial project setup
- f58ceff Airflow calculation (calc/airflow.py, UNPERFORATED_TOP = 25 mm)
- bfb479b Build pipeline, slotted inner tube, wave-lattice inner tube (WIP)

Left out of git on purpose (storage decision pending, item 2 below):
exports/step/inner_tube.step (16 MB), in-progress/inner_tube_wave.stl (35 MB).
Regenerate them with build.py / `inner_tube_wave.build_mesh()`.

## Contents of that commit
- `build.py`, `tools/validate.py`, `tools/render.py` — build/export/check
  pipeline. validate.py now has a bridge-aware overhang check
  (`bridge_allowance` per part) and a vectorised island check.
- `cad/lib/perforation.py`, `cad/inner_tube.py` — slotted inner tube.
  Passes all checks (exports/report.md). 666 slots, 37.6 % open.
- `cad/lib/wave_lattice.py`, `cad/inner_tube_wave.py` — wave-lattice inner
  tube (alternative). Concept from the user's Fusion model: every layer is
  continuous closed loops; bands alternate phase by half a wavelength; air
  passes through lens gaps at band interfaces.
- exports/ for inner_tube (STEP is 16 MB — open decision, see below).

## Wave tube status
- Parameters: 16 waves, λ 16.8 mm, amplitude 1.6, line 1.2 mm, max gap
  2.0 mm, bands 86 × 2.0 mm, min edge radius 3.74 mm.
- Build route: exact B-rep only for one 2-band unit (`unit()`) and the solid
  end sections; the full tube is made by tessellating, stacking mesh copies
  and merging with manifold3d (`build_mesh()`, ~2 s). Exact B-rep fuse of
  all bands is far too slow (and once returned a wrong result).
- Lessons: glue-mode fuse + 0.01 mm overlap gives separate solids (wrong);
  OCC volume of these spline solids is wrong (use STL volume); 12 points
  per wave is as accurate as 24; overlap 0.01 mm makes fusing ~6× faster.
- Last validated STL: `in-progress/inner_tube_wave.stl` — watertight, one
  shell, no overhangs > 45°, no islands. Two open failures:
  1. One bridge region 10.9 mm (> 10 mm allowance) at z = 178: the extra
     overlaid top band coincides with the band two below → sliver faces.
     Planned fix (not applied): make band count−2 double height instead of
     overlaying an extra band.
  2. One wall sample 1.12 mm at z = 116 (likely tessellation/overlap
     artifact; check after fix 1).
- Normal lattice bridges: 32 per interface, ~8.4 mm span.

## Open decisions for the user
1. Approve a rule exception "bridges ≤ 10 mm allowed in wave lattices"
   (needed for any closed-loop perforated wall) → then add to CLAUDE.md.
2. STEP policy: slotted tube STEP 16 MB; wave unit STEP huge (80 MB for
   4 bands, cause not yet investigated). Options: STEP only at releases,
   Git LFS, or reference-only STEP (one unit + ends) for the wave tube.
3. Slotted vs wave inner tube.
4. How to use text-to-cad (github.com/earthtojake/text-to-cad): installed
   (cad 0.11.21 + Claude Code plugin text-to-cad@earthtojake, telemetry
   still on — user's choice). Next: read its CAD skill, decide how it fits
   with our build.py/validate.py (keep ours as the rule check).

## Next planned parts
outer wall (reuse perforation/wave lib), base, lid with fan mount and
gasket, duct collar, gaskets, then firmware and docs.
