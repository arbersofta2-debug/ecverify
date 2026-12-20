"""TDD regression and analytical verification tests for Dlubal RFEM 6 table import."""

from __future__ import annotations

import csv
import json
import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from ecverify.cli import main
from ecverify.review import read_schedule

FIXTURE_SCOPE = Path(__file__).resolve().parent / "fixtures" / "rfem" / "pilot_scope.json"
DEFAULT_DESC = 'Beam | $:{link text="3 - IPE 300" data="Section,3" icon=""} | L : 6.000 m'


def build_rfem_beam_tsv(
    load_kn_per_m: Decimal | int | str,
    *,
    length_m: Decimal = Decimal("6"),
    stations_count: int = 13,
    station_scale: Decimal = Decimal("1"),
    force_scale: Decimal = Decimal("1"),
    moment_scale: Decimal = Decimal("1"),
    my_sign: int = 1,
    vz_sign: int = 1,
    start_node: str = "1",
    end_node: str = "2",
    description: str = DEFAULT_DESC,
    include_summary_footer: bool = True,
    omit_station_indices: set[int] | None = None,
) -> str:
    """Synthesize an RFEM 6.14 Results-by-Member Internal Forces TSV from beam equations."""
    w = Decimal(str(load_kn_per_m))
    omitted = omit_station_indices or set()
    lines: list[str] = []
    step = length_m / Decimal(stations_count - 1)

    max_vz = (w * (length_m / Decimal(2)) * force_scale).quantize(Decimal("0.00001"))
    min_vz = (-max_vz).quantize(Decimal("0.00001"))
    peak_my = (w * length_m * length_m / Decimal(8) * moment_scale).quantize(Decimal("0.00001"))
    z5 = "0.00000"
    x0 = format((Decimal(0) * station_scale).quantize(Decimal("0.001")), "f")
    x_mid = format(((length_m / Decimal(2)) * station_scale).quantize(Decimal("0.001")), "f")
    x_end = format((length_m * station_scale).quantize(Decimal("0.001")), "f")

    for idx in range(stations_count):
        if idx in omitted:
            continue
        x = step * Decimal(idx)
        node = start_node if idx == 0 else (end_node if idx == stations_count - 1 else " ")
        raw_vz = Decimal(vz_sign) * w * (length_m / Decimal(2) - x) * force_scale
        raw_my = Decimal(my_sign) * w * x * (length_m - x) / Decimal(2) * moment_scale
        x_str = format((x * station_scale).quantize(Decimal("0.001")), "f")
        vz_str = format(raw_vz.quantize(Decimal("0.00001")), "f")
        my_str = format(raw_my.quantize(Decimal("0.00001")), "f")
        lines.append("\t".join([node, x_str, " ", z5, z5, vz_str, z5, my_str, z5, description]))

    if include_summary_footer:
        v_pos = format(Decimal(vz_sign) * max_vz, "f")
        v_neg = format(Decimal(vz_sign) * min_vz, "f")
        m_peak = format(Decimal(my_sign) * peak_my, "f")
        for footer_desc, include_middle_sep in ((description, False), (" ", True)):
            extrema_rows = [
                [start_node, x0, "N", z5, z5, v_pos, z5, z5, z5, footer_desc],
                [start_node, x0, "N", z5, z5, v_pos, z5, z5, z5, footer_desc],
                [start_node, x0, "V<sub>y</sub>", z5, z5, v_pos, z5, z5, z5, footer_desc],
                [start_node, x0, "V<sub>y</sub>", z5, z5, v_pos, z5, z5, z5, footer_desc],
                [start_node, x0, "V<sub>z</sub>", z5, z5, v_pos, z5, z5, z5, footer_desc],
                [end_node, x_end, "V<sub>z</sub>", z5, z5, v_neg, z5, z5, z5, footer_desc],
                [start_node, x0, "M<sub>T</sub>", z5, z5, v_pos, z5, z5, z5, footer_desc],
                [start_node, x0, "M<sub>T</sub>", z5, z5, v_pos, z5, z5, z5, footer_desc],
                [" ", x_mid, "M<sub>y</sub>", z5, z5, z5, z5, m_peak, z5, footer_desc],
                [start_node, x0, "M<sub>y</sub>", z5, z5, v_pos, z5, z5, z5, footer_desc],
                [start_node, x0, "M<sub>z</sub>", z5, z5, v_pos, z5, z5, z5, footer_desc],
                [start_node, x0, "M<sub>z</sub>", z5, z5, v_pos, z5, z5, z5, footer_desc],
            ]
            for row in extrema_rows:
                lines.append("\t".join(row))
            if include_middle_sep:
                lines.append("\t" * 9)
            # Envelope summary rows intentionally place non-coincident max Vz and max My together.
            # On the final global summary row (include_middle_sep=True), RFEM 6.14 omits the
            # trailing 10th empty cell tab, producing 9 tab-separated fields on line 44.
            if not include_middle_sep:
                lines.append("\t".join([" ", " ", " ", z5, z5, v_pos, z5, m_peak, z5, footer_desc]))
                lines.append("\t".join([" ", " ", " ", z5, z5, v_neg, z5, z5, z5, footer_desc]))
            else:
                lines.append("\t".join([" ", " ", " ", z5, z5, v_pos, z5, m_peak, z5, " "]))
                lines.append("\t".join([" ", " ", " ", z5, z5, v_neg, z5, z5, z5]))
            if not include_middle_sep:
                lines.append("\t" * 9)
                lines.append("\t" * 9)

    return "\n".join(lines) + "\n"


