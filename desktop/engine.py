"""Batch comparison of saved RFEM tables. No resistance calculations."""

import hashlib
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from ecverify.rfem_table import (
    ParsedRfemTable,
    RfemAxes,
    RfemMemberSpec,
    RfemSignConvention,
    RfemTableSpec,
    RfemUnits,
    _parse_rfem_description,
    get_section,
    parse_rfem_member_table,
)

demo_dir = Path(__file__).resolve().parent / "demo"
units = RfemUnits("m", "kN", "kNm")
extensions = {".tsv", ".txt"}
limit = 50000


@dataclass
class Input:
    side: str
    path: Path
    member: str
    case: str
    data: ParsedRfemTable
    identity: tuple

    @property
    def profile(self):
        return (
            self.data.detail_rows[0].section,
            self.data.start_node,
            self.data.end_node,
            self.data.description_meta.length_m,
        )

    @property
    def label(self):
        section, start, end, length = self.profile
        return f"{section}  ·  {length:f} m  ·  {start} → {end}"


def suggest(stem, side):
    parts = re.split(r"[_ -]+", stem)
    if len(parts) == 3:
        revisions = [i for i, p in enumerate(parts) if p.upper() in ("A", "B")]
        if len(revisions) != 1:
            return "", ""
        if parts.pop(revisions[0]).upper() != side:
            raise ValueError(f"{stem} belongs on the other revision. Check its filename.")
    if len(parts) == 2 and parts[0].upper() in ("A", "B"):
        return "", parts[1] if re.fullmatch(r"LC[0-9]+", parts[1]) else ""
    if len(parts) == 2 and re.fullmatch(r"LC\d+", parts[1], re.I):
        return parts[0], parts[1].upper()
    return "", ""


def batch(paths, side, existing=()):
    seen = {item.identity for item in existing}
    files = []
    for path in paths:
        if path.is_dir():
            group = sorted(
                f for f in path.iterdir() if f.suffix.lower() in extensions and f.is_file()
            )
            if not group:
                raise ValueError(f"{path.name} has no .tsv or .txt tables at the top level.")
            files.extend(group)
        else:
            files.append(path)
    if not files or len(files) + len(existing) > 1000:
        raise ValueError("Choose 1 to 1,000 tables across both revisions.")
    loaded = []
    count = sum(len(i.data.detail_rows) for i in existing)
    for path in files:
        try:
            path = path.resolve(strict=True)
            stat = path.stat()
            identity = (stat.st_dev, stat.st_ino) if stat.st_ino else (path,)
            if identity in seen:
                raise ValueError("File already loaded. Do not reuse a file across both revisions.")
            seen.add(identity)
            if path.suffix.lower() not in extensions or not path.is_file():
                raise ValueError("Choose a saved RFEM internal forces .tsv or .txt file.")
            if stat.st_size > 8_000_000:
                raise ValueError("Table exceeds 8 MB. Export one member and one case per file.")
            with path.open(encoding="utf-8-sig") as f:
                fields = f.readline().split("\t")
            if len(fields) != 10:
                raise ValueError("Expected 10 tab-separated columns without headings.")
            meta = _parse_rfem_description(fields[-1].strip())
            if not meta.section or not meta.length_m or meta.length_m <= 0:
                raise ValueError("Include section and member length in the description column.")
            member, case = suggest(path.stem, side)
            spec = RfemTableSpec(side, path.name, path, member, case, case)
            model = RfemMemberSpec(
                member,
                member,
                get_section(meta.section).name,
                "",
                meta.length_m,
                RfemAxes("start_to_end", "unverified"),
                RfemSignConvention("+My", "+Vz"),
            )
            data = parse_rfem_member_table(spec, model, units)
            rows = data.detail_rows
            if (
                not data.start_node
                or not data.end_node
                or data.start_node == data.end_node
                or rows[0].x_m_dec != 0
                or rows[-1].x_m_dec != meta.length_m
            ):
                raise ValueError("Include both end nodes and stations from 0 to full length in m.")
            count += len(rows)
            if count > limit:
                raise ValueError("Over 50,000 station rows. Compare smaller batches.")
            loaded.append(Input(side, path, member, case, data, identity))
        except (ArithmeticError, ValueError, KeyError, OSError) as exc:
            raise ValueError(f"{path.name} — {exc}") from exc
    return loaded


def num(value: Decimal):
    if value == 0:
        return "0"
    s = format(value, "f")
    return s.rstrip("0").rstrip(".") if "." in s else s


headers = (
    "Finding",
    "Member",
    "Case",
    "x (m)",
    "My A",
    "My B",
    "Δ My",
    "Vz A",
    "Vz B",
    "Δ Vz",
    "Rows A / B",
)


@dataclass(frozen=True)
class Result:
    kind: str
    member: str
    case: str
    station: str
    values: tuple
    lines: str
    note: str

    def cells(self):
        return (self.kind, self.member, self.case, self.station, *self.values, self.lines)


def compare(items):
    tables = {"A": {}, "B": {}}
    profiles = {}
    for i in items:
        if i.side not in tables:
            raise ValueError("Invalid revision")
        for label in (i.member, i.case):
            if not label or len(label) > 55 or not label.isprintable() or label.strip() != label:
                raise ValueError(
                    f"{i.path.name} needs a member and case. Edit the highlighted cells."
                )
        key = (i.member, i.case)
        if key in tables[i.side]:
            raise ValueError(
                f"Duplicate {i.side} pair: {i.member} / {i.case}. Review the filenames."
            )
        if profiles.setdefault((i.side, i.member), i.profile) != i.profile:
            raise ValueError(f"{i.side} · {i.member} has conflicting geometry across cases.")
        if i.path.stat().st_size > 8_000_000 or (
            hashlib.sha256(i.path.read_bytes()).hexdigest() != i.data.sha256
        ):
            raise ValueError(f"{i.path.name} changed on disk. Remove and reload it.")
        tables[i.side][key] = i
    a, b = tables.values()
    if not a or not b:
        raise ValueError("Add files to both revisions.")
    out = []
    for key in sorted(a.keys() | b.keys()):
        left, right = a.get(key), b.get(key)
        desc = "   |   ".join(f"{i.side} · {i.path.name} · {i.label}" for i in (left, right) if i)

        def issue(kind, reason, key=key, desc=desc):
            out.append(Result(kind, *key, "", ("",) * 6, "", reason + "   |   " + desc))

        if not left or not right:
            issue("Only A" if left else "Only B", "Check for a missing export or changed ID.")
            continue
        if left.profile[1:] != right.profile[1:]:
            issue("Blocked", "Length or end nodes differ. No forces compared.")
            continue
        if left.profile[0] != right.profile[0]:
            issue("Section", f"{left.profile[0]} → {right.profile[0]}")
        xs, ys = ({r.x_m_dec: r for r in i.data.detail_rows} for i in (left, right))
        for x in sorted(xs.keys() | ys.keys()):
            p, q = xs.get(x), ys.get(x)
            vals = []
            for attr in ("raw_my_dec", "raw_vz_dec"):
                m, n = (getattr(row, attr) if row else None for row in (p, q))
                vals.extend(
                    [num(m) if p else "", num(n) if q else "", num(n - m) if p and q else ""]
                )
            if p and q:
                kind = "Same" if vals[2] == vals[5] == "0" else "Changed"
            else:
                kind = "Station A" if p else "Station B"
            lines = f"{p.source_line if p else '–'} / {q.source_line if q else '–'}"
            out.append(Result(kind, *key, num(x), tuple(vals), lines, desc))
    return out
