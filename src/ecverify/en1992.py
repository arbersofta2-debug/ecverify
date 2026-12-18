"""EN 1992-1-1: Design of Concrete Structures — Materials, Flexure & Shear."""

from __future__ import annotations

import math
from dataclasses import dataclass

from ecverify.core import EN_RECOMMENDED, CalcStep, CheckResult, NationalAnnex

CONCRETE_CLASSES: dict[str, int] = {
    "C12/15": 12,
    "C16/20": 16,
    "C20/25": 20,
    "C25/30": 25,
    "C30/37": 30,
    "C35/45": 35,
    "C40/50": 40,
    "C45/55": 45,
    "C50/60": 50,
}

REBAR_GRADES: dict[str, float] = {
    "B450C": 450.0,
    "B500A": 500.0,
    "B500B": 500.0,
    "B500C": 500.0,
}


@dataclass(frozen=True)
class Concrete:
    """Concrete material properties per EN 1992-1-1 Table 3.1 (f_ck <= 50 MPa)."""

    name: str
    f_ck_mpa: float

    def __post_init__(self) -> None:
        if self.f_ck_mpa <= 0 or self.f_ck_mpa > 50.0:
            raise ValueError("Concrete f_ck_mpa must be in (0, 50] MPa for standard stress block.")

    @classmethod
    def from_class(cls, strength_class: str) -> Concrete:
        key = strength_class.strip().upper()
        if key not in CONCRETE_CLASSES:
            supported = ", ".join(CONCRETE_CLASSES)
            raise ValueError(f"Unknown concrete class '{strength_class}'. Supported: {supported}")
        return cls(name=key, f_ck_mpa=float(CONCRETE_CLASSES[key]))

    @property
    def f_cm_mpa(self) -> float:
        return self.f_ck_mpa + 8.0

    @property
    def f_ctm_mpa(self) -> float:
        return float(0.30 * (self.f_ck_mpa ** (2.0 / 3.0)))

    @property
    def e_cm_gpa(self) -> float:
        return float(22.0 * ((self.f_cm_mpa / 10.0) ** 0.3))

    def f_cd_mpa(self, na: NationalAnnex = EN_RECOMMENDED) -> float:
        """Design compressive strength f_cd = alpha_cc * f_ck / gamma_c (§3.1.6)."""
        return na.alpha_cc * self.f_ck_mpa / na.gamma_c


@dataclass(frozen=True)
class RebarSteel:
    """Reinforcing steel properties per EN 1992-1-1 §3.2."""

    name: str
    f_yk_mpa: float
    e_s_mpa: float = 200_000.0

    @classmethod
    def from_grade(cls, grade: str) -> RebarSteel:
        key = grade.strip().upper()
        if key not in REBAR_GRADES:
            supported = ", ".join(REBAR_GRADES)
            raise ValueError(f"Unknown rebar grade '{grade}'. Supported: {supported}")
        return cls(name=key, f_yk_mpa=REBAR_GRADES[key])

    def f_yd_mpa(self, na: NationalAnnex = EN_RECOMMENDED) -> float:
        """Design yield strength f_yd = f_yk / gamma_s (§3.2.7)."""
        return self.f_yk_mpa / na.gamma_s


@dataclass(frozen=True)
class FlexureDesignResult:
    """Required longitudinal reinforcement for a singly-reinforced rectangular section."""

    m_ed_knm: float
    k_factor: float
    k_limit: float
    lever_arm_z_mm: float
    neutral_axis_x_mm: float
    as_req_mm2: float
    as_min_mm2: float
    as_governing_mm2: float
    needs_compression_steel: bool


