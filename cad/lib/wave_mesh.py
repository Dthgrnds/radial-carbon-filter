"""Fast mesh build of a wave-lattice wall between solid end sections.

The exact B-rep fuse of many wave bands is far too slow, so each band shape
is built exactly once, tessellated, copied up the wall and merged with
manifold3d together with the (exact, tessellated) solid end sections.

Joining: bands are exactly their pitch tall and only touch the next band
and the end sections. manifold3d merges solids that touch face to face into
one closed shell, so no overlap is needed. (An overlap — one band reaching
0.01 mm into the next — leaves a 0.01 mm lip wherever the next piece does not
cover it: thin-wall and overhang false alarms, and on small tubes even
separate 2-triangle shells.)
"""

from __future__ import annotations

from math import pi

from build123d import Part, extrude

from cad.lib import wave_lattice as W

TOLERANCE = 0.02     # mm chordal deviation
ANGULAR = 0.2        # rad


def to_manifold(part: Part, tolerance: float = TOLERANCE, angular: float = ANGULAR):
    import numpy as np
    import trimesh
    from manifold3d import Manifold, Mesh

    verts, tris = part.tessellate(tolerance, angular)
    tm = trimesh.Trimesh(np.array([[p.X, p.Y, p.Z] for p in verts]), np.array(tris))
    tm.merge_vertices(digits_vertex=5)  # faces share vertices -> closed manifold
    if not tm.is_watertight:
        raise RuntimeError("tessellated piece is not watertight")
    man = Manifold(Mesh(vert_properties=tm.vertices.astype(np.float32),
                        tri_verts=tm.faces.astype(np.uint32)))
    if man.status().name != "NoError":
        raise RuntimeError(f"manifold rejected a piece: {man.status()}")
    return man


SNAP = 1024  # band heights and positions on a 1/1024 mm grid (exact in binary floats)


def band_layout(z0: float, z1: float, band_height: float) -> tuple[int, float]:
    """Number of bands filling z0..z1 and their stretched height.

    The height is snapped to 1/1024 mm. With an arbitrary stretched height
    (e.g. 1.9907) band k's top and band k+1's bottom differ by ~1e-15 mm, so
    manifold does not merge them and the lattice falls apart into shells.
    The last band takes up the remainder (< 0.001 mm per band) so the
    lattice still ends exactly at z1.
    """
    count = max(2, round((z1 - z0) / band_height))
    return count, round((z1 - z0) / count * SNAP) / SNAP


def lattice_mesh(spec: W.WaveSpec, z0: float, z1: float, band_height: float,
                 bottom: Part, top: Part,
                 tolerance: float = TOLERANCE, angular: float = ANGULAR):
    """Wave bands filling z0..z1 between two solid sections; returns a trimesh.Trimesh.

    `bottom` ends at z0 and `top` starts at z1 (touching, no overlap).
    """
    import numpy as np
    import trimesh
    from manifold3d import Manifold, OpType

    for name, z in (("z0", z0), ("z1", z1)):
        assert z * SNAP == round(z * SNAP), f"{name}={z} must be a multiple of 1/{SNAP} mm"
    count, h = band_layout(z0, z1, band_height)
    z_last = z0 + (count - 1) * h        # exact: every value is on the 1/1024 grid

    def prism(phase: float, height: float):
        return to_manifold(extrude(W.band_face(spec, phase), amount=height).solid(),
                           tolerance, angular)

    band = [prism(0.0, h), prism(pi, h)]
    last = prism(pi * ((count - 1) % 2), z1 - z_last)
    pieces = [to_manifold(bottom, tolerance, angular), to_manifold(top, tolerance, angular)]
    for i in range(count):
        z = z0 + i * h
        if i == count - 2:
            # The second-to-last band is twice as tall, so the top band holds
            # both phases: the top section then only spans short pockets
            # instead of long ceiling bridges.
            # Two stacked copies of the normal band (touching pieces merge);
            # one 2h extrusion tessellates up to 0.13 mm too narrow at the
            # spline seam.
            pieces += [band[i % 2].translate((0, 0, z)), band[i % 2].translate((0, 0, z + h))]
        elif i == count - 1:
            pieces.append(last.translate((0, 0, z_last)))
        else:
            pieces.append(band[i % 2].translate((0, 0, z)))
    out = Manifold.batch_boolean(pieces, OpType.Add).to_mesh()
    return trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts),
                           process=True)
