"""Regression coverage for the standalone calculation-report footer."""

from pathlib import Path

from ecverify import __version__
from ecverify.report import ReportBuilder

REPO = "https://github.com/arbersofta2-debug/ecverify"


def test_html_report_footer_links_and_runtime_version(tmp_path: Path) -> None:
    report = ReportBuilder(title="Local <example>")
    output = report.save_html(tmp_path / "report.html").read_text(encoding="utf-8")

    assert "Local &lt;example&gt;" in output
    assert output.count("<footer class='report-footer'>") == 1
    assert output.index("Detailed Calculations") < output.index("<footer")
    assert f"Generated with ecverify v{__version__}" in output
    assert f"href='{REPO}/blob/main/LICENSE'>MIT License</a>" in output
    assert f"href='{REPO}'>Star on GitHub</a>" in output
    assert (
        f"href='{REPO}/issues/new?template=eurocode_clause.yml'>"
        "Report a clause discrepancy</a>"
    ) in output
    assert output.endswith("</footer></body></html>")


def test_footer_is_limited_to_full_html_report() -> None:
    report = ReportBuilder()
    for output in (report.to_markdown(), report.to_latex(), report._repr_html_()):
        assert "Generated with ecverify" not in output