def design_rc_beam_flexure(
    m_ed_knm: float,
    b_mm: float,
    d_mm: float,
    concrete: Concrete,
    rebar: RebarSteel,
    *,
    xi_limit: float = 0.45,
    na: NationalAnnex = EN_RECOMMENDED,
) -> FlexureDesignResult:
    """Design singly-reinforced rectangular RC beam in bending (EN 1992-1-1 §6.1 & §9.2.1.1)."""
    if m_ed_knm < 0 or b_mm <= 0 or d_mm <= 0:
        raise ValueError("m_ed_knm must be >= 0 and b_mm, d_mm must be > 0.")

    lam = 0.8
    eta = 1.0
    f_cd = concrete.f_cd_mpa(na)
    f_yd = rebar.f_yd_mpa(na)

    m_ed_nmm = m_ed_knm * 1e6
    k_val = m_ed_nmm / (b_mm * (d_mm**2) * f_cd)
    k_lim = eta * lam * xi_limit * (1.0 - 0.5 * lam * xi_limit)

    needs_comp = k_val > k_lim
    k_eff = min(k_val, k_lim)
    z_mm = min(d_mm * (0.5 + math.sqrt(max(0.0, 0.25 - k_eff / (2.0 * eta)))), 0.95 * d_mm)
    x_mm = 2.0 * (d_mm - z_mm) / lam

    as_req = m_ed_nmm / (f_yd * z_mm) if m_ed_nmm > 0 else 0.0
    as_min = max(0.26 * (concrete.f_ctm_mpa / rebar.f_yk_mpa) * b_mm * d_mm, 0.0013 * b_mm * d_mm)

    return FlexureDesignResult(
        m_ed_knm=m_ed_knm,
        k_factor=k_val,
        k_limit=k_lim,
        lever_arm_z_mm=z_mm,
        neutral_axis_x_mm=x_mm,
        as_req_mm2=as_req,
        as_min_mm2=as_min,
        as_governing_mm2=max(as_req, as_min),
        needs_compression_steel=needs_comp,
    )


def check_rc_beam_flexure(
    m_ed_knm: float,
    b_mm: float,
    d_mm: float,
    as_prov_mm2: float,
    concrete: Concrete,
    rebar: RebarSteel,
    *,
    xi_limit: float = 0.45,
    na: NationalAnnex = EN_RECOMMENDED,
) -> CheckResult:
    """Verify flexural capacity M_Rd of a rectangular RC beam per EN 1992-1-1 §6.1 & §3.1.7(3)."""
    if m_ed_knm < 0 or b_mm <= 0 or d_mm <= 0 or as_prov_mm2 <= 0:
        raise ValueError("m_ed_knm must be >= 0 and b_mm, d_mm, as_prov_mm2 must be > 0.")

    lam = 0.8
    eta = 1.0
    f_cd = concrete.f_cd_mpa(na)
    f_yd = rebar.f_yd_mpa(na)

    x_mm = (as_prov_mm2 * f_yd) / (eta * lam * f_cd * b_mm)
    xi = x_mm / d_mm
    notes: list[str] = []

    if xi > xi_limit:
        notes.append(
            f"Neutral axis depth ratio x/d = {xi:.3f} exceeds ductility limit {xi_limit:.2f}; "
            "capacity capped at balanced ductility limit (consider compression steel)."
        )
        x_eff_mm = xi_limit * d_mm
        f_cc_n = eta * f_cd * b_mm * lam * x_eff_mm
        z_mm = d_mm - 0.5 * lam * x_eff_mm
        m_rd_knm = (f_cc_n * z_mm) / 1e6
    else:
        z_mm = d_mm - 0.5 * lam * x_mm
        m_rd_knm = (as_prov_mm2 * f_yd * z_mm) / 1e6

    as_min = max(0.26 * (concrete.f_ctm_mpa / rebar.f_yk_mpa) * b_mm * d_mm, 0.0013 * b_mm * d_mm)
    if as_prov_mm2 < as_min:
        notes.append(
            f"Provided steel A_s = {as_prov_mm2:.1f} mm^2 is below A_s,min = {as_min:.1f} mm^2 "
            "(EN 1992-1-1 §9.2.1.1)."
        )

    utilization = m_ed_knm / m_rd_knm if m_rd_knm > 0 else float("inf")
    passed = (m_ed_knm <= m_rd_knm) and (as_prov_mm2 >= as_min)

    steps = (
        CalcStep(
            "Design concrete strength", "f_cd", "alpha_cc * f_ck / gamma_c", f_cd, "MPa", "§3.1.6"
        ),
        CalcStep("Design rebar yield strength", "f_yd", "f_yk / gamma_s", f_yd, "MPa", "§3.2.7"),
        CalcStep(
            "Neutral axis depth",
            "x",
            "A_s * f_yd / (eta * lambda * f_cd * b)",
            x_mm,
            "mm",
            "§3.1.7(3)",
        ),
        CalcStep("Relative neutral axis depth", "x/d", "x / d", xi, "-", "§5.5"),
        CalcStep("Internal lever arm", "z", "d - 0.5 * lambda * x", z_mm, "mm", "§3.1.7(3)"),
        CalcStep(
            "Minimum tension reinforcement",
            "A_s,min",
            "max(0.26*(f_ctm/f_yk)*b*d, 0.0013*b*d)",
            as_min,
            "mm^2",
            "§9.2.1.1",
        ),
        CalcStep("Design moment resistance", "M_Rd", "A_s * f_yd * z", m_rd_knm, "kNm", "§6.1"),
    )

    return CheckResult(
        name="RC Rectangular Beam Flexure Check",
        standard="EN 1992-1-1",
        clause="§6.1 / §3.1.7(3)",
        demand=m_ed_knm,
        capacity=m_rd_knm,
        unit="kNm",
        passed=passed,
        utilization=utilization,
        national_annex=f"{na.code} ({na.name})",
        steps=steps,
        notes=tuple(notes),
    )


