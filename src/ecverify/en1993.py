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

    @property
    def mass_kg_per_m(self) -> float:
        """Nominal linear mass [kg/m] assuming steel density 7850 kg/m^3."""
        return self.area_mm2 * 7.85e-3


def make_rolled_isection(
    name: str,
    h_mm: float,
    b_mm: float,
    t_w_mm: float,
    t_f_mm: float,
    r_mm: float,
) -> ISection:
    """Compute exact EN 10365 / EN 1993-1-1 geometric properties from nominal dimensions."""
    fillet_area = (4.0 - math.pi) * (r_mm**2)
    area = 2.0 * b_mm * t_f_mm + (h_mm - 2.0 * t_f_mm) * t_w_mm + fillet_area

    i_y = (
        (b_mm * (h_mm**3) - (b_mm - t_w_mm) * ((h_mm - 2.0 * t_f_mm) ** 3)) / 12.0
        + 0.03 * (r_mm**4)
        + 0.2146 * (r_mm**2) * ((h_mm - 2.0 * t_f_mm - 0.4468 * r_mm) ** 2)
    )
    i_z = (
        (2.0 * t_f_mm * (b_mm**3) + (h_mm - 2.0 * t_f_mm) * (t_w_mm**3)) / 12.0
        + 0.03 * (r_mm**4)
        + 0.2146 * (r_mm**2) * ((t_w_mm + 0.4468 * r_mm) ** 2)
    )
    w_el_y = 2.0 * i_y / h_mm
    w_pl_y = (
        b_mm * t_f_mm * (h_mm - t_f_mm)
        + 0.25 * t_w_mm * ((h_mm - 2.0 * t_f_mm) ** 2)
        + 0.4292 * (r_mm**2) * (h_mm - 2.0 * t_f_mm - 0.4468 * r_mm)
    )
    a_vz = max(
        area - 2.0 * b_mm * t_f_mm + (t_w_mm + 2.0 * r_mm) * t_f_mm,
        (h_mm - 2.0 * t_f_mm) * t_w_mm,
    )
    # St. Venant torsion constant I_t (SCI P385 / EN 10365 formulation)
    d_j = (((r_mm + 0.5 * t_w_mm) ** 2) + ((r_mm + t_f_mm) ** 2) - (r_mm**2)) / (
        2.0 * r_mm + t_f_mm
    )
    alpha_j = (t_w_mm / t_f_mm) * (0.145 + 0.1 * (r_mm / t_f_mm))
    i_t = (
        (2.0 / 3.0) * (b_mm - 0.63 * t_f_mm) * (t_f_mm**3)
        + (1.0 / 3.0) * (h_mm - 2.0 * t_f_mm) * (t_w_mm**3)
        + 2.0 * alpha_j * (d_j**4)
    )
    i_w = 0.25 * i_z * ((h_mm - t_f_mm) ** 2)

    return ISection(
        name=name,
        h_mm=h_mm,
        b_mm=b_mm,
        t_w_mm=t_w_mm,
        t_f_mm=t_f_mm,
        r_mm=r_mm,
        area_mm2=round(area, 1),
        i_y_mm4=i_y,
        i_z_mm4=i_z,
        i_t_mm4=i_t,
        i_w_mm6=i_w,
        w_el_y_mm3=w_el_y,
        w_pl_y_mm3=w_pl_y,
        a_vz_mm2=round(a_vz, 1),
    )


