"""Carbon-retaining slot perforations for cylindrical walls.

Slots are vertical, narrower than the smallest granule, with a flat bottom
(upward-facing, always printable) and a 45° pointed top, so no slot edge
overhangs more than 45° and no supports are needed. Rows are staggered by
half a pitch (brick pattern) so the horizontal rings stay continuous and the
wall keeps its hoop and axial stiffness.

Slot sides are parallel (constant width through the wall), so the rib between
two slots is narrowest at the inner surface. The slot count per row is chosen
so that rib stays at or above `rib_min` there.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from build123d import Plane, Polygon, Rot, Solid, extrude


@dataclass
class SlotField:
    cutters: list[Solid]
    count_per_row: int
    rows: int
    z_first: float          # bottom of the lowest slot row
    z_last: float           # top of the highest slot tip
    open_area: float        # total slot area on the outer surface, mm²
    rib_inner: float        # rib width at the inner surface, mm
    rib_outer: float        # rib width at the outer surface, mm
    slot_length: float      # actual slot length after stretching, mm

    def open_fraction(self, r_out: float, height: float) -> float:
        """Open area as a fraction of the outer wall area over `height`."""
        return self.open_area / (2 * math.pi * r_out * height)


def slot_profile(width: float, length: float) -> list[tuple[float, float]]:
    """Slot outline in local (tangent, z) coords, origin at the bottom centre."""
    tip = width / 2  # 45° flanks meeting in a point
    return [
        (-width / 2, 0.0),
        (width / 2, 0.0),
        (width / 2, length - tip),
        (0.0, length),
        (-width / 2, length - tip),
    ]


def slot_area(width: float, length: float) -> float:
    tip = width / 2
    return width * (length - tip) + width * tip / 2


def slot_cutter(r_out: float, wall: float, width: float, length: float, z0: float) -> Solid:
    """One radial slot cutter at angle 0 (on the +X axis), bottom at z0."""
    margin = 1.0
    # x_dir (0,-1,0) with z_dir (-1,0,0) makes the local y axis point to +Z
    plane = Plane(origin=(r_out + margin, 0, z0), x_dir=(0, -1, 0), z_dir=(-1, 0, 0))
    assert abs(plane.y_dir.Z - 1) < 1e-9
    face = plane * Polygon(*slot_profile(width, length))
    return extrude(face, amount=wall + 2 * margin).solid()


def slot_field(
    r_out: float,
    r_in: float,
    z0: float,
    z1: float,
    width: float,
    length: float,
    ring: float,
    rib_min: float,
) -> SlotField:
    """Staggered slot pattern filling the band z0..z1 of a cylindrical wall.

    width   slot width (must be smaller than the smallest granule)
    length  nominal slot height including the pointed tip; the actual length
            is stretched so a whole number of rows fills z0..z1 exactly
    ring    solid horizontal band between rows
    rib_min minimum rib width between slots, measured at the inner surface
    """
    n = math.floor(2 * math.pi * r_in / (width + rib_min))
    pitch_z = length + ring
    rows = math.floor((z1 - z0 + ring) / pitch_z)
    if rows < 1 or n < 3:
        raise ValueError("slot band too small for one row of slots")
    # Stretch the slots so the rows fill the band exactly.
    length = (z1 - z0 + ring) / rows - ring
    pitch_z = length + ring
    used = z1 - z0
    z_start = z0

    cutters: list[Solid] = []
    step = 360.0 / n
    for row in range(rows):
        z = z_start + row * pitch_z
        base = slot_cutter(r_out, r_out - r_in, width, length, z)
        offset = step / 2 if row % 2 else 0.0
        for i in range(n):
            cutters.append(Rot(0, 0, offset + i * step) * base)

    return SlotField(
        cutters=cutters,
        count_per_row=n,
        rows=rows,
        z_first=z_start,
        z_last=z_start + used,
        open_area=n * rows * slot_area(width, length),
        rib_inner=2 * math.pi * r_in / n - width,
        rib_outer=2 * math.pi * r_out / n - width,
        slot_length=length,
    )
