"""1st-Gen (EN 1992-1-1:2004) vs. 2nd-Gen (EN 1992-1-1:2023) Eurocode Shear Comparator."""

from __future__ import annotations

import html
import math
from dataclasses import dataclass

from ecverify.core import EN_RECOMMENDED, CalcStep, CheckResult, NationalAnnex
from ecverify.en1992 import Concrete, check_rc_beam_shear


def check_rc_beam_shear_ec2_2023(
    v_ed_kn: float,
    b_w_mm: float,
    d_mm: float,
    as_l_mm2: float,
    concrete: Concrete,
    *,
    d_lower_mm: float = 16.0,
    f_yd_mpa: float = 434.78,
    gamma_v: float = 1.40,
) -> CheckResult:
    """Verify shear without stirrups per 2nd-Gen EN 1992-1-1:2023 §8.2.2 Eq. (8.27/8.28)."""
    if v_ed_kn < 0 or b_w_mm <= 0 or d_mm <= 0 or as_l_mm2 < 0 or d_lower_mm <= 0 or gamma_v <= 0:
        raise ValueError("Invalid parameters for EN 1992-1-1:2023 §8.2.2 shear check.")

    # Shear-zone roughness parameter d_dg (§8.2.1(4) for f_ck <= 60 MPa)
    d_dg_mm = min(16.0 + d_lower_mm, 40.0)
    rho_l = max(as_l_mm2 / (b_w_mm * d_mm), 1e-6)

    tau_rd_c = (0.66 / gamma_v) * (
        (100.0 * rho_l * concrete.f_ck_mpa * (d_dg_mm / d_mm)) ** (1.0 / 3.0)
    )
    tau_rd_c_min = (11.0 / gamma_v) * math.sqrt((concrete.f_ck_mpa / f_yd_mpa) * (d_dg_mm / d_mm))
    tau_gov = max(tau_rd_c, tau_rd_c_min)

    v_rd_c_kn = (tau_gov * b_w_mm * d_mm) / 1e3
    utilization = v_ed_kn / v_rd_c_kn if v_rd_c_kn > 0 else float("inf")

    steps = (
        CalcStep(
            "Roughness parameter",
            "d_dg",
            "min(16 + D_lower, 40 mm)",
            d_dg_mm,
            "mm",
            "§8.2.1(4)",
            substitution=f"min(16 + {d_lower_mm:.0f}, 40)",
        ),
        CalcStep("Reinforcement ratio", "rho_l", "A_sl / (b_w * d)", rho_l, "-", "§8.2.2"),
        CalcStep(
            "Shear stress resistance",
            "tau_Rd,c",
            "(0.66/gamma_V)*(100*rho_l*f_ck*d_dg/d)^(1/3)",
            tau_rd_c,
            "MPa",
            "Eq. (8.27)",
        ),
        CalcStep(
            "Minimum shear stress",
            "tau_Rd,c,min",
            "(11/gamma_V)*sqrt((f_ck/f_yd)*(d_dg/d))",
            tau_rd_c_min,
            "MPa",
            "Eq. (8.28)",
        ),
        CalcStep(
            "Design shear capacity",
            "V_Rd,c",
            "max(tau_Rd,c, tau_min)*b_w*d",
            v_rd_c_kn,
            "kN",
            "§8.2.2",
        ),
    )

    return CheckResult(
        name="RC Beam Shear Resistance — 2nd-Gen Eurocode 2 (2023)",
        standard="EN 1992-1-1:2023",
        clause="§8.2.2 Eq. (8.27/8.28)",
        demand=v_ed_kn,
        capacity=v_rd_c_kn,
        unit="kN",
        passed=v_ed_kn <= v_rd_c_kn,
        utilization=utilization,
        national_annex=f"FprEN 2023 (gamma_V={gamma_v:.2f}, D_lower={d_lower_mm:.0f}mm)",
        steps=steps,
        notes=(
            "Closed-form Critical Shear Crack Theory (CSCT) model introduced in EN 1992-1-1:2023.",
        ),
    )