def check_rc_beam_shear(
    v_ed_kn: float,
    b_w_mm: float,
    d_mm: float,
    as_l_mm2: float,
    concrete: Concrete,
    *,
    n_ed_kn: float = 0.0,
    a_c_mm2: float | None = None,
    na: NationalAnnex = EN_RECOMMENDED,
) -> CheckResult:
    """Verify shear resistance V_Rd,c without shear reinforcement (EN 1992-1-1 §6.2.2)."""
    if v_ed_kn < 0 or b_w_mm <= 0 or d_mm <= 0 or as_l_mm2 < 0:
        raise ValueError("v_ed_kn, as_l_mm2 must be >= 0 and b_w_mm, d_mm must be > 0.")

    c_rd_c = 0.18 / na.gamma_c
    k_scale = min(1.0 + math.sqrt(200.0 / d_mm), 2.0)
    rho_l = min(as_l_mm2 / (b_w_mm * d_mm), 0.02)
    v_min = 0.035 * (k_scale**1.5) * math.sqrt(concrete.f_ck_mpa)
    k_1 = 0.15

    f_cd = concrete.f_cd_mpa(na)
    if n_ed_kn != 0.0:
        area = a_c_mm2 if a_c_mm2 is not None else (b_w_mm * d_mm)
        sigma_cp = min((n_ed_kn * 1e3) / area, 0.2 * f_cd)
    else:
        sigma_cp = 0.0

    v_rd_c_main_n = (
        (c_rd_c * k_scale * ((100.0 * rho_l * concrete.f_ck_mpa) ** (1.0 / 3.0)) + k_1 * sigma_cp)
        * b_w_mm
        * d_mm
    )
    v_rd_c_min_n = (v_min + k_1 * sigma_cp) * b_w_mm * d_mm
    v_rd_c_kn = max(v_rd_c_main_n, v_rd_c_min_n) / 1e3

    utilization = v_ed_kn / v_rd_c_kn if v_rd_c_kn > 0 else float("inf")
    passed = v_ed_kn <= v_rd_c_kn
    notes = (
        (
            "Shear reinforcement required per EN 1992-1-1 §6.2.3."
            if not passed
            else "No design shear reinforcement required (provide minimum links per §9.2.2)."
        ),
    )

    steps = (
        CalcStep(
            "Shear resistance coefficient", "C_Rd,c", "0.18 / gamma_c", c_rd_c, "-", "§6.2.2(1)"
        ),
        CalcStep(
            "Size effect factor", "k", "min(1 + sqrt(200 / d), 2.0)", k_scale, "-", "§6.2.2(1)"
        ),
        CalcStep(
            "Longitudinal reinforcement ratio",
            "rho_l",
            "min(A_sl / (b_w * d), 0.02)",
            rho_l,
            "-",
            "§6.2.2(1)",
        ),
        CalcStep(
            "Minimum shear stress",
            "v_min",
            "0.035 * k^(3/2) * f_ck^(1/2)",
            v_min,
            "MPa",
            "Eq. (6.3N)",
        ),
        CalcStep(
            "Shear resistance (Eq. 6.2a)",
            "V_Rd,c,1",
            "[C_Rd,c*k*(100*rho_l*f_ck)^(1/3) + k1*sigma_cp]*b_w*d",
            v_rd_c_main_n / 1e3,
            "kN",
            "Eq. (6.2a)",
        ),
        CalcStep(
            "Minimum shear resistance (Eq. 6.2b)",
            "V_Rd,c,min",
            "(v_min + k1*sigma_cp)*b_w*d",
            v_rd_c_min_n / 1e3,
            "kN",
            "Eq. (6.2b)",
        ),
        CalcStep(
            "Governing shear resistance",
            "V_Rd,c",
            "max(V_Rd,c,1, V_Rd,c,min)",
            v_rd_c_kn,
            "kN",
            "§6.2.2(1)",
        ),
    )

    return CheckResult(
        name="RC Beam Shear Resistance (No Stirrups)",
        standard="EN 1992-1-1",
        clause="§6.2.2 Eq. (6.2a/b)",
        demand=v_ed_kn,
        capacity=v_rd_c_kn,
        unit="kN",
        passed=passed,
        utilization=utilization,
        national_annex=f"{na.code} ({na.name})",
        steps=steps,
        notes=notes,
    )


