"""Compare paired major-axis bending and shear checks on mapped steel schedules."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from html import escape
from pathlib import Path

from ecverify.core import CheckResult
from ecverify.en1993 import SteelGrade, check_steel_beam_bending_shear, get_section

FIELDS = [
    "member_id",
    "combination",
    "x_m",
    "section",
    "grade",
    "na",
    "edition",
    "axis",
    "n_kn",
    "vy_kn",
    "t_knm",
    "mz_knm",
    "my_knm",
    "vz_kn",
]
Key = tuple[str, str, float]


@dataclass(frozen=True)
class Sample:
    section: str
    grade: str
    moment: float
    shear: float
    check: CheckResult


def read_schedule(path: Path) -> dict[Key, Sample]:
    rows: dict[Key, Sample] = {}
    profiles: dict[str, tuple[str, str]] = {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        if next(reader, None) != FIELDS:
            raise ValueError(f"{path}: expected {','.join(FIELDS)}")
        for fields in reader:
            try:
                if len(fields) != len(FIELDS) or any(not s.strip() for s in fields):
                    raise ValueError("expected 14 populated fields")
                member, case, station, section, grade, *_ = map(str.strip, fields)
                if fields[5:8] != ["EN", "EN1993-1-1:2005", "major-y"]:
                    raise ValueError("expected EN, EN1993-1-1:2005, major-y")
                x, m, v = map(float, (station, fields[12], fields[13]))
                if x < 0 or not all(map(math.isfinite, (x, m, v))):
                    raise ValueError("expected finite forces and nonnegative station")
                if any(not Decimal(s).is_zero() for s in fields[8:12]):
                    raise ValueError("N, Vy, T and Mz must be zero")
                key = member, case, x
                if key in rows:
                    raise ValueError(f"duplicate {key}")
                if profiles.setdefault(member, (section, grade)) != (section, grade):
                    raise ValueError("inconsistent member section or grade")
                result = check_steel_beam_bending_shear(
                    get_section(section), SteelGrade.from_name(grade), abs(m), abs(v)
                )
                # The engine returns +inf when high shear exhausts bending resistance.
                exhausted = result.capacity == 0 and not result.passed
                if not math.isfinite(result.utilization) and not exhausted:
                    raise ValueError("non-finite utilization")
                rows[key] = Sample(section, grade, m, v, result)
            except (ValueError, KeyError, ArithmeticError, InvalidOperation) as error:
                raise ValueError(f"{path}:{reader.line_num}: {error}") from error
    if not rows:
        raise ValueError(f"{path}: no rows")
    return rows


def describe(key: Key, sample: Sample) -> str:
    ratio = (
        "OVER LIMIT (zero bending resistance)"
        if sample.check.capacity == 0
        else f"{sample.check.utilization:.4%}"
    )
    return (
        f"{key[1]} @ {key[2]:g} m | {ratio} | "
        f"My {sample.moment:g} kNm, Vz {sample.shear:g} kN | "
        f"MRd {sample.check.capacity:.3f} kNm"
    )


def review(first: Path, second: Path, html: Path | None = None) -> int:
    a, b = read_schedule(first), read_schedule(second)
    if a.keys() != b.keys():
        raise ValueError(f"unmatched member/case/station {min(a.keys() ^ b.keys())}")
    groups: dict[str, list[Key]] = {}
    for key in sorted(a):
        if (a[key].section, a[key].grade) != (b[key].section, b[key].grade):
            raise ValueError(f"changed section or grade for {key}")
        groups.setdefault(key[0], []).append(key)
    output = []
    cards = []
    failures = 0
    for member, keys in groups.items():
        old = max(keys, key=lambda k: a[k].check.utilization)
        new = max(keys, key=lambda k: b[k].check.utilization)
        before, after = a[old], b[new]
        status = {
            (True, True): "WITHIN",
            (True, False): "NEW",
            (False, True): "RESOLVED",
            (False, False): "OPEN",
        }[before.check.passed, after.check.passed]
        failures += int(not after.check.passed)
        name = f"{member} / {after.section} {after.grade}"
        left, right = describe(old, before), describe(new, after)
        output.append(f"{name} {status}\n  A {left}\n  B {right}")
        rows = "".join(
            f"<tr><td>{escape(describe(k, a[k]))}</td><td>{escape(describe(k, b[k]))}</td></tr>"
            for k in keys
        )
        cards.append(
            f'<article class="{status}"><strong>{status}</strong> {escape(name)}'
            f"<p>A &nbsp; {escape(left)}</p><p>B &nbsp; {escape(right)}</p>"
            f"<details><summary>Compare {len(keys)} paired rows</summary>"
            f"<table><tr><th>A</th><th>B</th></tr>{rows}</table></details></article>"
        )
    if html:
        if html.suffix.lower() not in (".html", ".htm") or any(
            html.exists() and html.samefile(p) for p in (first, second)
        ):
            raise ValueError("use a separate HTML output file")
        html.write_text(
            """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Steel revision review</title><style>
body{background:#eef3f5;color:#163443;font:16px/1.5 system-ui;margin:5% auto;
max-width:980px;padding:0 16px;font-variant-numeric:tabular-nums}
article{margin:18px 0;background:white;padding:20px;border-left:5px solid #087868}
strong{color:#087868;margin-right:1em}.NEW,.OPEN{border-color:#b03918}
.NEW strong,.OPEN strong{color:#b03918}summary{cursor:pointer;color:#135a92}
details{overflow:auto}td,th{padding:8px;text-align:left;border-bottom:1px solid #ddd}
@media print{article{break-inside:avoid}}
</style><h1>Steel revision review</h1>EN 1993-1-1:2005 · EN preset · major-y
<p>Selected cross-section checks only. Verify mapping, stability and unreported stations
separately. Status compares governing utilization across supplied rows.</p>"""
            + f"<h2>{failures} of {len(groups)} over limit in B</h2>"
            + "".join(cards)
            + "</html>",
            encoding="utf-8",
        )
    print("\n".join(output))
    return int(bool(failures))
