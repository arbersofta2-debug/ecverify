"""Multi-check Markdown and print-ready HTML engineering calculation reports."""

from __future__ import annotations

import html
from dataclasses import dataclass, field
from pathlib import Path

from ecverify.core import CheckResult


@dataclass
class ReportBuilder:
    """Collect multiple Eurocode CheckResults into an auditable calculation sheet."""

    title: str = "Eurocode Structural Verification Report"
    project: str = ""
    engineer: str = ""
    results: list[CheckResult] = field(default_factory=list)

    def add(self, result: CheckResult) -> ReportBuilder:
        """Append a CheckResult and return self for chaining."""
        self.results.append(result)
        return self

    @property
    def all_passed(self) -> bool:
        return all(r.passed for r in self.results)

    def to_markdown(self) -> str:
        """Render an executive summary table plus detailed step-by-step calculations."""
        overall = "PASS" if self.all_passed else "FAIL"
        lines = [f"# {self.title}", ""]
        if self.project:
            lines.append(f"- **Project:** {self.project}")
        if self.engineer:
            lines.append(f"- **Engineer:** {self.engineer}")
        lines.append(f"- **Overall Status:** **{overall}** ({len(self.results)} checks)")
        lines.extend(
            [
                "",
                "## Summary",
                "",
                "| # | Check | Standard | Demand | Capacity | Utilization | Status |",
                "| ---: | :--- | :--- | ---: | ---: | ---: | :---: |",
            ]
        )
        for idx, res in enumerate(self.results, start=1):
            status = "PASS" if res.passed else "FAIL"
            lines.append(
                f"| {idx} | {res.name} | {res.standard} ({res.clause}) | "
                f"{res.demand:.2f} {res.unit} | {res.capacity:.2f} {res.unit} | "
                f"{res.utilization * 100:.1f}% | **{status}** |"
            )

        lines.extend(["", "## Detailed Calculations", ""])
        for res in self.results:
            lines.append(res.to_markdown())
            lines.append("")
        return "\n".join(lines).rstrip() + "\n"

    def to_html(self) -> str:
        """Render a self-contained, print-ready HTML5 engineering calculation sheet."""
        # Resolve at render time: package initialization imports ReportBuilder.
        from ecverify import __version__

        esc = html.escape
        repo = "https://github.com/arbersofta2-debug/ecverify"
        overall_cls = "pass" if self.all_passed else "fail"
        overall_txt = "ALL CHECKS PASSED" if self.all_passed else "ACTION REQUIRED (FAIL)"

        summary_rows: list[str] = []
        detail_blocks: list[str] = []

        for idx, res in enumerate(self.results, start=1):
            cls = "pass" if res.passed else "fail"
            status = "PASS" if res.passed else "FAIL"
            pct = min(res.utilization * 100.0, 100.0)
            summary_rows.append(
                f"<tr><td>{idx}</td><td>{esc(res.name)}</td>"
                f"<td>{esc(res.standard)} <small>({esc(res.clause)})</small></td>"
                f"<td class='num'>{res.demand:.2f} {esc(res.unit)}</td>"
                f"<td class='num'>{res.capacity:.2f} {esc(res.unit)}</td>"
                f"<td><div class='bar'>"
                f"<div class='fill {cls}' style='width:{pct:.1f}%'></div></div>"
                f"<span class='pct'>{res.utilization * 100:.1f}%</span></td>"
                f"<td><span class='badge {cls}'>{status}</span></td></tr>"
            )

            step_rows = "".join(
                f"<tr><td>{esc(s.label)}</td><td><code>{esc(s.symbol)}</code></td>"
                f"<td><code>"
                f"{esc(s.formula + (' = ' + s.substitution if s.substitution else ''))}"
                f"</code></td>"
                f"<td class='num'>{s.value:.4g}</td><td>{esc(s.unit)}</td>"
                f"<td>{esc(s.clause)}</td></tr>"
                for s in res.steps
            )
            notes_html = ""
            if res.notes:
                items = "".join(f"<li>{esc(n)}</li>" for n in res.notes)
                notes_html = f"<ul class='notes'>{items}</ul>"
            svg_html = f"<div class='diagram'>{res.svg_diagram}</div>" if res.svg_diagram else ""

            detail_blocks.append(
                f"<section class='card'>"
                f"<h3>{idx}. {esc(res.name)} <span class='badge {cls}'>{status}</span></h3>"
                f"<p class='meta'>{esc(res.standard)} ({esc(res.clause)}) &middot; "
                f"National Annex: {esc(res.national_annex)} &middot; "
                f"Demand: <strong>{res.demand:.3f} {esc(res.unit)}</strong> &middot; "
                f"Capacity: <strong>{res.capacity:.3f} {esc(res.unit)}</strong></p>"
                f"<table><thead><tr><th>Step</th><th>Symbol</th><th>Formula</th>"
                f"<th class='num'>Value</th><th>Unit</th><th>Clause</th></tr></thead>"
                f"<tbody>{step_rows}</tbody></table>{svg_html}{notes_html}</section>"
            )

        meta_parts = []
        if self.project:
            meta_parts.append(f"Project: <strong>{esc(self.project)}</strong>")
        if self.engineer:
            meta_parts.append(f"Engineer: <strong>{esc(self.engineer)}</strong>")
        meta_line = " &middot; ".join(meta_parts)

        return (
            "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
            f"<title>{esc(self.title)}</title>"
            "<style>"
            "body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:980px;"
            "margin:2rem auto;padding:0 1.25rem;color:#111827;line-height:1.45;background:#f9fafb;}"
            "header{display:flex;justify-content:space-between;align-items:center;"
            "border-bottom:2px solid #1f2937;padding-bottom:.75rem;margin-bottom:1.5rem;}"
            "h1{margin:0;font-size:1.5rem;}h2{font-size:1.15rem;margin-top:1.75rem;}"
            ".card{background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:1rem 1.25rem;"
            "margin-bottom:1rem;page-break-inside:avoid;}"
            "table{width:100%;border-collapse:collapse;font-size:.88rem;margin-top:.5rem;}"
            "th,td{padding:.42rem .55rem;border-bottom:1px solid #e5e7eb;text-align:left;}"
            "th{background:#f3f4f6;font-weight:600;}"
            ".num{text-align:right;font-variant-numeric:tabular-nums;}"
            "code{background:#f3f4f6;padding:.1rem .3rem;border-radius:4px;font-size:.84rem;}"
            ".badge{display:inline-block;padding:.15rem .5rem;border-radius:999px;"
            "font-size:.75rem;font-weight:700;}"
            ".badge.pass{background:#dcfce7;color:#166534;}"
            ".badge.fail{background:#fee2e2;color:#991b1b;}"
            ".bar{display:inline-block;width:64px;height:8px;background:#e5e7eb;border-radius:4px;"
            "vertical-align:middle;margin-right:6px;overflow:hidden;}"
            ".fill{height:100%;}.fill.pass{background:#16a34a;}.fill.fail{background:#dc2626;}"
            ".pct{font-size:.82rem;font-variant-numeric:tabular-nums;}"
            ".meta{color:#4b5563;font-size:.88rem;margin:.25rem 0 .6rem;}"
            ".notes{margin:.6rem 0 0;padding-left:1.2rem;color:#374151;font-size:.86rem;}"
            ".diagram{margin-top:.85rem;text-align:center;}"
            ".report-footer{margin-top:1.5rem;padding-top:.65rem;border-top:1px solid #d1d5db;"
            "color:#4b5563;font-size:.8rem;break-inside:avoid;}"
            ".report-footer a{color:#374151;text-decoration:underline;white-space:nowrap;}"
            "@media print{body{background:#fff;margin:0;max-width:none;}.card{box-shadow:none;}}"
            "</style></head><body>"
            f"<header><div><h1>{esc(self.title)}</h1>"
            f"<div class='meta'>{meta_line}</div></div>"
            f"<span class='badge {overall_cls}'>{overall_txt}</span></header>"
            "<h2>Summary</h2><div class='card'><table><thead><tr><th>#</th><th>Check</th>"
            "<th>Standard</th><th class='num'>Demand</th><th class='num'>Capacity</th>"
            "<th>Utilization</th><th>Status</th></tr></thead>"
            f"<tbody>{''.join(summary_rows)}</tbody></table></div>"
            f"<h2>Detailed Calculations</h2>{''.join(detail_blocks)}"
            f"<footer class='report-footer'>Generated with ecverify v{esc(__version__)}"
            f" &middot; <a href='{repo}/blob/main/LICENSE'>MIT License</a>"
            f" &middot; <a href='{repo}'>Star on GitHub</a>"
            f" &middot; <a href='{repo}/issues/new?template=eurocode_clause.yml'>"
            "Report a clause discrepancy</a></footer>"
            "</body></html>"
        )

    def save_html(self, path: str | Path) -> Path:
        out = Path(path)
        out.write_text(self.to_html(), encoding="utf-8")
        return out

    def save_markdown(self, path: str | Path) -> Path:
        out = Path(path)
        out.write_text(self.to_markdown(), encoding="utf-8")
        return out

    def to_latex(self) -> str:
        """Render a complete standalone LaTeX calculation document."""
        body = "\n\n".join(r.to_latex() for r in self.results)
        return (
            "\\documentclass[11pt,a4paper]{article}\n"
            "\\usepackage[margin=2cm]{geometry}\n"
            "\\usepackage{amsmath}\n"
            "\\begin{document}\n"
            f"\\section*{{{self.title}}}\n"
            f"{body}\n"
            "\\end{document}\n"
        )

    def save_latex(self, path: str | Path) -> Path:
        out = Path(path)
        out.write_text(self.to_latex(), encoding="utf-8")
        return out

    def _repr_html_(self) -> str:
        """Inline Jupyter Notebook display of the full multi-check report."""
        return "".join(r._repr_html_() for r in self.results)
