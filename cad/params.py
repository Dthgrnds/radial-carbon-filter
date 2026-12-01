"""Shared parameters for all parts. All lengths in mm, angles in degrees.

Change a value here and rebuild with `.venv/bin/python build.py`.
Part files must derive their dimensions from these values.
"""

# --- Carbon bed -------------------------------------------------------------
BED_OD = 150.0            # outer diameter of the carbon bed
BED_ID = 90.0             # inner diameter of the carbon bed
BED_HEIGHT = 200.0        # height of the carbon bed
GRANULE_MIN = 3.0         # smallest carbon granule size
GRANULE_MAX = 4.0         # largest carbon granule size

# --- Fan (pulls air out through the lid) -------------------------------------
FAN_SIZE = 120.0          # square frame size
FAN_HOLE_SPACING = 105.0  # mounting hole spacing (square pattern)
FAN_HOLE_D = 4.5          # clearance for M4 / fan screws
FAN_DEPTH = 25.0          # frame depth

# --- Duct collar (on the fan outlet) -----------------------------------------
DUCT_ID = 100.0           # nominal flexible duct inner diameter
DUCT_COLLAR_LEN = 40.0    # length the duct slides over

# --- Printer and material ----------------------------------------------------
PRINTER_X = 220.0
PRINTER_Y = 220.0
PRINTER_Z = 250.0
NOZZLE = 0.6              # reference for test prints now (the user's only
                          # nozzle). Release target is 0.4 (the common
                          # default): keep line and wall widths multiples of
                          # both, i.e. of 1.2 mm, and re-test with 0.4.
NOZZLE_RELEASE = 0.4
MAX_OVERHANG = 45.0       # degrees from vertical, no supports allowed
MIN_WALL = 1.2
FIT_CLEARANCE = 0.25      # per side, sliding fits (allowed range 0.2–0.3)

# --- Carbon retention perforations -------------------------------------------
# Openings must stop the smallest granule. Slots are vertical with pointed
# (45°) tops so they print without supports.
SLOT_WIDTH = 2.0
assert SLOT_WIDTH < GRANULE_MIN, "retention slots must be smaller than granules"
assert 0.2 <= FIT_CLEARANCE <= 0.3, "sliding-fit clearance out of range"

# --- Bypass protection (from calc/airflow.py, settling_band) -----------------
# Carbon settles ~5 % and leaves a gap under the lid. Slots must stop this far
# below the top of both walls so air cannot short-circuit through that gap.
UNPERFORATED_TOP = 25.0

# --- Wave lattice (perforated walls that print as closed loops) ---------------
# Wave density along the band centreline, so the same value works for any wall
# diameter. Set by the 2026-12-01 bridge test (PETG, 0.6 mm nozzle, 0.18 mm
# layers): no sagging up to 0.41 waves/cm (12.4 mm bridges), but the rings
# break at the band contact points; 0.59/cm (N16 on the inner tube) is the
# minimum for enough strength, 0.74/cm (N20) is preferred.
WAVES_PER_CM = 0.75