# Nominal EN 10365 dimensions: (name, h, b, t_w, t_f, r) across all 54 standard IPE/HEA/HEB sizes
_EN10365_DIMS: tuple[tuple[str, float, float, float, float, float], ...] = (
    # IPE 80 - IPE 600 (18 profiles)
    ("IPE 80", 80, 46, 3.8, 5.2, 5),
    ("IPE 100", 100, 55, 4.1, 5.7, 7),
    ("IPE 120", 120, 64, 4.4, 6.3, 7),
    ("IPE 140", 140, 73, 4.7, 6.9, 7),
    ("IPE 160", 160, 82, 5.0, 7.4, 9),
    ("IPE 180", 180, 91, 5.3, 8.0, 9),
    ("IPE 200", 200, 100, 5.6, 8.5, 12),
    ("IPE 220", 220, 110, 5.9, 9.2, 12),
    ("IPE 240", 240, 120, 6.2, 9.8, 15),
    ("IPE 270", 270, 135, 6.6, 10.2, 15),
    ("IPE 300", 300, 150, 7.1, 10.7, 15),
    ("IPE 330", 330, 160, 7.5, 11.5, 18),
    ("IPE 360", 360, 170, 8.0, 12.7, 18),
    ("IPE 400", 400, 180, 8.6, 13.5, 21),
    ("IPE 450", 450, 190, 9.4, 14.6, 21),
    ("IPE 500", 500, 200, 10.2, 16.0, 21),
    ("IPE 550", 550, 210, 11.1, 17.2, 24),
    ("IPE 600", 600, 220, 12.0, 19.0, 24),
    # HEA 100 - HEA 600 (18 profiles)
    ("HEA 100", 96, 100, 5.0, 8.0, 12),
    ("HEA 120", 114, 120, 5.0, 8.0, 12),
    ("HEA 140", 133, 140, 5.5, 8.5, 12),
    ("HEA 160", 152, 160, 6.0, 9.0, 15),
    ("HEA 180", 171, 180, 6.0, 9.5, 15),
    ("HEA 200", 190, 200, 6.5, 10.0, 18),
    ("HEA 220", 210, 220, 7.0, 11.0, 18),
    ("HEA 240", 230, 240, 7.5, 12.0, 21),
    ("HEA 260", 250, 260, 7.5, 12.5, 24),
    ("HEA 280", 270, 280, 8.0, 13.0, 24),
    ("HEA 300", 290, 300, 8.5, 14.0, 27),
    ("HEA 320", 310, 300, 9.0, 15.5, 27),
    ("HEA 340", 330, 300, 9.5, 16.5, 27),
    ("HEA 360", 350, 300, 10.0, 17.5, 27),
    ("HEA 400", 390, 300, 11.0, 19.0, 27),
    ("HEA 450", 440, 300, 11.5, 21.0, 27),
    ("HEA 500", 490, 300, 12.0, 23.0, 27),
    ("HEA 600", 590, 300, 13.0, 25.0, 27),
    # HEB 100 - HEB 600 (18 profiles)
    ("HEB 100", 100, 100, 6.0, 10.0, 12),
    ("HEB 120", 120, 120, 6.5, 11.0, 12),
    ("HEB 140", 140, 140, 7.0, 12.0, 12),
    ("HEB 160", 160, 160, 8.0, 13.0, 15),
    ("HEB 180", 180, 180, 8.5, 14.0, 15),
    ("HEB 200", 200, 200, 9.0, 15.0, 18),
    ("HEB 220", 220, 220, 9.5, 16.0, 18),
    ("HEB 240", 240, 240, 10.0, 17.0, 21),
    ("HEB 260", 260, 260, 10.0, 17.5, 24),
    ("HEB 280", 280, 280, 10.5, 18.0, 24),
    ("HEB 300", 300, 300, 11.0, 19.0, 27),
    ("HEB 320", 320, 300, 11.5, 20.5, 27),
    ("HEB 340", 340, 300, 12.0, 21.5, 27),
    ("HEB 360", 360, 300, 12.5, 22.5, 27),
    ("HEB 400", 400, 300, 13.5, 24.0, 27),
    ("HEB 450", 450, 300, 14.0, 26.0, 27),
    ("HEB 500", 500, 300, 14.5, 28.0, 27),
    ("HEB 600", 600, 300, 15.5, 30.0, 27),
)

SECTIONS: dict[str, ISection] = {dims[0]: make_rolled_isection(*dims) for dims in _EN10365_DIMS}
# Preserve exact published ArcelorMittal / EN 10365 benchmark table entries
SECTIONS.update(
    {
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
)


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


@dataclass(frozen=True)
class SteelOptimizationResult:
    """Lightest passing European steel section from an automated series search."""

    selected: ISection
    mass_kg_per_m: float
    max_utilization: float
    governing_check: CheckResult
    all_checks: tuple[CheckResult, ...]
    candidates_tested: int


def list_sections(series: Literal["IPE", "HEA", "HEB", "ALL"] = "ALL") -> list[ISection]:
    """Return standard European profiles sorted from lightest to heaviest."""
    prefix = series.upper()
    items = [
        sec for name, sec in SECTIONS.items() if prefix == "ALL" or name.startswith(prefix + " ")
    ]
    return sorted(items, key=lambda s: (s.area_mm2, s.h_mm))


def optimize_steel_section(
    *,
    series: Literal["IPE", "HEA", "HEB", "ALL"] = "IPE",
    grade: SteelGrade | None = None,
    m_ed_knm: float = 0.0,
    v_ed_kn: float = 0.0,
    n_ed_kn: float = 0.0,
    l_cr_ltb_mm: float | None = None,
    l_cr_buckling_mm: float | None = None,
    buckling_axis: Literal["y", "z"] = "z",
    c1: float = 1.0,
    max_utilization_limit: float = 1.0,
    na: NationalAnnex = EN_RECOMMENDED,
) -> SteelOptimizationResult:
    """Select the lightest European I/H section satisfying all requested EN 1993-1-1 checks."""
    steel = grade or SteelGrade.from_name("S355")
    candidates = list_sections(series)
    tested = 0

    for sec in candidates:
        tested += 1
        try:
            checks: list[CheckResult] = []
            if m_ed_knm > 0 or v_ed_kn > 0 or (n_ed_kn == 0):
                checks.append(check_steel_beam_bending_shear(sec, steel, m_ed_knm, v_ed_kn, na=na))
            if l_cr_ltb_mm is not None and m_ed_knm > 0:
                checks.append(check_steel_beam_ltb(sec, steel, m_ed_knm, l_cr_ltb_mm, c1=c1, na=na))
            if n_ed_kn > 0:
                l_col = l_cr_buckling_mm if l_cr_buckling_mm is not None else 3500.0
                checks.append(
                    check_steel_column_buckling(
                        sec, steel, n_ed_kn, l_col, axis=buckling_axis, na=na
                    )
                )
        except ValueError:
            # Skip Class 4 sections requiring effective-width reduction
            continue

        if all(c.passed and c.utilization <= max_utilization_limit for c in checks):
            gov = max(checks, key=lambda c: c.utilization)
            return SteelOptimizationResult(
                selected=sec,
                mass_kg_per_m=round(sec.mass_kg_per_m, 2),
                max_utilization=gov.utilization,
                governing_check=gov,
                all_checks=tuple(checks),
                candidates_tested=tested,
            )

    raise ValueError(
        f"No profile in series '{series}' ({steel.name}) satisfies the applied loads "
        f"(M_Ed={m_ed_knm} kNm, V_Ed={v_ed_kn} kN, N_Ed={n_ed_kn} kN)."
    )