@dataclass(frozen=True)
class GenerationComparison:
    """Side-by-side comparison between 1st-Gen (2004) and 2nd-Gen (2023) Eurocode checks."""

    gen1_2004: CheckResult
    gen2_2023: CheckResult
    capacity_delta_kn: float
    capacity_delta_percent: float

    def to_markdown(self) -> str:
        sign = "+" if self.capacity_delta_percent >= 0 else ""
        g1_s = "PASS" if self.gen1_2004.passed else "FAIL"
        g2_s = "PASS" if self.gen2_2023.passed else "FAIL"
        return "\n".join(
            [
                "### Eurocode Generation Comparison (EN 1992-1-1:2004 vs. EN 1992-1-1:2023)",
                "",
                "| Metric | 1st-Gen (`EN 1992-1-1:2004`) | 2nd-Gen (`EN 1992-1-1:2023`) | Change |",
                "| :--- | :---: | :---: | :---: |",
                f"| Clause | `{self.gen1_2004.clause}` | `{self.gen2_2023.clause}` | Reorganized |",
                (
                    f"| Capacity `V_Rd,c` | `{self.gen1_2004.capacity:.2f} kN` | "
                    f"`{self.gen2_2023.capacity:.2f} kN` | "
                    f"`{sign}{self.capacity_delta_percent:.1f}%` |"
                ),
                (
                    f"| Utilization | `{self.gen1_2004.utilization * 100:.1f}%` | "
                    f"`{self.gen2_2023.utilization * 100:.1f}%` | - |"
                ),
                f"| Status | **{g1_s}** | **{g2_s}** | - |",
            ]
        )

    def _repr_html_(self) -> str:
        esc = html.escape
        sign = "+" if self.capacity_delta_percent >= 0 else ""
        unit = esc(self.gen1_2004.unit)
        return (
            "<div style='font-family:system-ui,sans-serif;border:1px solid #cbd5e1;"
            "border-radius:8px;padding:12px 16px;background:#fff;max-width:820px'>"
            "<strong>Eurocode Generation Migration: EN 1992-1-1:2004 vs. EN 1992-1-1:2023</strong>"
            f"<p style='font-size:13px;color:#475569;margin:4px 0 8px'>Capacity shift: "
            f"<b>{sign}{self.capacity_delta_percent:.1f}% "
            f"({sign}{self.capacity_delta_kn:.2f} {unit})</b></p>"
            f"{self.gen1_2004._repr_html_()}{self.gen2_2023._repr_html_()}</div>"
        )


def compare_ec2_shear_generations(
    v_ed_kn: float,
    b_w_mm: float,
    d_mm: float,
    as_l_mm2: float,
    concrete: Concrete,
    *,
    d_lower_mm: float = 16.0,
    gamma_v_2023: float = 1.40,
    na_2004: NationalAnnex = EN_RECOMMENDED,
) -> GenerationComparison:
    """Compare 1st-Gen EN 1992-1-1:2004 (§6.2.2) vs. 2nd-Gen EN 1992-1-1:2023 (§8.2.2) shear."""
    g1 = check_rc_beam_shear(v_ed_kn, b_w_mm, d_mm, as_l_mm2, concrete, na=na_2004)
    g2 = check_rc_beam_shear_ec2_2023(
        v_ed_kn, b_w_mm, d_mm, as_l_mm2, concrete, d_lower_mm=d_lower_mm, gamma_v=gamma_v_2023
    )
    delta_kn = g2.capacity - g1.capacity
    delta_pct = (delta_kn / g1.capacity * 100.0) if g1.capacity > 0 else 0.0
    return GenerationComparison(
        gen1_2004=g1,
        gen2_2023=g2,
        capacity_delta_kn=delta_kn,
        capacity_delta_percent=delta_pct,
    )
