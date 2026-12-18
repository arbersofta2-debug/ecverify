"""Serviceability Limit State (SLS) Deflection, RC Crack Width (§7.3/§7.4) & Load-to-Beam Solver."""

from __future__ import annotations

import math
from typing import Literal

from ecverify.core import EN_RECOMMENDED, CalcStep, CheckResult, NationalAnnex
from ecverify.en1990 import (
    PSI_FACTORS,
    Action,
    generate_sls_combinations,
    generate_uls_combinations,
)
from ecverify.en1992 import Concrete, RebarSteel
from ecverify.en1993 import (
    ISection,
    SteelGrade,
    check_steel_beam_bending_shear,
    check_steel_beam_ltb,
    get_section,
    list_sections,
)
from ecverify.en1995 import TimberGrade
from ecverify.report import ReportBuilder

# EN 1995-1-1 Table 3.2 deformation factor k_def for solid and glulam timber
K_DEF_TIMBER: dict[int, float] = {1: 0.60, 2: 0.80, 3: 2.00}


def check_steel_beam_deflection(
    section: ISection,
    span_m: float,
    w_sls_knm: float,
    *,
    limit_ratio: float = 250.0,
    e_mpa: float = 210_000.0,
    label_suffix: str = "Total Characteristic",
) -> CheckResult:
    """Verify simply supported steel beam deflection under uniform SLS load (EN 1993-1-1 §7.2.1)."""
    if span_m <= 0 or w_sls_knm < 0 or limit_ratio <= 0:
        raise ValueError("Require span_m, limit_ratio > 0 and w_sls_knm >= 0.")

    l_mm = span_m * 1000.0
    # 1 kN/m == 1 N/mm
    delta_mm = (5.0 * w_sls_knm * (l_mm**4)) / (384.0 * e_mpa * section.i_y_mm4)
    delta_lim_mm = l_mm / limit_ratio
    utilization = delta_mm / delta_lim_mm if delta_lim_mm > 0 else float("inf")
    passed = delta_mm <= delta_lim_mm

    steps = (
        CalcStep(
            "Major-axis inertia",
            "I_y",
            "Section catalog",
            section.i_y_mm4 / 1e4,
            "cm^4",
            "EN 10365",
        ),
        CalcStep(
            "Midspan SLS deflection",
            "delta",
            "5 * w * L^4 / (384 * E * I_y)",
            delta_mm,
            "mm",
            "§7.2.1",
            substitution=(
                f"5 * {w_sls_knm:.2f} * {l_mm:.0f}^4 / "
                f"(384 * {e_mpa:.0f} * {section.i_y_mm4:.3g})"
            ),
        ),
        CalcStep(
            "Deflection limit",
            "delta_lim",
            f"L / {limit_ratio:.0f}",
            delta_lim_mm,
            "mm",
            "EN 1990 §A1.4.3",
            substitution=f"{l_mm:.0f} / {limit_ratio:.0f}",
        ),
    )

    return CheckResult(
        name=f"Steel Beam SLS Deflection ({section.name}, {label_suffix}, L/{limit_ratio:.0f})",
        standard="EN 1993-1-1",
        clause="§7.2.1 / EN 1990 §A1.4.3",
        demand=delta_mm,
        capacity=delta_lim_mm,
        unit="mm",
        passed=passed,
        utilization=utilization,
        national_annex="EN (SLS)",
        steps=steps,
        notes=(f"Actual span/deflection ratio = L/{l_mm / delta_mm:.0f}.",) if delta_mm > 0 else (),
    )


