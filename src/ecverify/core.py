"""Core data structures, National Annex presets, and auditable calculation traces."""

from __future__ import annotations

import html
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
    substitution: str = ""

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "label": self.label,
            "symbol": self.symbol,
            "formula": self.formula,
            "value": round(self.value, 6),
            "unit": self.unit,
            "clause": self.clause,
        }
        if self.substitution:
            payload["substitution"] = self.substitution
        return payload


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
            eq_txt = (
                f"`{step.formula}` = `{step.substitution}`"
                if step.substitution
                else f"`{step.formula}`"
            )
            lines.append(
                f"| {step.label} | `{step.symbol}` | {eq_txt} | "
                f"{step.value:.4g} | {step.unit} | {step.clause} |"
            )
        if self.notes:
            lines.append("")
            lines.append("**Notes:**")
            for note in self.notes:
                lines.append(f"- {note}")
        return "\n".join(lines)

    def to_latex(self) -> str:
        """Render a LaTeX calculation table suitable for engineering appendices."""
        status = "PASS" if self.passed else "FAIL"
        lines = [
            r"\subsection*{"
            + _latex_escape(self.name)
            + f" --- {status} ({self.utilization * 100:.1f}\\%)"
            + "}",
            r"\noindent\textbf{Standard:} "
            + _latex_escape(f"{self.standard} ({self.clause})")
            + r" \quad \textbf{NA:} "
            + _latex_escape(self.national_annex)
            + r"\\",
            r"\textbf{Demand:} $"
            + f"{self.demand:.3f}"
            + r"\,\text{"
            + _latex_escape(self.unit)
            + r"}$ \quad \textbf{Capacity:} $"
            + f"{self.capacity:.3f}"
            + r"\,\text{"
            + _latex_escape(self.unit)
            + r"}$ \quad \textbf{Utilization:} $"
            + f"{self.utilization:.4f}"
            + r"$",
            r"\begin{center}",
            r"\begin{tabular}{lllrll}",
            r"\hline",
            (
                r"\textbf{Step} & \textbf{Symbol} & \textbf{Expression} & "
                r"\textbf{Value} & \textbf{Unit} & \textbf{Clause} \\"
            ),
            r"\hline",
        ]
        for s in self.steps:
            expr = f"{s.formula} = {s.substitution}" if s.substitution else s.formula
            lines.append(
                f"{_latex_escape(s.label)} & \\texttt{{{_latex_escape(s.symbol)}}} & "
                f"\\texttt{{{_latex_escape(expr)}}} & {s.value:.4g} & "
                f"{_latex_escape(s.unit)} & {_latex_escape(s.clause)} \\\\"
            )
        lines.extend([r"\hline", r"\end{tabular}", r"\end{center}"])
        if self.notes:
            lines.append(r"\begin{itemize}")
            for note in self.notes:
                lines.append(r"  \item " + _latex_escape(note))
            lines.append(r"\end{itemize}")
        return "\n".join(lines)

    def _repr_html_(self) -> str:
        """Rich inline display for Jupyter Notebooks, VS Code Interactive, and Colab."""
        esc = html.escape
        bg = "#dcfce7" if self.passed else "#fee2e2"
        fg = "#166534" if self.passed else "#991b1b"
        bar = "#16a34a" if self.passed else "#dc2626"
        status = "PASS" if self.passed else "FAIL"
        pct = min(self.utilization * 100.0, 100.0)
        td = "padding:4px 8px;border-bottom:1px solid #e5e7eb"
        rows = "".join(
            f"<tr><td style='{td}'>{esc(s.label)}</td>"
            f"<td style='{td}'><code>{esc(s.symbol)}</code></td>"
            f"<td style='{td}'><code>"
            f"{esc(s.formula + (' = ' + s.substitution if s.substitution else ''))}</code></td>"
            f"<td style='{td};text-align:right'>{s.value:.4g}</td>"
            f"<td style='{td}'>{esc(s.unit)}</td>"
            f"<td style='{td}'>{esc(s.clause)}</td></tr>"
            for s in self.steps
        )
        svg_block = (
            f"<div style='margin-top:10px;text-align:center'>{self.svg_diagram}</div>"
            if self.svg_diagram
            else ""
        )
        return (
            "<div style='font-family:system-ui,sans-serif;border:1px solid #e5e7eb;"
            "border-radius:8px;padding:12px 16px;margin:8px 0;background:#fff;"
            "color:#111827;max-width:860px'>"
            "<div style='display:flex;justify-content:space-between;align-items:center'>"
            f"<strong>{esc(self.name)}</strong>"
            f"<span style='background:{bg};color:{fg};padding:2px 10px;border-radius:999px;"
            f"font-size:12px;font-weight:700'>{status} ({self.utilization * 100:.1f}%)</span></div>"
            f"<div style='font-size:12.5px;color:#4b5563;margin:4px 0 8px'>"
            f"{esc(self.standard)} ({esc(self.clause)}) · "
            f"NA: {esc(self.national_annex)} · Demand: <b>{self.demand:.3f} {esc(self.unit)}</b> · "
            f"Capacity: <b>{self.capacity:.3f} {esc(self.unit)}</b></div>"
            "<div style='height:7px;background:#e5e7eb;border-radius:4px;"
            "overflow:hidden;margin-bottom:8px'>"
            f"<div style='width:{pct:.1f}%;height:100%;background:{bar}'></div></div>"
            "<table style='width:100%;border-collapse:collapse;font-size:12.5px'>"
            "<thead><tr style='background:#f3f4f6'>"
            "<th style='padding:4px 8px;text-align:left'>Step</th>"
            "<th style='padding:4px 8px;text-align:left'>Symbol</th>"
            "<th style='padding:4px 8px;text-align:left'>Formula</th>"
            "<th style='padding:4px 8px;text-align:right'>Value</th>"
            "<th style='padding:4px 8px;text-align:left'>Unit</th>"
            "<th style='padding:4px 8px;text-align:left'>Clause</th></tr></thead>"
            f"<tbody>{rows}</tbody></table>{svg_block}</div>"
        )


def _latex_escape(text: str) -> str:
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\^{}",
        "§": r"\S{}",
    }
    return "".join(replacements.get(ch, ch) for ch in text)
