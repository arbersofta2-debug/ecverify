"""Generate a synthetic teaching example in a dedicated directory."""

import csv
import sys
from pathlib import Path

import ezdxf
from ezdxf import zoom

from ecverify.review import FIELDS, compare, read_schedule, review

# ULS-2 intensities in A and B. Only B02 reproduces the plan's load pair.
LOADS = [(32, 34), (36, 54), (40, 45), (46, 56), (53, 38), (35, 39), (56, 52), (38, 44)]


def generate(root):
    root.mkdir(parents=True, exist_ok=True)
    for revision in "AB":
        with (
            (root / f"{revision}.csv").open("w", newline="") as all_rows,
            (root / f"formula-{revision}.csv").open("w", newline="") as single,
        ):
            full, one = csv.writer(all_rows), csv.writer(single)
            full.writerow(FIELDS)
            one.writerow(FIELDS)
            for i, loads in enumerate(LOADS, 1):
                for case, w in enumerate((42, loads["AB".index(revision)]), 1):
                    for j in range(13):
                        x = j / 2
                        row = [
                            f"B{i:02}",
                            f"ULS-{case}",
                            x,
                            "IPE 300",
                            "S355",
                            "EN",
                            "EN1993-1-1:2005",
                            "major-y",
                            0,
                            0,
                            0,
                            0,
                            -w * x * (6 - x) / 2,
                            w * (3 - x),
                        ]
                        full.writerow(row)
                        if i == 2:
                            one.writerow(row)
    if review(root / "A.csv", root / "B.csv", root / "review.html") != 1:
        raise ValueError("Expected current exceedances")
    doc = ezdxf.new("R2010", units=6)
    space = doc.modelspace()
    for layer, color in zip(
        ["NEW", "OPEN", "RESOLVED", "WITHIN", "LABELS"], [1, 30, 4, 3, 7], strict=True
    ):
        doc.layers.add("ECV-" + layer, color=color)

    def label(value, x, y, size=0.21):
        space.add_text(value, height=size, dxfattribs={"layer": "ECV-LABELS"}).set_placement((x, y))

    label("REVISION B   /   STEEL REVIEW", 0, 10, 0.35)
    label("Synthetic teaching example   /   selected checks only   /   metres", 0, 9.45, 0.18)
    a, b = (read_schedule(root / f"{revision}.csv") for revision in "AB")
    for i, item in enumerate(compare(a, b)):
        status = item.status
        y = round((7 - i) * 1.2, 1)
        attrs = {"layer": "ECV-" + status}
        space.add_line((0, y), (6, y), dxfattribs=attrs)
        if status in ("NEW", "OPEN"):
            space.add_circle((item.new[2], y), 0.25, dxfattribs=attrs)
        label(item.member, -0.85, y - 0.1)
        label(status, 6.35, y - 0.1)
    zoom.extents(space, factor=1.15)
    doc.saveas(root / "review-B.dxf")


if __name__ == "__main__":
    generate(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("build/review"))