def check_timber_beam_deflection(
    b_mm: float,
    h_mm: float,
    span_m: float,
    w_g_knm: float,
    w_q_knm: float,
    timber: TimberGrade,
    *,
    service_class: Literal[1, 2, 3] = 1,
    category: str = "A",
    limit_ratio_fin: float = 250.0,
) -> CheckResult:
    """Verify timber beam final creep deflection u_fin per EN 1995-1-1 §7.2 & §2.2.3."""
    if b_mm <= 0 or h_mm <= 0 or span_m <= 0 or w_g_knm < 0 or w_q_knm < 0:
        raise ValueError("Require b_mm, h_mm, span_m > 0 and w_g_knm, w_q_knm >= 0.")

    l_mm = span_m * 1000.0
    i_y = b_mm * (h_mm**3) / 12.0
    k_def = K_DEF_TIMBER[service_class]
    psi_2 = PSI_FACTORS.get(category, (0.7, 0.5, 0.3))[2]

    u_inst_g = (5.0 * w_g_knm * (l_mm**4)) / (384.0 * timber.e_0_mean_mpa * i_y)
    u_inst_q = (5.0 * w_q_knm * (l_mm**4)) / (384.0 * timber.e_0_mean_mpa * i_y)
    u_fin = u_inst_g * (1.0 + k_def) + u_inst_q * (1.0 + psi_2 * k_def)
    u_lim = l_mm / limit_ratio_fin
    utilization = u_fin / u_lim if u_lim > 0 else float("inf")

    steps = (
        CalcStep(
            "Creep factor", "k_def", f"Table 3.2 (SC{service_class})", k_def, "-", "Table 3.2"
        ),
        CalcStep(
            "Instantaneous G deflection",
            "u_inst,G",
            "5*g*L^4/(384*E_0,mean*I)",
            u_inst_g,
            "mm",
            "§7.2",
        ),
        CalcStep(
            "Instantaneous Q deflection",
            "u_inst,Q",
            "5*q*L^4/(384*E_0,mean*I)",
            u_inst_q,
            "mm",
            "§7.2",
        ),
        CalcStep(
            "Final deflection with creep",
            "u_fin",
            "u_inst,G*(1+k_def) + u_inst,Q*(1+psi_2*k_def)",
            u_fin,
            "mm",
            "Eq. (2.2)",
            substitution=(
                f"{u_inst_g:.2f}*(1+{k_def:.2f}) + "
                f"{u_inst_q:.2f}*(1+{psi_2:.2f}*{k_def:.2f})"
            ),
        ),
        CalcStep(
            "Allowable final deflection",
            "u_fin,lim",
            f"L / {limit_ratio_fin:.0f}",
            u_lim,
            "mm",
            "Table 7.2",
        ),
    )

    return CheckResult(
        name=f"Timber Beam SLS Creep Deflection ({timber.name}, {b_mm:.0f}x{h_mm:.0f}mm)",
        standard="EN 1995-1-1",
        clause="§7.2 / §2.2.3 Eq. (2.2)",
        demand=u_fin,
        capacity=u_lim,
        unit="mm",
        passed=u_fin <= u_lim,
        utilization=utilization,
        national_annex=f"EN (SC{service_class}, psi_2={psi_2:.2f})",
        steps=steps,
    )


def check_rc_span_to_depth(
    span_m: float,
    b_mm: float,
    d_mm: float,
    as_prov_mm2: float,
    as_req_mm2: float,
    concrete: Concrete,
    rebar: RebarSteel,
    *,
    k_struct: float = 1.0,
    as_comp_mm2: float = 0.0,
) -> CheckResult:
    """Verify RC beam/slab deflection via span/depth ratio (EN 1992-1-1 §7.4.2 Eq. 7.16)."""
    if span_m <= 0 or b_mm <= 0 or d_mm <= 0 or as_prov_mm2 <= 0 or as_req_mm2 <= 0:
        raise ValueError("Require span_m, b_mm, d_mm, as_prov_mm2, as_req_mm2 > 0.")

    rho_0 = math.sqrt(concrete.f_ck_mpa) * 1e-3
    rho = as_req_mm2 / (b_mm * d_mm)
    rho_prime = as_comp_mm2 / (b_mm * d_mm)

    if rho <= rho_0:
        ld_base = k_struct * (
            11.0
            + 1.5 * math.sqrt(concrete.f_ck_mpa) * (rho_0 / rho)
            + 3.2 * math.sqrt(concrete.f_ck_mpa) * (((rho_0 / rho) - 1.0) ** 1.5)
        )
        eq_ref = "Eq. (7.16a)"
    else:
        denom = max(rho - rho_prime, 1e-5)
        ld_base = k_struct * (
            11.0
            + 1.5 * math.sqrt(concrete.f_ck_mpa) * (rho_0 / denom)
            + (1.0 / 12.0) * math.sqrt(concrete.f_ck_mpa) * math.sqrt(rho_prime / rho_0)
        )
        eq_ref = "Eq. (7.16b)"

    steel_mod = min((500.0 / rebar.f_yk_mpa) * (as_prov_mm2 / as_req_mm2), 1.5)
    span_mod = (7.0 / span_m) if span_m > 7.0 else 1.0
    ld_allow = ld_base * steel_mod * span_mod
    ld_actual = (span_m * 1000.0) / d_mm
    utilization = ld_actual / ld_allow if ld_allow > 0 else float("inf")

    steps = (
        CalcStep("Reference ratio", "rho_0", "sqrt(f_ck) * 10^-3", rho_0, "-", "§7.4.2(2)"),
        CalcStep("Required tension ratio", "rho", "A_s,req / (b * d)", rho, "-", "§7.4.2(2)"),
        CalcStep("Basic l/d limit", "(l/d)_0", eq_ref, ld_base, "-", eq_ref),
        CalcStep(
            "Steel over-provision factor",
            "f_s",
            "min((500/f_yk)*(A_s,prov/A_s,req), 1.5)",
            steel_mod,
            "-",
            "Eq. (7.17)",
        ),
        CalcStep(
            "Allowable l/d ratio", "(l/d)_lim", "(l/d)_0 * f_s * f_span", ld_allow, "-", "§7.4.2(2)"
        ),
        CalcStep("Actual l/d ratio", "l/d", "L / d", ld_actual, "-", "§7.4.2"),
    )

    return CheckResult(
        name=f"RC Beam Span-to-Depth Deflection Control (L={span_m:.2f}m, K={k_struct:.1f})",
        standard="EN 1992-1-1",
        clause=f"§7.4.2 {eq_ref}",
        demand=ld_actual,
        capacity=ld_allow,
        unit="-",
        passed=ld_actual <= ld_allow,
        utilization=utilization,
        national_annex="EN (§7.4.2)",
        steps=steps,
    )


