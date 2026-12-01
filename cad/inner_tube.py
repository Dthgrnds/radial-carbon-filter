"""Inner tube: perforated collector in the middle of the carbon bed.

Air leaves the carbon through the slots, flows up inside the tube and out
through the lid to the fan.

Print orientation: upright, closed floor on the bed. No supports.

Coordinates (print = assembly orientation): z = 0 is the bottom of the tube.
The tube stands SOCKET_DEPTH deep in a pocket in the base, so the carbon bed
spans z = SOCKET_DEPTH .. SOCKET_DEPTH + BED_HEIGHT.
"""

from __future__ import annotations

from build123d import Axis, Part, Plane, Polygon, revolve

from cad import params as P
from cad.lib.perforation import slot_field

NAME = "inner_tube"

# --- Part parameters (mm) ---------------------------------------------------
WALL = 2.4            # tube wall; 4 lines with 0.6 mm, 6 with 0.4 mm
FLOOR = 2.0           # closed bottom, so the base joint is not in the air path
SOCKET_DEPTH = 5.0    # how deep the tube stands in the base pocket
BOTTOM_BAND = 3.0     # solid wall above the base before the first slot row
RIM_WIDTH = 4.0       # flat top rim the lid gasket presses on
RIM_HEIGHT = 3.0      # straight part of the thickened rim
FOOT_CHAMFER = 0.5    # bottom outer edge, against elephant's foot
SLOT_LENGTH = 15.0    # nominal slot height incl. 45° tip; stretched to fill the band
SLOT_RING = 3.0       # solid ring between slot rows
RIB_MIN = 1.6         # rib between slots at the inner surface (>= MIN_WALL)

R_OUT = P.BED_ID / 2
R_IN = R_OUT - WALL
HEIGHT = SOCKET_DEPTH + P.BED_HEIGHT
BED_Z0 = SOCKET_DEPTH
SLOT_Z0 = BED_Z0 + BOTTOM_BAND
SLOT_Z1 = HEIGHT - P.UNPERFORATED_TOP

PRINT_ORIENTATION = "Upright, closed floor down on the bed."
FITS = [
    f"Outside Ø{2 * R_OUT:.1f} into base pocket Ø{2 * R_OUT + 2 * P.FIT_CLEARANCE:.1f} "
    f"({P.FIT_CLEARANCE} mm per side), {SOCKET_DEPTH:.0f} mm deep (base not designed yet).",
]
JOINTS = [
    "Bottom / base: tube floor is closed, so this joint is outside the air path; "
    "the 5 mm pocket also acts as a labyrinth against carbon dust.",
    "Top rim / lid: CRITICAL — a leak here lets air reach the fan without "
    f"passing the carbon. Flat {RIM_WIDTH:.0f} mm rim for a TPU or foam-tape gasket "
    "held in the lid (lid not designed yet).",
]


def _body() -> Part:
    rim_chamfer = RIM_WIDTH - WALL  # 45° transition from wall to rim, inside
    pts = [
        (0, 0),
        (R_OUT - FOOT_CHAMFER, 0),
        (R_OUT, FOOT_CHAMFER),
        (R_OUT, HEIGHT),
        (R_OUT - RIM_WIDTH, HEIGHT),
        (R_OUT - RIM_WIDTH, HEIGHT - RIM_HEIGHT),
        (R_IN, HEIGHT - RIM_HEIGHT - rim_chamfer),
        (R_IN, FLOOR),
        (0, FLOOR),
    ]
    return revolve(Plane.XZ * Polygon(*pts), axis=Axis.Z)


def slots():
    return slot_field(
        r_out=R_OUT,
        r_in=R_IN,
        z0=SLOT_Z0,
        z1=SLOT_Z1,
        width=P.SLOT_WIDTH,
        length=SLOT_LENGTH,
        ring=SLOT_RING,
        rib_min=RIB_MIN,
    )


def build() -> Part:
    field = slots()
    return _body() - field.cutters


def info() -> dict:
    f = slots()
    return {
        "slots per row": f.count_per_row,
        "slot rows": f.rows,
        "slot length mm": f"{f.slot_length:.2f}",
        "slots total": f.count_per_row * f.rows,
        "rib at inner / outer surface mm": f"{f.rib_inner:.2f} / {f.rib_outer:.2f}",
        "open fraction, whole bed face": f"{f.open_fraction(R_OUT, P.BED_HEIGHT):.1%}",
        "open fraction, slotted band": f"{f.open_fraction(R_OUT, f.z_last - f.z_first):.1%}",
        "slotted band z mm": f"{f.z_first:.1f} – {f.z_last:.1f}",
        "unslotted top band mm": f"{HEIGHT - f.z_last:.1f} (required {P.UNPERFORATED_TOP:.0f})",
    }
