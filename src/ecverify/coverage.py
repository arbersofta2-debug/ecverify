"""Independent result-coverage validation for mapped steel force schedules."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Literal

from ecverify import __version__
from ecverify.review import ForceRow, Key, ScheduleRow, _decimal, _number, read_schedule_rows

SUPPORTED_SCOPE_VERSION = 1
COVERAGE_NOTE = (
    "Scope coverage checks only whether declared rows exist; it is not a structural "
    "capacity check. Verify the scope against the analysis plan."
)
UnexpectedReason = Literal["undeclared_member", "undeclared_case", "undeclared_station"]


def format_station(x_m: float) -> str:
    """Format an IEEE-754 float station without scientific notation or lossy rounding."""
    normalized = Decimal(str(x_m)).normalize()
    rendered = format(normalized, "f")
    return "0" if rendered == "-0" else rendered


def _no_duplicate_object_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _require_identifier(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string")
    if not value or value != value.strip() or not value.isprintable():
        raise ValueError(
            f"{field_name} must be a non-empty printable string without surrounding spaces"
        )
    return value


def _parse_nonnegative_station(value: object, context: str) -> float:
    if not isinstance(value, str):
        raise ValueError(f"{context}: station must be a decimal string, got {value!r}")
    if not value or value != value.strip() or not value.isprintable():
        raise ValueError(f"{context}: station {value!r} must not contain extra whitespace")
    exact = _decimal(value)
    if exact < 0 or exact.is_signed():
        raise ValueError(f"{context}: station {value!r} must be nonnegative")
    return _number(value)


def _require_exact_keys(
    mapping: dict[str, object], expected: set[str], context: str
) -> None:
    missing = expected - set(mapping)
    if missing:
        raise ValueError(f"{context}: missing field(s): {', '.join(sorted(missing))}")
    extra = set(mapping) - expected
    if extra:
        raise ValueError(f"{context}: unexpected field(s): {', '.join(sorted(extra))}")


@dataclass(frozen=True)
class ScopeCase:
    combination: str
    stations_m: tuple[float, ...]


@dataclass(frozen=True)
class ScopeMember:
    member_id: str
    cases: tuple[ScopeCase, ...]


@dataclass(frozen=True)
class ScopeSpec:
    version: int
    members: tuple[ScopeMember, ...]

    @property
    def declared_members(self) -> tuple[str, ...]:
        return tuple(m.member_id for m in self.members)

    @property
    def declared_cases(self) -> tuple[tuple[str, str], ...]:
        return tuple(
            (m.member_id, c.combination) for m in self.members for c in m.cases
        )

    @property
    def expected_keys(self) -> tuple[Key, ...]:
        return tuple(
            (m.member_id, c.combination, x)
            for m in self.members
            for c in m.cases
            for x in c.stations_m
        )


def parse_scope_data(data: object, *, source: str = "<scope>") -> ScopeSpec:
    """Validate an already-parsed JSON scope object (without duplicate key suppression)."""
    if not isinstance(data, dict):
        raise ValueError(f"{source}: scope root must be a JSON object")
    _require_exact_keys(data, {"version", "members"}, source)

    version = data["version"]
    if type(version) is not int:
        raise ValueError(f"{source}: scope 'version' must be integer 1, got {version!r}")
    if version != SUPPORTED_SCOPE_VERSION:
        raise ValueError(
            f"{source}: unsupported scope version {version} (expected {SUPPORTED_SCOPE_VERSION})"
        )

    raw_members = data["members"]
    if not isinstance(raw_members, list) or not raw_members:
        raise ValueError(f"{source}: 'members' must be a non-empty list")

    parsed_members: list[ScopeMember] = []
    seen_members: set[str] = set()
    for index, raw_member in enumerate(raw_members, 1):
        m_ctx = f"{source}: members[{index}]"
        if not isinstance(raw_member, dict):
            raise ValueError(f"{m_ctx}: member entry must be a JSON object")
        _require_exact_keys(raw_member, {"member_id", "cases"}, m_ctx)

        member_id = _require_identifier(raw_member["member_id"], f"{m_ctx}.member_id")
        if member_id in seen_members:
            raise ValueError(f"{source}: duplicate member_id {member_id!r} in scope")
        seen_members.add(member_id)

        raw_cases = raw_member["cases"]
        if not isinstance(raw_cases, list) or not raw_cases:
            raise ValueError(f"{source}: member {member_id!r} 'cases' must be a non-empty list")

        parsed_cases: list[ScopeCase] = []
        seen_cases: set[str] = set()
        for c_index, raw_case in enumerate(raw_cases, 1):
            c_ctx = f"{source}: member {member_id!r} cases[{c_index}]"
            if not isinstance(raw_case, dict):
                raise ValueError(f"{c_ctx}: case entry must be a JSON object")
            _require_exact_keys(raw_case, {"combination", "stations_m"}, c_ctx)

            combination = _require_identifier(raw_case["combination"], f"{c_ctx}.combination")
            if combination in seen_cases:
                raise ValueError(
                    f"{source}: member {member_id!r} duplicate combination {combination!r}"
                )
            seen_cases.add(combination)

            raw_stations = raw_case["stations_m"]
            if not isinstance(raw_stations, list) or not raw_stations:
                raise ValueError(
                    f"{source}: member {member_id!r} case {combination!r} "
                    "'stations_m' must be a non-empty list"
                )

            stations: list[float] = []
            seen_stations: set[float] = set()
            s_ctx = f"{source}: member {member_id!r} case {combination!r}"
            for raw_station in raw_stations:
                station_val = _parse_nonnegative_station(raw_station, s_ctx)
                if station_val in seen_stations:
                    raise ValueError(
                        f"{s_ctx}: duplicate station {raw_station!r} "
                        f"({format_station(station_val)} m)"
                    )
                seen_stations.add(station_val)
                stations.append(station_val)

            parsed_cases.append(
                ScopeCase(
                    combination=combination,
                    stations_m=tuple(sorted(stations)),
                )
            )

        parsed_members.append(
            ScopeMember(
                member_id=member_id,
                cases=tuple(sorted(parsed_cases, key=lambda item: item.combination)),
            )
        )

    return ScopeSpec(
        version=version,
        members=tuple(sorted(parsed_members, key=lambda item: item.member_id)),
    )


def load_scope(path: Path) -> ScopeSpec:
    """Load and strictly validate a JSON coverage scope file."""
    text = path.read_text(encoding="utf-8-sig")
    try:
        raw = json.loads(text, object_pairs_hook=_no_duplicate_object_keys)
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error
    return parse_scope_data(raw, source=str(path))


def _key_dict(key: Key) -> dict[str, object]:
    return {"member_id": key[0], "combination": key[1], "x_m": key[2]}


def _case_dict(case_key: tuple[str, str]) -> dict[str, str]:
    return {"member_id": case_key[0], "combination": case_key[1]}


@dataclass(frozen=True)
class UnexpectedKey:
    member_id: str
    combination: str
    x_m: float
    reason: UnexpectedReason
    lines: tuple[int, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "member_id": self.member_id,
            "combination": self.combination,
            "x_m": self.x_m,
            "reason": self.reason,
            "lines": list(self.lines),
        }


@dataclass(frozen=True)
class DuplicateKey:
    member_id: str
    combination: str
    x_m: float
    lines: tuple[int, ...]

    @property
    def occurrences(self) -> int:
        return len(self.lines)

    def to_dict(self) -> dict[str, object]:
        return {
            "member_id": self.member_id,
            "combination": self.combination,
            "x_m": self.x_m,
            "occurrences": self.occurrences,
            "lines": list(self.lines),
        }


@dataclass(frozen=True)
class SideCoverage:
    side: str
    expected_rows: int
    observed_rows: int
    unique_observed_rows: int
    missing_members: tuple[str, ...]
    missing_cases: tuple[tuple[str, str], ...]
    missing: tuple[Key, ...]
    unexpected: tuple[UnexpectedKey, ...]
    duplicates: tuple[DuplicateKey, ...]

    @property
    def complete(self) -> bool:
        return not (self.missing or self.unexpected or self.duplicates)

    def to_dict(self) -> dict[str, object]:
        return {
            "side": self.side,
            "complete": self.complete,
            "expected_rows": self.expected_rows,
            "observed_rows": self.observed_rows,
            "unique_observed_rows": self.unique_observed_rows,
            "missing_members": list(self.missing_members),
            "missing_cases": [_case_dict(c) for c in self.missing_cases],
            "missing": [_key_dict(k) for k in self.missing],
            "unexpected": [u.to_dict() for u in self.unexpected],
            "duplicates": [d.to_dict() for d in self.duplicates],
        }

    def render_lines(self) -> list[str]:
        lines = [
            f"  {self.side}: expected {self.expected_rows}, "
            f"observed {self.observed_rows} ({self.unique_observed_rows} unique) | "
            f"missing {len(self.missing)}, unexpected {len(self.unexpected)}, "
            f"duplicates {len(self.duplicates)}"
        ]
        for member_id in self.missing_members:
            lines.append(f"    - missing member: {member_id}")
        for member_id, combination in self.missing_cases:
            lines.append(f"    - missing load case: {member_id} / {combination}")
        for member_id, combination, x_m in self.missing:
            lines.append(
                f"    - missing station: {member_id} / {combination} @ {format_station(x_m)} m"
            )
        for item in self.unexpected:
            reason_label = item.reason.replace("_", " ")
            line_label = _format_lines(item.lines)
            lines.append(
                f"    - unexpected row ({reason_label}): "
                f"{item.member_id} / {item.combination} @ {format_station(item.x_m)} m "
                f"({line_label})"
            )
        for dup in self.duplicates:
            lines.append(
                f"    - duplicate row: "
                f"{dup.member_id} / {dup.combination} @ {format_station(dup.x_m)} m "
                f"({dup.occurrences} occurrences: {_format_lines(dup.lines)})"
            )
        return lines

    def to_text(self, *, include_note: bool = True) -> str:
        header = "COVERAGE COMPLETE" if self.complete else "COVERAGE INCOMPLETE"
        lines = [f"{header} | side {self.side}", *self.render_lines()]
        if include_note:
            lines.append(f"Note: {COVERAGE_NOTE}")
        return "\n".join(lines)


@dataclass(frozen=True)
class PairCoverageReport:
    scope_version: int
    expected_members: int
    expected_cases: int
    expected_rows: int
    side_a: SideCoverage
    side_b: SideCoverage
    shared_missing_members: tuple[str, ...]
    shared_missing_cases: tuple[tuple[str, str], ...]
    shared_missing: tuple[Key, ...]
    note: str = COVERAGE_NOTE

    @property
    def complete(self) -> bool:
        return self.side_a.complete and self.side_b.complete

    def to_dict(self) -> dict[str, object]:
        return {
            "version": __version__,
            "scope_version": self.scope_version,
            "complete": self.complete,
            "expected_members": self.expected_members,
            "expected_cases": self.expected_cases,
            "expected_rows": self.expected_rows,
            "shared_missing_members": list(self.shared_missing_members),
            "shared_missing_cases": [_case_dict(c) for c in self.shared_missing_cases],
            "shared_missing": [_key_dict(k) for k in self.shared_missing],
            "sides": {
                self.side_a.side: self.side_a.to_dict(),
                self.side_b.side: self.side_b.to_dict(),
            },
            "note": self.note,
        }

    def to_text(self) -> str:
        header_state = "COVERAGE COMPLETE" if self.complete else "COVERAGE INCOMPLETE"
        member_word = "member" if self.expected_members == 1 else "members"
        case_word = "case" if self.expected_cases == 1 else "cases"
        row_word = "row" if self.expected_rows == 1 else "rows"
        lines = [
            f"{header_state} | scope v{self.scope_version} "
            f"({self.expected_members} {member_word}, {self.expected_cases} {case_word}, "
            f"{self.expected_rows} expected {row_word} per revision)"
        ]
        if (
            self.shared_missing_members
            or self.shared_missing_cases
            or self.shared_missing
        ):
            shared_count = len(self.shared_missing)
            shared_word = "row" if shared_count == 1 else "rows"
            lines.append(
                f"  Shared omissions in {self.side_a.side} and {self.side_b.side} "
                f"({shared_count} missing {shared_word}):"
            )
            for member_id in self.shared_missing_members:
                lines.append(f"    - missing member: {member_id}")
            for member_id, combination in self.shared_missing_cases:
                lines.append(f"    - missing load case: {member_id} / {combination}")
            for member_id, combination, x_m in self.shared_missing:
                lines.append(
                    f"    - missing station: {member_id} / {combination} @ {format_station(x_m)} m"
                )

        for side in (self.side_a, self.side_b):
            lines.extend(side.render_lines())
        lines.append(f"Note: {self.note}")
        return "\n".join(lines)


def _format_lines(line_numbers: Sequence[int]) -> str:
    if len(line_numbers) == 1:
        return f"line {line_numbers[0]}"
    return "lines " + ", ".join(str(n) for n in line_numbers)


def evaluate_rows_coverage(
    rows: Sequence[ScheduleRow | ForceRow],
    scope: ScopeSpec,
    *,
    side: str = "A",
) -> SideCoverage:
    """Compare parsed CSV rows with line numbers against an independent scope specification."""
    declared_members = set(scope.declared_members)
    declared_cases = set(scope.declared_cases)
    expected_keys = scope.expected_keys
    expected_key_set = set(expected_keys)

    lines_by_key: dict[Key, list[int]] = {}
    for row in rows:
        lines_by_key.setdefault(row.key, []).append(row.line)

    observed_members = {key[0] for key in lines_by_key}
    observed_cases = {(key[0], key[1]) for key in lines_by_key}

    missing_members = tuple(m for m in scope.declared_members if m not in observed_members)
    missing_cases = tuple(c for c in scope.declared_cases if c not in observed_cases)
    missing = tuple(k for k in expected_keys if k not in lines_by_key)

    unexpected_items: list[UnexpectedKey] = []
    duplicate_items: list[DuplicateKey] = []
    for key in sorted(lines_by_key):
        key_lines = tuple(lines_by_key[key])
        if key not in expected_key_set:
            if key[0] not in declared_members:
                reason: UnexpectedReason = "undeclared_member"
            elif (key[0], key[1]) not in declared_cases:
                reason = "undeclared_case"
            else:
                reason = "undeclared_station"
            unexpected_items.append(
                UnexpectedKey(
                    member_id=key[0],
                    combination=key[1],
                    x_m=key[2],
                    reason=reason,
                    lines=key_lines,
                )
            )
        if len(key_lines) > 1:
            duplicate_items.append(
                DuplicateKey(
                    member_id=key[0],
                    combination=key[1],
                    x_m=key[2],
                    lines=key_lines,
                )
            )

    return SideCoverage(
        side=side,
        expected_rows=len(expected_keys),
        observed_rows=len(rows),
        unique_observed_rows=len(lines_by_key),
        missing_members=missing_members,
        missing_cases=missing_cases,
        missing=missing,
        unexpected=tuple(unexpected_items),
        duplicates=tuple(duplicate_items),
    )


def check_schedule_coverage(
    path: Path,
    scope: ScopeSpec,
    *,
    side: str = "A",
) -> SideCoverage:
    """Validate one normalized CSV schedule against an independent scope."""
    rows = read_schedule_rows(path, allow_empty=True)
    return evaluate_rows_coverage(rows, scope, side=side)


def check_pair_coverage(
    first: Path,
    second: Path,
    scope: ScopeSpec,
) -> PairCoverageReport:
    """Validate paired baseline (A) and revised (B) CSV schedules against an independent scope."""
    side_a = check_schedule_coverage(first, scope, side="A")
    side_b = check_schedule_coverage(second, scope, side="B")

    missing_members_b = set(side_b.missing_members)
    shared_missing_members = tuple(
        m for m in side_a.missing_members if m in missing_members_b
    )

    missing_cases_b = set(side_b.missing_cases)
    shared_missing_cases = tuple(
        c for c in side_a.missing_cases if c in missing_cases_b
    )

    missing_b = set(side_b.missing)
    shared_missing = tuple(k for k in side_a.missing if k in missing_b)

    return PairCoverageReport(
        scope_version=scope.version,
        expected_members=len(scope.declared_members),
        expected_cases=len(scope.declared_cases),
        expected_rows=len(scope.expected_keys),
        side_a=side_a,
        side_b=side_b,
        shared_missing_members=shared_missing_members,
        shared_missing_cases=shared_missing_cases,
        shared_missing=shared_missing,
    )


def coverage(
    first: Path,
    second: Path,
    scope_path: Path,
    *,
    as_json: bool = False,
) -> int:
    """CLI handler: print coverage diagnostics and return 0 when complete, 2 otherwise."""
    scope = load_scope(scope_path)
    report = check_pair_coverage(first, second, scope)
    if as_json:
        print(json.dumps(report.to_dict(), allow_nan=False, indent=2))
    else:
        print(report.to_text())
    return 0 if report.complete else 2