def check_rc_crack_width(
    m_qp_knm: float,
    b_mm: float,
    h_mm: float,
    d_mm: float,
    as_prov_mm2: float,
    bar_dia_mm: float,
    cover_c_mm: float,
    concrete: Concrete,
    rebar: RebarSteel,
    *,
    w_max_mm: float = 0.30,
    kt: float = 0.4,
    alpha_e: float | None = None,
) -> CheckResult:
    """Calculate direct RC crack width w_k under quasi-permanent moment (EN 1992-1-1 §7.3.4)."""
    if (
        m_qp_knm < 0
        or b_mm <= 0
        or d_mm <= 0
        or h_mm <= d_mm
        or as_prov_mm2 <= 0
        or bar_dia_mm <= 0
    ):
        raise ValueError("Invalid beam geometry or reinforcement parameters for crack width check.")

    ae = alpha_e if alpha_e is not None else (rebar.e_s_mpa / (concrete.e_cm_gpa * 1000.0))
    # Cracked elastic neutral axis depth x_cr
    ae_as = ae * as_prov_mm2
    x_cr = (-ae_as + math.sqrt((ae_as**2) + 2.0 * b_mm * ae_as * d_mm)) / b_mm
    i_cr = (b_mm * (x_cr**3)) / 3.0 + ae_as * ((d_mm - x_cr) ** 2)
    sigma_s = ae * (m_qp_knm * 1e6) * (d_mm - x_cr) / i_cr if m_qp_knm > 0 else 0.0

    h_c_ef = min(2.5 * (h_mm - d_mm), (h_mm - x_cr) / 3.0, 0.5 * h_mm)
    rho_p_eff = as_prov_mm2 / (b_mm * h_c_ef)

    eps_diff = max(
        (sigma_s - kt * (concrete.f_ctm_mpa / rho_p_eff) * (1.0 + ae * rho_p_eff)) / rebar.e_s_mpa,
        0.6 * (sigma_s / rebar.e_s_mpa),
    )
    sr_max = 3.4 * cover_c_mm + (0.8 * 0.5 * 0.425 * bar_dia_mm) / rho_p_eff
    w_k_mm = sr_max * eps_diff
    utilization = w_k_mm / w_max_mm if w_max_mm > 0 else float("inf")

    steps = (
        CalcStep("Cracked neutral axis", "x_cr", "Elastic cracked section", x_cr, "mm", "§7.3.4"),
        CalcStep(
            "Quasi-permanent rebar stress",
            "sigma_s",
            "alpha_e * M_qp * (d - x_cr) / I_cr",
            sigma_s,
            "MPa",
            "§7.3.4",
        ),
        CalcStep(
            "Effective tension ratio",
            "rho_p,eff",
            "A_s / (b * h_c,ef)",
            rho_p_eff,
            "-",
            "Eq. (7.10)",
        ),
        CalcStep(
            "Mean strain difference", "eps_sm-eps_cm", "Eq. (7.9)", eps_diff, "-", "Eq. (7.9)"
        ),
        CalcStep(
            "Max crack spacing", "s_r,max", "3.4*c + 0.17*phi/rho_p,eff", sr_max, "mm", "Eq. (7.11)"
        ),
        CalcStep(
            "Characteristic crack width",
            "w_k",
            "s_r,max * (eps_sm - eps_cm)",
            w_k_mm,
            "mm",
            "Eq. (7.8)",
            substitution=f"{sr_max:.1f} * {eps_diff:.6f}",
        ),
    )

    return CheckResult(
        name=f"RC Beam Crack Width Check (w_max = {w_max_mm:.2f} mm)",
        standard="EN 1992-1-1",
        clause="§7.3.4 Eq. (7.8–7.11)",
        demand=w_k_mm,
        capacity=w_max_mm,
        unit="mm",
        passed=w_k_mm <= w_max_mm,
        utilization=utilization,
        national_annex="EN (Exposure XC2/XC3/XC4)",
        steps=steps,
    )


