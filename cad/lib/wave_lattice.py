"""Wave lattice: a perforated cylindrical wall that prints as continuous loops.

Every layer is one closed wavy loop (or a few parallel loops when the line
width is several extrusion widths), so the nozzle never retracts or stops.
The wall is built from stacked bands. Each band's centreline is

    r(θ) = r_c + A · sin(N·θ + band · π)

so consecutive bands are shifted by half a wavelength. Two bands overlap where
their curves cross (twice per wavelength) and leave lens-shaped gaps between
the crossings. Air passes the wall through those lenses at every band
interface: from the outer pocket of one band into the inner pocket of the next.

Printing consequence: at each band interface the new line spans from crossing
to crossing over the lens, i.e. a short bridge. Any wall whose layers are
closed loops needs this, because a gap between two layers means part of the
upper line has nothing beneath it. Shallow waves (large crest radius) print
faster but make the bridges longer; `bridge_span` reports them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from build123d import Edge, Face, Part, Pos, Solid, Wire, extrude
from shapely.geometry import Polygon as SPoly

PTS_PER_WAVE = 12     # spline points per wavelength (fewer = faster booleans)
OVERLAP = 0.01        # each band reaches this far into the next, so neighbours
                      # overlap in volume instead of only touching on a face


@dataclass
class WaveSpec:
    r_outer: float          # outer envelope radius (tips of the outer crests)
    amplitude: float        # A, centreline amplitude
    line: float             # line (strip) width, normal to the curve
    waves: int              # N, waves per revolution

    @property
    def r_c(self) -> float:
        return self.r_outer - self.line / 2 - self.amplitude

    @property
    def r_inner(self) -> float:
        return self.r_c - self.amplitude - self.line / 2

    @property
    def wavelength(self) -> float:
        return 2 * math.pi * self.r_c / self.waves

    @property
    def waves_per_cm(self) -> float:
        """Wave density along the centreline (independent of wall diameter)."""
        return 10.0 / self.wavelength


def _centreline(spec: WaveSpec, phase: float, n: int | None = None):
    n = n or spec.waves * PTS_PER_WAVE
    th = np.linspace(0, 2 * math.pi, n, endpoint=False)
    r = spec.r_c + spec.amplitude * np.sin(spec.waves * th + phase)
    dr = spec.amplitude * spec.waves * np.cos(spec.waves * th + phase)
    x, y = r * np.cos(th), r * np.sin(th)
    # tangent d/dθ of (r cosθ, r sinθ)
    tx = dr * np.cos(th) - r * np.sin(th)
    ty = dr * np.sin(th) + r * np.cos(th)
    t = np.hypot(tx, ty)
    nx, ny = ty / t, -tx / t  # outward normal (curve runs counter-clockwise)
    return x, y, nx, ny


def strip_edges(spec: WaveSpec, phase: float, n: int | None = None):
    """Outer and inner boundary points of the strip (offset ±line/2 along the normal)."""
    x, y, nx, ny = _centreline(spec, phase, n)
    h = spec.line / 2
    outer = np.column_stack([x + h * nx, y + h * ny])
    inner = np.column_stack([x - h * nx, y - h * ny])
    return outer, inner


def min_edge_radius(spec: WaveSpec) -> float:
    """Smallest radius of curvature on either strip edge (sets print speed)."""
    best = math.inf
    for pts in strip_edges(spec, 0.0, spec.waves * 200):
        d1 = (np.roll(pts, -1, 0) - np.roll(pts, 1, 0)) / 2
        d2 = np.roll(pts, -1, 0) - 2 * pts + np.roll(pts, 1, 0)
        k = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.hypot(*d1.T) ** 3
        best = min(best, 1 / k.max())
    return best


def waves_for_density(r_outer: float, amplitude: float, line: float, per_cm: float) -> int:
    """Whole number of waves per turn closest to `per_cm` waves per cm of centreline.

    The count must be whole so the loop closes; the actual density is
    `WaveSpec.waves_per_cm`.
    """
    r_c = WaveSpec(r_outer, amplitude, line, 1).r_c
    return max(3, round(per_cm * 2 * math.pi * r_c / 10.0))


def choose_waves(r_outer: float, amplitude: float, line: float, crest_radius: float) -> int:
    """Largest wave count whose strip edges keep at least `crest_radius`."""
    n = 3
    while min_edge_radius(WaveSpec(r_outer, amplitude, line, n + 1)) >= crest_radius:
        n += 1
    return n


def band_face(spec: WaveSpec, phase: float) -> Face:
    outer, inner = strip_edges(spec, phase)
    w_out = Wire([Edge.make_spline([(p[0], p[1], 0) for p in outer], periodic=True)])
    w_in = Wire([Edge.make_spline([(p[0], p[1], 0) for p in inner], periodic=True)])
    return Face(w_out, [w_in])


def bands(spec: WaveSpec, z0: float, z1: float, height: float,
          overlap: float | None = None) -> tuple[list[Solid], float]:
    """Stacked bands filling z0..z1; band height is stretched to fit exactly.

    Every band except the top one is `overlap` taller, reaching into the next.
    """
    overlap = OVERLAP if overlap is None else overlap
    count = max(1, round((z1 - z0) / height))
    h = (z1 - z0) / count
    protos = [extrude(band_face(spec, ph), amount=h + overlap).solid() for ph in (0.0, math.pi)]
    out = [Pos(0, 0, z0 + i * h) * protos[i % 2] for i in range(count - 1)]
    last = extrude(band_face(spec, math.pi * ((count - 1) % 2)), amount=h).solid()
    out.append(Pos(0, 0, z0 + (count - 1) * h) * last)
    return out, h


def _poly(pts) -> SPoly:
    return SPoly(pts).buffer(0)


def lens_stats(spec: WaveSpec) -> dict:
    """Open lenses at one band interface (2D, shapely)."""
    o0, i0 = strip_edges(spec, 0.0, spec.waves * 64)
    o1, i1 = strip_edges(spec, math.pi, spec.waves * 64)
    strip0 = _poly(o0).difference(_poly(i0))
    strip1 = _poly(o1).difference(_poly(i1))
    # region strictly between the two curves, minus both strips
    between = _poly(o0).symmetric_difference(_poly(o1))
    lenses = between.difference(strip0).difference(strip1)
    geoms = [g for g in getattr(lenses, "geoms", [lenses]) if g.area > 1e-3]
    widths, spans = [], []
    for g in geoms:
        rect = g.minimum_rotated_rectangle
        xs, ys = rect.exterior.coords.xy
        sides = sorted({round(math.dist((xs[i], ys[i]), (xs[i + 1], ys[i + 1])), 4) for i in range(4)})
        spans.append(max(sides))
        widths.append(min(sides))
    return {
        "count": len(geoms),
        "area": sum(g.area for g in geoms),
        "max_span": max(spans) if spans else 0.0,
        "max_width": max(widths) if widths else 0.0,
    }
