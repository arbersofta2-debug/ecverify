"""Declarative JSON batch verification runner & JSON Schema for engineers and AI agents."""

from __future__ import annotations

from typing import Any, Literal, cast

from ecverify.core import CheckResult, get_national_annex
from ecverify.en1992 import (
    Concrete,
    RebarSteel,
    check_rc_beam_flexure,
    check_rc_beam_shear,
    check_rc_column_nm,
    check_rc_punching_shear,
    design_rc_beam_stirrups,
)
from ecverify.en1993 import (
    SteelGrade,
    check_steel_beam_bending_shear,
    check_steel_beam_ltb,
    check_steel_column_buckling,
    get_section,
)
from ecverify.en1993_connections import check_bolted_shear_connection, check_fillet_weld
from ecverify.en1995 import LoadDuration, TimberGrade, check_timber_beam
from ecverify.en1997 import check_shallow_foundation_bearing
from ecverify.report import ReportBuilder

CHECK_TYPES = (
    "rc_beam_flexure",
    "rc_beam_shear",
    "rc_beam_stirrups",
    "rc_punching_shear",
    "rc_column_nm",
    "steel_beam",
    "steel_beam_ltb",
    "steel_column_buckling",
    "bolted_shear_connection",
    "fillet_weld",
    "timber_beam",
    "shallow_foundation",
)


def get_batch_json_schema() -> dict[str, Any]:
    """Return JSON Schema for declarative multi-member Eurocode verification specs."""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "ecverify Batch Verification Specification",
        "description": (
            "Deterministic Eurocode verification specification for batch engineering reports "
            "and AI coding-agent safety guardrails."
        ),
        "type": "object",
        "required": ["checks"],
        "properties": {
            "title": {"type": "string"},
            "project": {"type": "string"},
            "engineer": {"type": "string"},
            "national_annex": {"type": "string", "enum": ["EN", "UK", "DE", "FR", "IT"]},
            "checks": {
                "type": "array",
                "minItems": 1,
                "items": {
                    "type": "object",
                    "required": ["type"],
                    "properties": {
                        "type": {"type": "string", "enum": list(CHECK_TYPES)},
                        "na": {"type": "string", "enum": ["EN", "UK", "DE", "FR", "IT"]},
                    },
                },
            },
        },
    }


