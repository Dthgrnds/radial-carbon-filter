"""Bridge test coupons for the wave-lattice inner tube.

Four short rings at the real tube diameter, each a solid foot plus a few
wave bands. They differ only in waves per turn, which sets the bridge span at
every band interface (span ≈ half a wavelength). Gap (2.0 mm), line width,
amplitude and band height are the same as cad/inner_tube_wave.py, so the
coupons test exactly what the tube prints.

Identification: variant k has k vertical notches in the outside of the foot.

Print orientation: upright, foot down on the bed. No supports. Same slicer
settings as the tube (lattice filled with perimeters, no infill).

Usage:
  .venv/bin/python -m cad.wave_bridge_test
Writes exports/test_prints/*.stl and *.png and prints the checks.
"""

from __future__ import annotations

from math import pi, radians
from pathlib import Path

from build123d import Axis, Part, Plane, Polygon, Pos, Rot, extrude, revolve

from cad import inner_tube_wave as T
from cad.lib import wave_lattice as W

# --- Coupon parameters (mm) -------------------------------------------------
VARIANT_WAVES = [20, 16, 13, 11]   # waves per turn = 0.74, 0.59, 0.48, 0.41 waves/cm
                                   # → bridge ≈ 6.9, 8.5, 10.5, 12.4 mm
BAND_COUNT = 4                     # bands per coupon (3 bridged interfaces)
FOOT_HEIGHT = T.BOTTOM_BAND        # solid ring under the bands
NOTCH_DEPTH = 1.0                  # ID notches cut into the foot's outside
NOTCH_WIDTH = 1.5
NOTCH_PITCH_DEG = 5.0
FOOT_CHAMFER_W = T.FOOT_CHAMFER       # bed chamfer (elephant foot): width …
FOOT_CHAMFER_H = 1.4 * T.FOOT_CHAMFER # … and height: steeper than 45° so the
                                      # tessellated cone stays inside the limit
REPORT_ALLOWANCE = 20.0            # validation only: report spans, don't gate
OUT_DIR = Path(__file__).resolve().parents[1] / "exports" / "test_prints"

PRINT_ORIENTATION = "Upright, foot down on the bed."


def spec(waves: int) -> W.WaveSpec:
    return W.WaveSpec(T.R_OUT, T.AMPLITUDE, T.LINE_WIDTH, waves)


def foot(variant: int) -> Part:
    """Solid ring R_IN..R_OUT with a bed chamfer and `variant` ID notches."""
    pts = [(T.R_IN, 0), (T.R_OUT - FOOT_CHAMFER_W, 0), (T.R_OUT, FOOT_CHAMFER_H),
           (T.R_OUT, FOOT_HEIGHT + W.OVERLAP), (T.R_IN, FOOT_HEIGHT + W.OVERLAP)]
    ring = revolve(Plane.XZ * Polygon(*pts), axis=Axis.Z)
    # V-notch prism: tip NOTCH_DEPTH inside the outer wall, open outward
    tri = Polygon((T.R_OUT - NOTCH_DEPTH, 0), (T.R_OUT + 1, -NOTCH_WIDTH / 2 - 1),
                  (T.R_OUT + 1, NOTCH_WIDTH / 2 + 1))
    prism = extrude(tri, amount=FOOT_HEIGHT + 1)
    for i in range(variant):
        ring = ring - Rot(0, 0, i * NOTCH_PITCH_DEG) * Pos(0, 0, -0.5) * prism
    return ring


def build_mesh(variant: int, tolerance: float = 0.02, angular: float = 0.2):
    """Coupon `variant` (1-based) as a trimesh.Trimesh."""
    import numpy as np
    import trimesh
    from manifold3d import Manifold, Mesh, OpType

    def to_manifold(part):
        verts, tris = part.tessellate(tolerance, angular)
        tm = trimesh.Trimesh(np.array([[p.X, p.Y, p.Z] for p in verts]), np.array(tris))
        tm.merge_vertices(digits_vertex=5)
        if not tm.is_watertight:
            raise RuntimeError("tessellated piece is not watertight")
        return Manifold(Mesh(vert_properties=tm.vertices.astype(np.float32),
                             tri_verts=tm.faces.astype(np.uint32)))

    s = spec(VARIANT_WAVES[variant - 1])
    h = T.BAND_HEIGHT
    pieces = [to_manifold(foot(variant))]
    for i in range(BAND_COUNT):
        top = i == BAND_COUNT - 1
        band = extrude(W.band_face(s, pi * (i % 2)), amount=h + (0 if top else W.OVERLAP))
        pieces.append(to_manifold(Pos(0, 0, FOOT_HEIGHT + i * h) * band.solid()))
    out = Manifold.batch_boolean(pieces, OpType.Add).to_mesh()
    return trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts),
                           process=True)


def name(variant: int) -> str:
    return f"wave_bridge_test_{variant}_N{VARIANT_WAVES[variant - 1]}"


def main() -> int:
    from tools.render import render
    from tools.validate import validate

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ok_all = True
    for v in range(1, len(VARIANT_WAVES) + 1):
        n = name(v)
        stl, png = OUT_DIR / f"{n}.stl", OUT_DIR / f"{n}.png"
        build_mesh(v).export(stl)
        render(stl, png, n)
        rep = validate(n, None, stl, REPORT_ALLOWANCE)
        s = spec(VARIANT_WAVES[v - 1])
        print(f"{n}: {'PASS' if rep.ok else 'FAIL'}  ({s.waves_per_cm:.2f} waves/cm, λ {s.wavelength:.1f} mm, "
              f"min edge radius {W.min_edge_radius(s):.2f} mm, notches {v})")
        for c in rep.checks:
            print(f"  {'ok  ' if c.ok else 'FAIL'} {c.name}: {c.detail}")
        ok_all &= rep.ok
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
