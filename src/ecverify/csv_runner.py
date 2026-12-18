"""Bulk checker for normalized member CSV schedules and an optional anaStruct 2D frame bridge."""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any, Literal

from ecverify.core import EN_RECOMMENDED, CheckResult, NationalAnnex, get_national_annex
from ecverify.en1992 import Concrete, RebarSteel, check_rc_beam_flexure, check_rc_column_nm
from ecverify.en1993 import (
    SteelGrade,
    check_steel_beam_bending_shear,
    check_steel_beam_ltb,
    check_steel_column_buckling,
    get_section,
    optimize_steel_section,
)
from ecverify.report import ReportBuilder


def run_csv_member_schedule(
    csv_source: str | Path,
    *,
    default_na: str = "EN",
) -> tuple[list[dict[str, Any]], ReportBuilder]:
    """Verify or auto-size an entire schedule of structural members from CSV text or a CSV file.

    Supported columns:
      member_id, type (steel_beam | steel_column | rc_beam | rc_column),
      section (e.g. 'IPE 300', 'AUTO:IPE', 'AUTO:HEB'), grade (e.g. 'S355' or 'C30/37'),
      m_ed_knm, v_ed_kn, n_ed_kn, l_cr_mm, b_mm, h_mm, d_mm, as_mm2, na.
    """
    if isinstance(csv_source, Path) or "\n" not in csv_source:
        raw_text = Path(csv_source).read_text(encoding="utf-8-sig")
    else:
        raw_text = str(csv_source)

    reader = csv.DictReader(io.StringIO(raw_text))
    out_rows: list[dict[str, Any]] = []
    report = ReportBuilder(title="Bulk CSV Member Schedule Verification")

    for idx, row in enumerate(reader, start=1):
        mid = (row.get("member_id") or f"M-{idx}").strip()
        mtype = (row.get("type") or "steel_beam").strip().lower()
        na = get_national_annex((row.get("na") or default_na).strip() or default_na)

        m_ed = abs(float(row.get("m_ed_knm") or 0.0))
        v_ed = abs(float(row.get("v_ed_kn") or 0.0))
        n_ed = abs(float(row.get("n_ed_kn") or 0.0))
        l_cr_raw = (row.get("l_cr_mm") or "").strip()
        l_cr = float(l_cr_raw) if l_cr_raw else None

        selected_sec = (row.get("section") or "").strip()
        grade_str = (row.get("grade") or "").strip()

        if mtype in ("steel_beam", "steel_column"):
            steel = SteelGrade.from_name(grade_str or "S355")
            if selected_sec.upper().startswith("AUTO"):
                parts = selected_sec.upper().split(":")
                series_raw = (
                    parts[1] if len(parts) > 1 else ("HEB" if mtype == "steel_column" else "IPE")
                )
                series: Literal["IPE", "HEA", "HEB", "ALL"] = (
                    series_raw if series_raw in ("IPE", "HEA", "HEB", "ALL") else "IPE"  # type: ignore[assignment]
                )
                opt = optimize_steel_section(
                    series=series,
                    grade=steel,
                    m_ed_knm=m_ed,
                    v_ed_kn=v_ed,
                    n_ed_kn=n_ed if mtype == "steel_column" else 0.0,
                    l_cr_ltb_mm=l_cr if mtype == "steel_beam" else None,
                    l_cr_buckling_mm=l_cr if mtype == "steel_column" else None,
                    na=na,
                )
                selected_sec = opt.selected.name
                res = opt.governing_check
            else:
                sec = get_section(selected_sec or "IPE 300")
                selected_sec = sec.name
                if mtype == "steel_column":
                    res = check_steel_column_buckling(
                        sec, steel, n_ed, l_cr or 3500.0, axis="z", na=na
                    )
                elif l_cr is not None and m_ed > 0:
                    res = check_steel_beam_ltb(sec, steel, m_ed, l_cr, na=na)
                else:
                    res = check_steel_beam_bending_shear(sec, steel, m_ed, v_ed, na=na)
        elif mtype == "rc_beam":
            conc = Concrete.from_class(grade_str or "C30/37")
            reb = RebarSteel.from_grade((row.get("rebar") or "B500B").strip())
            res = check_rc_beam_flexure(
                m_ed_knm=m_ed,
                b_mm=float(row.get("b_mm") or 300.0),
                d_mm=float(row.get("d_mm") or 450.0),
                as_prov_mm2=float(row.get("as_mm2") or 1256.6),
                concrete=conc,
                rebar=reb,
                na=na,
            )
            selected_sec = (
                f"{float(row.get('b_mm') or 300):.0f}x{float(row.get('d_mm') or 450):.0f}"
            )
        elif mtype == "rc_column":
            conc = Concrete.from_class(grade_str or "C30/37")
            reb = RebarSteel.from_grade((row.get("rebar") or "B500B").strip())
            b_c = float(row.get("b_mm") or 400.0)
            h_c = float(row.get("h_mm") or b_c)
            res = check_rc_column_nm(
                n_ed_kn=n_ed,
                m_ed_knm=m_ed,
                b_mm=b_c,
                h_mm=h_c,
                d_prime_mm=50.0,
                as_total_mm2=float(row.get("as_mm2") or 2513.3),
                concrete=conc,
                rebar=reb,
                na=na,
            )
            selected_sec = f"{b_c:.0f}x{h_c:.0f}"
        else:
            raise ValueError(f"Unsupported CSV member type '{mtype}' on row {idx} ({mid}).")

        named_res = CheckResult(
            name=f"[{mid}] {res.name}",
            standard=res.standard,
            clause=res.clause,
            demand=res.demand,
            capacity=res.capacity,
            unit=res.unit,
            passed=res.passed,
            utilization=res.utilization,
            national_annex=res.national_annex,
            steps=res.steps,
            notes=res.notes,
            svg_diagram=res.svg_diagram,
        )
        report.add(named_res)
        out_rows.append(
            {
                "member_id": mid,
                "type": mtype,
                "selected_section": selected_sec,
                "standard": res.standard,
                "clause": res.clause,
                "demand": round(res.demand, 3),
                "capacity": round(res.capacity, 3),
                "unit": res.unit,
                "utilization": round(res.utilization, 4),
                "passed": res.passed,
            }
        )

    return out_rows, report


