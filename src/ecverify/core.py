"""Core data structures, National Annex presets, and auditable calculation traces."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class NationalAnnex:
    """Nationally Determined Parameters (NDPs) across Eurocodes.

    All defaults correspond to EN recommended values.
    """

    code: str = "EN"
    name: str = "EN Recommended Values"
    # EN 1990 partial factors (Table A1.2(B))
    gamma_g_sup: float = 1.35
    gamma_g_inf: float = 1.00
    gamma_q: float = 1.50
    xi: float = 0.85
    # EN 1992-1-1 partial factors & coefficients
    gamma_c: float = 1.50
    gamma_s: float = 1.15
    alpha_cc: float = 1.00
    alpha_ct: float = 1.00
    # EN 1993-1-1 partial factors
    gamma_m0: float = 1.00
    gamma_m1: float = 1.00
    gamma_m2: float = 1.25
    # EN 1997-1 partial bearing resistance factor (DA2 Table A.5)
    gamma_rv: float = 1.40


EN_RECOMMENDED = NationalAnnex(
    code="EN",
    name="EN Recommended Values",
    alpha_cc=1.00,
)

UK_NA = NationalAnnex(
    code="UK",
    name="UK National Annex (BS EN)",
    alpha_cc=0.85,
    xi=0.925,
)

DE_NA = NationalAnnex(
    code="DE",
    name="German National Annex (DIN EN)",
    alpha_cc=0.85,
    gamma_m1=1.10,
)

FR_NA = NationalAnnex(
    code="FR",
    name="French National Annex (NF EN)",
    alpha_cc=1.00,
)

IT_NA = NationalAnnex(
    code="IT",
    name="Italian National Annex (UNI EN / NTC)",
    alpha_cc=0.85,
    gamma_m0=1.05,
    gamma_m1=1.05,
)

NATIONAL_ANNEXES: dict[str, NationalAnnex] = {
    "EN": EN_RECOMMENDED,
    "UK": UK_NA,
    "DE": DE_NA,
    "FR": FR_NA,
    "IT": IT_NA,
}


def get_national_annex(code: str) -> NationalAnnex:
    """Resolve a National Annex preset by ISO-style code (e.g. 'EN', 'UK', 'DE')."""
    key = code.strip().upper()
    if key not in NATIONAL_ANNEXES:
        supported = ", ".join(sorted(NATIONAL_ANNEXES))
        raise ValueError(f"Unknown National Annex '{code}'. Supported: {supported}")
    return NATIONAL_ANNEXES[key]


@dataclass(frozen=True)
class CalcStep:
    """Single auditable calculation step with Eurocode clause citation."""

    label: str
    symbol: str
    formula: str
    value: float
    unit: str
    clause: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "symbol": self.symbol,
            "formula": self.formula,
            "value": round(self.value, 6),
            "unit": self.unit,
            "clause": self.clause,
        }


@dataclass(frozen=True)
class CheckResult:
    """Structured result of a Eurocode verification check."""

    name: str
    standard: str
    clause: str
    demand: float
    capacity: float
    unit: str
    passed: bool
    utilization: float
    national_annex: str
    steps: tuple[CalcStep, ...] = field(default_factory=tuple)
    notes: tuple[str, ...] = field(default_factory=tuple)
    svg_diagram: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "standard": self.standard,
            "clause": self.clause,
            "national_annex": self.national_annex,
            "demand": round(self.demand, 6),
            "capacity": round(self.capacity, 6),
            "unit": self.unit,
            "utilization": round(self.utilization, 6),
            "passed": self.passed,
            "steps": [step.to_dict() for step in self.steps],
            "notes": list(self.notes),
        }

    def to_markdown(self) -> str:
        status = "PASS" if self.passed else "FAIL"
        lines = [
            f"### {self.name} — **{status}** ({self.utilization * 100:.1f}%)",
            "",
            f"- **Standard:** {self.standard} ({self.clause})",
            f"- **National Annex:** {self.national_annex}",
            f"- **Demand:** `{self.demand:.3f} {self.unit}`",
            f"- **Capacity:** `{self.capacity:.3f} {self.unit}`",
            f"- **Utilization:** `{self.utilization:.4f}`",
            "",
            "| Step | Symbol | Formula | Value | Unit | Clause |",
            "| :--- | :--- | :--- | ---: | :--- | :--- |",
        ]
        for step in self.steps:
            lines.append(
                f"| {step.label} | `{step.symbol}` | `{step.formula}` | "
                f"{step.value:.4g} | {step.unit} | {step.clause} |"
            )
        if self.notes:
            lines.append("")
            lines.append("**Notes:**")
            for note in self.notes:
                lines.append(f"- {note}")
        return "\n".join(lines)