def _run_single_item(item: dict[str, Any], default_na: str) -> CheckResult:
    check_type = str(item["type"]).strip()
    na = get_national_annex(str(item.get("na", default_na)))

    if check_type == "rc_beam_flexure":
        return check_rc_beam_flexure(
            m_ed_knm=float(item["m_ed_knm"]),
            b_mm=float(item["b_mm"]),
            d_mm=float(item["d_mm"]),
            as_prov_mm2=float(item["as_prov_mm2"]),
            concrete=Concrete.from_class(str(item.get("concrete", "C30/37"))),
            rebar=RebarSteel.from_grade(str(item.get("rebar", "B500B"))),
            na=na,
        )
    if check_type == "rc_beam_shear":
        return check_rc_beam_shear(
            v_ed_kn=float(item["v_ed_kn"]),
            b_w_mm=float(item["b_w_mm"]),
            d_mm=float(item["d_mm"]),
            as_l_mm2=float(item["as_l_mm2"]),
            concrete=Concrete.from_class(str(item.get("concrete", "C30/37"))),
            na=na,
        )
    if check_type == "rc_beam_stirrups":
        return design_rc_beam_stirrups(
            v_ed_kn=float(item["v_ed_kn"]),
            b_w_mm=float(item["b_w_mm"]),
            d_mm=float(item["d_mm"]),
            concrete=Concrete.from_class(str(item.get("concrete", "C30/37"))),
            rebar=RebarSteel.from_grade(str(item.get("rebar", "B500B"))),
            cot_theta=float(item.get("cot_theta", 2.5)),
            na=na,
        )
    if check_type == "rc_punching_shear":
        return check_rc_punching_shear(
            v_ed_kn=float(item["v_ed_kn"]),
            d_mm=float(item["d_mm"]),
            rho_ly=float(item["rho_ly"]),
            rho_lz=float(item["rho_lz"]),
            concrete=Concrete.from_class(str(item.get("concrete", "C30/37"))),
            c1_mm=float(item["c1_mm"]) if "c1_mm" in item else None,
            c2_mm=float(item["c2_mm"]) if "c2_mm" in item else None,
            diameter_mm=float(item["diameter_mm"]) if "diameter_mm" in item else None,
            beta=float(item.get("beta", 1.15)),
            na=na,
        )
    if check_type == "rc_column_nm":
        return check_rc_column_nm(
            n_ed_kn=float(item["n_ed_kn"]),
            m_ed_knm=float(item["m_ed_knm"]),
            b_mm=float(item["b_mm"]),
            h_mm=float(item["h_mm"]),
            d_prime_mm=float(item["d_prime_mm"]),
            as_total_mm2=float(item["as_total_mm2"]),
            concrete=Concrete.from_class(str(item.get("concrete", "C30/37"))),
            rebar=RebarSteel.from_grade(str(item.get("rebar", "B500B"))),
            na=na,
        )
    if check_type == "steel_beam":
        return check_steel_beam_bending_shear(
            section=get_section(str(item["section"])),
            grade=SteelGrade.from_name(str(item.get("grade", "S355"))),
            m_ed_knm=float(item["m_ed_knm"]),
            v_ed_kn=float(item.get("v_ed_kn", 0.0)),
            na=na,
        )
    if check_type == "steel_beam_ltb":
        return check_steel_beam_ltb(
            section=get_section(str(item["section"])),
            grade=SteelGrade.from_name(str(item.get("grade", "S355"))),
            m_ed_knm=float(item["m_ed_knm"]),
            l_cr_mm=float(item["l_cr_mm"]),
            c1=float(item.get("c1", 1.0)),
            na=na,
        )
    if check_type == "steel_column_buckling":
        axis_raw = str(item.get("axis", "z")).lower()
        axis_val: Literal["y", "z"] = "y" if axis_raw == "y" else "z"
        return check_steel_column_buckling(
            section=get_section(str(item["section"])),
            grade=SteelGrade.from_name(str(item.get("grade", "S355"))),
            n_ed_kn=float(item["n_ed_kn"]),
            l_cr_mm=float(item["l_cr_mm"]),
            axis=axis_val,
            na=na,
        )
    if check_type == "bolted_shear_connection":
        return check_bolted_shear_connection(
            v_ed_kn=float(item["v_ed_kn"]),
            n_bolts=int(item["n_bolts"]),
            bolt_size=str(item.get("bolt_size", "M20")),
            bolt_class=str(item.get("bolt_class", "8.8")),
            plate_grade=SteelGrade.from_name(str(item.get("plate_grade", "S355"))),
            t_plate_mm=float(item.get("t_plate_mm", 10.0)),
            shear_planes=int(item.get("shear_planes", 1)),
            na=na,
        )
    if check_type == "fillet_weld":
        return check_fillet_weld(
            f_ed_kn=float(item["f_ed_kn"]),
            throat_a_mm=float(item["throat_a_mm"]),
            length_eff_mm=float(item["length_eff_mm"]),
            grade=SteelGrade.from_name(str(item.get("grade", "S355"))),
            na=na,
        )
    if check_type == "timber_beam":
        sc_int = int(item.get("service_class", 1))
        sc_val = cast(Literal[1, 2, 3], sc_int if sc_int in (1, 2, 3) else 1)
        ld_val = cast(LoadDuration, str(item.get("load_duration", "medium-term")))
        return check_timber_beam(
            b_mm=float(item["b_mm"]),
            h_mm=float(item["h_mm"]),
            m_ed_knm=float(item["m_ed_knm"]),
            v_ed_kn=float(item.get("v_ed_kn", 0.0)),
            timber=TimberGrade.from_class(str(item.get("timber", "C24"))),
            service_class=sc_val,
            load_duration=ld_val,
        )
    if check_type == "shallow_foundation":
        return check_shallow_foundation_bearing(
            v_ed_kn=float(item["v_ed_kn"]),
            b_m=float(item["b_m"]),
            l_m=float(item["l_m"]),
            phi_deg=float(item.get("phi_deg", 30.0)),
            c_kpa=float(item.get("c_kpa", 0.0)),
            gamma_knm3=float(item.get("gamma_knm3", 18.0)),
            embedment_d_m=float(item.get("embedment_d_m", 1.0)),
            undrained_cu_kpa=(
                float(item["undrained_cu_kpa"]) if "undrained_cu_kpa" in item else None
            ),
            na=na,
        )

    supported = ", ".join(CHECK_TYPES)
    raise ValueError(f"Unknown check type '{check_type}'. Supported: {supported}")


def run_batch_spec(spec: dict[str, Any]) -> ReportBuilder:
    """Execute a declarative JSON dictionary of Eurocode checks and return a ReportBuilder."""
    checks_raw = spec.get("checks")
    if not isinstance(checks_raw, list) or not checks_raw:
        raise ValueError("Batch specification must contain a non-empty 'checks' list.")

    default_na = str(spec.get("national_annex", "EN"))
    report = ReportBuilder(
        title=str(spec.get("title", "Eurocode Structural Verification Report")),
        project=str(spec.get("project", "")),
        engineer=str(spec.get("engineer", "")),
    )
    for item in checks_raw:
        if not isinstance(item, dict) or "type" not in item:
            raise ValueError("Each entry in 'checks' must be an object with a 'type' field.")
        report.add(_run_single_item(item, default_na))
    return report