def design_rc_beam_stirrups(
    v_ed_kn: float,
    b_w_mm: float,
    d_mm: float,
    concrete: Concrete,
    rebar: RebarSteel,
    *,
    cot_theta: float = 2.5,
    na: NationalAnnex = EN_RECOMMENDED,
) -> CheckResult:
    """Design vertical shear stirrups & verify strut crushing V_Rd,max (EN 1992-1-1 §6.2.3)."""
    if v_ed_kn < 0 or b_w_mm <= 0 or d_mm <= 0:
        raise ValueError("v_ed_kn must be >= 0 and b_w_mm, d_mm must be > 0.")
    if not (1.0 <= cot_theta <= 2.5):
        raise ValueError("cot_theta must be in [1.0, 2.5] per EN 1992-1-1 §6.2.3(2).")

    z_mm = 0.9 * d_mm
    f_cd = concrete.f_cd_mpa(na)
    f_ywd = rebar.f_yd_mpa(na)
    nu_1 = 0.6 * (1.0 - concrete.f_ck_mpa / 250.0)
    tan_theta = 1.0 / cot_theta

    v_rd_max_kn = (b_w_mm * z_mm * nu_1 * f_cd / (cot_theta + tan_theta)) / 1e3
    asw_over_s_req_mm2_per_mm = (v_ed_kn * 1e3) / (z_mm * f_ywd * cot_theta)
    rho_w_min = 0.08 * math.sqrt(concrete.f_ck_mpa) / rebar.f_yk_mpa
    asw_over_s_min_mm2_per_mm = rho_w_min * b_w_mm
    asw_over_s_gov_mm2_per_m = max(asw_over_s_req_mm2_per_mm, asw_over_s_min_mm2_per_mm) * 1000.0

    utilization = v_ed_kn / v_rd_max_kn if v_rd_max_kn > 0 else float("inf")
    passed = v_ed_kn <= v_rd_max_kn
    s_max_mm = min(0.75 * d_mm, 600.0)

    notes = (
        f"Required stirrup area per meter: A_sw/s = {asw_over_s_gov_mm2_per_m:.1f} mm^2/m "
        f"(max longitudinal spacing s_l,max = {s_max_mm:.0f} mm per §9.2.2(6)).",
    )

    steps = (
        CalcStep("Inner lever arm", "z", "0.9 * d", z_mm, "mm", "§6.2.3(1)"),
        CalcStep(
            "Strength reduction factor", "nu_1", "0.6*(1 - f_ck/250)", nu_1, "-", "Eq. (6.6N)"
        ),
        CalcStep(
            "Strut crushing resistance",
            "V_Rd,max",
            "b_w*z*nu_1*f_cd/(cot_theta+tan_theta)",
            v_rd_max_kn,
            "kN",
            "Eq. (6.9)",
        ),
        CalcStep(
            "Required stirrups",
            "A_sw/s,req",
            "V_Ed / (z * f_ywd * cot_theta)",
            asw_over_s_req_mm2_per_mm * 1000.0,
            "mm^2/m",
            "Eq. (6.8)",
        ),
        CalcStep(
            "Minimum stirrups",
            "A_sw/s,min",
            "0.08 * sqrt(f_ck) / f_yk * b_w",
            asw_over_s_min_mm2_per_mm * 1000.0,
            "mm^2/m",
            "Eq. (9.5N)",
        ),
        CalcStep(
            "Governing stirrups",
            "A_sw/s",
            "max(A_sw/s,req, A_sw/s,min)",
            asw_over_s_gov_mm2_per_m,
            "mm^2/m",
            "§6.2.3 / §9.2.2",
        ),
    )

    return CheckResult(
        name="RC Beam Shear Stirrup Design & Strut Check",
        standard="EN 1992-1-1",
        clause="§6.2.3 Eq. (6.8/6.9)",
        demand=v_ed_kn,
        capacity=v_rd_max_kn,
        unit="kN",
        passed=passed,
        utilization=utilization,
        national_annex=f"{na.code} ({na.name})",
        steps=steps,
        notes=notes,
    )


