"""Regression tests for independent schedule inventory and signed force differences."""

import json
from pathlib import Path

import pytest

from ecverify.cli import main

EX = Path(__file__).resolve().parents[1] / "examples"


def pair(root):
    a, b = root / "A.csv", root / "B.csv"
    header, one, two = (EX / "review-A.csv").read_text().splitlines()
    a.write_text("\n".join([header, one, two, one.replace("B02", "B01")]))
    b.write_text("\n".join([header, one.replace("300", "330"), one.replace("B02", "B03")]))
    return [str(a), str(b)]


def call(capsys, args, code):
    assert main(["diff", *args, "--format", "json"]) == code
    output = capsys.readouterr().out
    assert "utilization" not in output and "RESOLVED" not in output
    return json.loads(output)


def test_all_changes(tmp_path, capsys):
    args = pair(tmp_path)
    assert main(["review", *args]) == 2
    capsys.readouterr()
    report = call(capsys, args, 1)
    assert report["coverage"] == "unchecked"
    assert report["affected_members"] == 3
    items = {item["kind"]: item for item in report["findings"]}
    assert set(items) == {"member_only_a", "member_only_b", "section_changed", "case_only_a"}
    assert items["section_changed"]["lines_a"] == [2, 3]
    assert items["section_changed"]["after"] == "IPE 330"
    assert items["case_only_a"]["case"] == "ULS-2"
    assert all(i["action"] for i in items.values())


def test_map(tmp_path, capsys):
    args = pair(tmp_path)
    path = tmp_path / "map.json"
    path.write_text('{"version":1,"pairs":[{"from":"B01","to":"B03"}]}')
    result = call(capsys, [*args, "--map", str(path)], 1)
    assert result["affected_members"] == 2
    assert result["counts"] == {"renumbered": 1, "case_only_a": 1, "section_changed": 1}


@pytest.mark.parametrize(
    "pairs",
    [
        [("B01", "B03"), ("B01", "B02")],
        [("B01", "B03"), ("B02", "B03")],
        [("B01", "B02")],
        [("B02", "B03")],
        [("unknown", "B03")],
        [("B01", "unknown")],
        [],
    ],
)
def test_bad_map(tmp_path, pairs):
    path = tmp_path / "map.json"
    path.write_text(json.dumps({"version": 1, "pairs": [{"from": a, "to": b} for a, b in pairs]}))
    assert main(["diff", *pair(tmp_path), "--map", str(path)]) == 2


def test_scope_gaps_and_plans(tmp_path, capsys):
    args = pair(tmp_path)
    scope = EX / "review-scope.json"
    other = tmp_path / "other.json"
    spec = json.loads(scope.read_text())
    spec["members"][0]["cases"].pop()
    other.write_text(json.dumps(spec))
    assert main(["diff", *args, "--scope-a", str(scope)]) == 2
    capsys.readouterr()
    result = call(capsys, [*args, "--scope-a", str(scope), "--scope-b", str(other)], 2)
    assert result["coverage"] == "incomplete" and len(result["findings"]) == 4
    assert result["planned"][0]["kind"] == "case_only_a"
    args = [args[1]] * 2 + ["--scope-a", str(scope), "--scope-b", str(scope)]
    result = call(capsys, args, 2)
    assert all(side["missing"] for side in result["scopes"].values())


def test_no_calculations_and_force_option(monkeypatch, capsys):
    import importlib

    module = importlib.import_module("ecverify.review")
    monkeypatch.setattr(module, "check_steel_beam_bending_shear", lambda *args: pytest.fail())
    args = [str(EX / "review-A.csv"), str(EX / "review-B.csv")]
    assert call(capsys, args, 0)["findings"] == []
    (item,) = call(capsys, [*args, "--forces"], 1)["findings"]
    assert item["before"] == [-162, 0] and item["after"] == [-243, 0]
    assert item["case"] == "ULS-2" and item["x_m"] == 3


def test_stations_and_grade(tmp_path, capsys):
    args = pair(tmp_path)
    a, b = map(Path, args)
    b.write_text(a.read_text().replace("S355", "S275").replace(",3,", ",3.0,"))
    assert call(capsys, args, 1)["counts"] == {"grade_changed": 2}
    b.write_text(a.read_text().replace(",3,", ",3.0001,", 1))
    assert call(capsys, args, 1)["counts"] == {"station_only_a": 1, "station_only_b": 1}
    h, *rows = a.read_text().splitlines()
    b.write_text("\n".join([h, *reversed(rows)]))
    assert call(capsys, args, 0)["counts"] == {}
    for invalid in (h, h + "\n" + rows[0] + "\n" + rows[0].replace(",3,", ",3.0,")):
        b.write_text(invalid)
        assert main(["diff", *args]) == 2


def test_examples(capsys):
    args = [str(EX / f"diff-{s}.csv") for s in "AB"]
    assert main(["diff", *args]) == 1
    assert "Observed 4 findings across 3 affected members" in capsys.readouterr().out
    for s in "AB":
        args.extend(["--scope-" + s.lower(), str(EX / f"diff-scope-{s}.json")])
    result = call(capsys, [*args, "--map", str(EX / "diff-map.json")], 1)
    assert result["coverage"] == "complete"
    assert len(result["planned"]) == 3
    assert result["counts"] == {"renumbered": 1, "case_only_a": 1, "section_changed": 1}
