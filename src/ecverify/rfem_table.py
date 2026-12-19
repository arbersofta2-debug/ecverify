"""Import verified Dlubal RFEM 6 member internal-force TSV tables."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from ecverify import __version__
from ecverify.coverage import (
    PairCoverageReport,
    ScopeSpec,
    SideCoverage,
    _no_duplicate_object_keys,
    _require_exact_keys,
    _require_identifier,
    check_pair_coverage,
    check_schedule_coverage,
    format_station,
    load_scope,
)
from ecverify.en1993 import SteelGrade, get_section
from ecverify.review import FIELDS, _decimal, _number, read_schedule

SUPPORTED_MANIFEST_VERSION = 1
SUPPORTED_TABLE_FORMAT = "rfem6_member_internal_forces_tsv"

STATION_UNITS_TO_M: dict[str, Decimal] = {
    "m": Decimal("1"),
    "cm": Decimal("0.01"),
    "mm": Decimal("0.001"),
}
FORCE_UNITS_TO_KN: dict[str, Decimal] = {
    "kN": Decimal("1"),
    "N": Decimal("0.001"),
    "MN": Decimal("1000"),
}
MOMENT_UNITS_TO_KNM: dict[str, Decimal] = {
    "kNm": Decimal("1"),
    "Nm": Decimal("0.001"),
    "Nmm": Decimal("0.000001"),
    "kNcm": Decimal("0.01"),
    "MNm": Decimal("1000"),
}
MY_SIGN_FACTORS: dict[str, Decimal] = {
    "+My": Decimal("1"),
    "-My": Decimal("-1"),
}
VZ_SIGN_FACTORS: dict[str, Decimal] = {
    "+Vz": Decimal("1"),
    "-Vz": Decimal("-1"),
}
KNOWN_EXTREMA_LABELS: frozenset[str] = frozenset(
    {
        "N",
        "V<sub>y</sub>",
        "V<sub>z</sub>",
        "M<sub>T</sub>",
        "M<sub>y</sub>",
        "M<sub>z</sub>",
        "Vy",
        "Vz",
        "MT",
        "My",
        "Mz",
    }
)
AUDIT_CSV_FIELDS = [
    "source_file",
    "source_sha256",
    "source_line",
    "revision",
    "source_member",
    "source_case",
    "member_id",
    "combination",
    "node",
    "units",
    "axes",
    "sign_convention",
    "raw_x",
    "raw_n",
    "raw_vy",
    "raw_vz",
    "raw_mt",
    "raw_my",
    "raw_mz",
    "x_m",
    "my_knm",
    "vz_kn",
    "target_file",
    "target_line",
]

_LINK_TEXT_RE = re.compile(r'link\s+text="([^"]+)"')
_LENGTH_META_RE = re.compile(
    r"(?:^|\|)\s*L\s*:\s*([+-]?\d+(?:\.\d+)?)\s*([A-Za-z]+)\s*(?:$|\|)"
)


def _format_decimal(value: Decimal) -> str:
    clean = abs(value) if value.is_zero() else value
    return format(clean, "f")


_RECEIPT = ".ecverify-rfem-v1.json"


def _owned_batch(
    target_dir: Path, writes: dict[str, str], removals: Sequence[str]
) -> dict[str, str]:
    """Refuse collisions before changing anything, including stale revision cleanup."""
    receipt = target_dir / _RECEIPT
    if receipt.is_symlink():
        raise ValueError(f"Unsafe receipt {receipt}")
    previous = {}
    if receipt.exists():
        previous = json.loads(receipt.read_bytes(), object_pairs_hook=_no_duplicate_object_keys)
        audits = {"audit.json", "mapping_audit.csv"}
        if (
            not isinstance(previous, dict)
            or not audits.issubset(previous)
            or set(previous) - audits not in ({"A.csv"}, {"B.csv"}, {"A.csv", "B.csv"})
            or not all(isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v)
                       for v in previous.values())
        ):
            raise ValueError(f"Invalid import receipt in {target_dir}")
    for name in (*writes, *removals):
        dest = target_dir / name
        if dest.is_symlink() or (
            dest.exists()
            and (
                not dest.is_file()
                or previous.get(name) != hashlib.sha256(dest.read_bytes()).hexdigest()
            )
        ):
            raise ValueError(f"Unowned or modified output {dest}. Choose a fresh --out folder")
    hashes = {k: hashlib.sha256(v.encode("utf8")).hexdigest() for k, v in writes.items()}
    return {**writes, _RECEIPT: json.dumps(hashes, sort_keys=True) + "\n"}


def _transactional_promote_directory(
    target_dir: Path,
    writes: dict[str, str],
    removals: Sequence[str] = (),
) -> None:
    """Stage files, replace individually and attempt rollback on OS errors."""
    target_dir.mkdir(parents=True, exist_ok=True)
    writes = _owned_batch(target_dir, writes, removals)
    all_names = list(dict.fromkeys([*writes.keys(), *removals]))
    snapshots: dict[str, bytes | None] = {}
    for name in all_names:
        dest = target_dir / name
        snapshots[name] = dest.read_bytes() if dest.exists() else None

    staged_temps: dict[str, Path] = {}
    changed: list[str] = []
    try:
        for name, body in writes.items():
            with NamedTemporaryFile(dir=target_dir, delete=False) as handle:
                temp_path = Path(handle.name)
            staged_temps[name] = temp_path
            temp_path.write_text(body, encoding="utf-8", newline="")

        for name, temp_path in list(staged_temps.items()):
            temp_path.replace(target_dir / name)
            changed.append(name)
            del staged_temps[name]

        for name in removals:
            if name not in writes:
                (target_dir / name).unlink(missing_ok=True)
                changed.append(name)
    except OSError:
        for name in reversed(changed):
            original = snapshots[name]
            dest = target_dir / name
            try:
                if original is None:
                    dest.unlink(missing_ok=True)
                else:
                    dest.write_bytes(original)
            except OSError:
                pass
        raise
    finally:
        for temp_path in staged_temps.values():
            temp_path.unlink(missing_ok=True)


def _safe_display_path(raw_path: str, base_dir: Path, resolved: Path) -> str:
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        try:
            rel = resolved.relative_to(base_dir.resolve())
            return rel.as_posix()
        except ValueError:
            pass
    return resolved.name


def _parse_positive_decimal_str(value: object, context: str) -> Decimal:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError(f"{context}: expected decimal string, got {value!r}")
    dec = _decimal(value)
    if dec <= 0:
        raise ValueError(f"{context}: expected positive decimal, got {value!r}")
    _number(value)
    return dec


def _parse_signed_decimal_str(value: object, context: str) -> Decimal:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError(f"{context}: expected decimal string, got {value!r}")
    dec = _decimal(value)
    _number(value)
    return abs(dec) if dec.is_zero() else dec


@dataclass(frozen=True)
class RfemUnits:
    station: str
    force: str
    moment: str

    @property
    def station_to_m(self) -> Decimal:
        return STATION_UNITS_TO_M[self.station]

    @property
    def force_to_kn(self) -> Decimal:
        return FORCE_UNITS_TO_KN[self.force]

    @property
    def moment_to_knm(self) -> Decimal:
        return MOMENT_UNITS_TO_KNM[self.moment]

    @property
    def label(self) -> str:
        return f"{self.station} {self.force} {self.moment}"


@dataclass(frozen=True)
class RfemAxes:
    local_x: str
    local_z: str
    start_node: str | None = None
    end_node: str | None = None

    @property
    def label(self) -> str:
        nodes = (
            f" ({self.start_node}->{self.end_node})"
            if self.start_node is not None and self.end_node is not None
            else ""
        )
        return f"x:{self.local_x}{nodes}; z:{self.local_z}"


@dataclass(frozen=True)
class RfemSignConvention:
    my: str
    vz: str

    @property
    def my_factor(self) -> Decimal:
        return MY_SIGN_FACTORS[self.my]

    @property
    def vz_factor(self) -> Decimal:
        return VZ_SIGN_FACTORS[self.vz]

    @property
    def label(self) -> str:
        return f"{self.my},{self.vz}"


@dataclass(frozen=True)
class RfemMemberSpec:
    source_member: str
    member_id: str
    section: str
    grade: str
    length_m: Decimal | None
    axes: RfemAxes
    sign_convention: RfemSignConvention


@dataclass(frozen=True)
class RfemPreviewSpec:
    x_m_raw: str
    x_m_float: float
    mapped_my_knm: Decimal
    mapped_vz_kn: Decimal
    raw_my: Decimal | None = None
    raw_vz: Decimal | None = None


@dataclass(frozen=True)
class RfemTableSpec:
    revision: str
    display_path: str
    resolved_path: Path
    source_member: str
    source_case: str
    combination: str
    preview: RfemPreviewSpec | None = None


@dataclass(frozen=True)
class RfemManifest:
    version: int
    table_format: str
    scope_display_path: str
    scope_path: Path
    scope: ScopeSpec
    revisions: tuple[str, ...]
    units: RfemUnits
    members: dict[str, RfemMemberSpec]
    tables: tuple[RfemTableSpec, ...]


def load_rfem_manifest(manifest_path: Path) -> RfemManifest:
    """Load and validate an RFEM 6 TSV import manifest."""
    resolved_manifest = manifest_path.resolve()
    base_dir = resolved_manifest.parent
    text = resolved_manifest.read_text(encoding="utf-8-sig")
    try:
        data = json.loads(text, object_pairs_hook=_no_duplicate_object_keys)
    except ValueError as error:
        raise ValueError(f"{manifest_path}: {error}") from error

    if not isinstance(data, dict):
        raise ValueError(f"{manifest_path}: manifest root must be a JSON object")

    required_top = {"version", "format", "scope", "units", "members", "tables"}
    missing_top = required_top - set(data)
    if missing_top:
        raise ValueError(
            f"{manifest_path}: missing field(s): {', '.join(sorted(missing_top))}"
        )
    extra_top = set(data) - (required_top | {"revisions"})
    if extra_top:
        raise ValueError(
            f"{manifest_path}: unexpected field(s): {', '.join(sorted(extra_top))}"
        )

    version = data["version"]
    if type(version) is not int or version != SUPPORTED_MANIFEST_VERSION:
        raise ValueError(
            f"{manifest_path}: unsupported manifest version {version!r} "
            f"(expected integer {SUPPORTED_MANIFEST_VERSION})"
        )

    table_format = data["format"]
    if table_format != SUPPORTED_TABLE_FORMAT:
        raise ValueError(
            f"{manifest_path}: unsupported format {table_format!r} "
            f"(expected {SUPPORTED_TABLE_FORMAT!r})"
        )

    raw_scope = _require_identifier(data["scope"], f"{manifest_path}: scope")
    scope_path = (base_dir / raw_scope).resolve()
    scope = load_scope(scope_path)
    scope_display = _safe_display_path(raw_scope, base_dir, scope_path)

    raw_revisions = data.get("revisions", ["A", "B"])
    if not isinstance(raw_revisions, list) or not raw_revisions:
        raise ValueError(f"{manifest_path}: 'revisions' must be a non-empty list")
    revisions_list: list[str] = []
    for rev in raw_revisions:
        if rev not in ("A", "B"):
            raise ValueError(f"{manifest_path}: revision must be 'A' or 'B', got {rev!r}")
        if rev in revisions_list:
            raise ValueError(f"{manifest_path}: duplicate revision {rev!r}")
        revisions_list.append(rev)
    revisions = tuple(revisions_list)

    raw_units = data["units"]
    if not isinstance(raw_units, dict):
        raise ValueError(f"{manifest_path}: 'units' must be a JSON object")
    _require_exact_keys(raw_units, {"station", "force", "moment"}, f"{manifest_path}: units")
    u_station = raw_units["station"]
    u_force = raw_units["force"]
    u_moment = raw_units["moment"]
    if not isinstance(u_station, str) or u_station not in STATION_UNITS_TO_M:
        raise ValueError(
            f"{manifest_path}: unsupported station unit {u_station!r} "
            f"(supported: {', '.join(STATION_UNITS_TO_M)})"
        )
    if not isinstance(u_force, str) or u_force not in FORCE_UNITS_TO_KN:
        raise ValueError(
            f"{manifest_path}: unsupported force unit {u_force!r} "
            f"(supported: {', '.join(FORCE_UNITS_TO_KN)})"
        )
    if not isinstance(u_moment, str) or u_moment not in MOMENT_UNITS_TO_KNM:
        raise ValueError(
            f"{manifest_path}: unsupported moment unit {u_moment!r} "
            f"(supported: {', '.join(MOMENT_UNITS_TO_KNM)})"
        )
    units = RfemUnits(station=u_station, force=u_force, moment=u_moment)

    raw_members = data["members"]
    if not isinstance(raw_members, list) or not raw_members:
        raise ValueError(f"{manifest_path}: 'members' must be a non-empty list")

    members: dict[str, RfemMemberSpec] = {}
    seen_target_ids: set[str] = set()
    for idx, raw_member in enumerate(raw_members, 1):
        m_ctx = f"{manifest_path}: members[{idx}]"
        if not isinstance(raw_member, dict):
            raise ValueError(f"{m_ctx}: member entry must be a JSON object")
        req_m = {"source_member", "member_id", "section", "grade", "axes", "sign_convention"}
        miss_m = req_m - set(raw_member)
        if miss_m:
            raise ValueError(f"{m_ctx}: missing field(s): {', '.join(sorted(miss_m))}")
        extra_m = set(raw_member) - (req_m | {"length_m"})
        if extra_m:
            raise ValueError(f"{m_ctx}: unexpected field(s): {', '.join(sorted(extra_m))}")

        source_member = _require_identifier(
            raw_member["source_member"], f"{m_ctx}.source_member"
        )
        member_id = _require_identifier(raw_member["member_id"], f"{m_ctx}.member_id")
        if source_member in members:
            raise ValueError(f"{m_ctx}: duplicate source_member {source_member!r}")
        if member_id in seen_target_ids:
            raise ValueError(f"{m_ctx}: duplicate member_id {member_id!r}")
        seen_target_ids.add(member_id)

        section_raw = _require_identifier(raw_member["section"], f"{m_ctx}.section")
        grade_raw = _require_identifier(raw_member["grade"], f"{m_ctx}.grade")
        section_obj = get_section(section_raw)
        grade_obj = SteelGrade.from_name(grade_raw)

        length_m = (
            _parse_positive_decimal_str(raw_member["length_m"], f"{m_ctx}.length_m")
            if "length_m" in raw_member
            else None
        )

        raw_axes = raw_member["axes"]
        if not isinstance(raw_axes, dict):
            raise ValueError(f"{m_ctx}.axes: must be a JSON object")
        miss_ax = {"local_x", "local_z"} - set(raw_axes)
        if miss_ax:
            raise ValueError(
                f"{m_ctx}.axes: missing field(s): {', '.join(sorted(miss_ax))}"
            )
        extra_ax = set(raw_axes) - {"local_x", "local_z", "start_node", "end_node"}
        if extra_ax:
            raise ValueError(
                f"{m_ctx}.axes: unexpected field(s): {', '.join(sorted(extra_ax))}"
            )
        local_x = raw_axes["local_x"]
        local_z = raw_axes["local_z"]
        if local_x != "start_to_end":
            raise ValueError(
                f"{m_ctx}.axes.local_x: expected 'start_to_end' matching scope station origin, "
                f"got {local_x!r}"
            )
        if local_z not in ("down", "up"):
            raise ValueError(
                f"{m_ctx}.axes.local_z: expected 'down' or 'up', got {local_z!r}"
            )
        start_node = (
            _require_identifier(raw_axes["start_node"], f"{m_ctx}.axes.start_node")
            if "start_node" in raw_axes
            else None
        )
        end_node = (
            _require_identifier(raw_axes["end_node"], f"{m_ctx}.axes.end_node")
            if "end_node" in raw_axes
            else None
        )
        if (start_node is None) != (end_node is None):
            raise ValueError(
                f"{m_ctx}.axes: start_node and end_node must both be provided or both omitted"
            )
        if start_node is not None and end_node is not None and start_node == end_node:
            raise ValueError(f"{m_ctx}.axes: start_node and end_node must be distinct")

        raw_sign = raw_member["sign_convention"]
        if not isinstance(raw_sign, dict):
            raise ValueError(f"{m_ctx}.sign_convention: must be a JSON object")
        _require_exact_keys(raw_sign, {"my", "vz"}, f"{m_ctx}.sign_convention")
        my_conv = raw_sign["my"]
        vz_conv = raw_sign["vz"]
        if not isinstance(my_conv, str) or my_conv not in MY_SIGN_FACTORS:
            raise ValueError(
                f"{m_ctx}.sign_convention.my: expected '+My' or '-My', got {my_conv!r}"
            )
        if not isinstance(vz_conv, str) or vz_conv not in VZ_SIGN_FACTORS:
            raise ValueError(
                f"{m_ctx}.sign_convention.vz: expected '+Vz' or '-Vz', got {vz_conv!r}"
            )

        members[source_member] = RfemMemberSpec(
            source_member=source_member,
            member_id=member_id,
            section=section_obj.name,
            grade=grade_obj.name,
            length_m=length_m,
            axes=RfemAxes(
                local_x=local_x,
                local_z=local_z,
                start_node=start_node,
                end_node=end_node,
            ),
            sign_convention=RfemSignConvention(my=my_conv, vz=vz_conv),
        )

    raw_tables = data["tables"]
    if not isinstance(raw_tables, list) or not raw_tables:
        raise ValueError(f"{manifest_path}: 'tables' must be a non-empty list")

    tables: list[RfemTableSpec] = []
    seen_source_tables: set[tuple[str, str, str]] = set()
    seen_target_tables: set[tuple[str, str, str]] = set()
    for idx, raw_table in enumerate(raw_tables, 1):
        t_ctx = f"{manifest_path}: tables[{idx}]"
        if not isinstance(raw_table, dict):
            raise ValueError(f"{t_ctx}: table entry must be a JSON object")
        req_t = {"revision", "path", "source_member", "source_case", "combination"}
        miss_t = req_t - set(raw_table)
        if miss_t:
            raise ValueError(f"{t_ctx}: missing field(s): {', '.join(sorted(miss_t))}")
        extra_t = set(raw_table) - (req_t | {"preview"})
        if extra_t:
            raise ValueError(f"{t_ctx}: unexpected field(s): {', '.join(sorted(extra_t))}")

        revision = _require_identifier(raw_table["revision"], f"{t_ctx}.revision")
        if revision not in revisions:
            raise ValueError(
                f"{t_ctx}: revision {revision!r} not in declared revisions {list(revisions)}"
            )
        raw_path = _require_identifier(raw_table["path"], f"{t_ctx}.path")
        resolved_table_path = (base_dir / raw_path).resolve()
        display_table_path = _safe_display_path(raw_path, base_dir, resolved_table_path)

        source_member = _require_identifier(
            raw_table["source_member"], f"{t_ctx}.source_member"
        )
        if source_member not in members:
            raise ValueError(
                f"{t_ctx}: undeclared source_member {source_member!r} (not in 'members')"
            )
        source_case = _require_identifier(raw_table["source_case"], f"{t_ctx}.source_case")
        combination = _require_identifier(raw_table["combination"], f"{t_ctx}.combination")

        src_key = (revision, source_member, source_case)
        if src_key in seen_source_tables:
            raise ValueError(f"{t_ctx}: duplicate source table assignment {src_key}")
        seen_source_tables.add(src_key)

        target_member_id = members[source_member].member_id
        dst_key = (revision, target_member_id, combination)
        if dst_key in seen_target_tables:
            raise ValueError(f"{t_ctx}: duplicate target combination assignment {dst_key}")
        seen_target_tables.add(dst_key)

        preview: RfemPreviewSpec | None = None
        if "preview" in raw_table:
            p_ctx = f"{t_ctx}.preview"
            raw_preview = raw_table["preview"]
            if not isinstance(raw_preview, dict):
                raise ValueError(f"{p_ctx}: must be a JSON object")
            req_p = {"x_m", "mapped_my_knm", "mapped_vz_kn"}
            miss_p = req_p - set(raw_preview)
            if miss_p:
                raise ValueError(f"{p_ctx}: missing field(s): {', '.join(sorted(miss_p))}")
            extra_p = set(raw_preview) - (req_p | {"raw_my", "raw_vz"})
            if extra_p:
                raise ValueError(f"{p_ctx}: unexpected field(s): {', '.join(sorted(extra_p))}")
            x_raw = raw_preview["x_m"]
            if not isinstance(x_raw, str) or not x_raw or x_raw != x_raw.strip():
                raise ValueError(f"{p_ctx}.x_m: expected nonnegative decimal string")
            x_dec = _decimal(x_raw)
            if x_dec < 0 or x_dec.is_signed():
                raise ValueError(f"{p_ctx}.x_m: station must be nonnegative")
            x_flt = _number(x_raw)
            preview = RfemPreviewSpec(
                x_m_raw=x_raw,
                x_m_float=x_flt,
                mapped_my_knm=_parse_signed_decimal_str(
                    raw_preview["mapped_my_knm"], f"{p_ctx}.mapped_my_knm"
                ),
                mapped_vz_kn=_parse_signed_decimal_str(
                    raw_preview["mapped_vz_kn"], f"{p_ctx}.mapped_vz_kn"
                ),
                raw_my=(
                    _parse_signed_decimal_str(raw_preview["raw_my"], f"{p_ctx}.raw_my")
                    if "raw_my" in raw_preview
                    else None
                ),
                raw_vz=(
                    _parse_signed_decimal_str(raw_preview["raw_vz"], f"{p_ctx}.raw_vz")
                    if "raw_vz" in raw_preview
                    else None
                ),
            )

        tables.append(
            RfemTableSpec(
                revision=revision,
                display_path=display_table_path,
                resolved_path=resolved_table_path,
                source_member=source_member,
                source_case=source_case,
                combination=combination,
                preview=preview,
            )
        )

    unreferenced = sorted(set(members) - {t.source_member for t in tables})
    if unreferenced:
        raise ValueError(
            f"{manifest_path}: member(s) declared in 'members' have no entries in 'tables': "
            f"{', '.join(unreferenced)}"
        )

    return RfemManifest(
        version=version,
        table_format=table_format,
        scope_display_path=scope_display,
        scope_path=scope_path,
        scope=scope,
        revisions=revisions,
        units=units,
        members=members,
        tables=tuple(tables),
    )


@dataclass(frozen=True)
class SourceDescriptionMeta:
    raw: str
    section: str | None
    length_m: Decimal | None
    length_unit: str | None


def _parse_rfem_description(description: str) -> SourceDescriptionMeta:
    section_name: str | None = None
    link_match = _LINK_TEXT_RE.search(description)
    if link_match:
        raw_sec = link_match.group(1).strip()
        section_name = re.sub(r"^\d+\s*-\s*", "", raw_sec).strip() or None
    else:
        parts = [part.strip() for part in description.split("|")]
        if len(parts) >= 2 and not re.match(r"^L\s*:", parts[1]):
            cleaned = re.sub(r"^\d+\s*-\s*", "", parts[1]).strip()
            if cleaned:
                section_name = cleaned

    length_m: Decimal | None = None
    length_unit: str | None = None
    len_match = _LENGTH_META_RE.search(description)
    length_fields = re.findall(r"(?:^|\|)\s*L\s*:", description)
    if length_fields and (len(length_fields) != 1 or len_match is None):
        raise ValueError(f"Malformed or ambiguous RFEM length in {description!r}")
    if len_match:
        len_val_str, unit_str = len_match.group(1), len_match.group(2)
        if unit_str not in STATION_UNITS_TO_M:
            raise ValueError(
                f"unsupported length unit {unit_str!r} in RFEM description {description!r}"
            )
        length_unit = unit_str
        length_m = _decimal(len_val_str) * STATION_UNITS_TO_M[unit_str]

    return SourceDescriptionMeta(
        raw=description,
        section=section_name,
        length_m=length_m,
        length_unit=length_unit,
    )


@dataclass(frozen=True)
class ParsedDetailRow:
    source_file: str
    source_sha256: str
    source_line: int
    revision: str
    source_member: str
    source_case: str
    member_id: str
    combination: str
    section: str
    grade: str
    node: str
    raw_x: str
    raw_n: str
    raw_vy: str
    raw_vz: str
    raw_mt: str
    raw_my: str
    raw_mz: str
    raw_my_dec: Decimal
    raw_vz_dec: Decimal
    x_m_dec: Decimal
    x_m_float: float
    mapped_my_dec: Decimal
    mapped_vz_dec: Decimal
    units_label: str
    axes_label: str
    sign_label: str

    @property
    def x_m_str(self) -> str:
        return _format_decimal(self.x_m_dec)

    @property
    def mapped_my_str(self) -> str:
        return _format_decimal(self.mapped_my_dec)

    @property
    def mapped_vz_str(self) -> str:
        return _format_decimal(self.mapped_vz_dec)

    def to_schedule_row(self) -> list[str]:
        zero = "0.00000" if "." in self.raw_n else "0"
        return [
            self.member_id,
            self.combination,
            self.x_m_str,
            self.section,
            self.grade,
            "EN",
            "EN1993-1-1:2005",
            "major-y",
            zero,
            zero,
            zero,
            zero,
            self.mapped_my_str,
            self.mapped_vz_str,
        ]


@dataclass(frozen=True)
class ParsedRfemTable:
    table: RfemTableSpec
    sha256: str
    total_lines: int
    detail_rows: tuple[ParsedDetailRow, ...]
    excluded_extrema: int
    excluded_totals: int
    excluded_separators: int
    description_meta: SourceDescriptionMeta
    start_node: str
    end_node: str
    preview_checked: bool

    @property
    def excluded_total(self) -> int:
        return self.excluded_extrema + self.excluded_totals + self.excluded_separators

    def to_audit_dict(self) -> dict[str, object]:
        return {
            "source_file": self.table.display_path,
            "source_sha256": self.sha256,
            "revision": self.table.revision,
            "source_member": self.table.source_member,
            "source_case": self.table.source_case,
            "member_id": self.detail_rows[0].member_id,
            "combination": self.table.combination,
            "total_lines": self.total_lines,
            "detail_rows": len(self.detail_rows),
            "excluded_rows": {
                "extrema": self.excluded_extrema,
                "totals": self.excluded_totals,
                "separators": self.excluded_separators,
                "total": self.excluded_total,
            },
            "verified_source_metadata": {
                "section_in_description": self.description_meta.section,
                "length_m_in_description": (
                    _format_decimal(self.description_meta.length_m)
                    if self.description_meta.length_m is not None
                    else None
                ),
                "length_unit_in_description": self.description_meta.length_unit,
                "start_node": self.start_node,
                "end_node": self.end_node,
            },
            "preview_verified": self.preview_checked,
        }


def parse_rfem_member_table(
    table: RfemTableSpec,
    member: RfemMemberSpec,
    units: RfemUnits,
) -> ParsedRfemTable:
    """Parse one RFEM 6.14 single-member, single-static-case internal-force TSV table."""
    label = table.display_path
    raw_bytes = table.resolved_path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    text = raw_bytes.decode("utf-8-sig")
    lines = text.splitlines()
    if not lines:
        raise ValueError(f"{label}: empty RFEM table")

    detail_rows: list[ParsedDetailRow] = []
    excluded_extrema = 0
    excluded_totals = 0
    excluded_separators = 0
    in_summary = False
    prev_x_m: Decimal | None = None
    first_desc: str | None = None
    desc_meta: SourceDescriptionMeta | None = None

    for line_no, raw_line in enumerate(lines, 1):
        cells = raw_line.split("\t")
        if any(not cell.isprintable() for cell in cells):
            raise ValueError(f"{label}:{line_no}: control characters in table cells")

        if len(cells) <= 10 and not any(cell.strip() for cell in cells):
            if not detail_rows:
                raise ValueError(
                    f"{label}:{line_no}: blank separator row before any detail station rows"
                )
            in_summary = True
            excluded_separators += 1
            continue

        # RFEM omits the trailing tab on final global summary rows with an empty 10th cell.
        if len(cells) == 9:
            cells = [*cells, ""]
        elif len(cells) != 10:
            raise ValueError(
                f"{label}:{line_no}: unsupported layout with {len(cells)} tab-separated "
                "columns (expected 10 columns from RFEM 6 Results by Member -> Internal Forces)"
            )

        node_s, x_s, ext_s = cells[0].strip(), cells[1].strip(), cells[2].strip()
        force_strs = [cell.strip() for cell in cells[3:9]]
        desc_s = cells[9].strip()

        if any(not val for val in force_strs):
            raise ValueError(
                f"{label}:{line_no}: blank internal force cell (missing values are never "
                "assumed zero)"
            )

        try:
            d_n, d_vy, d_vz, d_mt, d_my, d_mz = (_decimal(val) for val in force_strs)
        except ValueError as error:
            raise ValueError(
                f"{label}:{line_no}: invalid numeric force cell ({error}); headerless "
                "RFEM clipboard rows are required"
            ) from error

        # Enforce zero unsupported force components across detail, extrema, and envelope rows
        # so inter-station N, Vy, MT, or Mz peaks cannot slip past station sampling.
        for comp_name, comp_val in (("N", d_n), ("Vy", d_vy), ("MT", d_mt), ("Mz", d_mz)):
            if not comp_val.is_zero():
                raise ValueError(
                    f"{label}:{line_no}: non-zero unsupported force component "
                    f"{comp_name}={comp_val} (only major-y My and Vz are supported)"
                )

        # Detail station row: station present, extrema label blank.
        if x_s and not ext_s:
            if in_summary:
                raise ValueError(
                    f"{label}:{line_no}: second member boundary or detail row after summary "
                    "block (export one member and one static load case per table)"
                )
            if not desc_s:
                raise ValueError(
                    f"{label}:{line_no}: missing section/member description in column 10"
                )
            if first_desc is None:
                first_desc = desc_s
                desc_meta = _parse_rfem_description(desc_s)
                if desc_meta.section is None:
                    raise ValueError(
                        f"{label}:{line_no}: column 10 description {desc_s!r} does not "
                        "contain an identifiable RFEM cross-section"
                    )
                try:
                    parsed_sec = get_section(desc_meta.section).name
                except ValueError as error:
                    raise ValueError(
                        f"{label}:{line_no}: unrecognized section {desc_meta.section!r} "
                        "in RFEM description"
                    ) from error
                if parsed_sec != member.section:
                    raise ValueError(
                        f"{label}:{line_no}: RFEM section {parsed_sec!r} disagrees with "
                        f"manifest section {member.section!r}"
                    )
                if (
                    desc_meta.length_m is not None
                    and member.length_m is not None
                    and desc_meta.length_m != member.length_m
                ):
                    raise ValueError(
                        f"{label}:{line_no}: RFEM length {_format_decimal(desc_meta.length_m)} m "
                        f"disagrees with manifest length_m {_format_decimal(member.length_m)} m"
                    )
            elif desc_s != first_desc:
                raise ValueError(
                    f"{label}:{line_no}: column 10 description changed mid-table "
                    "(second member boundary)"
                )

            raw_x_dec = _decimal(x_s)
            if raw_x_dec < 0 or raw_x_dec.is_signed():
                raise ValueError(f"{label}:{line_no}: negative station {x_s!r}")

            x_m_dec = raw_x_dec * units.station_to_m
            if x_m_dec.is_zero():
                x_m_dec = abs(x_m_dec)
            x_m_float = _number(_format_decimal(x_m_dec))

            if prev_x_m is not None:
                if x_m_dec == prev_x_m:
                    raise ValueError(
                        f"{label}:{line_no}: ambiguous duplicate station {x_s!r} "
                        f"({format_station(x_m_float)} m)"
                    )
                if x_m_dec < prev_x_m:
                    raise ValueError(
                        f"{label}:{line_no}: non-increasing station {x_s!r} after "
                        f"{_format_decimal(prev_x_m)} m (possible second member boundary)"
                    )
            prev_x_m = x_m_dec

            effective_len = (
                member.length_m
                if member.length_m is not None
                else (desc_meta.length_m if desc_meta is not None else None)
            )
            if effective_len is not None and x_m_dec > effective_len:
                raise ValueError(
                    f"{label}:{line_no}: converted station {_format_decimal(x_m_dec)} m "
                    f"exceeds member length {_format_decimal(effective_len)} m "
                    "(check station units)"
                )

            mapped_my_dec = d_my * units.moment_to_knm * member.sign_convention.my_factor
            mapped_vz_dec = d_vz * units.force_to_kn * member.sign_convention.vz_factor
            if mapped_my_dec.is_zero():
                mapped_my_dec = abs(mapped_my_dec)
            if mapped_vz_dec.is_zero():
                mapped_vz_dec = abs(mapped_vz_dec)
            _number(_format_decimal(mapped_my_dec))
            _number(_format_decimal(mapped_vz_dec))

            detail_rows.append(
                ParsedDetailRow(
                    source_file=label,
                    source_sha256=sha256,
                    source_line=line_no,
                    revision=table.revision,
                    source_member=table.source_member,
                    source_case=table.source_case,
                    member_id=member.member_id,
                    combination=table.combination,
                    section=member.section,
                    grade=member.grade,
                    node=node_s,
                    raw_x=x_s,
                    raw_n=force_strs[0],
                    raw_vy=force_strs[1],
                    raw_vz=force_strs[2],
                    raw_mt=force_strs[3],
                    raw_my=force_strs[4],
                    raw_mz=force_strs[5],
                    raw_my_dec=abs(d_my) if d_my.is_zero() else d_my,
                    raw_vz_dec=abs(d_vz) if d_vz.is_zero() else d_vz,
                    x_m_dec=x_m_dec,
                    x_m_float=x_m_float,
                    mapped_my_dec=mapped_my_dec,
                    mapped_vz_dec=mapped_vz_dec,
                    units_label=units.label,
                    axes_label=member.axes.label,
                    sign_label=member.sign_convention.label,
                )
            )
            continue

        # Known component extrema row: station present, recognized extrema label in col 3.
        if x_s and ext_s:
            if not detail_rows or first_desc is None:
                raise ValueError(
                    f"{label}:{line_no}: extrema row appeared before any detail rows"
                )
            raw_ext_x = _decimal(x_s)
            if raw_ext_x < 0 or raw_ext_x.is_signed():
                raise ValueError(f"{label}:{line_no}: negative extrema station {x_s!r}")
            if ext_s not in KNOWN_EXTREMA_LABELS:
                raise ValueError(
                    f"{label}:{line_no}: unrecognized extrema row label {ext_s!r}"
                )
            if desc_s not in ("", first_desc):
                raise ValueError(
                    f"{label}:{line_no}: extrema row description disagrees with single-member "
                    "table"
                )
            in_summary = True
            excluded_extrema += 1
            continue

        # Known max/min envelope total row: node, station, and extrema label are all blank.
        if not node_s and not x_s and not ext_s:
            if not detail_rows or first_desc is None:
                raise ValueError(
                    f"{label}:{line_no}: total envelope row appeared before any detail rows"
                )
            if desc_s not in ("", first_desc):
                raise ValueError(
                    f"{label}:{line_no}: total row description disagrees with single-member "
                    "table"
                )
            in_summary = True
            excluded_totals += 1
            continue

        raise ValueError(f"{label}:{line_no}: unrecognized or ambiguous RFEM table row")

    if not detail_rows or desc_meta is None:
        raise ValueError(f"{label}: no detail station rows found")

    start_node = detail_rows[0].node
    end_node = detail_rows[-1].node
    if member.axes.start_node is not None and start_node != member.axes.start_node:
        raise ValueError(
            f"{label}:{detail_rows[0].source_line}: start node {start_node!r} disagrees with "
            f"declared axes.start_node {member.axes.start_node!r} (check member orientation)"
        )
    if member.axes.end_node is not None and end_node != member.axes.end_node:
        raise ValueError(
            f"{label}:{detail_rows[-1].source_line}: end node {end_node!r} disagrees with "
            f"declared axes.end_node {member.axes.end_node!r} (check member orientation)"
        )

    preview_checked = False
    if table.preview is not None:
        pv = table.preview
        matched = [row for row in detail_rows if row.x_m_float == pv.x_m_float]
        if not matched:
            raise ValueError(
                f"{label}: preview station x_m={pv.x_m_raw!r} not found after unit conversion "
                "(check declared station units)"
            )
        target = matched[0]
        if pv.raw_my is not None and target.raw_my_dec != pv.raw_my:
            raise ValueError(
                f"{label}:{target.source_line}: preview raw_my mismatch at x_m={pv.x_m_raw} "
                f"(expected {pv.raw_my}, found {target.raw_my})"
            )
        if pv.raw_vz is not None and target.raw_vz_dec != pv.raw_vz:
            raise ValueError(
                f"{label}:{target.source_line}: preview raw_vz mismatch at x_m={pv.x_m_raw} "
                f"(expected {pv.raw_vz}, found {target.raw_vz})"
            )
        if target.mapped_my_dec != pv.mapped_my_knm:
            raise ValueError(
                f"{label}:{target.source_line}: preview mapped_my_knm mismatch at "
                f"x_m={pv.x_m_raw} (expected {_format_decimal(pv.mapped_my_knm)}, "
                f"converted {target.mapped_my_str}; check moment units, local axes, "
                "and sign_convention)"
            )
        if target.mapped_vz_dec != pv.mapped_vz_kn:
            raise ValueError(
                f"{label}:{target.source_line}: preview mapped_vz_kn mismatch at "
                f"x_m={pv.x_m_raw} (expected {_format_decimal(pv.mapped_vz_kn)}, "
                f"converted {target.mapped_vz_str}; check force units, local axes, "
                "and sign_convention)"
            )
        preview_checked = True

    return ParsedRfemTable(
        table=table,
        sha256=sha256,
        total_lines=len(lines),
        detail_rows=tuple(detail_rows),
        excluded_extrema=excluded_extrema,
        excluded_totals=excluded_totals,
        excluded_separators=excluded_separators,
        description_meta=desc_meta,
        start_node=start_node,
        end_node=end_node,
        preview_checked=preview_checked,
    )


def _render_csv_string(header: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue()


def _build_assumptions_record(
    manifest: RfemManifest, *, all_have_length_meta: bool
) -> dict[str, object]:
    verification_basis = (
        "verified via column-10 length metadata and signed preview."
        if all_have_length_meta
        else "verified via declared scope stations and signed preview (column-10 length omitted)."
    )
    return {
        "units_declared_by_user": {
            "station": manifest.units.station,
            "force": manifest.units.force,
            "moment": manifest.units.moment,
            "reason": f"RFEM clipboard rows omit unit headers; {verification_basis}",
        },
        "member_mappings": [
            {
                "source_member": spec.source_member,
                "member_id": spec.member_id,
                "section": spec.section,
                "grade_assumed_by_user": spec.grade,
                "axes_declared_by_user": {
                    "local_x": spec.axes.local_x,
                    "local_z": spec.axes.local_z,
                    "start_node": spec.axes.start_node,
                    "end_node": spec.axes.end_node,
                },
                "sign_convention_declared_by_user": {
                    "my": spec.sign_convention.my,
                    "vz": spec.sign_convention.vz,
                },
            }
            for spec in manifest.members.values()
        ],
        "table_case_assignments": [
            {
                "source_file": t.display_path,
                "revision": t.revision,
                "source_member": t.source_member,
                "source_case": t.source_case,
                "combination": t.combination,
            }
            for t in manifest.tables
        ],
        "design_scope": (
            "EN1993-1-1:2005 major-y cross-section bending and shear only (EN preset); "
            "member stability, LTB, buckling, and connections remain outside scope."
        ),
    }


@dataclass(frozen=True)
class RfemImportResult:
    promoted: bool
    scope_file: str
    revisions: tuple[str, ...]
    total_detail_rows: int
    total_excluded_rows: int
    tables: tuple[ParsedRfemTable, ...]
    coverage_report: PairCoverageReport | SideCoverage
    assumptions: dict[str, object]

    @property
    def coverage_complete(self) -> bool:
        return self.coverage_report.complete

    def to_dict(self) -> dict[str, object]:
        excluded_extrema = sum(t.excluded_extrema for t in self.tables)
        excluded_totals = sum(t.excluded_totals for t in self.tables)
        excluded_separators = sum(t.excluded_separators for t in self.tables)
        return {
            "version": __version__,
            "manifest_version": SUPPORTED_MANIFEST_VERSION,
            "format": SUPPORTED_TABLE_FORMAT,
            "scope_file": self.scope_file,
            "promoted": self.promoted,
            "revisions": list(self.revisions),
            "total_detail_rows": self.total_detail_rows,
            "total_excluded_rows": self.total_excluded_rows,
            "excluded_breakdown": {
                "extrema": excluded_extrema,
                "totals": excluded_totals,
                "separators": excluded_separators,
            },
            "tables": [t.to_audit_dict() for t in self.tables],
            "user_supplied_assumptions": self.assumptions,
            "coverage": self.coverage_report.to_dict(),
        }

    def to_text(self) -> str:
        state = "RFEM IMPORT PROMOTED" if self.promoted else "RFEM IMPORT BLOCKED BY COVERAGE"
        lines = [
            f"{state} | {len(self.tables)} table(s), {self.total_detail_rows} detail row(s), "
            f"{self.total_excluded_rows} excluded summary row(s)",
        ]
        for parsed in self.tables:
            lines.append(
                f"  [{parsed.table.revision}] {parsed.table.display_path} -> "
                f"{parsed.detail_rows[0].member_id} / {parsed.table.combination}: "
                f"{len(parsed.detail_rows)} detail, {parsed.excluded_total} excluded "
                f"(sha256 {parsed.sha256[:12]}...)"
            )
        if isinstance(self.coverage_report, PairCoverageReport):
            lines.append(self.coverage_report.to_text())
        else:
            lines.append(self.coverage_report.to_text(include_note=True))
        return "\n".join(lines)


def import_rfem_manifest(manifest_path: Path, out_dir: Path) -> RfemImportResult:
    """Import RFEM 6 TSV tables from a manifest, validate coverage, and promote outputs."""
    manifest = load_rfem_manifest(manifest_path)
    resolved_manifest = manifest_path.resolve()
    resolved_out = out_dir.resolve()

    if resolved_out.exists() and not resolved_out.is_dir():
        raise ValueError(f"{out_dir}: output path must be a directory, not an existing file")

    protected_inputs = {
        resolved_manifest,
        manifest.scope_path,
        *(t.resolved_path for t in manifest.tables),
    }
    managed_filenames = ("A.csv", "B.csv", "audit.json", "mapping_audit.csv", _RECEIPT)
    failed_dir = resolved_out / "failed"
    if failed_dir.is_symlink() or failed_dir.resolve() != failed_dir:
        raise ValueError("Refusing redirected failed output directory")
    candidate_targets = {
        *(resolved_out / name for name in managed_filenames),
        *(resolved_out / "failed" / name for name in managed_filenames),
    }
    if protected_inputs & candidate_targets:
        raise ValueError(f"{out_dir}: output directory would overwrite manifest or input files")

    parsed_tables: list[ParsedRfemTable] = []
    rows_by_member: dict[str, list[ParsedDetailRow]] = {}
    previews_by_member: dict[str, list[tuple[RfemTableSpec, RfemPreviewSpec]]] = {}
    meta_by_rev_member: dict[tuple[str, str], tuple[str, str, str]] = {}
    geom_by_member: dict[str, tuple[str, str, Decimal | None]] = {}

    sources: dict[tuple[int, int], str] = {}
    for table_spec in manifest.tables:
        stat = table_spec.resolved_path.stat()
        identity = (stat.st_dev, stat.st_ino)
        if identity in sources:
            raise ValueError(
                f"{table_spec.display_path} and {sources[identity]} use the same source file. "
                "Supply a separate export per revision, member and case"
            )
        sources[identity] = table_spec.display_path
        member_spec = manifest.members[table_spec.source_member]
        parsed = parse_rfem_member_table(table_spec, member_spec, manifest.units)
        parsed_tables.append(parsed)
        rows_by_member.setdefault(table_spec.source_member, []).extend(parsed.detail_rows)
        if table_spec.preview is not None:
            previews_by_member.setdefault(table_spec.source_member, []).append(
                (table_spec, table_spec.preview)
            )
        sig = (parsed.start_node, parsed.end_node, parsed.description_meta.raw)
        prev_sig = meta_by_rev_member.setdefault(
            (table_spec.revision, table_spec.source_member), sig
        )
        if prev_sig != sig:
            raise ValueError(
                f"{table_spec.display_path}: start/end nodes or description changed across "
                f"load cases for revision {table_spec.revision} member {table_spec.source_member}"
            )
        geom = (parsed.start_node, parsed.end_node, parsed.description_meta.length_m)
        prev_geom = geom_by_member.setdefault(table_spec.source_member, geom)
        if (prev_geom[0], prev_geom[1]) != (geom[0], geom[1]):
            raise ValueError(
                f"{table_spec.display_path}: member start/end nodes "
                f"({geom[0]!r}->{geom[1]!r}) changed from ({prev_geom[0]!r}->{prev_geom[1]!r}) "
                f"across revisions for source_member {table_spec.source_member!r} "
                "(check member orientation)"
            )
        if prev_geom[2] != geom[2]:
            raise ValueError(
                f"{table_spec.display_path}: column 10 member length changed across revisions "
                f"for source_member {table_spec.source_member!r}"
            )

    # Verify every active member has a meaningful signed preview checking non-zero forces
    # and a positive station coordinate (when positive stations exist).
    for source_member, member_rows in rows_by_member.items():
        member_spec = manifest.members[source_member]
        member_previews = previews_by_member.get(source_member, [])
        if not member_previews:
            raise ValueError(
                f"member {member_spec.member_id!r} (source_member {source_member!r}) requires "
                "at least one table 'preview' entry to verify units and sign convention"
            )
        has_nonzero_my = any(not r.mapped_my_dec.is_zero() for r in member_rows)
        if has_nonzero_my and all(pv.mapped_my_knm.is_zero() for _, pv in member_previews):
            raise ValueError(
                f"member {member_spec.member_id!r}: preview must inspect a non-zero My station "
                "to verify moment units and sign convention"
            )
        has_nonzero_vz = any(not r.mapped_vz_dec.is_zero() for r in member_rows)
        if has_nonzero_vz and all(pv.mapped_vz_kn.is_zero() for _, pv in member_previews):
            raise ValueError(
                f"member {member_spec.member_id!r}: preview must inspect a non-zero Vz station "
                "to verify force units and sign convention"
            )
        has_positive_x = any(r.x_m_dec > 0 for r in member_rows)
        if has_positive_x and all(pv.x_m_float == 0.0 for _, pv in member_previews):
            raise ValueError(
                f"member {member_spec.member_id!r}: at least one preview must inspect a "
                "positive station x_m > 0 to verify station unit scaling"
            )

    # Build deterministic per-revision CSV texts and row-level audit records.
    rows_by_rev: dict[str, list[ParsedDetailRow]] = {rev: [] for rev in manifest.revisions}
    for parsed in parsed_tables:
        rows_by_rev[parsed.table.revision].extend(parsed.detail_rows)

    csv_texts: dict[str, str] = {}
    audit_csv_rows: list[list[object]] = []
    for rev in manifest.revisions:
        sorted_rows = sorted(
            rows_by_rev[rev],
            key=lambda r: (r.member_id, r.combination, r.x_m_dec),
        )
        schedule_matrix = [r.to_schedule_row() for r in sorted_rows]
        csv_texts[rev] = _render_csv_string(FIELDS, schedule_matrix)
        target_filename = f"{rev}.csv"
        for target_line, row in enumerate(sorted_rows, 2):
            audit_csv_rows.append(
                [
                    row.source_file,
                    row.source_sha256,
                    row.source_line,
                    row.revision,
                    row.source_member,
                    row.source_case,
                    row.member_id,
                    row.combination,
                    row.node,
                    row.units_label,
                    row.axes_label,
                    row.sign_label,
                    row.raw_x,
                    row.raw_n,
                    row.raw_vy,
                    row.raw_vz,
                    row.raw_mt,
                    row.raw_my,
                    row.raw_mz,
                    row.x_m_str,
                    row.mapped_my_str,
                    row.mapped_vz_str,
                    target_filename,
                    target_line,
                ]
            )

    mapping_audit_text = _render_csv_string(AUDIT_CSV_FIELDS, audit_csv_rows)
    all_have_length_meta = all(t.description_meta.length_m is not None for t in parsed_tables)
    assumptions = _build_assumptions_record(
        manifest, all_have_length_meta=all_have_length_meta
    )

    # Stage candidate CSVs and run coverage + schedule validation before promoting outputs.
    with TemporaryDirectory() as stage_tmp:
        stage_dir = Path(stage_tmp)
        staged_paths: dict[str, Path] = {}
        for rev, content in csv_texts.items():
            staged_file = stage_dir / f"{rev}.csv"
            staged_file.write_text(content, encoding="utf-8", newline="")
            staged_paths[rev] = staged_file

        if manifest.revisions == ("A", "B"):
            cov_report: PairCoverageReport | SideCoverage = check_pair_coverage(
                staged_paths["A"], staged_paths["B"], manifest.scope
            )
        elif manifest.revisions == ("B", "A"):
            cov_report = check_pair_coverage(
                staged_paths["A"], staged_paths["B"], manifest.scope
            )
        else:
            only_rev = manifest.revisions[0]
            cov_report = check_schedule_coverage(
                staged_paths[only_rev], manifest.scope, side=only_rev
            )

        promoted = cov_report.complete
        if promoted:
            for staged_file in staged_paths.values():
                read_schedule(staged_file)

        result = RfemImportResult(
            promoted=promoted,
            scope_file=manifest.scope_display_path,
            revisions=manifest.revisions,
            total_detail_rows=sum(len(t.detail_rows) for t in parsed_tables),
            total_excluded_rows=sum(t.excluded_total for t in parsed_tables),
            tables=tuple(parsed_tables),
            coverage_report=cov_report,
            assumptions=assumptions,
        )
        audit_json_text = json.dumps(result.to_dict(), allow_nan=False, indent=2) + "\n"
        writes = {
            **{f"{rev}.csv": content for rev, content in csv_texts.items()},
            "mapping_audit.csv": mapping_audit_text,
            "audit.json": audit_json_text,
        }
        stale_revs = [f"{r}.csv" for r in ("A", "B") if r not in manifest.revisions]

        if promoted:
            _transactional_promote_directory(resolved_out, writes, removals=stale_revs)
        else:
            _transactional_promote_directory(
                resolved_out / "failed", writes, removals=stale_revs
            )

    return result


def import_rfem(manifest_path: Path, out_dir: Path, *, as_json: bool = False) -> int:
    """CLI handler for `ecverify import-rfem`."""
    result = import_rfem_manifest(manifest_path, out_dir)
    if as_json:
        print(json.dumps(result.to_dict(), allow_nan=False, indent=2))
    else:
        print(result.to_text())
    return 0 if result.promoted else 2
