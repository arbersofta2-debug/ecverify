"""Offline inventory comparison. Never assign a structural status to a difference."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ecverify import __version__
from ecverify.coverage import (
    _no_duplicate_object_keys,
    _require_identifier,
    evaluate_rows_coverage,
    load_scope,
)
from ecverify.review import ForceRow, Key, read_force_rows
from ecverify.rfem_table import _RECEIPT, AUDIT_CSV_FIELDS, SUPPORTED_TABLE_FORMAT


@dataclass
class Member:
    cases: dict[str, dict[float, int]] = field(default_factory=dict)
    section: str | None = None
    grade: str | None = None
    source: str | None = None

    def lines(self, case: str | None, x: float | None) -> list[int]:
        groups = self.cases.values() if case is None else [self.cases.get(case, {})]
        return sorted(
            line
            for stations in groups
            for line in (stations.values() if x is None else [stations.get(x, 0)])
            if line
        )


@dataclass
class Inventory:
    members: dict[str, Member] = field(default_factory=dict)
    rows: dict[Key, ForceRow] = field(default_factory=dict)
    trace: dict[int, dict[str, str]] = field(default_factory=dict)

    def add(self, key: Key, row: ForceRow | None = None) -> None:
        mid, case, x = key
        member = self.members.setdefault(mid, Member())
        stations = member.cases.setdefault(case, {})
        if x in stations:
            raise ValueError(
                f"duplicate key {key} on lines {stations[x]}, {row.line if row else 0}"
            )
        stations[x] = row.line if row else 0
        if row:
            self.rows[key] = row
            member.section, member.grade = row.section, row.grade

    @classmethod
    def planned(cls, keys: Iterable[Key]) -> Inventory:
        result = cls()
        for key in keys:
            result.add(key)
        return result


def _json(path: Path) -> dict[str, object]:
    data = json.loads(
        path.read_text(encoding="utf-8-sig"), object_pairs_hook=_no_duplicate_object_keys
    )
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: expected JSON object")
    return data


def _trace(path: Path, inv: Inventory, side: str) -> None:
    """Use only an intact promoted schedule and its own sibling audit."""
    if path.name != f"{side}.csv":
        raise ValueError(f"expected RFEM {side}.csv")
    receipt = _json(path.parent / _RECEIPT)
    audit = path.parent / "audit.json"
    mapping = path.parent / "mapping_audit.csv"
    for file in (path, audit, mapping):
        if hashlib.sha256(file.read_bytes()).hexdigest() != receipt.get(file.name):
            raise ValueError(f"{file.name}: RFEM receipt mismatch")
    meta = _json(audit)
    if meta.get("format") != SUPPORTED_TABLE_FORMAT or meta.get("promoted") is not True:
        raise ValueError("expected promoted RFEM import")
    with mapping.open(encoding="utf8", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if reader.fieldnames != AUDIT_CSV_FIELDS:
            raise ValueError("expected RFEM mapping audit header")
        for record in reader:
            if None in record or None in record.values():
                raise ValueError("invalid mapping row")
            if record["revision"] != side:
                continue
            line = int(record["target_line"])
            key = record["member_id"], record["combination"], float(record["x_m"])
            row = inv.rows.get(key)
            if (
                record["target_file"] != path.name
                or line in inv.trace
                or not row
                or row.line != line
                or row.moment != float(record["my_knm"])
                or row.shear != float(record["vz_kn"])
            ):
                raise ValueError(f"RFEM mapping mismatch at {side} line {line}")
            member = inv.members[key[0]]
            source = _require_identifier(record["source_member"], "source_member")
            if member.source and member.source != source:
                raise ValueError("ambiguous RFEM source member")
            member.source = source
            inv.trace[line] = {
                k: record[k]
                for k in (
                    "source_member",
                    "source_case",
                    "source_file",
                    "source_line",
                    "axes",
                    "sign_convention",
                )
            }
    if len(inv.trace) != len(inv.rows):
        raise ValueError(f"incomplete mapping for {side}")


def _renames(path: Path | None, a: Inventory, b: Inventory) -> dict[str, str]:
    if path is None:
        return {}
    spec = _json(path)
    pairs = spec.get("pairs")
    if (
        set(spec) != {"version", "pairs"}
        or type(spec["version"]) is not int
        or spec["version"] != 1
        or not isinstance(pairs, list)
        or not pairs
    ):
        raise ValueError("expected version 1 map with nonempty pairs")
    result: dict[str, str] = {}
    targets: set[str] = set()
    for pair in pairs:
        if not isinstance(pair, dict) or set(pair) != {"from", "to"}:
            raise ValueError("map entries require from and to")
        old = _require_identifier(pair["from"], "from")
        new = _require_identifier(pair["to"], "to")
        if (
            old not in a.members
            or new not in b.members
            or old in b.members
            or new in a.members
            or old in result
            or new in targets
        ):
            raise ValueError(f"unknown or ambiguous renumbering {old} -> {new}")
        result[old] = new
        targets.add(new)
    return result


@dataclass
class Finding:
    kind: str
    member_a: str | None
    member_b: str | None
    case: str | None
    x_m: float | None
    before: object
    after: object
    lines_a: list[int]
    lines_b: list[int]
    action: str


def _compare(
    a: Inventory, b: Inventory, renames: dict[str, str], forces: bool = False
) -> list[Finding]:
    findings: list[Finding] = []
    matched: set[str] = set()
    for old, left in a.members.items():
        new = renames.get(old, old)
        right = b.members.get(new)
        if right is None:
            findings.append(
                Finding(
                    "member_only_a",
                    old,
                    None,
                    None,
                    None,
                    old,
                    None,
                    left.lines(None, None),
                    [],
                    "Check B export, removal or renumbering.",
                )
            )
            continue
        matched.add(new)
        for kind, before, after, action in (
            ("renumbered", old, new, "Confirm the ID mapping."),
            ("section_changed", left.section, right.section, "Check the revised section."),
            ("grade_changed", left.grade, right.grade, "Check the material specification."),
            ("rfem_number_changed", left.source, right.source, "Verify the RFEM member mapping."),
        ):
            if before != after:
                findings.append(
                    Finding(
                        kind,
                        old,
                        new,
                        None,
                        None,
                        before,
                        after,
                        left.lines(None, None),
                        right.lines(None, None),
                        action,
                    )
                )
        for case in left.cases.keys() | right.cases.keys():
            xs = left.cases.get(case, {})
            ys = right.cases.get(case, {})
            if not xs or not ys:
                findings.append(
                    Finding(
                        "case_only_a" if xs else "case_only_b",
                        old,
                        new,
                        case,
                        None,
                        case if xs else None,
                        case if ys else None,
                        left.lines(case, None),
                        right.lines(case, None),
                        "Check case selection and the load register.",
                    )
                )
                continue
            for x in xs.keys() ^ ys.keys():
                findings.append(
                    Finding(
                        "station_only_a" if x in xs else "station_only_b",
                        old,
                        new,
                        case,
                        x,
                        x if x in xs else None,
                        x if x in ys else None,
                        left.lines(case, x),
                        right.lines(case, x),
                        "Check output divisions and origin.",
                    )
                )
            if a.trace and b.trace:

                def convention(trace: dict[str, str]) -> list[str]:
                    return [trace["axes"], trace["sign_convention"]]

                left_frame = convention(a.trace[next(iter(xs.values()))])
                right_frame = convention(b.trace[next(iter(ys.values()))])
                if left_frame != right_frame:
                    findings.append(
                        Finding(
                            "convention_changed",
                            old,
                            new,
                            case,
                            None,
                            left_frame,
                            right_frame,
                            left.lines(case, None),
                            right.lines(case, None),
                            "Check axes and signs. Force comparison skipped for this case.",
                        )
                    )
                    continue
            if forces:
                for x in xs.keys() & ys.keys():
                    first, second = a.rows[old, case, x], b.rows[new, case, x]
                    before_pair = [first.moment, first.shear]
                    after_pair = [second.moment, second.shear]
                    if before_pair != after_pair:
                        findings.append(
                            Finding(
                                "forces_changed",
                                old,
                                new,
                                case,
                                x,
                                before_pair,
                                after_pair,
                                [first.line],
                                [second.line],
                                "Verify case identity, units, origin and local axes.",
                            )
                        )
    for new in b.members.keys() - matched:
        findings.append(
            Finding(
                "member_only_b",
                None,
                new,
                None,
                None,
                None,
                new,
                [],
                b.members[new].lines(None, None),
                "Check A export, addition or renumbering.",
            )
        )
    return sorted(
        findings,
        key=lambda f: (
            f.member_a or f.member_b or "",
            f.kind,
            f.case or "",
            f.x_m if f.x_m is not None else -1,
        ),
    )


def _text(f: Finding) -> str:
    return (
        f"{f.kind} {f.member_a or '-'} -> {f.member_b or '-'} "
        f"{f.case or ''} {str(f.x_m) + ' m' if f.x_m is not None else ''} "
        f"{f.before} -> {f.after} | A lines {f.lines_a} B lines {f.lines_b} | {f.action}"
    )


def run_diff(
    first: Path,
    second: Path,
    scope_a: Path | None = None,
    scope_b: Path | None = None,
    mapping: Path | None = None,
    *,
    forces: bool = False,
    rfem: bool = False,
    as_json: bool = False,
) -> int:
    if (scope_a is None) != (scope_b is None):
        raise ValueError("supply --scope-a and --scope-b together")
    a, b = Inventory(), Inventory()
    scopes = {}
    plans = {}
    coverage = "unchecked"
    details = []
    for side, path, scope_path, inv in (("A", first, scope_a, a), ("B", second, scope_b, b)):
        rows = read_force_rows(path, allow_empty=scope_path is not None)
        for row in rows:
            inv.add(row.key, row)
        if rfem:
            _trace(path, inv, side)
        if scope_path:
            scope = load_scope(scope_path)
            check = evaluate_rows_coverage(rows, scope, side=side)
            plans[side] = Inventory.planned(scope.expected_keys)
            scopes[side] = check.to_dict()
            details.extend(check.render_lines())
            if coverage != "incomplete":
                coverage = "complete" if check.complete else "incomplete"
    renames = _renames(mapping, a, b)
    changes = _compare(a, b, renames, forces)
    planned = _compare(plans["A"], plans["B"], {}) if plans else []
    ids_a = sorted({f.member_a for f in changes if f.member_a})
    ids_b = sorted({f.member_b for f in changes if f.member_b})
    selection = {}
    traces = {}
    if rfem:
        for side, inv, ids in (("A", a, ids_a), ("B", b, ids_b)):
            selection[side] = sorted({source for i in ids if (source := inv.members[i].source)})
            traces[side] = inv.trace
    note = "Inventory only. "
    note += (
        "Signed pairs [My kNm, Vz kN] at matching keys only. Verify axes and units."
        if forces
        else "Force values excluded. Use --forces to compare signed pairs."
    )
    counts = dict(sorted(Counter(f.kind for f in changes).items()))
    blocked = forces and "convention_changed" in counts
    if as_json:
        print(
            json.dumps(
                {
                    "version": __version__,
                    "coverage": coverage,
                    "scopes": scopes,
                    "planned": [asdict(f) for f in planned],
                    "findings": [asdict(f) for f in changes],
                    "counts": counts,
                    "affected_members": len({(f.member_a, f.member_b) for f in changes}),
                    "members": {"A": ids_a, "B": ids_b},
                    "rfem_members": selection,
                    "source_by_line": traces,
                    "note": note,
                },
                allow_nan=False,
                indent=2,
            )
        )
    else:
        print(f"Coverage {coverage}. {note}")
        for line in details:
            print(line)
        for f in planned:
            print("Declared", _text(f))
        print(
            f"Observed {len(changes)} findings across "
            f"{len({(f.member_a, f.member_b) for f in changes})} affected members"
        )
        for kind, count in counts.items():
            print(f"{kind}: {count}")
        for f in changes:
            print(_text(f))
        for label, ids in (("A", ids_a), ("B", ids_b)):
            print(f"{label} marks: {', '.join(ids)}")
            if rfem:
                print(f"{label} RFEM members: {', '.join(selection[label])}")
    return 2 if blocked or coverage == "incomplete" else int(bool(changes))