def write_pilot_workspace(
    root: Path,
    *,
    omit_b2_midspan: bool = False,
) -> tuple[Path, Path]:
    """Create a complete synthetic 4-table RFEM workspace and manifest."""
    tables_dir = root / "exports"
    tables_dir.mkdir(parents=True, exist_ok=True)
    scope_copy = root / "scope.json"
    shutil.copyfile(FIXTURE_SCOPE, scope_copy)

    (tables_dir / "A_LC1.txt").write_text(build_rfem_beam_tsv(42), encoding="utf-8")
    (tables_dir / "A_LC2.txt").write_text(build_rfem_beam_tsv(36), encoding="utf-8")
    (tables_dir / "B_LC1.txt").write_text(build_rfem_beam_tsv(42), encoding="utf-8")
    (tables_dir / "B_LC2.txt").write_text(
        build_rfem_beam_tsv(54, omit_station_indices={6} if omit_b2_midspan else None),
        encoding="utf-8",
    )

    manifest = {
        "version": 1,
        "format": "rfem6_member_internal_forces_tsv",
        "scope": "scope.json",
        "units": {"station": "m", "force": "kN", "moment": "kNm"},
        "members": [
            {
                "source_member": "1",
                "member_id": "B02",
                "section": "IPE 300",
                "grade": "S355",
                "length_m": "6.000",
                "axes": {
                    "local_x": "start_to_end",
                    "local_z": "down",
                    "start_node": "1",
                    "end_node": "2",
                },
                "sign_convention": {"my": "-My", "vz": "+Vz"},
            }
        ],
        "tables": [
            {
                "revision": "A",
                "path": "exports/A_LC1.txt",
                "source_member": "1",
                "source_case": "LC1",
                "combination": "ULS-1",
            },
            {
                "revision": "A",
                "path": "exports/A_LC2.txt",
                "source_member": "1",
                "source_case": "LC2",
                "combination": "ULS-2",
            },
            {
                "revision": "B",
                "path": "exports/B_LC1.txt",
                "source_member": "1",
                "source_case": "LC1",
                "combination": "ULS-1",
            },
            {
                "revision": "B",
                "path": "exports/B_LC2.txt",
                "source_member": "1",
                "source_case": "LC2",
                "combination": "ULS-2",
                "preview": {
                    "x_m": "1.5",
                    "raw_my": "182.25000",
                    "raw_vz": "81.00000",
                    "mapped_my_knm": "-182.25",
                    "mapped_vz_kn": "81",
                },
            },
        ],
    }
    manifest_path = root / "mapping.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest_path, scope_copy


