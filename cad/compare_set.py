"""Wave vs slotted comparison set: small test tubes and full-size tubes.

Variants (ID = notch count, kept from the ring coupons):
  1  wave 0.74 waves/cm  (N20 on Ø90, the current design)
  2  wave 0.59 waves/cm  (N16 on Ø90)
  3  wave 0.48 waves/cm  (N13 on Ø90)
  4  wave 0.41 waves/cm  (N11 on Ø90)
  5  slotted A, 1.2 mm wall (thinnest printable)
  6  slotted B, 1.8 mm wall (≈ same material as the wave)
  7  wave 0.89 waves/cm  (N24 on Ø90, to see where strength levels off)

Slotted variants match the open area of variant 1 at the same size, with
2 mm slots (flat bottom, 45° pointed top), ribs ≥ MIN_WALL at the inner
surface, staggered rows.

Test tubes (strength testing, printed together on one plate):
  Ø TEST_D × TEST_HEIGHT, plain closed rings END_RING high at top and bottom.
  TEST_D = 51.5 is the diameter near 50 mm where whole wave counts best fit
  the tested densities (max 2.2 % off; Ø50 would be 5.6 %).
  ID notches are cut down into the top ring (open on top: no bridge).
  → exports/test_prints/tubes_d51.5/

Full tubes (slicer print-time comparison only, not for printing):
  Ø90 × 205, the same ends as cad/inner_tube_wave.py (floor + socket, 25 mm
  unperforated top, rim). Slotted versions join the wall to the same top
  section with a 45° chamfer inside.
  → in-progress/compare_full/ (large, gitignored)

Print orientation: upright, bottom ring down. No supports.

Usage:
  .venv/bin/python -m cad.compare_set          # test tubes, then full tubes
  .venv/bin/python -m cad.compare_set test     # test tubes only
  .venv/bin/python -m cad.compare_set full     # full tubes only
"""

from __future__ import annotations

import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from build123d import Axis, Box, Part, Plane, Polygon, Pos, Rot, export_stl, revolve

from cad import params as P
from cad import inner_tube_wave as T
from cad import wave_bridge_test as C
from cad.lib import perforation as S
from cad.lib import wave_lattice as W
from cad.lib.wave_mesh import band_layout, lattice_mesh

ROOT = Path(__file__).resolve().parents[1]

# --- Parameters (mm) --------------------------------------------------------
TEST_D = 51.5
TEST_HEIGHT = 30.0
END_RING = 2.0                  # closed ring at top and bottom of a test tube
NOTCH_WIDTH = 1.5               # ID notches cut down into the top ring
NOTCH_DEPTH = 0.7               # leaves ≥ MIN_WALL of the 2 mm ring below
NOTCH_PITCH_DEG = 8.0
SLOT_RING_TARGET = 3.0          # preferred solid ring between slot rows (as inner_tube.py)
REFERENCE_ID = 1                # wave variant the slotted ones are matched to

# Wave density per variant, defined by the wave counts printed on Ø90.
WAVE_N90 = {1: 20, 2: 16, 3: 13, 4: 11, 7: 24}
SLOTTED_WALL = {5: 1.2, 6: 1.8}

TEST_DIR = ROOT / "exports" / "test_prints" / "tubes_d51.5"
FULL_DIR = ROOT / "in-progress" / "compare_full"
STL_TOLERANCE = 0.01
STL_ANGULAR = 0.1

PRINT_ORIENTATION = "Upright, bottom ring down on the bed."


def density(vid: int) -> float:
    """Target waves per cm of centreline for a wave variant."""
    return WAVE_N90[vid] / (2 * math.pi * T.SPEC.r_c / 10)


def wave_spec(vid: int, r_out: float) -> W.WaveSpec:
    n = W.waves_for_density(r_out, T.AMPLITUDE, T.LINE_WIDTH, density(vid))
    return W.WaveSpec(r_out, T.AMPLITUDE, T.LINE_WIDTH, n)


def wave_open_area(spec: W.WaveSpec, z0: float, z1: float) -> float:
    """Lens area over all open band interfaces (the top two bands are fused)."""
    count, _ = band_layout(z0, z1, T.BAND_HEIGHT)
    return W.lens_stats(spec)["area"] * (count - 2)


def wave_contact(spec: W.WaveSpec) -> float:
    """Layer contact at a band interface (the weakest joint), mm²."""
    o0, i0 = W.strip_edges(spec, 0.0, spec.waves * 256)
    o1, i1 = W.strip_edges(spec, math.pi, spec.waves * 256)
    return (W._poly(o0).difference(W._poly(i0))
            .intersection(W._poly(o1).difference(W._poly(i1))).area)


