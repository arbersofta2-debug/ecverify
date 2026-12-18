"""CLI smoke tests for ecverify."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ecverify.cli import main

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_cli_rc_beam_json(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "rc-beam",
            "--m-ed",
            "180",
            "--b",
            "300",
            "--d",
            "450",
            "--as-prov",
            "1256.6",
            "--concrete",
            "C30/37",
            "--rebar",
            "B500B",
            "--na",
            "UK",
            "--format",
            "json",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["passed"] is True
    assert payload["standard"] == "EN 1992-1-1"


def test_cli_steel_beam_markdown(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "steel-beam",
            "--section",
            "IPE 300",
            "--grade",
            "S355",
            "--m-ed",
            "165",
            "--v-ed",
            "120",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "PASS" in out
    assert "EN 1993-1-1" in out


def test_cli_spectrum_json(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "spectrum",
            "--t",
            "0.4",
            "--agr",
            "2.45",
            "--ground",
            "C",
            "--type",
            "1",
            "--format",
            "json",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["se_ms2"] == pytest.approx(2.45 * 1.15 * 2.5, rel=1e-6)


def test_cli_batch_and_schema(
    capsys: pytest.CaptureFixture[str], tmp_path: pytest.TempPathFactory
) -> None:
    assert main(["schema"]) == 0
    schema = json.loads(capsys.readouterr().out)
    assert "checks" in schema["properties"]

    html_out = tmp_path / "demo.html"  # type: ignore[operator]
    code = main(
        [
            "batch",
            str(REPO_ROOT / "examples" / "sample_project.json"),
            "--html",
            str(html_out),
            "--format",
            "json",
        ]
    )
    assert code == 0
    batch_payload = json.loads(capsys.readouterr().out)
    assert batch_payload["all_passed"] is True
    assert len(batch_payload["results"]) == 6
    assert "<svg " in html_out.read_text(encoding="utf-8")
