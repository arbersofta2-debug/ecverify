import csv

import pytest

from ecverify.cli import main
from ecverify.review import FIELDS


def row(moment, case="ULS-1", station="3"):
    return [
        "B02",
        case,
        station,
        "IPE 300",
        "S355",
        "EN",
        "EN1993-1-1:2005",
        "major-y",
        0,
        0,
        0,
        0,
        moment,
        0,
    ]


def run(tmp_path, first, second):
    paths = [tmp_path / name for name in ("a.csv", "b.csv")]
    for path, rows in zip(paths, (first, second), strict=True):
        with path.open("w", newline="") as file:
            csv.writer(file).writerows([FIELDS, *rows])
    return main(["review", *map(str, paths), "--html", str(tmp_path / "review.html")])


@pytest.mark.parametrize(
    "a,b,status,code",
    [
        (189, 243, "NEW", 1),
        (243, 243, "OPEN", 1),
        (243, 189, "RESOLVED", 0),
        (189, 189, "WITHIN", 0),
    ],
)
def test_status(tmp_path, a, b, status, code):
    assert run(tmp_path, [row(-a)], [row(-b)]) == code
    assert status in (tmp_path / "review.html").read_text(encoding="utf8")


@pytest.mark.parametrize(
    "index,value",
    [
        (0, ""),
        (1, "other"),
        (2, -1),
        (2, "nan"),
        (2, 4),
        (3, "IPE 200"),
        (4, "S275"),
        (5, "XX"),
        (6, "old"),
        (7, "z"),
        (8, 1e-12),
        (9, 1),
        (10, -1),
        (11, ""),
        (12, "inf"),
        (13, "nan"),
    ],
)
def test_invalid(tmp_path, index, value):
    bad = row(189)
    bad[index] = value
    assert run(tmp_path, [row(189)], [bad]) == 2
    assert not (tmp_path / "review.html").exists()


@pytest.mark.parametrize("bad", [[], [row(1), row(2)], [row(1)[:-1]], [row(1) + [0]]])
def test_structure(tmp_path, bad):
    assert run(tmp_path, bad, bad) == 2


def test_switch(tmp_path, capsys):
    a, b = row(-189), row(-162, "ULS-2")
    assert run(tmp_path, [a, b], [row(-243, "ULS-2"), a]) == 1
    out = capsys.readouterr().out
    assert "84.7222%" in out and "108.9286%" in out
    assert "ULS-2" in out and "223.082" in out


def test_html_escapes_ids_and_rejects_alias(tmp_path):
    sample = row(50, "<script>alert(1)</script>")
    assert run(tmp_path, [sample], [sample]) == 0
    html = (tmp_path / "review.html").read_text(encoding="utf8")
    assert "&lt;script&gt;" in html and "<script>" not in html
    src = tmp_path / "a.csv"
    original = src.read_bytes()
    assert main(["review", str(src), str(src), "--html", str(src)]) == 2
    assert src.read_bytes() == original


def test_missing_key(tmp_path):
    assert run(tmp_path, [row(50), row(60, "ULS-2")], [row(50)]) == 2


def test_shear_governs(tmp_path):
    sample = row(0)
    sample[-1] = -1000
    assert run(tmp_path, [row(10)], [sample]) == 1


def test_json_and_html_share_results(tmp_path, capsys):
    import json

    from ecverify import __version__

    assert run(tmp_path, [row(-189)], [row(-243)]) == 1
    capsys.readouterr()
    args = ["review", str(tmp_path / "a.csv"), str(tmp_path / "b.csv"), "--format", "json"]
    assert main(args) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["version"] == __version__
    assert data["counts"] == {"NEW": 1, "OPEN": 0, "RESOLVED": 0, "WITHIN": 0}
    member = data["members"][0]
    assert member["status"] == "NEW"
    assert member["a"]["my_knm"] == -189
    assert member["b"]["utilization"] == pytest.approx(243 / 223.082)
    assert member["b"]["x_m"] == 3
    html = (tmp_path / "review.html").read_text(encoding="utf8")
    assert __version__ in html and "NEW" in html and "24.21" in html


def test_zero_resistance_serializes_as_null(tmp_path, capsys):
    import json

    b = row(0)
    b[-1] = 1000
    assert run(tmp_path, [row(0)], [b]) == 1
    capsys.readouterr()
    assert (
        main(["review", str(tmp_path / "a.csv"), str(tmp_path / "b.csv"), "--format", "json"]) == 1
    )
    out = capsys.readouterr().out
    assert "Infinity" not in out
    assert json.loads(out)["members"][0]["b"]["utilization"] is None


@pytest.mark.parametrize(
    "index,value",
    [(2, "3.00000000000000000001"), (12, "1e-999"), (13, "1_000"), (8, "0_0"), (0, "B02\nNEW")],
)
def test_reject_lossy_or_ambiguous_inputs(tmp_path, index, value):
    a, b = row(20), row(30)
    b[index] = value
    if index == 0:
        a[index] = value
    assert run(tmp_path, [a], [b]) == 2


def test_version(capsys):
    from ecverify import __version__

    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == "ecverify " + __version__
