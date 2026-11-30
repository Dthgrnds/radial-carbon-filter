"""Airflow calculation for the radial-flow carbon filter.

Computes, for the bed geometry in cad/params.py:
  - carbon volume and mass
  - superficial (face) velocity at the outer and inner bed faces
  - empty-bed contact time (EBCT)
  - radial pressure drop through the bed (Ergun equation, integrated over r)
  - minor losses: wall perforations, fan inlet, flexible duct
  - operating point for two generic 120 mm PC fan types
  - required unperforated band at the top of the walls (carbon settling)

Run:  .venv/bin/python calc/airflow.py
Writes calc/airflow_results.md and docs/img/airflow_operating_point.png.

All assumptions are named constants below, with the reasoning next to them.
Inputs in mm (from params), calculations in SI units.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cad import params as P  # noqa: E402

# --- Air (20 °C, sea level) -------------------------------------------------
RHO_AIR = 1.204        # kg/m³
MU_AIR = 1.81e-5       # Pa·s

# --- Carbon bed assumptions -------------------------------------------------
# Granular activated carbon, 3–4 mm. Irregular granules pack loosely.
VOID_FRACTION = 0.40           # typical 0.35–0.45 for GAC; varied in sensitivity
SPHERICITY = 0.65              # crushed/irregular granules; pellets ~0.8
BULK_DENSITY = 480.0           # kg/m³, typical GAC 400–550
SETTLING = 0.05                # bed height loss after transport/vibration (3–5 %)

# --- Wall perforations -----------------------------------------------------
OPEN_FRACTION = 0.30           # slot area / wall area (slots + 1.2 mm ribs)
K_PERFORATION = 2.5            # loss coefficient on slot velocity (thin plate, sharp)

# --- Outlet --------------------------------------------------------------
K_FAN_INLET = 1.0              # 90 mm tube → 120 mm fan plenum, sudden expansion
DUCT_LENGTH = 2.0              # m of 100 mm flexible duct (0 = recirculating)
DUCT_FRICTION = 0.05           # Darcy factor, corrugated flexible duct (smooth ≈ 0.02)
K_DUCT_FITTINGS = 1.5          # one bend + exit loss

# --- Design targets -------------------------------------------------------
# Gas-phase adsorption: lower face velocity and longer contact time give
# better capture. Consumer carbon filters run far below industrial EBCT
# (0.5–2 s); for a hobby enclosure we target at least 0.1 s and a face
# velocity at the inner face below 0.5 m/s.
TARGET_EBCT_S = 0.10
TARGET_V_INNER = 0.50          # m/s

# --- Generic 120 mm fans (linearised fan curves) ------------------------------
# Datasheet values for common 25 mm thick 120 mm fans:
#   case/airflow fan:        ~50 CFM free air, ~1.5–2.0 mmH2O max static
#   static-pressure fan:     ~60 CFM free air, ~3–4 mmH2O max static
# 1 CFM = 1.699 m³/h, 1 mmH2O = 9.81 Pa. Real curves sag in the middle, so
# the linear model is optimistic by about 10–20 % near the operating point.
FANS = {
    "120 mm case fan (50 CFM, 1.8 mmH2O)": (50 * 1.699, 1.8 * 9.81),
    "120 mm static-pressure fan (60 CFM, 3.5 mmH2O)": (60 * 1.699, 3.5 * 9.81),
}

MM = 1e-3


def geometry():
    ro = P.BED_OD / 2 * MM
    ri = P.BED_ID / 2 * MM
    h = P.BED_HEIGHT * MM
    volume = math.pi * (ro**2 - ri**2) * h
    return ro, ri, h, volume


def ergun_coeffs(eps: float, d_p: float, phi: float):
    """Return (A, B) so that dP/dr = A·μ·v + B·ρ·v² for superficial velocity v."""
    d = phi * d_p
    a = 150 * (1 - eps) ** 2 / (eps**3 * d**2)
    b = 1.75 * (1 - eps) / (eps**3 * d)
    return a, b


def bed_dp(q: np.ndarray, eps=VOID_FRACTION, d_p=None, phi=SPHERICITY) -> np.ndarray:
    """Radial Ergun pressure drop [Pa] for flow q [m³/s].

    v(r) = q / (2π r h), integrated from ri to ro:
      ∫ v dr  = q/(2πh) · ln(ro/ri)
      ∫ v² dr = (q/(2πh))² · (1/ri − 1/ro)
    """
    if d_p is None:
        d_p = (P.GRANULE_MIN + P.GRANULE_MAX) / 2 * MM
    ro, ri, h, _ = geometry()
    a, b = ergun_coeffs(eps, d_p, phi)
    c = q / (2 * math.pi * h)
    return a * MU_AIR * c * math.log(ro / ri) + b * RHO_AIR * c**2 * (1 / ri - 1 / ro)


def minor_dp(q: np.ndarray, duct_length=DUCT_LENGTH) -> np.ndarray:
    ro, ri, h, _ = geometry()
    q_dyn = lambda v: 0.5 * RHO_AIR * v**2  # noqa: E731
    v_slot_out = q / (2 * math.pi * ro * h * OPEN_FRACTION)
    v_slot_in = q / (2 * math.pi * ri * h * OPEN_FRACTION)
    v_tube = q / (math.pi * ri**2)
    d_duct = P.DUCT_ID * MM
    v_duct = q / (math.pi * d_duct**2 / 4)
    dp = K_PERFORATION * (q_dyn(v_slot_out) + q_dyn(v_slot_in))
    dp += K_FAN_INLET * q_dyn(v_tube)
    if duct_length > 0:
        dp += (DUCT_FRICTION * duct_length / d_duct + K_DUCT_FITTINGS) * q_dyn(v_duct)
    return dp


def system_dp(q, duct_length=DUCT_LENGTH):
    return bed_dp(q) + minor_dp(q, duct_length)


def operating_point(q_max_m3h: float, p_max: float, duct_length=DUCT_LENGTH):
    """Intersect the linear fan curve with the system curve (bisection)."""
    lo, hi = 0.0, q_max_m3h / 3600
    for _ in range(80):
        mid = (lo + hi) / 2
        fan_p = p_max * (1 - mid * 3600 / q_max_m3h)
        if system_dp(mid, duct_length) < fan_p:
            lo = mid
        else:
            hi = mid
    q = (lo + hi) / 2
    return q, float(system_dp(q, duct_length))


def settling_band() -> float:
    """Unperforated band [mm] needed at the top of both walls.

    Carbon settles by SETTLING·H, leaving an open gap under the lid. Air could
    enter the top slots, rise through carbon into the gap, cross it and go
    back down through carbon to the inner slots. That detour must be at least
    as long as the normal radial path (the bed thickness):
        2·(band − settle) ≥ bed thickness  →  band ≥ settle + thickness/2
    """
    settle = SETTLING * P.BED_HEIGHT
    thickness = (P.BED_OD - P.BED_ID) / 2
    return settle + thickness / 2


def main():
    ro, ri, h, vol = geometry()
    mass = vol * BULK_DENSITY
    lines = []
    out = lines.append

    out("# Airflow calculation results\n")
    out("Generated by `calc/airflow.py`. Do not edit by hand.\n")
    out("## Bed\n")
    out(f"- Bed: OD {P.BED_OD:.0f} mm, ID {P.BED_ID:.0f} mm, height {P.BED_HEIGHT:.0f} mm, "
        f"thickness {(P.BED_OD - P.BED_ID) / 2:.0f} mm")
    out(f"- Carbon volume {vol * 1e3:.2f} L, mass ≈ {mass:.2f} kg "
        f"(bulk density {BULK_DENSITY:.0f} kg/m³)")
    out(f"- Assumed void fraction {VOID_FRACTION}, sphericity {SPHERICITY}, "
        f"granule {P.GRANULE_MIN:.0f}–{P.GRANULE_MAX:.0f} mm\n")

    out("## Flow sweep (2 m duct)\n")
    out("| Flow m³/h | v outer m/s | v inner m/s | EBCT s | Bed Pa | Other Pa | Total Pa |")
    out("|---:|---:|---:|---:|---:|---:|---:|")
    for q_h in (20, 30, 40, 50, 60, 80, 100):
        q = q_h / 3600
        out(f"| {q_h} | {q / (2 * math.pi * ro * h):.3f} | {q / (2 * math.pi * ri * h):.3f} | "
            f"{vol / q:.3f} | {bed_dp(q):.1f} | {minor_dp(q):.1f} | {system_dp(q):.1f} |")

    out("\n## Sensitivity of bed pressure drop at 50 m³/h\n")
    out("| Void fraction | Granule mm | Bed Pa |")
    out("|---:|---:|---:|")
    for eps in (0.35, 0.40, 0.45):
        for d in (3.0, 4.0):
            out(f"| {eps} | {d:.0f} | {bed_dp(50 / 3600, eps=eps, d_p=d * MM):.1f} |")

    out("\n## Operating points\n")
    out("| Fan | Duct | Flow m³/h | Pressure Pa | EBCT s | v inner m/s | Targets met |")
    out("|---|---|---:|---:|---:|---:|---|")
    ops = {}
    for name, (qmax, pmax) in FANS.items():
        for duct in (0.0, DUCT_LENGTH):
            q, dp = operating_point(qmax, pmax, duct)
            ebct = vol / q
            v_in = q / (2 * math.pi * ri * h)
            ok = ebct >= TARGET_EBCT_S and v_in <= TARGET_V_INNER
            ops[(name, duct)] = (q, dp)
            label = "none" if duct == 0 else f"{duct:.0f} m"
            out(f"| {name} | {label} | {q * 3600:.0f} | {dp:.1f} | {ebct:.3f} | "
                f"{v_in:.3f} | {'yes' if ok else 'NO'} |")

    out(f"\nTargets: EBCT ≥ {TARGET_EBCT_S} s, inner face velocity ≤ {TARGET_V_INNER} m/s.")
    out("Linear fan curves are optimistic by roughly 10–20 % near the operating point.\n")

    band = settling_band()
    out("## Carbon settling\n")
    out(f"- Expected settling {SETTLING * 100:.0f} % → {SETTLING * P.BED_HEIGHT:.0f} mm")
    out(f"- Both walls need an unperforated band of at least **{band:.0f} mm** at the top "
        "so air cannot bypass the carbon through the settling gap.")
    out("- Fill carbon to the top of the walls; the lid closes the annulus.\n")

    text = "\n".join(lines)
    (ROOT / "calc" / "airflow_results.md").write_text(text + "\n")
    print(text)
    plot(ops)


def plot(ops):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    q_h = np.linspace(0, 110, 200)
    q = q_h / 3600
    fig, ax = plt.subplots(figsize=(7, 5.2), dpi=120)
    ax.plot(q_h, system_dp(q, 0.0), color="#1f5f8b", lw=2, label="System, no duct")
    ax.plot(q_h, system_dp(q, DUCT_LENGTH), color="#1f5f8b", lw=2, ls="--",
            label=f"System, {DUCT_LENGTH:.0f} m duct")
    ax.plot(q_h, bed_dp(q), color="#8aa9c1", lw=1.2, label="Carbon bed only")
    colors = ["#c0392b", "#d68910"]
    for (name, (qmax, pmax)), col in zip(FANS.items(), colors):
        ax.plot([0, qmax], [pmax, 0], color=col, lw=1.5, label=name)
        for duct in (0.0, DUCT_LENGTH):
            qo, dp = ops[(name, duct)]
            ax.plot(qo * 3600, dp, "o", color=col, ms=5)
    ax.set_xlim(0, 110)
    ax.set_ylim(0, 40)
    ax.set_xlabel("Flow (m³/h)")
    ax.set_ylabel("Pressure (Pa)")
    ax.set_title("Fan curves vs. filter system curve")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, frameon=False)
    out = ROOT / "docs" / "img" / "airflow_operating_point.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out)
    print(f"\nPlot: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
