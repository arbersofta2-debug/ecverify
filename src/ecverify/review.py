"""Compare paired major-axis bending and shear checks on mapped steel schedules."""

from __future__ import annotations

import csv
import json
import math
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile

from ecverify import __version__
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


@dataclass(frozen=True)
class ScheduleRow:
    line: int
    key: Key
    sample: Sample


def _decimal(value: str) -> Decimal:
    if not re.fullmatch(
        r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", value.strip()
    ):
        raise ValueError(f"invalid decimal {value!r}")
    return Decimal(value)


def _number(value: str) -> float:
    exact = _decimal(value)
    number = float(exact)
    if not math.isfinite(number) or Decimal(str(number)) != exact:
        raise ValueError(f"precision loss converting {value!r}")
    return 0.0 if number == 0 else number


@dataclass(frozen=True)
class ForceRow:
    line: int
    key: Key
    section: str
    grade: str
    moment: float
    shear: float


def read_force_rows(path: Path, *, allow_empty: bool = False) -> list[ForceRow]:
    rows: list[ForceRow] = []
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
                if any(not field.isprintable() for field in fields):
                    raise ValueError("control characters in CSV fields")
                x, m, v = map(_number, (station, fields[12], fields[13]))
                if x < 0:
                    raise ValueError("expected nonnegative station")
                if any(not _decimal(s).is_zero() for s in fields[8:12]):
                    raise ValueError("N, Vy, T and Mz must be zero")
                key = member, case, x
                if profiles.setdefault(member, (section, grade)) != (section, grade):
                    raise ValueError("inconsistent member section or grade")
                rows.append(ForceRow(reader.line_num, key, section, grade, m, v))
            except (ValueError, KeyError, ArithmeticError, InvalidOperation) as error:
                raise ValueError(f"{path}:{reader.line_num}: {error}") from error
    if not rows and not allow_empty:
        raise ValueError(f"{path}: no rows")
    return rows


def read_schedule_rows(path: Path, *, allow_empty: bool = False) -> list[ScheduleRow]:
    rows = []
    for row in read_force_rows(path, allow_empty=allow_empty):
        try:
            result = check_steel_beam_bending_shear(
                get_section(row.section),
                SteelGrade.from_name(row.grade),
                abs(row.moment),
                abs(row.shear),
            )
            exhausted = result.capacity == 0 and not result.passed
            if not math.isfinite(result.utilization) and not exhausted:
                raise ValueError("non-finite utilization")
            sample = Sample(row.section, row.grade, row.moment, row.shear, result)
            rows.append(ScheduleRow(row.line, row.key, sample))
        except (ValueError, KeyError, ArithmeticError, InvalidOperation) as error:
            raise ValueError(f"{path}:{row.line}: {error}") from error
    return rows


def read_schedule(path: Path) -> dict[Key, Sample]:
    rows: dict[Key, Sample] = {}
    for item in read_schedule_rows(path, allow_empty=False):
        if item.key in rows:
            raise ValueError(f"{path}:{item.line}: duplicate {item.key}")
        rows[item.key] = item.sample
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


@dataclass(frozen=True)
class MemberReview:
    member: str
    keys: list[Key]
    old: Key
    new: Key
    status: str


def compare(a: dict[Key, Sample], b: dict[Key, Sample]) -> list[MemberReview]:
    """Pair every station before computing the governing point in each revision."""
    if a.keys() != b.keys():
        missing = min(a.keys() ^ b.keys())
        side = "B" if missing in a else "A"
        raise ValueError(f"unmatched member/case/station {missing} missing in {side}")
    groups: dict[str, list[Key]] = {}
    for key in sorted(a):
        if (a[key].section, a[key].grade) != (b[key].section, b[key].grade):
            raise ValueError(f"changed section or grade for {key}")
        groups.setdefault(key[0], []).append(key)
    reviews = []
    for member, keys in groups.items():
        old = max(keys, key=lambda k: a[k].check.utilization)
        new = max(keys, key=lambda k: b[k].check.utilization)
        status = {
            (True, True): "WITHIN",
            (True, False): "NEW",
            (False, True): "RESOLVED",
            (False, False): "OPEN",
        }[a[old].check.passed, b[new].check.passed]
        reviews.append(MemberReview(member, keys, old, new, status))
    return reviews