def design_steel_beam_from_loads(
    span_m: float,
    g_knm: float,
    q_knm: float,
    *,
    category: str = "A",
    section: str = "AUTO:IPE",
    grade: str = "S355",
    unbraced_ltb: bool = False,
    deflection_limit_tot: float = 250.0,
    deflection_limit_var: float = 360.0,
    na: NationalAnnex = EN_RECOMMENDED,
) -> ReportBuilder:
    """End-to-end simply supported steel beam solver: EN 1990 combos -> ULS + SLS -> auto-sizing."""
    if span_m <= 0 or g_knm < 0 or q_knm < 0:
        raise ValueError("Require span_m > 0 and g_knm, q_knm >= 0.")

    perm = [Action("G", g_knm, kind="G")]
    var = [Action("Q", q_knm, kind="Q", category=category)] if q_knm > 0 else []
    w_uls = generate_uls_combinations(perm, var, na=na).governing.value
    w_sls_tot = generate_sls_combinations(perm, var, sls_type="characteristic").governing.value

    m_ed = w_uls * (span_m**2) / 8.0
    v_ed = w_uls * span_m / 2.0
    steel = SteelGrade.from_name(grade)

    def _eval(sec: ISection) -> list[CheckResult]:
        chks = [check_steel_beam_bending_shear(sec, steel, m_ed, v_ed, na=na)]
        if unbraced_ltb:
            chks.append(check_steel_beam_ltb(sec, steel, m_ed, span_m * 1000.0, c1=1.13, na=na))
        chks.append(
            check_steel_beam_deflection(
                sec, span_m, w_sls_tot, limit_ratio=deflection_limit_tot, label_suffix="Total SLS"
            )
        )
        if q_knm > 0:
            chks.append(
                check_steel_beam_deflection(
                    sec, span_m, q_knm, limit_ratio=deflection_limit_var, label_suffix="Variable Q"
                )
            )
        return chks

    if section.upper().startswith("AUTO"):
        parts = section.upper().split(":")
        series: Literal["IPE", "HEA", "HEB", "ALL"] = (
            parts[1] if len(parts) > 1 and parts[1] in ("IPE", "HEA", "HEB", "ALL") else "IPE"  # type: ignore[assignment]
        )
        chosen_checks: list[CheckResult] | None = None
        chosen_sec: ISection | None = None
        for cand in list_sections(series):
            try:
                res_list = _eval(cand)
            except ValueError:
                continue
            if all(r.passed for r in res_list):
                chosen_sec = cand
                chosen_checks = res_list
                break
        if chosen_checks is None or chosen_sec is None:
            raise ValueError(f"No '{series}' profile satisfies both ULS and SLS for L={span_m}m.")
    else:
        chosen_sec = get_section(section)
        chosen_checks = _eval(chosen_sec)

    rep = ReportBuilder(
        title=f"Steel Beam ULS + SLS Design ({chosen_sec.name}, L={span_m:.2f}m)",
        project=(
            f"w_ULS={w_uls:.2f} kN/m, w_SLS={w_sls_tot:.2f} kN/m "
            f"({chosen_sec.mass_kg_per_m:.1f} kg/m)"
        ),
    )
    for c in chosen_checks:
        rep.add(c)
    return rep
