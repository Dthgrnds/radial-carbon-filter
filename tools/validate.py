"""Printability and integrity checks for one exported part.

Every part is modelled in its print orientation (z up, bed at the lowest z).

Checks:
  solid       OCC solid validity and number of solids (build123d)
  watertight  exported STL is closed and consistently wound (trimesh)
  volume      printer build volume vs. bounding box
  overhang    triangles facing down more than MAX_OVERHANG from vertical,
              excluding the bed contact face
  islands     mesh vertices that are local minima above the bed (would start
              printing in mid-air)
  min wall    ray casting: from sample points on the surface, cast a ray
              inward and find where it leaves the solid. Only exits through
              a roughly opposite face count as a wall (this ignores the short
              chords near edges and corners that are not real walls).
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cad import params as P  # noqa: E402

ANGLE_TOL = 0.5        # degrees of slack for tessellation of 45° surfaces
BED_TOL = 0.01         # mm: faces this close to the lowest z are on the bed
WALL_TOL = 0.05        # mm of slack on the minimum wall
WALL_SAMPLES = 40000
OPPOSITE_DOT = 0.5     # exit normal · ray direction must exceed this
SUBLAYER = 0.05        # mm: lattice overhang regions shorter than this are
                       # mesh-joint slivers no slicer can see (layers ≥ 0.1)
LAYER_STEP = 0.1       # mm between sections in the per-layer wall check


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


@dataclass
class Report:
    part: str
    checks: list[Check] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(c.ok for c in self.checks)

    def add(self, name, ok, detail):
        self.checks.append(Check(name, bool(ok), detail))


def check_solid(rep: Report, part) -> None:
    solids = part.solids()
    rep.add("solid", part.is_valid and len(solids) == 1,
            f"is_valid={part.is_valid}, solids={len(solids)}, volume={part.volume / 1000:.1f} cm³")


def check_watertight(rep: Report, mesh: trimesh.Trimesh) -> None:
    bodies = mesh.split(only_watertight=False)
    rep.add("watertight", mesh.is_watertight and mesh.is_winding_consistent and len(bodies) == 1,
            f"watertight={mesh.is_watertight}, winding={mesh.is_winding_consistent}, "
            f"shells={len(bodies)}, triangles={len(mesh.faces)}")


def check_build_volume(rep: Report, mesh: trimesh.Trimesh) -> None:
    ext = mesh.extents
    ok = ext[0] <= P.PRINTER_X and ext[1] <= P.PRINTER_Y and ext[2] <= P.PRINTER_Z
    rep.add("build volume", ok,
            f"{ext[0]:.1f} × {ext[1]:.1f} × {ext[2]:.1f} mm "
            f"(max {P.PRINTER_X:.0f} × {P.PRINTER_Y:.0f} × {P.PRINTER_Z:.0f})")


def check_overhang(rep: Report, mesh: trimesh.Trimesh, bridge_allowance: float = 0.0,
                   lattice: bool = False) -> None:
    """Overhangs over MAX_OVERHANG fail, except horizontal bridges.

    Horizontal downward faces (normal within 0.5° of straight down) above the
    bed are bridges. They pass only if the part declares a bridge allowance
    and every bridge region's span is within it. Span = longest extent of the
    connected bridge region (principal-axis length).
    """
    n = mesh.face_normals
    zmin = mesh.bounds[0][2]
    limit = math.sin(math.radians(P.MAX_OVERHANG + ANGLE_TOL))
    centroid_z = mesh.triangles_center[:, 2]
    on_bed = centroid_z < zmin + BED_TOL
    horizontal = n[:, 2] < -math.cos(math.radians(ANGLE_TOL))
    steep = (n[:, 2] < -limit) & ~on_bed & ~horizontal
    bridge = horizontal & ~on_bed

    ignored = 0
    if lattice and steep.any():
        # drop sub-layer slivers left where band outlines cross at shallow angles
        idx = np.where(steep)[0]
        adj = mesh.face_adjacency
        keep = np.isin(adj, idx).all(axis=1)
        for g in trimesh.graph.connected_components(adj[keep], nodes=idx, min_len=1):
            if np.ptp(mesh.triangles[g][:, :, 2]) < SUBLAYER:
                steep[g] = False
                ignored += 1
    area = mesh.area_faces[steep].sum()
    detail = f"sloped faces over {P.MAX_OVERHANG:.0f}°: {area:.2f} mm²"
    if ignored:
        detail += f"; {ignored} sub-layer slivers (< {SUBLAYER} mm tall) ignored"
    if steep.any():
        z = centroid_z[steep]
        detail += f" (z {z.min():.1f}–{z.max():.1f})"
    rep.add("overhang ≤45°", not steep.any(), detail)

    if not bridge.any():
        rep.add("bridges", True, "none")
        return
    idx = np.where(bridge)[0]
    adj = mesh.face_adjacency
    keep = np.isin(adj, idx).all(axis=1)
    groups = trimesh.graph.connected_components(adj[keep], nodes=idx, min_len=1)
    spans = []
    for g in groups:
        pts = mesh.triangles[g].reshape(-1, 3)[:, :2]
        c = pts - pts.mean(axis=0)
        axes = np.linalg.svd(c, full_matrices=False)[2]
        spans.append(np.ptp(c @ axes.T, axis=0).max())
    spans = np.array(spans)
    ok = bridge_allowance > 0 and spans.max() <= bridge_allowance
    rep.add("bridges", ok,
            f"{len(groups)} regions, {mesh.area_faces[bridge].sum():.0f} mm², longest span "
            f"{spans.max():.1f} mm, mean {spans.mean():.1f} mm (allowance "
            f"{bridge_allowance:.0f} mm{' — none allowed' if bridge_allowance <= 0 else ''})")


def check_islands(rep: Report, mesh: trimesh.Trimesh) -> None:
    z = mesh.vertices[:, 2]
    zmin = z.min()
    # a vertex is a local minimum if every edge from it goes up
    e = mesh.edges_unique
    dz = z[e[:, 1]] - z[e[:, 0]]
    has_lower = np.zeros(len(z), dtype=bool)
    np.logical_or.at(has_lower, e[:, 0], dz < 1e-6)
    np.logical_or.at(has_lower, e[:, 1], -dz < 1e-6)
    minima = np.where(~has_lower & (z > zmin + BED_TOL))[0].tolist()
    detail = f"{len(minima)} local minima above the bed"
    if minima:
        detail += f" (first at z={z[minima[0]]:.2f})"
    rep.add("no islands", not minima, detail)


def check_min_wall(rep: Report, mesh: trimesh.Trimesh) -> None:
    pts, fidx = trimesh.sample.sample_surface_even(mesh, WALL_SAMPLES, seed=1)
    normals = mesh.face_normals[fidx]
    origins = pts - normals * 1e-4
    dirs = -normals
    locs, ray_idx, tri_idx = mesh.ray.intersects_location(origins, dirs, multiple_hits=False)
    dist = np.linalg.norm(locs - origins[ray_idx], axis=1)
    exit_dot = np.einsum("ij,ij->i", mesh.face_normals[tri_idx], dirs[ray_idx])
    wall = exit_dot > OPPOSITE_DOT
    thin = wall & (dist < P.MIN_WALL - WALL_TOL)
    measured = dist[wall]
    detail = (f"thinnest wall {measured.min():.2f} mm, 1st percentile {np.percentile(measured, 1):.2f} mm "
              f"({wall.sum()} rays); below {P.MIN_WALL} mm: {thin.sum()}")
    if thin.any():
        z = locs[thin][:, 2]
        detail += f" (z {z.min():.1f}–{z.max():.1f})"
    rep.add("min wall ≥1.2 mm", not thin.any(), detail)


def check_min_wall_layers(rep: Report, mesh: trimesh.Trimesh) -> None:
    """Line width per print layer, for lattices.

    Ray casting reports chords through the corners where lattice bands cross;
    those are not walls. What the slicer prints is each layer's section, so
    cut a section every LAYER_STEP and measure the width there: for every
    boundary vertex, the distance to the nearest other boundary ring of the
    same region (a strip's width). Regions without holes (cut end rings) are
    checked by shrinking them by half the minimum.
    """
    import shapely

    limit = P.MIN_WALL - WALL_TOL
    zmin, zmax = mesh.bounds[0][2], mesh.bounds[1][2]
    worst, worst_z, bad_layers, n = math.inf, None, 0, 0
    for z in np.arange(zmin + LAYER_STEP / 2, zmax, LAYER_STEP):
        sec = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        if sec is None:
            continue
        planar, to3d = sec.to_2D()
        layer_min = math.inf
        for poly in planar.polygons_full:
            rings = [poly.exterior, *poly.interiors]
            if len(rings) == 1:
                if poly.buffer(-limit / 2).is_empty:
                    layer_min = min(layer_min, 0.0)
                continue
            for i, ring in enumerate(rings):
                pts = shapely.points(np.asarray(ring.coords))
                others = shapely.MultiLineString([r for j, r in enumerate(rings) if j != i])
                layer_min = min(layer_min, shapely.distance(pts, others).min())
        n += 1
        if layer_min < limit:
            bad_layers += 1
        if layer_min < worst:
            worst, worst_z = layer_min, z
    rep.add("min wall ≥1.2 mm", bad_layers == 0,
            f"per layer ({n} sections every {LAYER_STEP} mm): narrowest line {worst:.2f} mm "
            f"at z {worst_z:.2f}; layers below {limit:.2f} mm: {bad_layers}")


def validate(name: str, part, stl_path: Path, bridge_allowance: float = 0.0,
             lattice: bool = False) -> Report:
    """`part` is the exact B-rep, or None for parts built as meshes.

    `lattice`: wave-lattice wall — walls are checked per print layer and
    sub-layer overhang slivers are ignored (both reported).
    """
    rep = Report(name)
    if part is not None:
        check_solid(rep, part)
    mesh = trimesh.load(stl_path, force="mesh")
    check_watertight(rep, mesh)
    check_build_volume(rep, mesh)
    check_overhang(rep, mesh, bridge_allowance, lattice)
    check_islands(rep, mesh)
    (check_min_wall_layers if lattice else check_min_wall)(rep, mesh)
    return rep