def check_rc_punching_shear(
    v_ed_kn: float,
    d_mm: float,
    rho_ly: float,
    rho_lz: float,
    concrete: Concrete,
    *,
    c1_mm: float | None = None,
    c2_mm: float | None = None,
    diameter_mm: float | None = None,
    beta: float = 1.15,
    sigma_cp_mpa: float = 0.0,
    na: NationalAnnex = EN_RECOMMENDED,
) -> CheckResult:
    """Verify flat-slab punching shear at u_1 and strut crushing at u_0 (EN 1992-1-1 §6.4)."""
    if v_ed_kn < 0 or d_mm <= 0 or rho_ly < 0 or rho_lz < 0 or beta <= 0:
        raise ValueError("v_ed_kn, rho_ly, rho_lz must be >= 0 and d_mm, beta must be > 0.")

    if diameter_mm is not None:
        if diameter_mm <= 0:
            raise ValueError("diameter_mm must be > 0.")
        u_0_mm = math.pi * diameter_mm
        u_1_mm = math.pi * (diameter_mm + 4.0 * d_mm)
        col_desc = f"D={diameter_mm:.0f}mm"
    elif c1_mm is not None and c2_mm is not None:
        if c1_mm <= 0 or c2_mm <= 0:
            raise ValueError("c1_mm and c2_mm must be > 0.")
        u_0_mm = 2.0 * (c1_mm + c2_mm)
        u_1_mm = u_0_mm + 4.0 * math.pi * d_mm
        col_desc = f"{c1_mm:.0f}x{c2_mm:.0f}mm"
    else:
        raise ValueError("Provide either diameter_mm or both c1_mm and c2_mm.")

    v_ed_1_mpa = (beta * v_ed_kn * 1e3) / (u_1_mm * d_mm)
    v_ed_0_mpa = (beta * v_ed_kn * 1e3) / (u_0_mm * d_mm)

    c_rd_c = 0.18 / na.gamma_c
    k_scale = min(1.0 + math.sqrt(200.0 / d_mm), 2.0)
    rho_l = min(math.sqrt(rho_ly * rho_lz), 0.02)
    v_min = 0.035 * (k_scale**1.5) * math.sqrt(concrete.f_ck_mpa)
    k_1 = 0.10

    v_rd_c_main = c_rd_c * k_scale * ((100.0 * rho_l * concrete.f_ck_mpa) ** (1.0 / 3.0))
    v_rd_c_mpa = max(v_rd_c_main, v_min) + k_1 * sigma_cp_mpa

    nu = 0.6 * (1.0 - concrete.f_ck_mpa / 250.0)
    v_rd_max_mpa = 0.4 * nu * concrete.f_cd_mpa(na)

    util_u1 = v_ed_1_mpa / v_rd_c_mpa if v_rd_c_mpa > 0 else float("inf")
    util_u0 = v_ed_0_mpa / v_rd_max_mpa if v_rd_max_mpa > 0 else float("inf")
    passed = (v_ed_1_mpa <= v_rd_c_mpa) and (v_ed_0_mpa <= v_rd_max_mpa)

    notes: list[str] = []
    if v_ed_0_mpa > v_rd_max_mpa:
        notes.append(
            f"Column-face crushing: v_Ed,0 = {v_ed_0_mpa:.3f} MPa > v_Rd,max = "
            f"{v_rd_max_mpa:.3f} MPa (§6.4.5(3)); increase slab depth or column size."
        )
    elif v_ed_1_mpa > v_rd_c_mpa:
        notes.append(
            "v_Ed > v_Rd,c at u_1 (v_Ed,0 <= v_Rd,max): punching shear reinforcement "
            "required per EN 1992-1-1 §6.4.5."
        )
    else:
        notes.append("No punching shear reinforcement required (v_Ed <= v_Rd,c).")

    steps = (
        CalcStep("Column perimeter", "u_0", "2*(c1+c2) or pi*D", u_0_mm, "mm", "§6.4.5(3)"),
        CalcStep("Control perimeter (2d)", "u_1", "u_0 + 4*pi*d", u_1_mm, "mm", "§6.4.2"),
        CalcStep(
            "Applied stress at u_1",
            "v_Ed",
            "beta * V_Ed / (u_1 * d)",
            v_ed_1_mpa,
            "MPa",
            "Eq. (6.38)",
        ),
        CalcStep(
            "Applied stress at u_0",
            "v_Ed,0",
            "beta * V_Ed / (u_0 * d)",
            v_ed_0_mpa,
            "MPa",
            "§6.4.5(3)",
        ),
        CalcStep(
            "Max punching resistance",
            "v_Rd,max",
            "0.4 * nu * f_cd",
            v_rd_max_mpa,
            "MPa",
            "§6.4.5(3)",
        ),
        CalcStep(
            "Concrete punching resistance",
            "v_Rd,c",
            "max(C_Rd,c*k*(100*rho_l*f_ck)^(1/3), v_min) + k1*s_cp",
            v_rd_c_mpa,
            "MPa",
            "Eq. (6.47)",
        ),
    )

    return CheckResult(
        name=f"RC Flat-Slab Punching Shear ({col_desc}, d={d_mm:.0f}mm)",
        standard="EN 1992-1-1",
        clause="§6.4.4 Eq. (6.47)",
        demand=v_ed_1_mpa,
        capacity=v_rd_c_mpa,
        unit="MPa",
        passed=passed,
        utilization=max(util_u1, util_u0),
        national_annex=f"{na.code} ({na.name})",
        steps=steps,
        notes=tuple(notes),
    )
