"""EN 1998-1: Design of Structures for Earthquake Resistance — Response Spectra."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

# EN 1998-1 Table 3.2 (Type 1) & Table 3.3 (Type 2): (S, T_B, T_C, T_D)
SPECTRUM_PARAMS: dict[int, dict[str, tuple[float, float, float, float]]] = {
    1: {
        "A": (1.00, 0.15, 0.40, 2.00),
        "B": (1.20, 0.15, 0.50, 2.00),
        "C": (1.15, 0.20, 0.60, 2.00),
        "D": (1.35, 0.20, 0.80, 2.00),
        "E": (1.40, 0.15, 0.50, 2.00),
    },
    2: {
        "A": (1.00, 0.05, 0.25, 1.20),
        "B": (1.35, 0.05, 0.25, 1.20),
        "C": (1.50, 0.10, 0.25, 1.20),
        "D": (1.80, 0.10, 0.30, 1.20),
        "E": (1.60, 0.05, 0.25, 1.20),
    },
}


@dataclass(frozen=True)
class SpectrumPoint:
    """Evaluated EN 1998-1 horizontal elastic/design spectrum ordinate."""

    t_s: float
    a_g_ms2: float
    ground_type: str
    spectrum_type: int
    s_factor: float
    t_b_s: float
    t_c_s: float
    t_d_s: float
    eta: float
    se_ms2: float
    sd_ms2: float | None
    branch: str


def elastic_response_spectrum(
    t_s: float,
    a_gr_ms2: float,
    *,
    ground_type: Literal["A", "B", "C", "D", "E"] = "C",
    spectrum_type: Literal[1, 2] = 1,
    importance_factor: float = 1.0,
    damping_percent: float = 5.0,
    behavior_factor_q: float | None = None,
    beta: float = 0.2,
) -> SpectrumPoint:
    """Evaluate horizontal elastic S_e(T) and optional design S_d(T) spectrum (EN 1998-1 §3.2.2)."""
    if t_s < 0 or a_gr_ms2 < 0 or importance_factor <= 0:
        raise ValueError("t_s, a_gr_ms2 must be >= 0 and importance_factor must be > 0.")
    gt = ground_type.strip().upper()
    if spectrum_type not in SPECTRUM_PARAMS or gt not in SPECTRUM_PARAMS[spectrum_type]:
        raise ValueError(f"Unsupported spectrum_type={spectrum_type}, ground_type='{ground_type}'.")

    s_fac, t_b, t_c, t_d = SPECTRUM_PARAMS[spectrum_type][gt]
    a_g = a_gr_ms2 * importance_factor
    eta = max(math.sqrt(10.0 / (5.0 + damping_percent)), 0.55)

    # Elastic spectrum S_e(T) — Eq. (3.2) to (3.5)
    if t_s < t_b:
        se = a_g * s_fac * (1.0 + (t_s / t_b) * (eta * 2.5 - 1.0))
        branch = "0 <= T < T_B (Eq. 3.2)"
    elif t_s <= t_c:
        se = a_g * s_fac * eta * 2.5
        branch = "T_B <= T <= T_C (Eq. 3.3)"
    elif t_s <= t_d:
        se = a_g * s_fac * eta * 2.5 * (t_c / t_s)
        branch = "T_C < T <= T_D (Eq. 3.4)"
    else:
        se = a_g * s_fac * eta * 2.5 * (t_c * t_d / (t_s**2))
        branch = "T > T_D (Eq. 3.5)"

    # Optional design spectrum S_d(T) — §3.2.2.5 Eq. (3.13) to (3.16)
    sd: float | None = None
    if behavior_factor_q is not None:
        if behavior_factor_q < 1.0:
            raise ValueError("behavior_factor_q must be >= 1.0.")
        q = behavior_factor_q
        if t_s < t_b:
            sd = a_g * s_fac * ((2.0 / 3.0) + (t_s / t_b) * ((2.5 / q) - (2.0 / 3.0)))
        elif t_s <= t_c:
            sd = a_g * s_fac * (2.5 / q)
        elif t_s <= t_d:
            sd = max(a_g * s_fac * (2.5 / q) * (t_c / t_s), beta * a_g)
        else:
            sd = max(a_g * s_fac * (2.5 / q) * (t_c * t_d / (t_s**2)), beta * a_g)

    return SpectrumPoint(
        t_s=t_s,
        a_g_ms2=a_g,
        ground_type=gt,
        spectrum_type=spectrum_type,
        s_factor=s_fac,
        t_b_s=t_b,
        t_c_s=t_c,
        t_d_s=t_d,
        eta=eta,
        se_ms2=se,
        sd_ms2=sd,
        branch=branch,
    )
