"""Slotted comparison rings for the wave-lattice test (print time and strength).

Reference: wave coupon 1 (cad/wave_bridge_test.py, WAVES_PER_CM density,
N20 on Ø90): 3 mm foot + 8 mm wave zone, open area 31.9 % of the zone's
outer face (lens area at 3 band interfaces), weakest layer joint 60 mm²
(40 contact patches at a band interface).

A slotted wall cannot get its weakest layer down to 60 mm² with 2 mm
granule-retaining slots and printable ribs (it would need 0.44 mm ribs), so
there are two rings, both with the same foot, height and open area:

  A  thinnest printable: 1.2 mm wall (2 × 0.6 / 3 × 0.4 lines), ribs ≥ 1.2 mm.
     Closest to the wave's weakest joint; less material than the wave.
  B  same total bonded area: 1.8 mm wall (3 × 0.6 lines). Total layer-to-
     layer bond ≈ lattice volume / layer height, so this matches the wave's
     material in the zone. Test ring only: 1.8 mm is not a whole number of
     0.4 mm lines.

One row of vertical 2 mm slots (flat bottom, 45° pointed top, as
cad/lib/perforation.py), centred in the 8 mm zone, length set so the open
area equals the wave coupon's.

Identification: ring A has 5 notches, ring B 6, cut into the INSIDE edge of
the foot (the slotted wall sits on the outer part of the foot, so notches
there would end in small bridges). The wave coupons have 1–4 outside.

Print orientation: upright, foot down on the bed. No supports.

Usage:
  .venv/bin/python -m cad.slot_compare_test
Writes exports/test_prints/slot_compare_*.stl and *.png and prints the checks.
"""

from __future__ import annotations

import math

from build123d import Axis, Part, Plane, Polygon, Pos, Rot, export_stl, extrude, revolve

from cad import params as P
from cad import inner_tube_wave as T
from cad import wave_bridge_test as C
from cad.lib import perforation as S
from cad.lib import wave_lattice as W

# --- Ring parameters (mm) ---------------------------------------------------
REFERENCE_VARIANT = 1                  # wave coupon matched (N20)
ZONE = C.BAND_COUNT * T.BAND_HEIGHT    # perforated zone height, as the wave coupon
RIB_MIN = P.MIN_WALL                   # rib between slots at the inner surface
RINGS = {                              # name: (wall thickness, notches)
    "A_wall1.2": (1.2, 5),
    "B_wall1.8": (1.8, 6),
}
STL_TOLERANCE = 0.01
STL_ANGULAR = 0.1

PRINT_ORIENTATION = "Upright, foot down on the bed."


def reference() -> dict:
    """Open area and weakest-joint contact of the matched wave coupon."""
    spec = C.spec(C.VARIANT_WAVES[REFERENCE_VARIANT - 1])
    lens = W.lens_stats(spec)
    interfaces = C.BAND_COUNT - 1
    o0, i0 = W.strip_edges(spec, 0.0, spec.waves * 256)
    o1, i1 = W.strip_edges(spec, math.pi, spec.waves * 256)
    s0 = W._poly(o0).difference(W._poly(i0))
    s1 = W._poly(o1).difference(W._poly(i1))
    return {
        "open_area": lens["area"] * interfaces,
        "open_fraction": lens["area"] * interfaces / (2 * math.pi * T.R_OUT * ZONE),
        "weakest_contact": s0.intersection(s1).area,
        "layer_area": s0.area,
    }


def foot(notches: int) -> Part:
    """The wave coupon's foot, with ID notches on its inside edge."""
    part = C.foot(0)
    tri = Polygon((T.R_IN + C.NOTCH_DEPTH, 0), (T.R_IN - 1, C.NOTCH_WIDTH / 2 + 1),
                  (T.R_IN - 1, -C.NOTCH_WIDTH / 2 - 1))
    prism = Pos(0, 0, -0.5) * extrude(tri, amount=C.FOOT_HEIGHT + 1)
    for i in range(notches):
        part = part - Rot(0, 0, i * C.NOTCH_PITCH_DEG) * prism
    return part


def ring(wall: float, notches: int) -> tuple[Part, dict]:
    ref = reference()
    r_in = T.R_OUT - wall
    n = math.floor(2 * math.pi * r_in / (P.SLOT_WIDTH + RIB_MIN))
    # slot_area(w, L) = w·L − w²/4  →  L for the matched open area
    length = (ref["open_area"] / n + P.SLOT_WIDTH ** 2 / 4) / P.SLOT_WIDTH
    if length > ZONE - 2 * P.MIN_WALL:
        raise ValueError("slots too long for the zone")
    z_slot = C.FOOT_HEIGHT + (ZONE - length) / 2

    wall_pts = [(r_in, C.FOOT_HEIGHT), (T.R_OUT, C.FOOT_HEIGHT),
                (T.R_OUT, C.FOOT_HEIGHT + ZONE), (r_in, C.FOOT_HEIGHT + ZONE)]
    part = foot(notches) + revolve(Plane.XZ * Polygon(*wall_pts), axis=Axis.Z)
    cutter = S.slot_cutter(T.R_OUT, wall, P.SLOT_WIDTH, length, z_slot)
    for i in range(n):
        part = part - Rot(0, 0, i * 360.0 / n) * cutter

    rib_in = 2 * math.pi * r_in / n - P.SLOT_WIDTH
    rib_out = 2 * math.pi * T.R_OUT / n - P.SLOT_WIDTH
    open_area = n * S.slot_area(P.SLOT_WIDTH, length)
    facts = {
        "slots": n,
        "slot length mm": f"{length:.2f} (z {z_slot:.2f}–{z_slot + length:.2f})",
        "rib mm": f"{rib_in:.2f} inside – {rib_out:.2f} outside",
        "open area": f"{open_area:.0f} mm² = {open_area / (2 * math.pi * T.R_OUT * ZONE):.1%} "
                     f"(wave {ref['open_area']:.0f} mm² = {ref['open_fraction']:.1%})",
        "weakest layer contact": f"{n * wall * (rib_in + rib_out) / 2:.0f} mm² "
                                 f"(wave {ref['weakest_contact']:.0f} mm²)",
        "zone volume": f"{part.volume - foot(notches).volume:.0f} mm³ "
                       f"(wave ≈ {ref['layer_area'] * ZONE:.0f} mm³)",
    }
    return part, facts


def main() -> int:
    from tools.render import render
    from tools.validate import validate

    C.OUT_DIR.mkdir(parents=True, exist_ok=True)
    ok_all = True
    for key, (wall, notches) in RINGS.items():
        name = f"slot_compare_{key}"
        part, facts = ring(wall, notches)
        stl, png = C.OUT_DIR / f"{name}.stl", C.OUT_DIR / f"{name}.png"
        export_stl(part, stl, tolerance=STL_TOLERANCE, angular_tolerance=STL_ANGULAR)
        render(stl, png, name)
        rep = validate(name, part, stl)
        print(f"{name}: {'PASS' if rep.ok else 'FAIL'}  (notches {notches})")
        for k, v in facts.items():
            print(f"  {k}: {v}")
        for c in rep.checks:
            print(f"  {'ok  ' if c.ok else 'FAIL'} {c.name}: {c.detail}")
        ok_all &= rep.ok
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