def test_import_rfem_52_row_analytical_benchmark_and_review_switch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest_path, scope_path = write_pilot_workspace(tmp_path)
    out_dir = tmp_path / "imported"

    code = main(
        ["import-rfem", "--manifest", str(manifest_path), "--out", str(out_dir), "--format", "json"]
    )
    assert code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["promoted"] is True
    assert report["total_detail_rows"] == 52
    assert report["total_excluded_rows"] == 124
    assert report["coverage"]["complete"] is True
    assert "user_supplied_assumptions" in report

    a_csv = out_dir / "A.csv"
    b_csv = out_dir / "B.csv"
    audit_json = out_dir / "audit.json"
    audit_csv = out_dir / "mapping_audit.csv"
    assert a_csv.exists() and b_csv.exists() and audit_json.exists() and audit_csv.exists()

    # Ensure personal/absolute host paths are not leaked into audit artifacts.
    root_str = str(tmp_path)
    assert root_str not in audit_json.read_text(encoding="utf-8")
    assert root_str not in audit_csv.read_text(encoding="utf-8")

    with audit_csv.open(encoding="utf-8", newline="") as handle:
        audit_rows = list(csv.DictReader(handle))
    assert len(audit_rows) == 52

    # Independently check all 52 rows against closed-form analytical beam equations.
    for csv_path, loads in ((a_csv, (42, 36)), (b_csv, (42, 54))):
        schedule = read_schedule(csv_path)
        assert len(schedule) == 26
        for case_idx, w in enumerate(loads, 1):
            for station_idx in range(13):
                x = station_idx / 2
                sample = schedule[("B02", f"ULS-{case_idx}", x)]
                expected_my = -w * x * (6 - x) / 2
                expected_vz = w * (3 - x)
                assert sample.moment == pytest.approx(expected_my, abs=1e-9)
                assert sample.shear == pytest.approx(expected_vz, abs=1e-9)

    # Coverage CLI confirms completeness.
    assert main(["coverage", str(a_csv), str(b_csv), "--scope", str(scope_path)]) == 0
    capsys.readouterr()

    # Review CLI reproduces exact governing case switch: 84.7222% (A) -> 108.9286% (B), exit 1.
    html_path = out_dir / "review.html"
    assert (
        main(["review", str(a_csv), str(b_csv), "--html", str(html_path), "--format", "json"]) == 1
    )
    review_out = json.loads(capsys.readouterr().out)
    member = review_out["members"][0]
    assert member["status"] == "NEW"
    assert member["a"]["combination"] == "ULS-1"
    assert member["a"]["x_m"] == 3.0
    assert member["a"]["my_knm"] == -189.0
    assert round(member["a"]["utilization"] * 100, 4) == 84.7222
    assert member["b"]["combination"] == "ULS-2"
    assert member["b"]["x_m"] == 3.0
    assert member["b"]["my_knm"] == -243.0
    assert round(member["b"]["utilization"] * 100, 4) == 108.9286


