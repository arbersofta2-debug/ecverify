"""EN 1995-1-1: Design of Timber Structures — Solid & Glulam Beam Bending and Shear."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ecverify.core import CalcStep, CheckResult

# (f_m_k, f_v_k, e_0_mean, is_glulam, gamma_m_rec)
TIMBER_CLASSES: dict[str, tuple[float, float, float, bool, float]] = {
    "C16": (16.0, 3.2, 8000.0, False, 1.30),
    "C24": (24.0, 4.0, 11000.0, False, 1.30),
    "C30": (30.0, 4.0, 12000.0, False, 1.30),
    "GL24H": (24.0, 3.5, 11500.0, True, 1.25),
    "GL28H": (28.0, 3.5, 12600.0, True, 1.25),
    "GL32H": (32.0, 3.5, 13700.0, True, 1.25),
}

LoadDuration = Literal["permanent", "long-term", "medium-term", "short-term", "instantaneous"]

K_MOD_TABLE: dict[int, dict[str, float]] = {
    1: {
        "permanent": 0.60,
        "long-term": 0.70,
        "medium-term": 0.80,
        "short-term": 0.90,
        "instantaneous": 1.10,
    },
    2: {
        "permanent": 0.60,
        "long-term": 0.70,
        "medium-term": 0.80,
        "short-term": 0.90,
        "instantaneous": 1.10,
    },
    3: {
        "permanent": 0.50,
        "long-term": 0.55,
        "medium-term": 0.65,
        "short-term": 0.70,
        "instantaneous": 0.90,
    },
}


@dataclass(frozen=True)
class TimberGrade:
    """Solid softwood (EN 338) or homogeneous glulam (EN 14080) strength class."""

    name: str
    f_m_k_mpa: float
    f_v_k_mpa: float
    e_0_mean_mpa: float
    is_glulam: bool
    gamma_m: float

    @classmethod
    def from_class(cls, strength_class: str) -> TimberGrade:
        key = strength_class.strip().upper()
        if key not in TIMBER_CLASSES:
            supported = ", ".join(TIMBER_CLASSES)
            raise ValueError(f"Unknown timber class '{strength_class}'. Supported: {supported}")
        f_m, f_v, e_0, glulam, gamma_m = TIMBER_CLASSES[key]
        return cls(
            name=key,
            f_m_k_mpa=f_m,
            f_v_k_mpa=f_v,
            e_0_mean_mpa=e_0,
            is_glulam=glulam,
            gamma_m=gamma_m,
        )


def check_timber_beam(
    b_mm: float,
    h_mm: float,
    m_ed_knm: float,
    v_ed_kn: float,
    timber: TimberGrade,
    *,
    service_class: Literal[1, 2, 3] = 1,
    load_duration: LoadDuration = "medium-term",
    k_crit: float = 1.0,
    k_cr: float = 0.67,
) -> CheckResult:
    """Verify rectangular timber beam in bending (§6.1.6 / §6.3.3) and shear (§6.1.7)."""
    if b_mm <= 0 or h_mm <= 0 or m_ed_knm < 0 or v_ed_kn < 0:
        raise ValueError("b_mm, h_mm must be > 0 and m_ed_knm, v_ed_kn must be >= 0.")
    if service_class not in K_MOD_TABLE or load_duration not in K_MOD_TABLE[service_class]:
        raise ValueError("Invalid service_class (1..3) or load_duration.")

    k_mod = K_MOD_TABLE[service_class][load_duration]
    if timber.is_glulam:
        k_h = min(float((600.0 / h_mm) ** 0.1), 1.1) if h_mm < 600.0 else 1.0
    else:
        k_h = min(float((150.0 / h_mm) ** 0.2), 1.3) if h_mm < 150.0 else 1.0

    w_y_mm3 = b_mm * (h_mm**2) / 6.0
    sigma_m_d = (m_ed_knm * 1e6) / w_y_mm3
    f_m_d = k_h * k_mod * timber.f_m_k_mpa / timber.gamma_m
    bending_util = sigma_m_d / (k_crit * f_m_d)

    b_eff = k_cr * b_mm
    tau_d = 1.5 * (v_ed_kn * 1e3) / (b_eff * h_mm)
    f_v_d = k_mod * timber.f_v_k_mpa / timber.gamma_m
    shear_util = tau_d / f_v_d

    governing_util = max(bending_util, shear_util)
    passed = (bending_util <= 1.0) and (shear_util <= 1.0)

    steps = (
        CalcStep(
            "Modification factor",
            "k_mod",
            f"Table 3.1 (SC{service_class}, {load_duration})",
            k_mod,
            "-",
            "§3.1.3",
        ),
        CalcStep("Depth factor", "k_h", "§3.2(3) / §3.3(3)", k_h, "-", "§3.2 / §3.3"),
        CalcStep(
            "Design bending stress", "sigma_m,d", "M_Ed / (b*h^2/6)", sigma_m_d, "MPa", "§6.1.6"
        ),
        CalcStep(
            "Design bending strength",
            "k_crit*f_m,d",
            "k_crit * k_h * k_mod * f_m,k / gamma_M",
            k_crit * f_m_d,
            "MPa",
            "Eq. (6.11/6.33)",
        ),
        CalcStep(
            "Design shear stress", "tau_d", "1.5 * V_Ed / (k_cr * b * h)", tau_d, "MPa", "§6.1.7(2)"
        ),
        CalcStep(
            "Design shear strength", "f_v,d", "k_mod * f_v,k / gamma_M", f_v_d, "MPa", "Eq. (6.13)"
        ),
    )

    return CheckResult(
        name=f"Timber Beam Bending & Shear ({timber.name}, {b_mm:.0f}x{h_mm:.0f}mm)",
        standard="EN 1995-1-1",
        clause="§6.1.6 / §6.1.7",
        demand=sigma_m_d,
        capacity=k_crit * f_m_d,
        unit="MPa",
        passed=passed,
        utilization=governing_util,
        national_annex=f"EN (gamma_M={timber.gamma_m:.2f}, k_cr={k_cr:.2f})",
        steps=steps,
        notes=(
            f"Bending utilization = {bending_util * 100:.1f}%, "
            f"Shear utilization = {shear_util * 100:.1f}%.",
        ),
    )
