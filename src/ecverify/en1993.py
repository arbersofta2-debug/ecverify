"""EN 1993-1-1: Design of Steel Structures — Grades, Profiles, Classification, Bending & Shear."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from ecverify.core import EN_RECOMMENDED, CalcStep, CheckResult, NationalAnnex

BUCKLING_ALPHA: dict[str, float] = {
    "a0": 0.13,
    "a": 0.21,
    "b": 0.34,
    "c": 0.49,
    "d": 0.76,
}

STEEL_GRADES: dict[str, tuple[float, float]] = {
    "S235": (235.0, 360.0),
    "S275": (275.0, 430.0),
    "S355": (355.0, 490.0),
    "S420": (420.0, 520.0),
    "S460": (460.0, 540.0),
}


@dataclass(frozen=True)
class SteelGrade:
    """Structural steel grade per EN 1993-1-1 Table 3.1 (t <= 40 mm)."""

    name: str
    f_y_mpa: float
    f_u_mpa: float
    e_mpa: float = 210_000.0

    @classmethod
    def from_name(cls, name: str) -> SteelGrade:
        key = name.strip().upper()
        if key not in STEEL_GRADES:
            supported = ", ".join(STEEL_GRADES)
            raise ValueError(f"Unknown steel grade '{name}'. Supported: {supported}")
        f_y, f_u = STEEL_GRADES[key]
        return cls(name=key, f_y_mpa=f_y, f_u_mpa=f_u)

    @property
    def epsilon(self) -> float:
        """Material factor epsilon = sqrt(235 / f_y) (Table 5.2)."""
        return math.sqrt(235.0 / self.f_y_mpa)


@dataclass(frozen=True)
class ISection:
    """Rolled European I/H-section geometric properties (mm, mm^2, mm^3, mm^4)."""

    name: str
    h_mm: float
    b_mm: float
    t_w_mm: float
    t_f_mm: float
    r_mm: float
    area_mm2: float
    i_y_mm4: float
    i_z_mm4: float
    i_t_mm4: float
    i_w_mm6: float
    w_el_y_mm3: float
    w_pl_y_mm3: float
    a_vz_mm2: float


SECTIONS: dict[str, ISection] = {
    "IPE 200": ISection(
        "IPE 200",
        200,
        100,
        5.6,
        8.5,
        12,
        2850,
        19.43e6,
        1.42e6,
        69.8e3,
        12.99e9,
        194.3e3,
        220.6e3,
        1400,
    ),
    "IPE 240": ISection(
        "IPE 240",
        240,
        120,
        6.2,
        9.8,
        15,
        3910,
        38.92e6,
        2.84e6,
        128.8e3,
        37.39e9,
        324.3e3,
        366.6e3,
        1914,
    ),
    "IPE 300": ISection(
        "IPE 300",
        300,
        150,
        7.1,
        10.7,
        15,
        5380,
        83.56e6,
        6.04e6,
        201.2e3,
        125.9e9,
        557.1e3,
        628.4e3,
        2568,
    ),
    "IPE 360": ISection(
        "IPE 360",
        360,
        170,
        8.0,
        12.7,
        18,
        7270,
        162.7e6,
        10.43e6,
        373.2e3,
        313.6e9,
        903.6e3,
        1019.0e3,
        3514,
    ),
    "IPE 400": ISection(
        "IPE 400",
        400,
        180,
        8.6,
        13.5,
        21,
        8450,
        231.3e6,
        13.18e6,
        510.8e3,
        490.0e9,
        1156.0e3,
        1307.0e3,
        4269,
    ),
    "HEA 200": ISection(
        "HEA 200",
        190,
        200,
        6.5,
        10.0,
        18,
        5380,
        36.92e6,
        13.36e6,
        209.8e3,
        108.0e9,
        388.6e3,
        429.5e3,
        1808,
    ),
    "HEA 300": ISection(
        "HEA 300",
        290,
        300,
        8.5,
        14.0,
        27,
        11250,
        182.6e6,
        63.10e6,
        851.7e3,
        1200.0e9,
        1260.0e3,
        1383.0e3,
        3728,
    ),
    "HEB 200": ISection(
        "HEB 200",
        200,
        200,
        9.0,
        15.0,
        18,
        7810,
        56.96e6,
        20.03e6,
        592.8e3,
        171.1e9,
        569.6e3,
        642.5e3,
        2483,
    ),
    "HEB 300": ISection(
        "HEB 300",
        300,
        300,
        11.0,
        19.0,
        27,
        14910,
        251.7e6,
        85.63e6,
        1850.0e3,
        1688.0e9,
        1678.0e3,
        1869.0e3,
        4743,
    ),
}


def get_section(name: str) -> ISection:
    """Retrieve a standard European I/H section by designation (e.g. 'IPE 300')."""
    normalized = " ".join(name.strip().upper().split())
    if normalized not in SECTIONS:
        supported = ", ".join(SECTIONS)
        raise ValueError(f"Unknown section '{name}'. Supported: {supported}")
    return SECTIONS[normalized]


def classify_section_bending(section: ISection, grade: SteelGrade) -> int:
    """Classify an I/H-section in pure major-axis bending (EN 1993-1-1 Table 5.2)."""
    eps = grade.epsilon
    c_f = (section.b_mm - section.t_w_mm - 2.0 * section.r_mm) / 2.0
    flange_ratio = c_f / section.t_f_mm

    if flange_ratio <= 9.0 * eps:
        flange_class = 1
    elif flange_ratio <= 10.0 * eps:
        flange_class = 2
    elif flange_ratio <= 14.0 * eps:
        flange_class = 3
    else:
        flange_class = 4

    c_w = section.h_mm - 2.0 * section.t_f_mm - 2.0 * section.r_mm
    web_ratio = c_w / section.t_w_mm

    if web_ratio <= 72.0 * eps:
        web_class = 1
    elif web_ratio <= 83.0 * eps:
        web_class = 2
    elif web_ratio <= 124.0 * eps:
        web_class = 3
    else:
        web_class = 4

    return max(flange_class, web_class)


def check_steel_beam_bending_shear(
    section: ISection,
    grade: SteelGrade,
    m_ed_knm: float,
    v_ed_kn: float = 0.0,
    *,
    na: NationalAnnex = EN_RECOMMENDED,
) -> CheckResult:
    """Verify major-axis bending & shear interaction per EN 1993-1-1 §6.2.5, §6.2.6, §6.2.8."""
    if m_ed_knm < 0 or v_ed_kn < 0:
        raise ValueError("m_ed_knm and v_ed_kn must be >= 0.")

    sec_class = classify_section_bending(section, grade)
    if sec_class == 4:
        raise ValueError(
            f"{section.name} ({grade.name}) is Class 4; effective section required (EN 1993-1-5)."
        )

    # Shear resistance (§6.2.6)
    v_pl_rd_kn = (section.a_vz_mm2 * (grade.f_y_mpa / math.sqrt(3.0)) / na.gamma_m0) / 1e3
    shear_util = v_ed_kn / v_pl_rd_kn if v_pl_rd_kn > 0 else float("inf")

    # Bending resistance (§6.2.5)
    modulus = section.w_pl_y_mm3 if sec_class in (1, 2) else section.w_el_y_mm3
    m_c_rd_knm = (modulus * grade.f_y_mpa / na.gamma_m0) / 1e6

    notes: list[str] = [f"Cross-section class in bending: Class {sec_class} (Table 5.2)."]
    m_rd_eff_knm = m_c_rd_knm
    rho = 0.0

    # High-shear interaction (§6.2.8)
    if v_ed_kn > 0.5 * v_pl_rd_kn:
        rho = ((2.0 * v_ed_kn / v_pl_rd_kn) - 1.0) ** 2
        h_w = section.h_mm - 2.0 * section.t_f_mm
        a_w = h_w * section.t_w_mm
        w_pl_red = max(0.0, section.w_pl_y_mm3 - (rho * (a_w**2)) / (4.0 * section.t_w_mm))
        m_rd_eff_knm = min(m_c_rd_knm, (w_pl_red * grade.f_y_mpa / na.gamma_m0) / 1e6)
        notes.append(
            f"High shear V_Ed > 0.5*V_pl,Rd: applied moment reduction factor "
            f"rho = {rho:.3f} (§6.2.8)."
        )

    bending_util = m_ed_knm / m_rd_eff_knm if m_rd_eff_knm > 0 else float("inf")
    governing_util = max(bending_util, shear_util)
    passed = (m_ed_knm <= m_rd_eff_knm) and (v_ed_kn <= v_pl_rd_kn)

    steps = (
        CalcStep(
            "Cross-section class",
            "Class",
            "Table 5.2 (flange & web)",
            float(sec_class),
            "-",
            "§5.5.2",
        ),
        CalcStep(
            "Plastic shear resistance",
            "V_pl,Rd",
            "A_v * (f_y / sqrt(3)) / gamma_M0",
            v_pl_rd_kn,
            "kN",
            "§6.2.6",
        ),
        CalcStep(
            "Shear utilization", "V_Ed / V_pl,Rd", "V_Ed / V_pl,Rd", shear_util, "-", "§6.2.6"
        ),
        CalcStep(
            "Unreduced bending resistance",
            "M_c,Rd",
            "W_y * f_y / gamma_M0",
            m_c_rd_knm,
            "kNm",
            "§6.2.5",
        ),
        CalcStep(
            "High-shear reduction factor",
            "rho",
            "(2*V_Ed/V_pl,Rd - 1)^2 if V_Ed > 0.5*V_pl,Rd else 0",
            rho,
            "-",
            "§6.2.8",
        ),
        CalcStep(
            "Effective bending resistance",
            "M_V,Rd",
            "M_c,Rd (reduced if high shear)",
            m_rd_eff_knm,
            "kNm",
            "§6.2.8",
        ),
    )

    return CheckResult(
        name=f"Steel Beam Bending & Shear ({section.name}, {grade.name})",
        standard="EN 1993-1-1",
        clause="§6.2.5 / §6.2.6 / §6.2.8",
        demand=m_ed_knm,
        capacity=m_rd_eff_knm,
        unit="kNm",
        passed=passed,
        utilization=governing_util,
        national_annex=f"{na.code} ({na.name})",
        steps=steps,
        notes=tuple(notes),
    )


def select_buckling_curve(section: ISection, grade: SteelGrade, axis: Literal["y", "z"]) -> str:
    """Select buckling curve for rolled I/H-section (t_f <= 40 mm) per EN 1993-1-1 Table 6.2."""
    is_s460 = grade.f_y_mpa >= 460.0
    if section.h_mm / section.b_mm > 1.2:
        if is_s460:
            return "a0"
        return "a" if axis == "y" else "b"
    if is_s460:
        return "a"
    return "b" if axis == "y" else "c"


def check_steel_column_buckling(
    section: ISection,
    grade: SteelGrade,
    n_ed_kn: float,
    l_cr_mm: float,
    *,
    axis: Literal["y", "z"] = "z",
    na: NationalAnnex = EN_RECOMMENDED,
) -> CheckResult:
    """Verify flexural buckling resistance N_b,Rd of a steel column (EN 1993-1-1 §6.3.1)."""
    if n_ed_kn < 0 or l_cr_mm <= 0:
        raise ValueError("n_ed_kn must be >= 0 and l_cr_mm must be > 0.")

    inertia = section.i_y_mm4 if axis == "y" else section.i_z_mm4
    curve = select_buckling_curve(section, grade, axis)
    alpha = BUCKLING_ALPHA[curve]

    n_cr_n = (math.pi**2) * grade.e_mpa * inertia / (l_cr_mm**2)
    lambda_bar = math.sqrt((section.area_mm2 * grade.f_y_mpa) / n_cr_n)
    phi = 0.5 * (1.0 + alpha * (lambda_bar - 0.2) + (lambda_bar**2))
    chi = min(1.0, 1.0 / (phi + math.sqrt(max(0.0, (phi**2) - (lambda_bar**2)))))
    n_b_rd_kn = (chi * section.area_mm2 * grade.f_y_mpa / na.gamma_m1) / 1e3

    utilization = n_ed_kn / n_b_rd_kn if n_b_rd_kn > 0 else float("inf")
    passed = n_ed_kn <= n_b_rd_kn

    steps = (
        CalcStep(
            "Euler critical force", "N_cr", "pi^2 * E * I / L_cr^2", n_cr_n / 1e3, "kN", "§6.3.1.2"
        ),
        CalcStep(
            "Slenderness", "lambda_bar", "sqrt(A * f_y / N_cr)", lambda_bar, "-", "Eq. (6.50)"
        ),
        CalcStep(
            "Imperfection factor", "alpha", f"Table 6.1 (curve {curve})", alpha, "-", "Table 6.1"
        ),
        CalcStep("Buckling parameter", "Phi", "0.5*[1+alpha*(l-0.2)+l^2]", phi, "-", "Eq. (6.49)"),
        CalcStep(
            "Reduction factor", "chi", "min(1, 1/(Phi+sqrt(Phi^2-l^2)))", chi, "-", "Eq. (6.49)"
        ),
        CalcStep(
            "Buckling resistance",
            "N_b,Rd",
            "chi * A * f_y / gamma_M1",
            n_b_rd_kn,
            "kN",
            "Eq. (6.47)",
        ),
    )

    return CheckResult(
        name=f"Steel Column Buckling ({section.name}, {grade.name}, {axis}-{axis})",
        standard="EN 1993-1-1",
        clause="§6.3.1 Eq. (6.47/6.49)",
        demand=n_ed_kn,
        capacity=n_b_rd_kn,
        unit="kN",
        passed=passed,
        utilization=utilization,
        national_annex=f"{na.code} ({na.name})",
        steps=steps,
        notes=(
            f"Buckling curve '{curve}' selected per EN 1993-1-1 Table 6.2 ({axis}-{axis} axis).",
        ),
    )


def check_steel_beam_ltb(
    section: ISection,
    grade: SteelGrade,
    m_ed_knm: float,
    l_cr_mm: float,
    *,
    c1: float = 1.0,
    na: NationalAnnex = EN_RECOMMENDED,
) -> CheckResult:
    """Verify Lateral-Torsional Buckling M_b,Rd of a rolled steel beam (EN 1993-1-1 §6.3.2.3)."""
    if m_ed_knm < 0 or l_cr_mm <= 0 or c1 <= 0:
        raise ValueError("m_ed_knm must be >= 0 and l_cr_mm, c1 must be > 0.")

    sec_class = classify_section_bending(section, grade)
    if sec_class == 4:
        raise ValueError(f"{section.name} ({grade.name}) is Class 4; effective section required.")

    w_y = section.w_pl_y_mm3 if sec_class in (1, 2) else section.w_el_y_mm3
    g_mpa = grade.e_mpa / (2.0 * (1.0 + 0.3))
    n_cr_z = (math.pi**2) * grade.e_mpa * section.i_z_mm4 / (l_cr_mm**2)
    m_cr_nmm = (
        c1
        * n_cr_z
        * math.sqrt(
            (section.i_w_mm6 / section.i_z_mm4)
            + ((l_cr_mm**2) * g_mpa * section.i_t_mm4)
            / ((math.pi**2) * grade.e_mpa * section.i_z_mm4)
        )
    )
    m_cr_knm = m_cr_nmm / 1e6

    lambda_lt = math.sqrt((w_y * grade.f_y_mpa) / m_cr_nmm)
    curve = "b" if (section.h_mm / section.b_mm) <= 2.0 else "c"
    alpha_lt = BUCKLING_ALPHA[curve]
    lambda_lt_0 = 0.4
    beta = 0.75

    if lambda_lt <= lambda_lt_0:
        phi_lt = 0.5
        chi_lt = 1.0
    else:
        phi_lt = 0.5 * (1.0 + alpha_lt * (lambda_lt - lambda_lt_0) + beta * (lambda_lt**2))
        disc = max(0.0, (phi_lt**2) - beta * (lambda_lt**2))
        chi_lt = min(1.0, 1.0 / (lambda_lt**2), 1.0 / (phi_lt + math.sqrt(disc)))

    m_b_rd_knm = (chi_lt * w_y * grade.f_y_mpa / na.gamma_m1) / 1e6
    utilization = m_ed_knm / m_b_rd_knm if m_b_rd_knm > 0 else float("inf")
    passed = m_ed_knm <= m_b_rd_knm

    steps = (
        CalcStep(
            "Elastic critical moment",
            "M_cr",
            "C1*N_cr,z*sqrt(Iw/Iz + L^2*G*It/(pi^2*E*Iz))",
            m_cr_knm,
            "kNm",
            "§6.3.2.2",
        ),
        CalcStep(
            "LTB slenderness", "lambda_LT", "sqrt(W_y * f_y / M_cr)", lambda_lt, "-", "Eq. (6.56)"
        ),
        CalcStep(
            "LTB imperfection factor",
            "alpha_LT",
            f"Table 6.5 (curve {curve})",
            alpha_lt,
            "-",
            "§6.3.2.3",
        ),
        CalcStep(
            "LTB parameter",
            "Phi_LT",
            "0.5*[1+a_LT*(l_LT-0.4)+0.75*l_LT^2]",
            phi_lt,
            "-",
            "Eq. (6.57)",
        ),
        CalcStep(
            "LTB reduction factor",
            "chi_LT",
            "min(1, 1/l^2, 1/(Phi+sqrt(Phi^2-0.75*l^2)))",
            chi_lt,
            "-",
            "Eq. (6.57)",
        ),
        CalcStep(
            "Design LTB resistance",
            "M_b,Rd",
            "chi_LT * W_y * f_y / gamma_M1",
            m_b_rd_knm,
            "kNm",
            "Eq. (6.55)",
        ),
    )

    return CheckResult(
        name=f"Steel Beam LTB ({section.name}, {grade.name}, L_cr={l_cr_mm / 1000:.2f}m)",
        standard="EN 1993-1-1",
        clause="§6.3.2.3 Eq. (6.55/6.57)",
        demand=m_ed_knm,
        capacity=m_b_rd_knm,
        unit="kNm",
        passed=passed,
        utilization=utilization,
        national_annex=f"{na.code} ({na.name})",
        steps=steps,
        notes=(
            f"Rolled-section LTB curve '{curve}' "
            f"(h/b = {section.h_mm / section.b_mm:.2f}, C1 = {c1:.2f}).",
        ),
    )