# --- Slots -------------------------------------------------------------------
@dataclass
class SlotLayout:
    n: int
    rows: int
    length: float
    ring: float

    def open_area(self) -> float:
        return self.n * self.rows * S.slot_area(P.SLOT_WIDTH, self.length)


def slot_layout(r_out: float, wall: float, z0: float, z1: float, open_area: float) -> SlotLayout:
    """Rows of slots filling z0..z1 with the given total open area.

    Slot count per row from the rib minimum; row count chosen so the solid
    ring between rows is closest to SLOT_RING_TARGET (and ≥ MIN_WALL).
    """
    w, zone = P.SLOT_WIDTH, z1 - z0
    n = math.floor(2 * math.pi * (r_out - wall) / (w + P.MIN_WALL))
    best = None
    for rows in range(1, 200):
        length = (open_area / (n * rows) + w * w / 4) / w
        if length < w:  # slot shorter than its own pointed top
            break
        ring = (zone - rows * length) / (rows - 1) if rows > 1 else zone - length
        if ring < P.MIN_WALL:
            continue
        cand = SlotLayout(n, rows, length, ring)
        if best is None or abs(ring - SLOT_RING_TARGET) < abs(best.ring - SLOT_RING_TARGET):
            best = cand
    if best is None:
        raise ValueError("open area not reachable with printable slots")
    return best


def cut_slots(part: Part, r_out: float, wall: float, z0: float, lay: SlotLayout) -> Part:
    step = 360.0 / lay.n
    cutters = []
    for row in range(lay.rows):
        z = z0 + row * (lay.length + lay.ring)
        base = S.slot_cutter(r_out, wall, P.SLOT_WIDTH, lay.length, z)
        offset = step / 2 if row % 2 else 0.0
        cutters += [Rot(0, 0, offset + i * step) * base for i in range(lay.n)]
    return part.cut(*cutters)


def slotted_contact(r_out: float, wall: float, lay: SlotLayout) -> float:
    rib_in = 2 * math.pi * (r_out - wall) / lay.n - P.SLOT_WIDTH
    rib_out = 2 * math.pi * r_out / lay.n - P.SLOT_WIDTH
    return lay.n * wall * (rib_in + rib_out) / 2


# --- Shapes ------------------------------------------------------------------
def ring(r_in: float, r_out: float, z0: float, z1: float, bed_chamfer: bool = False) -> Part:
    if bed_chamfer:
        pts = [(r_in, z0), (r_out - C.FOOT_CHAMFER_W, z0), (r_out, z0 + C.FOOT_CHAMFER_H),
               (r_out, z1), (r_in, z1)]
    else:
        pts = [(r_in, z0), (r_out, z0), (r_out, z1), (r_in, z1)]
    return revolve(Plane.XZ * Polygon(*pts), axis=Axis.Z)


def notch(part: Part, r_in: float, r_out: float, top: float, count: int) -> Part:
    box = Pos((r_in + r_out) / 2, 0, top) * Box(r_out - r_in + 2, NOTCH_WIDTH, 2 * NOTCH_DEPTH)
    return part.cut(*[Rot(0, 0, i * NOTCH_PITCH_DEG) * box for i in range(count)])


def test_tube(vid: int):
    """(mesh or Part, facts) for a Ø TEST_D test tube."""
    r_out = TEST_D / 2
    z0, z1 = END_RING, TEST_HEIGHT - END_RING
    ref = wave_spec(REFERENCE_ID, r_out)
    if vid in WAVE_N90:
        spec = wave_spec(vid, r_out)
        r_in = spec.r_inner
        bottom = ring(r_in, r_out, 0.0, z0)
        top = ring(r_in + T.TOP_INSET, r_out - T.TOP_INSET, z1, TEST_HEIGHT)
        top = notch(top, r_in, r_out, TEST_HEIGHT, vid)
        mesh = lattice_mesh(spec, z0, z1, T.BAND_HEIGHT, bottom, top)
        return mesh, wave_facts(spec, z0, z1)
    wall = SLOTTED_WALL[vid]
    lay = slot_layout(r_out, wall, z0, z1, wave_open_area(ref, z0, z1))
    part = ring(r_out - wall, r_out, 0.0, TEST_HEIGHT)
    part = cut_slots(part, r_out, wall, z0, lay)
    part = notch(part, r_out - wall, r_out, TEST_HEIGHT, vid)
    return part, slotted_facts(r_out, wall, z0, z1, lay, ref)


