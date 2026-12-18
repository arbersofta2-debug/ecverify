"""Check teaching data and optionally a separate ASCII AutoCAD round-trip."""

import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import ezdxf
from build import generate

from ecverify.review import read_schedule


def geometry(path):
    doc = ezdxf.readfile(path)
    assert doc.dxfversion == "AC1024" and doc.units == 6
    assert not path.read_bytes().startswith(b"AutoCAD Binary DXF")

    def point(p):
        return tuple(round(v, 6) for v in p)

    result = []
    for item in doc.modelspace():
        kind = item.dxftype()
        d = item.dxf
        if kind == "LINE":
            data = (point(d.start), point(d.end))
        elif kind == "CIRCLE":
            data = (point(d.center), round(d.radius, 6))
        else:
            assert kind == "TEXT"
            data = (point(d.insert), d.text, round(d.height, 6), d.rotation)
        result.append((kind, d.layer, *data))
    assert Counter(r[0] for r in result) == {"LINE": 8, "TEXT": 18, "CIRCLE": 3}
    assert sorted((r[1], r[2]) for r in result if r[0] == "CIRCLE") == [
        ("ECV-NEW", (3, 4.8, 0)),
        ("ECV-NEW", (3, 7.2, 0)),
        ("ECV-OPEN", (3, 1.2, 0)),
    ]
    return Counter(result)


def check_pair(paths):
    for path, loads in zip(paths, ((42, 36), (42, 54)), strict=True):
        data = read_schedule(path)
        assert len(data) == 26
        for i, w in enumerate(loads, 1):
            for j in range(13):
                x = j / 2
                row = data["B02", f"ULS-{i}", x]
                assert (row.section, row.grade) == ("IPE 300", "S355")
                assert abs(row.moment + w * x * (6 - x) / 2) <= 0.000501
                assert abs(row.shear - w * (3 - x)) <= 0.000501


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--pair", nargs=2, type=Path)
    parser.add_argument("--dxf", type=Path)
    args = parser.parse_args()
    if not __debug__:
        sys.exit("Run without Python optimization to enable assertions")
    with TemporaryDirectory() as folder:
        root = Path(folder)
        generate(root)
        check_pair(args.pair or [root / "formula-A.csv", root / "formula-B.csv"])
        doc = (root / "review.html").read_text(encoding="utf-8")
        for i, status in enumerate(
            ["WITHIN", "NEW", "WITHIN", "NEW", "RESOLVED", "WITHIN", "OPEN", "WITHIN"], 1
        ):
            assert f"<strong>{status}</strong> B{i:02} " in doc
        original = geometry(root / "review-B.dxf")
        if args.dxf:
            assert original == geometry(args.dxf)
        print("PASS: 52 formula comparisons, 8 lines, 3 circles, 18 labels")