def test_unit_conversion_mm_n_nm_and_wrong_unit_rejection(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    desc_mm = 'Beam | $:{link text="3 - IPE 300" data="Section,3" icon=""} | L : 6000 mm'
    exports = tmp_path / "exports"
    exports.mkdir()
    scope_copy = tmp_path / "scope.json"
    shutil.copyfile(FIXTURE_SCOPE, scope_copy)

    for name, w in (("A1.txt", 42), ("A2.txt", 36), ("B1.txt", 42), ("B2.txt", 54)):
        (exports / name).write_text(
            build_rfem_beam_tsv(
                w,
                station_scale=Decimal("1000"),
                force_scale=Decimal("1000"),
                moment_scale=Decimal("1000"),
                description=desc_mm,
            ),
            encoding="utf-8",
        )

    manifest = {
        "version": 1,
        "format": "rfem6_member_internal_forces_tsv",
        "scope": "scope.json",
        "units": {"station": "mm", "force": "N", "moment": "Nm"},
        "members": [
            {
                "source_member": "1",
                "member_id": "B02",
                "section": "IPE 300",
                "grade": "S355",
                "length_m": "6",
                "axes": {"local_x": "start_to_end", "local_z": "down"},
                "sign_convention": {"my": "-My", "vz": "+Vz"},
            }
        ],
        "tables": [
            {
                "revision": "A",
                "path": "exports/A1.txt",
                "source_member": "1",
                "source_case": "LC1",
                "combination": "ULS-1",
            },
            {
                "revision": "A",
                "path": "exports/A2.txt",
                "source_member": "1",
                "source_case": "LC2",
                "combination": "ULS-2",
            },
            {
                "revision": "B",
                "path": "exports/B1.txt",
                "source_member": "1",
                "source_case": "LC1",
                "combination": "ULS-1",
            },
            {
                "revision": "B",
                "path": "exports/B2.txt",
                "source_member": "1",
                "source_case": "LC2",
                "combination": "ULS-2",
                "preview": {
                    "x_m": "1.5",
                    "mapped_my_knm": "-182.25",
                    "mapped_vz_kn": "81",
                },
            },
        ],
    }
    m_path = tmp_path / "mapping.json"
    m_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    out_dir = tmp_path / "out-si"
    assert main(["import-rfem", "--manifest", str(m_path), "--out", str(out_dir)]) == 0
    capsys.readouterr()
    assert read_schedule(out_dir / "B.csv")[("B02", "ULS-2", 3.0)].moment == -243.0

    # Wrong force/moment unit declaration (declaring kNm when table is actually Nm) must fail!
    bad_manifest = json.loads(json.dumps(manifest))
    bad_manifest["units"]["moment"] = "kNm"
    bad_m_path = tmp_path / "bad-units.json"
    bad_m_path.write_text(json.dumps(bad_manifest, indent=2), encoding="utf-8")
    code = main(["import-rfem", "--manifest", str(bad_m_path), "--out", str(tmp_path / "out-bad")])
    assert code == 2
    assert "preview" in capsys.readouterr().err.lower()


def test_inverted_orientation_and_node_reversal_rejected_unless_explicitly_mapped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest_path, _ = write_pilot_workspace(tmp_path)
    # Overwrite B_LC2 with an inverted local-z orientation (raw sagging My is negative)
    (tmp_path / "exports" / "B_LC2.txt").write_text(
        build_rfem_beam_tsv(54, my_sign=-1, vz_sign=-1),
        encoding="utf-8",
    )
    assert (
        main(["import-rfem", "--manifest", str(manifest_path), "--out", str(tmp_path / "out-inv")])
        == 2
    )
    err = capsys.readouterr().err.lower()
    assert "preview" in err or "sign" in err

    # Reversed member node direction (2 -> 1 instead of declared 1 -> 2) is also caught.
    (tmp_path / "exports" / "B_LC2.txt").write_text(
        build_rfem_beam_tsv(54, start_node="2", end_node="1"),
        encoding="utf-8",
    )
    assert (
        main(["import-rfem", "--manifest", str(manifest_path), "--out", str(tmp_path / "out-node")])
        == 2
    )
    assert "node" in capsys.readouterr().err.lower()


def test_second_member_boundary_blank_force_duplicate_station_and_nonzero_unsupported_rejected(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # 1. Second member boundary after summary block
    manifest_path, _ = write_pilot_workspace(tmp_path)
    b2_path = tmp_path / "exports" / "B_LC2.txt"
    original_b2 = b2_path.read_text(encoding="utf-8")
    second_member = build_rfem_beam_tsv(
        30, start_node="3", end_node="4", include_summary_footer=False
    )
    b2_path.write_text(original_b2 + second_member, encoding="utf-8")
    code_1 = main(["import-rfem", "--manifest", str(manifest_path), "--out", str(tmp_path / "o1")])
    assert code_1 == 2
    assert "second member" in capsys.readouterr().err.lower()

    # 2. Second member concatenated directly without summary block (station resets 6.000 -> 0.000)
    direct_concat = build_rfem_beam_tsv(54, include_summary_footer=False) + build_rfem_beam_tsv(
        30, include_summary_footer=False
    )
    b2_path.write_text(direct_concat, encoding="utf-8")
    code_2 = main(["import-rfem", "--manifest", str(manifest_path), "--out", str(tmp_path / "o2")])
    assert code_2 == 2
    err2 = capsys.readouterr().err.lower()
    assert "station" in err2 or "member" in err2

    # 3. Ambiguous duplicate station (1.500 repeated)
    b2_lines = original_b2.splitlines()
    dup_text = "\n".join([*b2_lines[:4], b2_lines[3], *b2_lines[4:]]) + "\n"
    b2_path.write_text(dup_text, encoding="utf-8")
    code_3 = main(["import-rfem", "--manifest", str(manifest_path), "--out", str(tmp_path / "o3")])
    assert code_3 == 2
    assert "duplicate" in capsys.readouterr().err.lower()

    # 4. Blank force cell is never replaced with zero
    cells = b2_lines[3].split("\t")
    cells[7] = " "  # blank My
    blank_text = "\n".join([*b2_lines[:3], "\t".join(cells), *b2_lines[4:]]) + "\n"
    b2_path.write_text(blank_text, encoding="utf-8")
    code_4 = main(["import-rfem", "--manifest", str(manifest_path), "--out", str(tmp_path / "o4")])
    assert code_4 == 2
    err4 = capsys.readouterr().err.lower()
    assert "blank" in err4 or "force" in err4

    # 5. Non-zero unsupported force component (e.g. axial N != 0)
    cells_n = b2_lines[3].split("\t")
    cells_n[3] = "-12.50000"  # N
    b2_path.write_text(
        "\n".join([*b2_lines[:3], "\t".join(cells_n), *b2_lines[4:]]) + "\n", encoding="utf-8"
    )
    code_5 = main(["import-rfem", "--manifest", str(manifest_path), "--out", str(tmp_path / "o5")])
    assert code_5 == 2
    err5 = capsys.readouterr().err.lower()
    assert "unsupported" in err5 or "n=" in err5

    # 6. Unrecognized summary row label blocks conversion
    bad_summary = b2_lines.copy()
    s_cells = bad_summary[14].split("\t")
    s_cells[2] = "UNKNOWN_ENVELOPE"
    bad_summary[14] = "\t".join(s_cells)
    b2_path.write_text("\n".join(bad_summary) + "\n", encoding="utf-8")
    code_6 = main(["import-rfem", "--manifest", str(manifest_path), "--out", str(tmp_path / "o6")])
    assert code_6 == 2
    err6 = capsys.readouterr().err.lower()
    assert "extrema" in err6 or "unrecognized" in err6


def test_failed_coverage_run_is_isolated_and_preserves_last_successful_outputs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    good_dir = tmp_path / "good"
    good_manifest, _ = write_pilot_workspace(good_dir)
    out_dir = tmp_path / "published"

    assert main(["import-rfem", "--manifest", str(good_manifest), "--out", str(out_dir)]) == 0
    capsys.readouterr()

    saved_a = (out_dir / "A.csv").read_bytes()
    saved_b = (out_dir / "B.csv").read_bytes()
    saved_audit = (out_dir / "audit.json").read_bytes()

    # Attempt an incomplete run (omitting midspan x = 3.0 m in B_LC2) into the SAME out_dir.
    bad_dir = tmp_path / "incomplete"
    bad_manifest, _ = write_pilot_workspace(bad_dir, omit_b2_midspan=True)
    code = main(
        ["import-rfem", "--manifest", str(bad_manifest), "--out", str(out_dir), "--format", "json"]
    )
    assert code == 2
    failed_payload = json.loads(capsys.readouterr().out)
    assert failed_payload["promoted"] is False
    assert failed_payload["coverage"]["complete"] is False
    assert failed_payload["coverage"]["sides"]["B"]["missing"] == [
        {"member_id": "B02", "combination": "ULS-2", "x_m": 3.0}
    ]

    # Last successful promoted files in out_dir must be 100% preserved!
    assert (out_dir / "A.csv").read_bytes() == saved_a
    assert (out_dir / "B.csv").read_bytes() == saved_b
    assert (out_dir / "audit.json").read_bytes() == saved_audit
    # Failed run audit is kept separate in out_dir/failed/audit.json.
    assert (out_dir / "failed" / "audit.json").exists()


def test_explicit_inverted_orientation_mapping_and_single_revision_mode(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """When local_z is explicitly 'up' and sign_convention is '+My, -Vz' with matching preview,
    an inverted-axis table imports cleanly in single-revision mode.
    """
    exports = tmp_path / "exports"
    exports.mkdir()
    scope_copy = tmp_path / "scope.json"
    shutil.copyfile(FIXTURE_SCOPE, scope_copy)

    # Plain-text col 10 format without $:{link ...} markup and local_z pointing up:
    plain_desc = "Beam | 3 - IPE 300 | L : 6.000 m"
    (exports / "A1.txt").write_text(
        build_rfem_beam_tsv(42, my_sign=-1, vz_sign=-1, description=plain_desc),
        encoding="utf-8",
    )
    (exports / "A2.txt").write_text(
        build_rfem_beam_tsv(36, my_sign=-1, vz_sign=-1, description=plain_desc),
        encoding="utf-8",
    )

    manifest = {
        "version": 1,
        "format": "rfem6_member_internal_forces_tsv",
        "revisions": ["A"],
        "scope": "scope.json",
        "units": {"station": "m", "force": "kN", "moment": "kNm"},
        "members": [
            {
                "source_member": "1",
                "member_id": "B02",
                "section": "IPE 300",
                "grade": "S355",
                "length_m": "6.000",
                "axes": {"local_x": "start_to_end", "local_z": "up"},
                "sign_convention": {"my": "+My", "vz": "-Vz"},
            }
        ],
        "tables": [
            {
                "revision": "A",
                "path": "exports/A1.txt",
                "source_member": "1",
                "source_case": "LC1",
                "combination": "ULS-1",
                "preview": {
                    "x_m": "1.5",
                    "raw_my": "-141.75000",
                    "raw_vz": "-63.00000",
                    "mapped_my_knm": "-141.75",
                    "mapped_vz_kn": "63",
                },
            },
            {
                "revision": "A",
                "path": "exports/A2.txt",
                "source_member": "1",
                "source_case": "LC2",
                "combination": "ULS-2",
            },
        ],
    }
    m_path = tmp_path / "single.json"
    m_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    out_dir = tmp_path / "single-out"

    assert main(["import-rfem", "--manifest", str(m_path), "--out", str(out_dir)]) == 0
    text = capsys.readouterr().out
    assert "RFEM IMPORT PROMOTED" in text
    assert (out_dir / "A.csv").exists() and not (out_dir / "B.csv").exists()
    schedule_a = read_schedule(out_dir / "A.csv")
    assert schedule_a[("B02", "ULS-1", 3.0)].moment == -189.0


def test_manifest_and_table_metadata_guards(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest_path, _ = write_pilot_workspace(tmp_path)
    base = json.loads(manifest_path.read_text(encoding="utf-8"))

    # 1. Missing preview altogether is rejected (prevents guessing sign convention)
    no_preview = json.loads(json.dumps(base))
    del no_preview["tables"][3]["preview"]
    p1 = tmp_path / "no-preview.json"
    p1.write_text(json.dumps(no_preview), encoding="utf-8")
    assert main(["import-rfem", "--manifest", str(p1), "--out", str(tmp_path / "g1")]) == 2
    assert "preview" in capsys.readouterr().err.lower()

    # 2. Zero-moment preview at x = 0 m when beam has non-zero My is rejected
    zero_my_preview = json.loads(json.dumps(base))
    zero_my_preview["tables"][3]["preview"] = {
        "x_m": "0",
        "mapped_my_knm": "0",
        "mapped_vz_kn": "162",
    }
    p2 = tmp_path / "zero-my-preview.json"
    p2.write_text(json.dumps(zero_my_preview), encoding="utf-8")
    assert main(["import-rfem", "--manifest", str(p2), "--out", str(tmp_path / "g2")]) == 2
    assert "non-zero my" in capsys.readouterr().err.lower()

    # 3. Section mismatch between manifest (IPE 330) and RFEM column 10 (IPE 300)
    sec_mismatch = json.loads(json.dumps(base))
    sec_mismatch["members"][0]["section"] = "IPE 330"
    p3 = tmp_path / "sec-mismatch.json"
    p3.write_text(json.dumps(sec_mismatch), encoding="utf-8")
    assert main(["import-rfem", "--manifest", str(p3), "--out", str(tmp_path / "g3")]) == 2
    assert "section" in capsys.readouterr().err.lower()

    # 4. Length mismatch between manifest (5.000 m) and RFEM column 10 (6.000 m)
    len_mismatch = json.loads(json.dumps(base))
    len_mismatch["members"][0]["length_m"] = "5.000"
    p4 = tmp_path / "len-mismatch.json"
    p4.write_text(json.dumps(len_mismatch), encoding="utf-8")
    assert main(["import-rfem", "--manifest", str(p4), "--out", str(tmp_path / "g4")]) == 2
    assert "length" in capsys.readouterr().err.lower()

    # 5. Unsupported unit name (kip)
    bad_unit = json.loads(json.dumps(base))
    bad_unit["units"]["force"] = "kip"
    p5 = tmp_path / "bad-unit.json"
    p5.write_text(json.dumps(bad_unit), encoding="utf-8")
    assert main(["import-rfem", "--manifest", str(p5), "--out", str(tmp_path / "g5")]) == 2
    assert "unsupported force unit" in capsys.readouterr().err.lower()

    # 6. Wrong column count (8 columns) and text header row (non-numeric cells)
    bad_tsv = tmp_path / "bad-cols.txt"
    bad_tsv.write_text("1\t0.000\t \t0\t0\t126\t0\t0\n", encoding="utf-8")
    bad_cols = json.loads(json.dumps(base))
    bad_cols["tables"][0]["path"] = "bad-cols.txt"
    p6 = tmp_path / "bad-cols.json"
    p6.write_text(json.dumps(bad_cols), encoding="utf-8")
    assert main(["import-rfem", "--manifest", str(p6), "--out", str(tmp_path / "g6")]) == 2
    assert "10" in capsys.readouterr().err

    hdr_tsv = tmp_path / "header.txt"
    hdr_tsv.write_text("Node\tx\tExt\tN\tVy\tVz\tMT\tMy\tMz\tDesc\n", encoding="utf-8")
    hdr_manifest = json.loads(json.dumps(base))
    hdr_manifest["tables"][0]["path"] = "header.txt"
    p7 = tmp_path / "header.json"
    p7.write_text(json.dumps(hdr_manifest), encoding="utf-8")
    assert main(["import-rfem", "--manifest", str(p7), "--out", str(tmp_path / "g7")]) == 2
    assert "headerless" in capsys.readouterr().err.lower()


def test_review_hardening_extrema_forces_cross_rev_nodes_and_stale_cleanup(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest_path, _ = write_pilot_workspace(tmp_path)
    base = json.loads(manifest_path.read_text(encoding="utf-8"))
    b2_path = tmp_path / "exports" / "B_LC2.txt"
    original_b2 = b2_path.read_text(encoding="utf-8")

    # 1. Non-zero unsupported force component (Mz) appearing ONLY on an extrema row
    # (simulating inter-station lateral load with Mz=0 at sampled stations) must be rejected.
    b2_lines = original_b2.splitlines()
    ext_mz_cells = b2_lines[24].split("\t")
    ext_mz_cells[8] = "14.50000"  # Mz on M<sub>z</sub> extrema row
    b2_path.write_text(
        "\n".join([*b2_lines[:24], "\t".join(ext_mz_cells), *b2_lines[25:]]) + "\n",
        encoding="utf-8",
    )
    rc_h1 = main(["import-rfem", "--manifest", str(manifest_path), "--out", str(tmp_path / "h1")])
    assert rc_h1 == 2
    assert "mz=14.50000" in capsys.readouterr().err.lower()

    # 2. Cross-revision node swap (A has 1->2, B has 2->1) rejected even when optional
    # start_node/end_node are omitted from the manifest.
    no_nodes = json.loads(json.dumps(base))
    no_nodes["members"][0]["axes"] = {"local_x": "start_to_end", "local_z": "down"}
    no_nodes_path = tmp_path / "no-nodes.json"
    no_nodes_path.write_text(json.dumps(no_nodes), encoding="utf-8")
    (tmp_path / "exports" / "B_LC1.txt").write_text(
        build_rfem_beam_tsv(42, start_node="2", end_node="1"), encoding="utf-8"
    )
    b2_path.write_text(build_rfem_beam_tsv(54, start_node="2", end_node="1"), encoding="utf-8")
    rc_h2 = main(["import-rfem", "--manifest", str(no_nodes_path), "--out", str(tmp_path / "h2")])
    assert rc_h2 == 2
    assert "across revisions" in capsys.readouterr().err.lower()

    # Restore valid exports
    (tmp_path / "exports" / "B_LC1.txt").write_text(build_rfem_beam_tsv(42), encoding="utf-8")
    b2_path.write_text(original_b2, encoding="utf-8")

    # 3. Half-specified start_node without end_node and unreferenced member are rejected.
    half_nodes = json.loads(json.dumps(base))
    del half_nodes["members"][0]["axes"]["end_node"]
    half_path = tmp_path / "half-nodes.json"
    half_path.write_text(json.dumps(half_nodes), encoding="utf-8")
    assert main(["import-rfem", "--manifest", str(half_path), "--out", str(tmp_path / "h3")]) == 2
    assert "both be provided" in capsys.readouterr().err.lower()

    unref = json.loads(json.dumps(base))
    extra_member = json.loads(json.dumps(base["members"][0]))
    extra_member["source_member"] = "99"
    extra_member["member_id"] = "B99"
    unref["members"].append(extra_member)
    unref_path = tmp_path / "unref.json"
    unref_path.write_text(json.dumps(unref), encoding="utf-8")
    assert main(["import-rfem", "--manifest", str(unref_path), "--out", str(tmp_path / "h4")]) == 2
    assert "no entries in 'tables'" in capsys.readouterr().err.lower()

    # 4. Column-10 description lacking an identifiable cross-section (e.g. "Beam | L: 6.000 m")
    no_sec_tsv = tmp_path / "no-sec.txt"
    no_sec_tsv.write_text(
        build_rfem_beam_tsv(42, description="Beam | L: 6.000 m"), encoding="utf-8"
    )
    no_sec_m = json.loads(json.dumps(base))
    no_sec_m["tables"][0]["path"] = "no-sec.txt"
    no_sec_path = tmp_path / "no-sec.json"
    no_sec_path.write_text(json.dumps(no_sec_m), encoding="utf-8")
    assert main(["import-rfem", "--manifest", str(no_sec_path), "--out", str(tmp_path / "h5")]) == 2
    assert "identifiable rfem cross-section" in capsys.readouterr().err.lower()

    # 5. Promoting a single-revision ["A"] import into an existing dual-revision ["A", "B"]
    # output directory removes stale B.csv so old B.csv cannot be paired with new A.csv.
    shared_out = tmp_path / "shared-out"
    assert main(["import-rfem", "--manifest", str(manifest_path), "--out", str(shared_out)]) == 0
    capsys.readouterr()
    assert (shared_out / "A.csv").exists() and (shared_out / "B.csv").exists()

    single_a = json.loads(json.dumps(base))
    single_a["revisions"] = ["A"]
    single_a["tables"] = [t for t in single_a["tables"] if t["revision"] == "A"]
    single_a["tables"][0]["preview"] = {
        "x_m": "1.5",
        "mapped_my_knm": "-141.75",
        "mapped_vz_kn": "63",
    }
    single_a_path = tmp_path / "single-a.json"
    single_a_path.write_text(json.dumps(single_a), encoding="utf-8")
    assert main(["import-rfem", "--manifest", str(single_a_path), "--out", str(shared_out)]) == 0
    capsys.readouterr()
    assert (shared_out / "A.csv").exists()
    assert not (shared_out / "B.csv").exists()


@pytest.mark.parametrize("alias", ["same", "relative", "hardlink"])
def test_reused_table_cannot_hide_exceedance(tmp_path, alias, capsys):
    path, _ = write_pilot_workspace(tmp_path)
    data = json.loads(path.read_text())
    tables = data["tables"]
    tables[0]["preview"] = {"x_m": "1.5", "mapped_my_knm": "-141.75", "mapped_vz_kn": "63"}
    del tables[3]["preview"]
    tables[3]["path"] = tables[2]["path"]
    if alias == "relative":
        tables[3]["path"] = "exports/../exports/B_LC1.txt"
    elif alias == "hardlink":
        (tmp_path / "alias.txt").hardlink_to(tmp_path / tables[2]["path"])
        tables[3]["path"] = "alias.txt"
    path.write_text(json.dumps(data))
    out = tmp_path / "out"
    assert main(["import-rfem", "--manifest", str(path), "--out", str(out)]) == 2
    assert "same source file" in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize("name", ["A.csv", "B.csv", "audit.json", "mapping_audit.csv"])
@pytest.mark.parametrize("failed", [False, True])
def test_single_revision_preserves_unowned_files(tmp_path, name, failed):
    path, _ = write_pilot_workspace(tmp_path, omit_b2_midspan=failed)
    data = json.loads(path.read_text())
    data["revisions"] = ["B"]
    data["tables"] = data["tables"][2:]
    path.write_text(json.dumps(data))
    out = tmp_path / "out"
    target = out / "failed" if failed else out
    target.mkdir(parents=True)
    (target / name).write_bytes(b"unrelated")
    assert main(["import-rfem", "--manifest", str(path), "--out", str(out)]) == 2
    assert {p.name: p.read_bytes() for p in target.iterdir()} == {name: b"unrelated"}


def test_rerun_preserves_modified_schedule(tmp_path):
    path, _ = write_pilot_workspace(tmp_path)
    out = tmp_path / "out"
    args = ["import-rfem", "--manifest", str(path), "--out", str(out)]
    assert main(args) == main(args) == 0
    (out / "B.csv").write_bytes(b"manual edits")
    assert main(args) == 2
    assert (out / "B.csv").read_bytes() == b"manual edits"


@pytest.mark.parametrize("length", ["6,000 m", "6.000 m | L : 5.000 m"])
def test_invalid_length_metadata_blocks_import(tmp_path, length, capsys):
    path, _ = write_pilot_workspace(tmp_path)
    for table in (tmp_path / "exports").glob("*.txt"):
        table.write_text(table.read_text().replace("6.000 m", length))
    assert main(["import-rfem", "--manifest", str(path), "--out", str(tmp_path / "out")]) == 2
    assert "length" in capsys.readouterr().err.lower()


def test_revision_trace(tmp_path, capsys):
    manifest, scope = write_pilot_workspace(tmp_path)
    out = tmp_path / "out"
    assert main(["import-rfem", "--manifest", str(manifest), "--out", str(out)]) == 0
    capsys.readouterr()
    args = [
        "diff",
        str(out / "A.csv"),
        str(out / "B.csv"),
        "--rfem",
        "--forces",
        "--scope-a",
        str(scope),
        "--scope-b",
        str(scope),
        "--format",
        "json",
    ]
    assert main(args) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["rfem_members"] == {"A": ["1"], "B": ["1"]}
    assert report["counts"] == {"forces_changed": 13}
    assert report["source_by_line"]["B"]["21"]["source_line"] == "7"
    other = tmp_path / "other"
    data = json.loads(manifest.read_text())
    axes = data["members"][0]["axes"]
    del axes["start_node"], axes["end_node"]
    manifest.write_text(json.dumps(data))
    assert main(["import-rfem", "--manifest", str(manifest), "--out", str(other)]) == 0
    capsys.readouterr()
    assert main([*args[:2], str(other / "B.csv"), *args[3:]]) == 2
    assert json.loads(capsys.readouterr().out)["counts"] == {"convention_changed": 2}
    with (out / "mapping_audit.csv").open("a") as file:
        file.write("edited")
    assert main(args) == 2


def test_independent_rfem_resize(tmp_path, capsys):
    schedules = []
    for side in "AB":
        root = tmp_path / side
        path, _ = write_pilot_workspace(root)
        spec = json.loads(path.read_text())
        spec["revisions"] = [side]
        spec["tables"] = [r for r in spec["tables"] if r["revision"] == side]
        if side == "A":
            spec["tables"][0]["preview"] = dict(
                x_m="1.5", raw_my="141.75", raw_vz="63", mapped_my_knm="-141.75", mapped_vz_kn="63"
            )
        if side == "B":
            spec["members"][0]["section"] = "IPE 330"
            spec["members"][0]["source_member"] = "12"
            for row in spec["tables"]:
                row["source_member"] = "12"
                data = root / row["path"]
                data.write_text(data.read_text().replace("IPE 300", "IPE 330"))
        path.write_text(json.dumps(spec))
        out = root / "imported"
        assert main(["import-rfem", "--manifest", str(path), "--out", str(out)]) == 0
        schedules.append(str(out / f"{side}.csv"))
    capsys.readouterr()
    assert main(["diff", *schedules, "--rfem", "--format", "json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["counts"] == {"section_changed": 1, "rfem_number_changed": 1}
    assert report["rfem_members"] == {"A": ["1"], "B": ["12"]}
