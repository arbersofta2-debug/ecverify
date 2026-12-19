"""Regression and unit tests for independent result coverage validation."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from ecverify.cli import main
from ecverify.review import FIELDS

REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_A = REPO_ROOT / "examples" / "review-A.csv"
EXAMPLE_B = REPO_ROOT / "examples" / "review-B.csv"
EXAMPLE_SCOPE = REPO_ROOT / "examples" / "review-scope.json"


def make_row(
    member: str = "B02",
    case: str = "ULS-1",
    station: str = "3",
    moment: float | str = -189,
    shear: float | str = 0,
    section: str = "IPE 300",
    grade: str = "S355",
) -> list[object]:
    return [
        member,
        case,
        station,
        section,
        grade,
        "EN",
        "EN1993-1-1:2005",
        "major-y",
        0,
        0,
        0,
        0,
        moment,
        shear,
    ]


def write_csv(path: Path, rows: list[list[object]]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows([FIELDS, *rows])
    return path


def write_scope(path: Path, payload: object) -> Path:
    text = payload if isinstance(payload, str) else json.dumps(payload, indent=2)
    path.write_text(text, encoding="utf-8")
    return path


def _drop_case(src: Path, dst: Path, dropped_case: str) -> Path:
    with src.open(encoding="utf-8", newline="") as infile:
        rows = list(csv.reader(infile))
    filtered = [rows[0], *(r for r in rows[1:] if r[1] != dropped_case)]
    with dst.open("w", encoding="utf-8", newline="") as outfile:
        csv.writer(outfile).writerows(filtered)
    return dst


def test_shared_omission_weakness_in_review_caught_by_coverage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Reproduce 0.7.0 weakness: omitting ULS-2 from both copies makes review exit 0 (WITHIN),
    whereas independent coverage detects both missing rows and exits 2 with no utilization verdict.
    """
    # 1. Full example schedules: review detects NEW exceedance in B (108.9286%) and exits 1.
    assert main(["review", str(EXAMPLE_A), str(EXAMPLE_B)]) == 1
    full_out = capsys.readouterr().out
    assert "NEW" in full_out and "108.9286%" in full_out

    # 2. Omit governing ULS-2 @ 3 m from temporary copies of BOTH A and B.
    incomplete_a = _drop_case(EXAMPLE_A, tmp_path / "A-missing-uls2.csv", "ULS-2")
    incomplete_b = _drop_case(EXAMPLE_B, tmp_path / "B-missing-uls2.csv", "ULS-2")

    # Existing review pairs the remaining ULS-1 rows and reports WITHIN (84.7222%), exit 0.
    assert main(["review", str(incomplete_a), str(incomplete_b)]) == 0
    weak_out = capsys.readouterr().out
    assert "WITHIN" in weak_out and "84.7222%" in weak_out

    # 3. Independent coverage must reject the incomplete pair with exit 2 and name both gaps.
    code = main(
        [
            "coverage",
            str(incomplete_a),
            str(incomplete_b),
            "--scope",
            str(EXAMPLE_SCOPE),
            "--format",
            "json",
        ]
    )
    assert code == 2
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["complete"] is False
    assert payload["shared_missing"] == [
        {"member_id": "B02", "combination": "ULS-2", "x_m": 3.0}
    ]
    assert payload["shared_missing_cases"] == [{"member_id": "B02", "combination": "ULS-2"}]
    assert payload["sides"]["A"]["missing"] == [
        {"member_id": "B02", "combination": "ULS-2", "x_m": 3.0}
    ]
    assert payload["sides"]["B"]["missing"] == [
        {"member_id": "B02", "combination": "ULS-2", "x_m": 3.0}
    ]
    # Coverage must never emit a structural utilization verdict.
    for forbidden in ("WITHIN", "NEW", "OPEN", "RESOLVED", "passed", "utilization", "m_rd_knm"):
        assert forbidden not in captured.out


def test_clean_example_coverage_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "coverage",
            str(EXAMPLE_A),
            str(EXAMPLE_B),
            "--scope",
            str(EXAMPLE_SCOPE),
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "COVERAGE COMPLETE" in out
    assert "not a structural" in out.lower()
    for forbidden in ("WITHIN", "NEW", "OPEN", "RESOLVED", "84.7222%", "108.9286%"):
        assert forbidden not in out