def full_tube(vid: int):
    """(mesh or Part, facts) for a full Ø90 comparison tube."""
    z0, z1 = T.LATTICE_Z0, T.LATTICE_Z1
    ref = wave_spec(REFERENCE_ID, T.R_OUT)
    if vid in WAVE_N90:
        spec = wave_spec(vid, T.R_OUT)
        return T.build_mesh(spec=spec), wave_facts(spec, z0, z1)
    wall = SLOTTED_WALL[vid]
    lay = slot_layout(T.R_OUT, wall, z0, z1, wave_open_area(ref, z0, z1))
    bottom, _ = T.end_sections()
    w_in = T.R_OUT - wall
    ri = T.R_IN + T.TOP_INSET
    top = revolve(Plane.XZ * Polygon((w_in, z1), (T.R_OUT, z1), (T.R_OUT, T.HEIGHT),
                                     (ri, T.HEIGHT), (ri, z1 + (w_in - ri))), axis=Axis.Z)
    part = bottom + ring(w_in, T.R_OUT, z0, z1 + W.OVERLAP) + top
    part = cut_slots(part, T.R_OUT, wall, z0, lay)
    return part, slotted_facts(T.R_OUT, wall, z0, z1, lay, ref)


def wave_facts(spec: W.WaveSpec, z0: float, z1: float) -> dict:
    face = 2 * math.pi * spec.r_outer * (z1 - z0)
    oa = wave_open_area(spec, z0, z1)
    return {"kind": "wave", "per_cm": f"{spec.waves_per_cm:.2f}", "N": spec.waves,
            "open": f"{oa:.0f} mm² = {oa / face:.1%}",
            "contact": f"{wave_contact(spec):.0f}"}


def slotted_facts(r_out, wall, z0, z1, lay: SlotLayout, ref: W.WaveSpec) -> dict:
    face = 2 * math.pi * r_out * (z1 - z0)
    return {"kind": f"slotted {wall} mm", "per_cm": "-", "N": "-",
            "open": f"{lay.open_area():.0f} mm² = {lay.open_area() / face:.1%}",
            "contact": f"{slotted_contact(r_out, wall, lay):.0f}",
            "slots": f"{lay.n} × {lay.rows} rows, {lay.length:.2f} long, ring {lay.ring:.2f}"}


# --- Run ---------------------------------------------------------------------
def name(vid: int, full: bool) -> str:
    if vid in WAVE_N90:
        spec = wave_spec(vid, T.R_OUT if full else TEST_D / 2)
        body = f"wave{spec.waves_per_cm:.2f}cm_N{spec.waves}"
    else:
        body = f"slotted{'AB'[vid - 5]}_wall{SLOTTED_WALL[vid]}"
    return f"{'full_d90' if full else 'test_d51.5'}_{vid}_{body}"


def run(full: bool) -> bool:
    from tools.render import render
    from tools.validate import validate

    out_dir = FULL_DIR if full else TEST_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    ok_all = True
    for vid in sorted([*WAVE_N90, *SLOTTED_WALL]):
        t0 = time.time()
        shape, facts = (full_tube if full else test_tube)(vid)
        n = name(vid, full)
        stl, png = out_dir / f"{n}.stl", out_dir / f"{n}.png"
        part = None
        if hasattr(shape, "tessellate"):   # exact B-rep (slotted)
            part = shape
            export_stl(part, stl, tolerance=STL_TOLERANCE, angular_tolerance=STL_ANGULAR)
        else:                              # trimesh (wave)
            shape.export(stl)
        t_build = time.time() - t0
        render(stl, png, n)
        rep = validate(n, part, stl, C.REPORT_ALLOWANCE, lattice=part is None)
        print(f"{n}: {'PASS' if rep.ok else 'FAIL'}  build {t_build:.0f} s, total {time.time() - t0:.0f} s")
        print("  " + ", ".join(f"{k} {v}" for k, v in facts.items()))
        for c in rep.checks:
            print(f"  {'ok  ' if c.ok else 'FAIL'} {c.name}: {c.detail}")
        sys.stdout.flush()
        ok_all &= rep.ok
    return ok_all


if __name__ == "__main__":
    which = sys.argv[1:] or ["test", "full"]
    ok = True
    for w in which:
        ok &= run(w == "full")
    raise SystemExit(0 if ok else 1)
