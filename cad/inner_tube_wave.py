"""Inner tube, wave-lattice version (alternative to inner_tube.py).

The perforated band is a stack of wavy bands (see cad/lib/wave_lattice.py):
every layer is a few continuous closed loops, so the printer never stops or
retracts, and shallow waves let it keep its speed through the curves. Air
passes through lens-shaped gaps where consecutive bands cross.

Same interfaces as inner_tube.py: Ø90 outside, 205 mm tall, closed floor,
5 mm into the base pocket, flat 4 mm top rim for the lid gasket, 25 mm
unperforated at the top against bypass after carbon settling.

Print orientation: upright, closed floor down on the bed. No supports.
Slicer: the lattice line is LINE_WIDTH wide; set wall/perimeter count so the
slicer fills it with loops (1.2 mm = 2 × 0.6 mm or 3 × 0.4 mm lines) and no infill.
Short bridges at each band interface are intentional (BRIDGE_ALLOWANCE).
"""

from __future__ import annotations


from build123d import Axis, Part, Plane, Polygon, revolve

from cad import params as P
from cad.lib import wave_lattice as W

NAME = "inner_tube_wave"

# --- Part parameters (mm) ---------------------------------------------------
LINE_WIDTH = 1.2      # lattice line width; = MIN_WALL (3 lines of 0.4)
GAP = P.SLOT_WIDTH    # widest gap between bands; must stop the granules
BAND_HEIGHT = 2.0     # nominal band height; stretched to fill the zone
FLOOR = 2.0
SOCKET_DEPTH = 5.0
BOTTOM_BAND = 3.0
FOOT_CHAMFER = 0.5

# Rule exception approved in CLAUDE.md: a closed-loop lattice cannot have
# openings without short bridges (see wave_lattice.py). Longest allowed
# unsupported span at a band interface.
BRIDGE_ALLOWANCE = 10.0

AMPLITUDE = (GAP + LINE_WIDTH) / 2   # max gap between bands = 2A − line
R_OUT = P.BED_ID / 2
WAVES = W.waves_for_density(R_OUT, AMPLITUDE, LINE_WIDTH, P.WAVES_PER_CM)
SPEC = W.WaveSpec(R_OUT, AMPLITUDE, LINE_WIDTH, WAVES)
R_IN = SPEC.r_inner                   # solid sections span the full lattice depth
# The top section is inset so the wave crests overlap it instead of only
# touching its radius (tangency joins the pockets into one long bridge and
# leaves sliver triangles).
TOP_INSET = 0.3
RIM_WIDTH = R_OUT - R_IN - 2 * TOP_INSET   # flat top rim the lid gasket presses on
HEIGHT = SOCKET_DEPTH + P.BED_HEIGHT
LATTICE_Z0 = SOCKET_DEPTH + BOTTOM_BAND
LATTICE_Z1 = HEIGHT - P.UNPERFORATED_TOP

PRINT_ORIENTATION = "Upright, closed floor down on the bed."
FITS = [
    f"Outside Ø{2 * R_OUT:.1f} into base pocket Ø{2 * R_OUT + 2 * P.FIT_CLEARANCE:.1f} "
    f"({P.FIT_CLEARANCE} mm per side), {SOCKET_DEPTH:.0f} mm deep (base not designed yet).",
]
JOINTS = [
    "Bottom / base: tube floor is closed, so this joint is outside the air path; "
    "the 5 mm pocket also acts as a labyrinth against carbon dust.",
    "Top rim / lid: CRITICAL — a leak here lets air reach the fan without "
    f"passing the carbon. Flat {RIM_WIDTH:.1f} mm rim for a TPU or foam-tape gasket "
    "held in the lid (lid not designed yet).",
]


def _solid_section(z0: float, z1: float, top: bool) -> Part:
    """Solid tube section spanning the lattice depth (R_IN..R_OUT)."""
    if not top:
        pts = [(0, z0), (R_OUT - FOOT_CHAMFER, z0), (R_OUT, z0 + FOOT_CHAMFER),
               (R_OUT, z1), (R_IN, z1), (R_IN, FLOOR), (0, FLOOR)]
    else:
        ri, ro = R_IN + TOP_INSET, R_OUT - TOP_INSET
        pts = [(ri, z0), (ro, z0), (ro, z1), (ri, z1)]
    return revolve(Plane.XZ * Polygon(*pts), axis=Axis.Z)


def end_sections() -> tuple[Part, Part]:
    """Solid bottom (floor + socket) and top (unperforated band + rim).

    They touch the bands at LATTICE_Z0 and LATTICE_Z1 (see cad/lib/wave_mesh.py).
    """
    return (_solid_section(0.0, LATTICE_Z0, top=False),
            _solid_section(LATTICE_Z1, HEIGHT, top=True))


def build_mesh(tolerance: float = 0.02, angular: float = 0.2, spec: W.WaveSpec = SPEC):
    """Full tube as a mesh (seconds; see cad/lib/wave_mesh.py). Returns a trimesh.Trimesh.

    `spec` lets comparison builds use another wave count with the same ends.
    """
    from cad.lib.wave_mesh import lattice_mesh

    return lattice_mesh(spec, LATTICE_Z0, LATTICE_Z1, BAND_HEIGHT, *end_sections(),
                        tolerance=tolerance, angular=angular)


def build() -> Part:
    """Exact B-rep of the whole tube (slow: ~0.7 s per band). Prefer build_mesh."""
    bottom, top = end_sections()
    bands, _ = W.bands(SPEC, LATTICE_Z0, LATTICE_Z1, BAND_HEIGHT)
    return bottom.fuse(top, *bands)


def info() -> dict:
    bands, h = W.bands(SPEC, LATTICE_Z0, LATTICE_Z1, BAND_HEIGHT)
    lens = W.lens_stats(SPEC)
    interfaces = len(bands) - 1
    open_area = lens["area"] * interfaces
    return {
        "waves per cm": f"{SPEC.waves_per_cm:.2f} (target {P.WAVES_PER_CM}; {WAVES} per turn)",
        "wavelength mm": f"{SPEC.wavelength:.1f}",
        "amplitude mm": f"{AMPLITUDE:.2f}",
        "min edge radius mm": f"{W.min_edge_radius(SPEC):.2f}",
        "lattice depth mm": f"{R_OUT - R_IN:.1f} (r {R_IN:.1f} – {R_OUT:.1f})",
        "bands": f"{len(bands)} × {h:.3f} mm",
        "max gap between bands mm": f"{2 * AMPLITUDE - LINE_WIDTH:.2f} (granules ≥ {P.GRANULE_MIN})",
        "lens span (≈ bridge) mm": f"{lens['max_span']:.1f}",
        "open area, whole bed face": f"{open_area / (2 * 3.141592653589793 * R_OUT * P.BED_HEIGHT):.1%}",
        "inside Ø at lattice mm": f"{2 * R_IN:.1f}",
    }