def _point(key: Key, sample: Sample) -> dict[str, object]:
    return {
        "combination": key[1],
        "x_m": key[2],
        "my_knm": sample.moment,
        "vz_kn": sample.shear,
        "m_rd_knm": sample.check.capacity,
        "passed": sample.check.passed,
        "utilization": sample.check.utilization if sample.check.capacity else None,
    }


def _write_report(path: Path, body: str) -> None:
    # Replace only after a complete write, including when the filesystem is full.
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        temp.write_text(body, encoding="utf-8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def review(first: Path, second: Path, html: Path | None = None, *, as_json: bool = False) -> int:
    a, b = read_schedule(first), read_schedule(second)
    members = compare(a, b)
    counts = {status: 0 for status in ("NEW", "OPEN", "RESOLVED", "WITHIN")}
    output = []
    cards = []
    records = []
    for item in members:
        member, keys, status = item.member, item.keys, item.status
        counts[status] += 1
        before, after = a[item.old], b[item.new]
        name = f"{member} / {after.section} {after.grade}"
        if as_json:
            records.append(
                {
                    "member_id": member,
                    "section": after.section,
                    "grade": after.grade,
                    "status": status,
                    "paired_rows": len(keys),
                    "a": _point(item.old, before),
                    "b": _point(item.new, after),
                }
            )
        left, right = describe(item.old, before), describe(item.new, after)
        output.append(f"{name} {status}\n  A {left}\n  B {right}")
        if html is None:
            continue
        delta = after.check.utilization - before.check.utilization
        change = f"{delta * 100:+.2f} pp" if math.isfinite(delta) else "No finite change"
        rows = "".join(
            f"<tr><td>{escape(describe(k, a[k]))}</td><td>{escape(describe(k, b[k]))}</td></tr>"
            for k in keys
        )
        cards.append(
            f'<article class="{status}"><strong>{status}</strong> {escape(name)}'
            f"<span>{change}</span><p>A &nbsp; {escape(left)}</p><p>B &nbsp; {escape(right)}</p>"
            f"<details><summary>Compare {len(keys)} paired rows</summary>"
            f"<table><tr><th>A</th><th>B</th></tr>{rows}</table></details></article>"
        )
    failures = counts["NEW"] + counts["OPEN"]
    if html:
        if html.suffix.lower() not in (".html", ".htm") or any(
            html.exists() and html.samefile(p) for p in (first, second)
        ):
            raise ValueError("use a separate HTML output file")
        filters = "".join(f'<option value="{k}">{k} ({v})</option>' for k, v in counts.items())
        _write_report(
            html,
            _HEADER
            + f"<small>ecverify {__version__} · {len(a)} paired rows</small>"
            + f"<h1>{failures} of {len(members)} over limit in B</h1>"
            + "<label>Show <select onchange=\"document.querySelectorAll('article').forEach("
            + 'a => a.hidden = !!this.value &amp;&amp; a.className !== this.value)">'
            + f'<option value="">All members</option>{filters}</select></label>'
            + "<p>Change in percentage points (pp) compares the governing rows.</p>"
            + "".join(cards)
            + "</main></html>",
        )
    if as_json:
        print(
            json.dumps(
                {"version": __version__, "counts": counts, "members": records},
                allow_nan=False,
                indent=2,
            )
        )
    else:
        print("\n".join(output))
    return int(bool(failures))


_HEADER = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Steel revision review</title><style>
body{background:#eef3f5;color:#163443;font:16px/1.5 system-ui;margin:5% auto;
max-width:980px;padding:0 16px;font-variant-numeric:tabular-nums}
article{margin:18px 0;background:white;padding:20px;border-left:5px solid #087868;
overflow-wrap:anywhere}
strong{color:#087868;margin-right:1em}.NEW,.OPEN{border-color:#b03918}
.NEW strong,.OPEN strong{color:#b03918}summary{cursor:pointer;color:#135a92}
details{overflow:auto}td,th{padding:8px;text-align:left;border-bottom:1px solid #ddd}
select,span{padding:.35em .7em;font:inherit;border-radius:.3em;background:#eef3f5}
span{display:inline-block;margin-left:1em}h1{line-height:1.15}
@media print{article{break-inside:avoid}article[hidden]{display:block}label{display:none}}
</style><main><b>STEEL REVISION REVIEW</b> · EN 1993-1-1:2005 · EN preset · major-y
<p>Selected cross-section checks only. Verify mapping, stability and unreported stations
separately. Status compares governing utilization across supplied rows.</p>"""
