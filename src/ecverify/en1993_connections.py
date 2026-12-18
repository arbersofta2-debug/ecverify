"""EN 1993-1-8: Design of Joints — Bolted Shear/Bearing & Fillet Weld Connections."""

from __future__ import annotations

import math

from ecverify.core import EN_RECOMMENDED, CalcStep, CheckResult, NationalAnnex
from ecverify.en1993 import SteelGrade

# (f_yb_mpa, f_ub_mpa, alpha_v_threads_in_plane)
BOLT_CLASSES: dict[str, tuple[float, float, float]] = {
    "4.6": (240.0, 400.0, 0.6),
    "5.6": (300.0, 500.0, 0.6),
    "8.8": (640.0, 800.0, 0.6),
    "10.9": (900.0, 1000.0, 0.5),
}

# ISO metric bolt (d_mm, d0_hole_mm, a_s_mm2)
BOLT_SIZES: dict[str, tuple[float, float, float]] = {
    "M12": (12.0, 13.0, 84.3),
    "M16": (16.0, 18.0, 157.0),
    "M20": (20.0, 22.0, 245.0),
    "M24": (24.0, 26.0, 353.0),
    "M30": (30.0, 33.0, 561.0),
}

# EN 1993-1-8 Table 4.1 correlation factor beta_w
WELD_BETA_W: dict[str, float] = {
    "S235": 0.80,
    "S275": 0.85,
    "S355": 0.90,
    "S420": 1.00,
    "S460": 1.00,
}


def check_bolted_shear_connection(
    v_ed_kn: float,
    n_bolts: int,
    bolt_size: str = "M20",
    bolt_class: str = "8.8",
    *,
    plate_grade: SteelGrade | None = None,
    t_plate_mm: float = 10.0,
    e1_mm: float = 40.0,
    e2_mm: float = 35.0,
    p1_mm: float = 60.0,
    p2_mm: float = 60.0,
    shear_planes: int = 1,
    na: NationalAnnex = EN_RECOMMENDED,
) -> CheckResult:
    """Verify non-preloaded bolted shear & bearing connection (EN 1993-1-8 Table 3.4)."""
    if v_ed_kn < 0 or n_bolts < 1 or t_plate_mm <= 0 or shear_planes < 1:
        raise ValueError("Require v_ed_kn >= 0, n_bolts >= 1, t_plate_mm > 0, shear_planes >= 1.")

    b_size = bolt_size.strip().upper()
    b_cls = bolt_class.strip()
    if b_size not in BOLT_SIZES:
        raise ValueError(f"Unknown bolt_size '{bolt_size}'. Supported: {', '.join(BOLT_SIZES)}")
    if b_cls not in BOLT_CLASSES:
        raise ValueError(f"Unknown bolt_class '{bolt_class}'. Supported: {', '.join(BOLT_CLASSES)}")

    plate = plate_grade or SteelGrade.from_name("S355")
    d_mm, d0_mm, a_s_mm2 = BOLT_SIZES[b_size]
    _, f_ub, alpha_v = BOLT_CLASSES[b_cls]

    if e1_mm < 1.2 * d0_mm or e2_mm < 1.2 * d0_mm:
        raise ValueError(
            f"Edge distances e1, e2 must be >= 1.2*d0 = {1.2 * d0_mm:.1f} mm (Table 3.3)."
        )

    # Single-bolt shear resistance across shear_planes (Table 3.4)
    f_v_rd_bolt_kn = shear_planes * (alpha_v * f_ub * a_s_mm2 / na.gamma_m2) / 1e3

    # Bearing resistance per bolt (Table 3.4)
    alpha_d_end = e1_mm / (3.0 * d0_mm)
    alpha_d_inner = (p1_mm / (3.0 * d0_mm)) - 0.25 if n_bolts > 1 else alpha_d_end
    alpha_b = min(alpha_d_end, alpha_d_inner, f_ub / plate.f_u_mpa, 1.0)

    k1_edge = 2.8 * (e2_mm / d0_mm) - 1.7
    k1_inner = 1.4 * (p2_mm / d0_mm) - 1.7 if n_bolts > 1 else k1_edge
    k1 = min(max(0.0, k1_edge), max(0.0, k1_inner), 2.5)

    f_b_rd_bolt_kn = (k1 * alpha_b * plate.f_u_mpa * d_mm * t_plate_mm / na.gamma_m2) / 1e3

    gov_per_bolt_kn = min(f_v_rd_bolt_kn, f_b_rd_bolt_kn)
    total_rd_kn = n_bolts * gov_per_bolt_kn
    utilization = v_ed_kn / total_rd_kn if total_rd_kn > 0 else float("inf")
    passed = v_ed_kn <= total_rd_kn
    mode = "Bolt shear" if f_v_rd_bolt_kn <= f_b_rd_bolt_kn else "Plate bearing"

    steps = (
        CalcStep(
            "Shear per bolt",
            "F_v,Rd",
            "m * alpha_v * f_ub * A_s / gamma_M2",
            f_v_rd_bolt_kn,
            "kN",
            "Table 3.4",
        ),
        CalcStep(
            "Bearing factor alpha_b",
            "alpha_b",
            "min(e1/(3*d0), p1/(3*d0)-0.25, f_ub/f_u, 1)",
            alpha_b,
            "-",
            "Table 3.4",
        ),
        CalcStep(
            "Bearing factor k_1",
            "k_1",
            "min(2.8*e2/d0-1.7, 1.4*p2/d0-1.7, 2.5)",
            k1,
            "-",
            "Table 3.4",
        ),
        CalcStep(
            "Bearing per bolt",
            "F_b,Rd",
            "k_1 * alpha_b * f_u * d * t / gamma_M2",
            f_b_rd_bolt_kn,
            "kN",
            "Table 3.4",
        ),
        CalcStep(
            "Connection capacity",
            "V_Rd",
            "n_bolts * min(F_v,Rd, F_b,Rd)",
            total_rd_kn,
            "kN",
            "§3.6.1",
        ),
    )

    return CheckResult(
        name=f"Bolted Shear Connection ({n_bolts}x {b_size} Class {b_cls})",
        standard="EN 1993-1-8",
        clause="§3.6.1 Table 3.4",
        demand=v_ed_kn,
        capacity=total_rd_kn,
        unit="kN",
        passed=passed,
        utilization=utilization,
        national_annex=f"{na.code} ({na.name})",
        steps=steps,
        notes=(f"Governing single-bolt mode: {mode} ({gov_per_bolt_kn:.2f} kN/bolt).",),
    )


