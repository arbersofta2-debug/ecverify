"""EN 1997-1: Geotechnical Design — Shallow Foundation Bearing Resistance (Annex D)."""

from __future__ import annotations

import math

from ecverify.core import EN_RECOMMENDED, CalcStep, CheckResult, NationalAnnex


def check_shallow_foundation_bearing(
    v_ed_kn: float,
    b_m: float,
    l_m: float,
    *,
    phi_deg: float = 30.0,
    c_kpa: float = 0.0,
    gamma_knm3: float = 18.0,
    embedment_d_m: float = 1.0,
    e_b_m: float = 0.0,
    e_l_m: float = 0.0,
    undrained_cu_kpa: float | None = None,
    na: NationalAnnex = EN_RECOMMENDED,
) -> CheckResult:
    """Verify shallow foundation bearing resistance per EN 1997-1 Annex D (drained or undrained)."""
    if v_ed_kn < 0 or b_m <= 0 or l_m <= 0 or embedment_d_m < 0:
        raise ValueError("v_ed_kn, embedment_d_m must be >= 0 and b_m, l_m must be > 0.")

    b_eff = b_m - 2.0 * abs(e_b_m)
    l_eff = l_m - 2.0 * abs(e_l_m)
    if b_eff <= 0 or l_eff <= 0:
        raise ValueError("Effective foundation dimensions B' and L' must be > 0.")

    b_prime, l_prime = min(b_eff, l_eff), max(b_eff, l_eff)
    area_eff = b_prime * l_prime
    q_surcharge = gamma_knm3 * embedment_d_m

    if undrained_cu_kpa is not None:
        if undrained_cu_kpa <= 0:
            raise ValueError("undrained_cu_kpa must be > 0.")
        s_c = 1.0 + 0.2 * (b_prime / l_prime)
        r_ult_kpa = (math.pi + 2.0) * undrained_cu_kpa * s_c + q_surcharge
        r_d_kn = (area_eff * r_ult_kpa) / na.gamma_rv
        steps: tuple[CalcStep, ...] = (
            CalcStep("Effective area", "A'", "B' * L'", area_eff, "m^2", "Annex D.1"),
            CalcStep("Overburden pressure", "q", "gamma * D", q_surcharge, "kPa", "Annex D.3"),
            CalcStep("Shape factor", "s_c", "1 + 0.2 * (B'/L')", s_c, "-", "Annex D.3"),
            CalcStep(
                "Ultimate bearing", "r_u", "(pi + 2) * c_u * s_c + q", r_ult_kpa, "kPa", "Eq. (D.1)"
            ),
            CalcStep("Design resistance", "R_d", "A' * r_u / gamma_R,v", r_d_kn, "kN", "§6.5.2.1"),
        )
        clause = "Annex D.3 Eq. (D.1)"
        mode = "Undrained"
    else:
        if not (0.0 < phi_deg < 50.0):
            raise ValueError("Drained friction angle phi_deg must be in (0, 50) degrees.")
        phi_rad = math.radians(phi_deg)
        n_q = math.exp(math.pi * math.tan(phi_rad)) * (math.tan(math.pi / 4.0 + phi_rad / 2.0) ** 2)
        n_c = (n_q - 1.0) / math.tan(phi_rad)
        n_gamma = 2.0 * (n_q - 1.0) * math.tan(phi_rad)

        ratio = b_prime / l_prime
        s_q = 1.0 + ratio * math.sin(phi_rad)
        s_gamma = 1.0 - 0.3 * ratio
        s_c = (s_q * n_q - 1.0) / (n_q - 1.0)

        r_ult_kpa = (
            c_kpa * n_c * s_c
            + q_surcharge * n_q * s_q
            + 0.5 * gamma_knm3 * b_prime * n_gamma * s_gamma
        )
        r_d_kn = (area_eff * r_ult_kpa) / na.gamma_rv
        steps = (
            CalcStep("Effective area", "A'", "B' * L'", area_eff, "m^2", "Annex D.1"),
            CalcStep(
                "Bearing factor N_q",
                "N_q",
                "exp(pi*tan(phi'))*tan^2(45+phi'/2)",
                n_q,
                "-",
                "Annex D.4",
            ),
            CalcStep("Bearing factor N_c", "N_c", "(N_q - 1) * cot(phi')", n_c, "-", "Annex D.4"),
            CalcStep(
                "Bearing factor N_gamma",
                "N_gamma",
                "2 * (N_q - 1) * tan(phi')",
                n_gamma,
                "-",
                "Annex D.4",
            ),
            CalcStep("Shape factor s_q", "s_q", "1 + (B'/L')*sin(phi')", s_q, "-", "Annex D.4"),
            CalcStep(
                "Ultimate bearing",
                "r_u",
                "c'*Nc*sc + q'*Nq*sq + 0.5*g'*B'*Ng*sg",
                r_ult_kpa,
                "kPa",
                "Eq. (D.2)",
            ),
            CalcStep("Design resistance", "R_d", "A' * r_u / gamma_R,v", r_d_kn, "kN", "§6.5.2.1"),
        )
        clause = "Annex D.4 Eq. (D.2)"
        mode = "Drained"

    utilization = v_ed_kn / r_d_kn if r_d_kn > 0 else float("inf")
    passed = v_ed_kn <= r_d_kn

    return CheckResult(
        name=f"Shallow Foundation Bearing ({mode}, {b_m:.2f}m x {l_m:.2f}m)",
        standard="EN 1997-1",
        clause=clause,
        demand=v_ed_kn,
        capacity=r_d_kn,
        unit="kN",
        passed=passed,
        utilization=utilization,
        national_annex=f"{na.code} ({na.name})",
        steps=steps,
        notes=(f"Partial bearing resistance factor gamma_R,v = {na.gamma_rv:.2f} (DA2).",),
    )