def write_csv_results(rows: list[dict[str, Any]], out_path: str | Path) -> Path:
    """Write bulk verification summary rows to a CSV file."""
    target = Path(out_path)
    if not rows:
        target.write_text("", encoding="utf-8")
        return target
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    target.write_text(buf.getvalue(), encoding="utf-8")
    return target


def check_anastruct_system(
    system: Any,
    section_map: dict[int, str] | str = "AUTO:IPE",
    *,
    grade: str = "S355",
    unbraced_ltb: bool = False,
    na: NationalAnnex = EN_RECOMMENDED,
) -> ReportBuilder:
    """Verify or auto-size every element of a solved `anaStruct` SystemElements 2D frame model.

    Uses duck-typing (`system.element_map`) so `anastruct` remains an optional peer package.
    """
    element_map = getattr(system, "element_map", None)
    if not isinstance(element_map, dict) or not element_map:
        raise ValueError(
            "Expected a solved anaStruct SystemElements object with a non-empty element_map."
        )

    steel = SteelGrade.from_name(grade)
    report = ReportBuilder(title="anaStruct 2D Frame — EN 1993-1-1 Verification")

    for el_id, el in sorted(element_map.items()):
        # Extract peak internal forces from solved anaStruct element arrays/attributes
        m_arr = getattr(el, "bending_moment", None)
        v_arr = getattr(el, "shear_force", None)
        n_arr = getattr(el, "axial_force", None)
        length_m = float(getattr(el, "l", 1.0))

        m_ed = max((abs(float(x)) for x in m_arr), default=0.0) if m_arr is not None else 0.0
        v_ed = max((abs(float(x)) for x in v_arr), default=0.0) if v_arr is not None else 0.0
        n_ed = max((abs(float(x)) for x in n_arr), default=0.0) if n_arr is not None else 0.0
        # anaStruct default units can be N/Nm or kN/kNm; users working in kN/m pass kN/kNm directly
        sec_spec = (
            section_map.get(int(el_id), "AUTO:IPE")
            if isinstance(section_map, dict)
            else section_map
        )

        if sec_spec.upper().startswith("AUTO"):
            parts = sec_spec.upper().split(":")
            series: Literal["IPE", "HEA", "HEB", "ALL"] = (
                parts[1] if len(parts) > 1 and parts[1] in ("IPE", "HEA", "HEB", "ALL") else "IPE"  # type: ignore[assignment]
            )
            opt = optimize_steel_section(
                series=series,
                grade=steel,
                m_ed_knm=m_ed,
                v_ed_kn=v_ed,
                n_ed_kn=n_ed,
                l_cr_ltb_mm=length_m * 1000.0 if unbraced_ltb else None,
                l_cr_buckling_mm=length_m * 1000.0 if n_ed > 0 else None,
                na=na,
            )
            chk = opt.governing_check
            label = f"[Element {el_id} -> {opt.selected.name}] {chk.name}"
        else:
            sec = get_section(sec_spec)
            if n_ed > 0 and m_ed == 0:
                chk = check_steel_column_buckling(sec, steel, n_ed, length_m * 1000.0, na=na)
            elif unbraced_ltb and m_ed > 0:
                chk = check_steel_beam_ltb(sec, steel, m_ed, length_m * 1000.0, na=na)
            else:
                chk = check_steel_beam_bending_shear(sec, steel, m_ed, v_ed, na=na)
            label = f"[Element {el_id}] {chk.name}"

        report.add(
            CheckResult(
                name=label,
                standard=chk.standard,
                clause=chk.clause,
                demand=chk.demand,
                capacity=chk.capacity,
                unit=chk.unit,
                passed=chk.passed,
                utilization=chk.utilization,
                national_annex=chk.national_annex,
                steps=chk.steps,
                notes=chk.notes,
            )
        )

    return report