def check_fillet_weld(
    f_ed_kn: float,
    throat_a_mm: float,
    length_eff_mm: float,
    grade: SteelGrade,
    *,
    na: NationalAnnex = EN_RECOMMENDED,
) -> CheckResult:
    """Verify fillet weld design resistance via simplified method (EN 1993-1-8 §4.5.3.3)."""
    if f_ed_kn < 0 or throat_a_mm < 3.0 or length_eff_mm <= 0:
        raise ValueError("Require f_ed_kn >= 0, throat_a_mm >= 3.0 mm (§4.5.2), length_eff_mm > 0.")
    if length_eff_mm < max(30.0, 6.0 * throat_a_mm):
        raise ValueError(
            "Effective weld length must be >= max(30 mm, 6*a) per EN 1993-1-8 §4.5.1(2)."
        )

    beta_w = WELD_BETA_W.get(grade.name, 1.0)
    f_vw_d_mpa = (grade.f_u_mpa / math.sqrt(3.0)) / (beta_w * na.gamma_m2)
    f_w_rd_per_mm_n = f_vw_d_mpa * throat_a_mm
    total_rd_kn = (f_w_rd_per_mm_n * length_eff_mm) / 1e3

    utilization = f_ed_kn / total_rd_kn if total_rd_kn > 0 else float("inf")
    passed = f_ed_kn <= total_rd_kn

    steps = (
        CalcStep(
            "Correlation factor", "beta_w", f"Table 4.1 ({grade.name})", beta_w, "-", "Table 4.1"
        ),
        CalcStep(
            "Design shear strength",
            "f_vw,d",
            "(f_u / sqrt(3)) / (beta_w * gamma_M2)",
            f_vw_d_mpa,
            "MPa",
            "Eq. (4.4)",
        ),
        CalcStep(
            "Resistance per mm", "F_w,Rd", "f_vw,d * a", f_w_rd_per_mm_n / 1e3, "kN/mm", "Eq. (4.3)"
        ),
        CalcStep("Total weld resistance", "F_Rd", "F_w,Rd * l_eff", total_rd_kn, "kN", "§4.5.3.3"),
    )

    return CheckResult(
        name=(
            f"Fillet Weld Resistance "
            f"(a={throat_a_mm:.1f}mm, L={length_eff_mm:.0f}mm, {grade.name})"
        ),
        standard="EN 1993-1-8",
        clause="§4.5.3.3 Eq. (4.3/4.4)",
        demand=f_ed_kn,
        capacity=total_rd_kn,
        unit="kN",
        passed=passed,
        utilization=utilization,
        national_annex=f"{na.code} ({na.name})",
        steps=steps,
        notes=("Simplified directional-independent fillet weld resistance method (§4.5.3.3).",),
    )