def test_one_sided_gap_named_explicitly(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    incomplete_b = _drop_case(EXAMPLE_B, tmp_path / "B-missing-uls2.csv", "ULS-2")
    code = main(
        [
            "coverage",
            str(EXAMPLE_A),
            str(incomplete_b),
            "--scope",
            str(EXAMPLE_SCOPE),
            "--format",
            "json",
        ]
    )
    assert code == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["complete"] is False
    assert payload["shared_missing"] == []
    assert payload["sides"]["A"]["complete"] is True
    assert payload["sides"]["A"]["missing"] == []
    assert payload["sides"]["B"]["complete"] is False
    assert payload["sides"]["B"]["missing"] == [
        {"member_id": "B02", "combination": "ULS-2", "x_m": 3.0}
    ]


def test_reordered_rows_and_equivalent_station_decimals_match(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    scope = write_scope(
        tmp_path / "scope.json",
        {
            "version": 1,
            "members": [
                {
                    "member_id": "B02",
                    "cases": [
                        {"combination": "ULS-1", "stations_m": ["0", "3.000", "6.0"]},
                        {"combination": "ULS-2", "stations_m": ["3"]},
                    ],
                }
            ],
        },
    )
    a = write_csv(
        tmp_path / "a.csv",
        [
            make_row("B02", "ULS-2", "3.00", -162),
            make_row("B02", "ULS-1", "6", 0, -126),
            make_row("B02", "ULS-1", "0.000", 0, 126),
            make_row("B02", "ULS-1", "3", -189, 0),
        ],
    )
    b = write_csv(
        tmp_path / "b.csv",
        [
            make_row("B02", "ULS-1", "0", 0, 126),
            make_row("B02", "ULS-1", "3.0", -189, 0),
            make_row("B02", "ULS-1", "6.000", 0, -126),
            make_row("B02", "ULS-2", "3", -243),
        ],
    )
    assert main(["coverage", str(a), str(b), "--scope", str(scope), "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["complete"] is True
    assert payload["sides"]["A"]["expected_rows"] == 4
    assert payload["sides"]["A"]["observed_rows"] == 4


def test_distinct_nearby_stations_are_never_rounded_together(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    scope = write_scope(
        tmp_path / "scope.json",
        {
            "version": 1,
            "members": [
                {
                    "member_id": "B02",
                    "cases": [{"combination": "ULS-1", "stations_m": ["3.0001"]}],
                }
            ],
        },
    )
    a = write_csv(tmp_path / "a.csv", [make_row("B02", "ULS-1", "3.0002", -189)])
    b = write_csv(tmp_path / "b.csv", [make_row("B02", "ULS-1", "3.0001", -189)])
    assert main(["coverage", str(a), str(b), "--scope", str(scope), "--format", "json"]) == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["sides"]["A"]["missing"] == [
        {"member_id": "B02", "combination": "ULS-1", "x_m": 3.0001}
    ]
    assert payload["sides"]["A"]["unexpected"] == [
        {
            "member_id": "B02",
            "combination": "ULS-1",
            "x_m": 3.0002,
            "reason": "undeclared_station",
            "lines": [2],
        }
    ]
    assert payload["sides"]["B"]["complete"] is True


def test_duplicate_equivalent_decimals_preserve_all_source_lines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    a = write_csv(
        tmp_path / "a.csv",
        [
            make_row("B02", "ULS-1", "3", -189),
            make_row("B02", "ULS-2", "3", -162),
            make_row("B02", "ULS-1", "3.000", -189),
        ],
    )
    code = main(
        ["coverage", str(a), str(EXAMPLE_B), "--scope", str(EXAMPLE_SCOPE), "--format", "json"]
    )
    assert code == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["sides"]["A"]["expected_rows"] == 2
    assert payload["sides"]["A"]["observed_rows"] == 3
    assert payload["sides"]["A"]["duplicates"] == [
        {
            "member_id": "B02",
            "combination": "ULS-1",
            "x_m": 3.0,
            "occurrences": 2,
            "lines": [2, 4],
        }
    ]
    assert payload["sides"]["B"]["complete"] is True


def test_multiple_simultaneous_gaps_missing_member_unexpected_and_deterministic_sort(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    scope = write_scope(
        tmp_path / "scope.json",
        {
            "version": 1,
            "members": [
                {
                    "member_id": "B02",
                    "cases": [
                        {"combination": "ULS-2", "stations_m": ["10", "2"]},
                        {"combination": "ULS-1", "stations_m": ["0", "3"]},
                    ],
                },
                {
                    "member_id": "B01",
                    "cases": [{"combination": "ULS-1", "stations_m": ["0"]}],
                },
            ],
        },
    )
    # Side A omits entire member B01, omits B02 ULS-1 @ 3 and ULS-2 @ 10, adds unexpected
    # member B99, case ULS-9, station 4.5, and duplicates B02 ULS-1 @ 0.
    a = write_csv(
        tmp_path / "a.csv",
        [
            make_row("B99", "ULS-1", "0", -50),
            make_row("B02", "ULS-1", "4.5", -140),
            make_row("B02", "ULS-9", "0", -10),
            make_row("B02", "ULS-2", "2", -120),
            make_row("B02", "ULS-1", "0", 0),
            make_row("B02", "ULS-1", "0.0", 0),
        ],
    )
    # Side B also omits B01 (shared missing member) and omits B02 ULS-2 completely (missing case).
    b = write_csv(
        tmp_path / "b.csv",
        [
            make_row("B02", "ULS-1", "3", -189),
            make_row("B02", "ULS-1", "0", 0),
        ],
    )
    assert main(["coverage", str(a), str(b), "--scope", str(scope), "--format", "json"]) == 2
    payload = json.loads(capsys.readouterr().out)

    assert payload["shared_missing_members"] == ["B01"]
    assert payload["shared_missing"] == [
        {"member_id": "B01", "combination": "ULS-1", "x_m": 0.0},
        {"member_id": "B02", "combination": "ULS-2", "x_m": 10.0},
    ]

    side_a = payload["sides"]["A"]
    assert side_a["missing_members"] == ["B01"]
    # Numeric station sorting: 2 < 10 (not lexical "10" < "2"), and B01 before B02.
    assert side_a["missing"] == [
        {"member_id": "B01", "combination": "ULS-1", "x_m": 0.0},
        {"member_id": "B02", "combination": "ULS-1", "x_m": 3.0},
        {"member_id": "B02", "combination": "ULS-2", "x_m": 10.0},
    ]
    assert side_a["unexpected"] == [
        {
            "member_id": "B02",
            "combination": "ULS-1",
            "x_m": 4.5,
            "reason": "undeclared_station",
            "lines": [3],
        },
        {
            "member_id": "B02",
            "combination": "ULS-9",
            "x_m": 0.0,
            "reason": "undeclared_case",
            "lines": [4],
        },
        {
            "member_id": "B99",
            "combination": "ULS-1",
            "x_m": 0.0,
            "reason": "undeclared_member",
            "lines": [2],
        },
    ]
    assert side_a["duplicates"] == [
        {
            "member_id": "B02",
            "combination": "ULS-1",
            "x_m": 0.0,
            "occurrences": 2,
            "lines": [6, 7],
        }
    ]

    side_b = payload["sides"]["B"]
    assert side_b["missing_members"] == ["B01"]
    assert side_b["missing_cases"] == [
        {"member_id": "B01", "combination": "ULS-1"},
        {"member_id": "B02", "combination": "ULS-2"},
    ]
    assert side_b["missing"] == [
        {"member_id": "B01", "combination": "ULS-1", "x_m": 0.0},
        {"member_id": "B02", "combination": "ULS-2", "x_m": 2.0},
        {"member_id": "B02", "combination": "ULS-2", "x_m": 10.0},
    ]

    # Also verify human-readable text mode reports every diagnostic clearly.
    assert main(["coverage", str(a), str(b), "--scope", str(scope)]) == 2
    text_out = capsys.readouterr().out
    assert "COVERAGE INCOMPLETE" in text_out
    assert "B01" in text_out
    assert "B99" in text_out
    assert "lines 6, 7" in text_out


def _single_scope(
    *,
    version: object = 1,
    member_id: object = "B02",
    cases: object | None = None,
    stations: object | None = None,
) -> dict[str, object]:
    case_list = (
        cases
        if cases is not None
        else [{"combination": "ULS-1", "stations_m": ["0"] if stations is None else stations}]
    )
    return {"version": version, "members": [{"member_id": member_id, "cases": case_list}]}


@pytest.mark.parametrize(
    "bad_scope",
    [
        _single_scope(version=2),
        _single_scope(version=True),
        _single_scope(version="1"),
        {"version": 1, "members": []},
        _single_scope(member_id=""),
        _single_scope(cases=[]),
        _single_scope(stations=[]),
        _single_scope(stations=[3]),
        _single_scope(stations=["-0.5"]),
        _single_scope(stations=["-0"]),
        _single_scope(stations=["3", "3.0"]),
        {
            "version": 1,
            "members": [
                {"member_id": "B02", "cases": [{"combination": "ULS-1", "stations_m": ["0"]}]},
                {"member_id": "B02", "cases": [{"combination": "ULS-2", "stations_m": ["0"]}]},
            ],
        },
        {
            "version": 1,
            "members": [
                {
                    "member_id": "B02",
                    "cases": [
                        {"combination": "ULS-1", "stations_m": ["0"]},
                        {"combination": "ULS-1", "stations_m": ["3"]},
                    ],
                }
            ],
        },
        {**_single_scope(), "extra": 1},
        (
            '{"version": 1, "version": 1, "members": [{"member_id": "B02", '
            '"cases": [{"combination": "ULS-1", "stations_m": ["0"]}]}]}'
        ),
        "{not valid json",
    ],
)
def test_invalid_scope_definitions_fail_explicitly(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], bad_scope: object
) -> None:
    scope = write_scope(tmp_path / "bad-scope.json", bad_scope)
    assert main(["coverage", str(EXAMPLE_A), str(EXAMPLE_B), "--scope", str(scope)]) == 2
    err = capsys.readouterr().err
    assert "Invalid coverage:" in err


@pytest.mark.parametrize(
    "bad_csv_content",
    [
        "",
        "wrong,header\n1,2\n",
        (
            ",".join(FIELDS)
            + "\nB02,ULS-1,3,IPE 300,S355,EN,EN1993-1-1:2005,major-y,1,0,0,0,-189,0\n"
        ),
        (
            ",".join(FIELDS)
            + "\nB02,ULS-1,-1,IPE 300,S355,EN,EN1993-1-1:2005,major-y,0,0,0,0,-189,0\n"
        ),
        (
            ",".join(FIELDS)
            + "\nB02,ULS-1,0,IPE 300,S355,EN,EN1993-1-1:2005,major-y,0,0,0,0,0,0"
            + "\nB02,ULS-2,3,IPE 330,S355,EN,EN1993-1-1:2005,major-y,0,0,0,0,-162,0\n"
        ),
    ],
)
def test_malformed_csv_inputs_fail_explicitly(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], bad_csv_content: str
) -> None:
    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text(bad_csv_content, encoding="utf-8")
    assert main(["coverage", str(bad_csv), str(EXAMPLE_B), "--scope", str(EXAMPLE_SCOPE)]) == 2
    err = capsys.readouterr().err
    assert "Invalid coverage:" in err


def test_header_only_csv_reports_all_declared_members_cases_and_rows_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    empty_b = write_csv(tmp_path / "empty-b.csv", [])
    assert (
        main(
            [
                "coverage",
                str(EXAMPLE_A),
                str(empty_b),
                "--scope",
                str(EXAMPLE_SCOPE),
                "--format",
                "json",
            ]
        )
        == 2
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["sides"]["A"]["complete"] is True
    assert payload["sides"]["B"]["observed_rows"] == 0
    assert payload["sides"]["B"]["missing_members"] == ["B02"]
    assert payload["sides"]["B"]["missing_cases"] == [
        {"member_id": "B02", "combination": "ULS-1"},
        {"member_id": "B02", "combination": "ULS-2"},
    ]
    assert len(payload["sides"]["B"]["missing"]) == 2


def test_coverage_allows_section_resize_across_revisions_while_checking_keys(
    tmp_path: Path,
) -> None:
    from ecverify import check_pair_coverage, load_scope

    a = write_csv(
        tmp_path / "a.csv",
        [
            make_row("B02", "ULS-1", "3", -189, section="IPE 300"),
            make_row("B02", "ULS-2", "3", -162, section="IPE 300"),
        ],
    )
    b = write_csv(
        tmp_path / "b.csv",
        [
            make_row("B02", "ULS-1", "3", -189, section="IPE 330"),
            make_row("B02", "ULS-2", "3", -243, section="IPE 330"),
        ],
    )
    report = check_pair_coverage(a, b, load_scope(EXAMPLE_SCOPE))
    assert report.complete is True
