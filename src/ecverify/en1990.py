"""EN 1990: Basis of Structural Design — Load Combinations (ULS & SLS)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ecverify.core import EN_RECOMMENDED, NationalAnnex

# EN 1990 Table A1.1 recommended values of psi factors for buildings
PSI_FACTORS: dict[str, tuple[float, float, float]] = {
    "A": (0.7, 0.5, 0.3),  # Domestic, residential
    "B": (0.7, 0.5, 0.3),  # Office areas
    "C": (0.7, 0.7, 0.6),  # Congregation areas
    "D": (0.7, 0.7, 0.6),  # Shopping areas
    "E": (1.0, 0.9, 0.8),  # Storage areas
    "F": (0.7, 0.7, 0.6),  # Traffic area, vehicle weight <= 30 kN
    "G": (0.7, 0.5, 0.3),  # Traffic area, 30 kN < vehicle weight <= 160 kN
    "H": (0.0, 0.0, 0.0),  # Roofs
    "snow_low": (0.5, 0.2, 0.0),  # Snow loads (H <= 1000 m)
    "snow_high": (0.7, 0.5, 0.2),  # Snow loads (H > 1000 m)
    "wind": (0.6, 0.2, 0.0),  # Wind loads on buildings
    "thermal": (0.6, 0.5, 0.0),  # Temperature (non-fire)
}


@dataclass(frozen=True)
class Action:
    """Characteristic structural action (permanent G or variable Q)."""

    name: str
    value: float
    kind: Literal["G", "Q"] = "G"
    category: str = "A"
    favorable: bool = False

    @property
    def psi(self) -> tuple[float, float, float]:
        if self.kind == "G":
            return (1.0, 1.0, 1.0)
        if self.category not in PSI_FACTORS:
            supported = ", ".join(sorted(PSI_FACTORS))
            raise ValueError(
                f"Unknown variable action category '{self.category}'. Supported: {supported}"
            )
        return PSI_FACTORS[self.category]


@dataclass(frozen=True)
class CombinationResult:
    """Evaluated load combination value with equation reference."""

    name: str
    equation: str
    value: float
    expression: str


@dataclass(frozen=True)
class CombinationEnvelope:
    """Collection of evaluated combinations and the governing maximum."""

    combinations: tuple[CombinationResult, ...]
    governing: CombinationResult


def generate_uls_combinations(
    permanent: list[Action],
    variable: list[Action] | None = None,
    *,
    method: Literal["6.10", "6.10ab"] = "6.10",
    na: NationalAnnex = EN_RECOMMENDED,
) -> CombinationEnvelope:
    """Generate ULS fundamental load combinations per EN 1990 §6.4.3.2.

    Supports both Eq. (6.10) and the less-conservative Eq. (6.10a)/(6.10b) pair.
    """
    variable_actions = variable or []
    results: list[CombinationResult] = []

    def _perm_sum(apply_xi: bool) -> tuple[float, str]:
        total = 0.0
        parts: list[str] = []
        for g in permanent:
            factor = (
                na.gamma_g_inf
                if g.favorable
                else (na.xi * na.gamma_g_sup if apply_xi else na.gamma_g_sup)
            )
            total += factor * g.value
            parts.append(f"{factor:.3g}*{g.name}")
        return total, " + ".join(parts) if parts else "0"

    if not variable_actions:
        g_val, g_expr = _perm_sum(apply_xi=False)
        res = CombinationResult(
            name="ULS-G-only",
            equation="EN 1990 Eq. (6.10)",
            value=g_val,
            expression=g_expr,
        )
        return CombinationEnvelope(combinations=(res,), governing=res)

    if method == "6.10":
        g_val, g_expr = _perm_sum(apply_xi=False)
        for idx, lead in enumerate(variable_actions):
            total = g_val + (0.0 if lead.favorable else na.gamma_q * lead.value)
            parts = [g_expr]
            if not lead.favorable:
                parts.append(f"{na.gamma_q:.3g}*{lead.name}")
            for j, acc in enumerate(variable_actions):
                if j == idx or acc.favorable:
                    continue
                psi_0 = acc.psi[0]
                total += na.gamma_q * psi_0 * acc.value
                parts.append(f"{na.gamma_q:.3g}*{psi_0:.2g}*{acc.name}")
            results.append(
                CombinationResult(
                    name=f"ULS-6.10 (lead: {lead.name})",
                    equation="EN 1990 Eq. (6.10)",
                    value=total,
                    expression=" + ".join(parts),
                )
            )
    else:
        # Eq. (6.10a): all variable actions multiplied by psi_0
        g_val_a, g_expr_a = _perm_sum(apply_xi=False)
        total_a = g_val_a
        parts_a = [g_expr_a]
        for q in variable_actions:
            if q.favorable:
                continue
            psi_0 = q.psi[0]
            total_a += na.gamma_q * psi_0 * q.value
            parts_a.append(f"{na.gamma_q:.3g}*{psi_0:.2g}*{q.name}")
        results.append(
            CombinationResult(
                name="ULS-6.10a (permanent dominant)",
                equation="EN 1990 Eq. (6.10a)",
                value=total_a,
                expression=" + ".join(parts_a),
            )
        )

        # Eq. (6.10b): reduced permanent actions + each leading variable action
        g_val_b, g_expr_b = _perm_sum(apply_xi=True)
        for idx, lead in enumerate(variable_actions):
            total_b = g_val_b + (0.0 if lead.favorable else na.gamma_q * lead.value)
            parts_b = [g_expr_b]
            if not lead.favorable:
                parts_b.append(f"{na.gamma_q:.3g}*{lead.name}")
            for j, acc in enumerate(variable_actions):
                if j == idx or acc.favorable:
                    continue
                psi_0 = acc.psi[0]
                total_b += na.gamma_q * psi_0 * acc.value
                parts_b.append(f"{na.gamma_q:.3g}*{psi_0:.2g}*{acc.name}")
            results.append(
                CombinationResult(
                    name=f"ULS-6.10b (lead: {lead.name})",
                    equation="EN 1990 Eq. (6.10b)",
                    value=total_b,
                    expression=" + ".join(parts_b),
                )
            )

    governing = max(results, key=lambda r: r.value)
    return CombinationEnvelope(combinations=tuple(results), governing=governing)


def generate_sls_combinations(
    permanent: list[Action],
    variable: list[Action] | None = None,
    *,
    sls_type: Literal["characteristic", "frequent", "quasi-permanent"] = "characteristic",
) -> CombinationEnvelope:
    """Generate SLS combinations per EN 1990 §6.5.3 (Eq. 6.14b, 6.15b, 6.16b)."""
    variable_actions = variable or []
    g_val = sum(g.value for g in permanent)
    g_expr = " + ".join(g.name for g in permanent) if permanent else "0"

    if sls_type == "quasi-permanent" or not variable_actions:
        total = g_val
        parts = [g_expr]
        for q in variable_actions:
            psi_2 = q.psi[2]
            total += psi_2 * q.value
            parts.append(f"{psi_2:.2g}*{q.name}")
        res = CombinationResult(
            name="SLS-Quasi-Permanent",
            equation="EN 1990 Eq. (6.16b)",
            value=total,
            expression=" + ".join(parts),
        )
        return CombinationEnvelope(combinations=(res,), governing=res)

    results: list[CombinationResult] = []
    eq = "EN 1990 Eq. (6.14b)" if sls_type == "characteristic" else "EN 1990 Eq. (6.15b)"
    for idx, lead in enumerate(variable_actions):
        lead_factor = 1.0 if sls_type == "characteristic" else lead.psi[1]
        total = g_val + lead_factor * lead.value
        parts = [g_expr, f"{lead_factor:.2g}*{lead.name}"]
        for j, acc in enumerate(variable_actions):
            if j == idx:
                continue
            acc_factor = acc.psi[0] if sls_type == "characteristic" else acc.psi[2]
            total += acc_factor * acc.value
            parts.append(f"{acc_factor:.2g}*{acc.name}")
        results.append(
            CombinationResult(
                name=f"SLS-{sls_type.capitalize()} (lead: {lead.name})",
                equation=eq,
                value=total,
                expression=" + ".join(parts),
            )
        )

    governing = max(results, key=lambda r: r.value)
    return CombinationEnvelope(combinations=tuple(results), governing=governing)
