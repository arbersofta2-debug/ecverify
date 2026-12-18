"""Tests for v0.6.0: 54-profile catalog, optimizer, CSV/anaStruct, SLS, Gen-2 EC2, LaTeX."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from ecverify import (
    UK_NA,
    Concrete,
    RebarSteel,
    SteelGrade,
    TimberGrade,
    check_anastruct_system,
    check_rc_crack_width,
    check_rc_span_to_depth,
    check_steel_beam_deflection,
    check_timber_beam_deflection,
    compare_ec2_shear_generations,
    design_steel_beam_from_loads,
    get_section,
    list_sections,
    optimize_steel_section,
    run_csv_member_schedule,
)
from ecverify.cli import main

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_full_54_profile_catalog_and_optimizer() -> None:
    all_secs = list_sections("ALL")
    assert len(all_secs) == 54
    assert get_section("IPE 80").h_mm == 80
    assert get_section("IPE 600").h_mm == 600
    assert get_section("HEA 240").b_mm == 240
    assert get_section("HEB 260").h_mm == 260

    opt = optimize_steel_section(
        series="IPE",
        grade=SteelGrade.from_name("S355"),
        m_ed_knm=165.0,
        v_ed_kn=120.0,
        l_cr_ltb_mm=4500.0,
        na=UK_NA,
    )
    assert opt.governing_check.passed is True
    assert opt.max_utilization <= 1.0
    assert opt.selected.h_mm >= 300


def test_csv_schedule_and_anastruct_duck_bridge(tmp_path: Path) -> None:
    sample_csv = REPO_ROOT / "examples" / "sample_forces.csv"
    rows, rep = run_csv_member_schedule(sample_csv, default_na="UK")
    assert len(rows) == 5
    assert rep.all_passed is True
    # AUTO:IPE and AUTO:HEB rows resolved to concrete profile names
    assert rows[0]["selected_section"].startswith("IPE ")
    assert rows[2]["selected_section"].startswith("HEB ")

    latex = rep.to_latex()
    assert r"\documentclass" in latex and r"\begin{tabular}" in latex
    assert "<div " in rep._repr_html_()

    # Mock solved anaStruct SystemElements via duck-typing
    @dataclass
    class _MockEl:
        l: float  # noqa: E741
        bending_moment: list[float]
        shear_force: list[float]
        axial_force: list[float]

    @dataclass
    class _MockSys:
        element_map: dict[int, _MockEl]

    sys_obj = _MockSys(
        element_map={
            1: _MockEl(
                l=6.0, bending_moment=[0.0, 120.0, -85.0], shear_force=[75.0], axial_force=[0.0]
            ),
            2: _MockEl(l=3.8, bending_moment=[0.0], shear_force=[0.0], axial_force=[850.0]),
        }
    )
    frame_rep = check_anastruct_system(sys_obj, {1: "AUTO:IPE", 2: "AUTO:HEB"}, grade="S355")
    assert frame_rep.all_passed is True
    assert len(frame_rep.results) == 2

    out_csv = tmp_path / "out.csv"
    assert main(["csv", str(sample_csv), "--out", str(out_csv), "--format", "json"]) == 0
    assert out_csv.exists()


def test_sls_deflection_crack_width_and_load_solver() -> None:
    # Steel deflection: IPE 300, L=6m, w=15 kN/m -> delta = 14.42 mm <= 24 mm
    d_steel = check_steel_beam_deflection(get_section("IPE 300"), span_m=6.0, w_sls_knm=15.0)
    assert d_steel.passed is True
    assert d_steel.demand == pytest.approx(14.42, abs=0.1)

    # Timber final creep deflection
    d_tim = check_timber_beam_deflection(
        140.0, 360.0, span_m=5.5, w_g_knm=3.0, w_q_knm=4.0, timber=TimberGrade.from_class("GL28h")
    )
    assert d_tim.passed is True

    # RC span-to-depth (§7.4.2) & direct crack width (§7.3.4)
    c30 = Concrete.from_class("C30/37")
    b500 = RebarSteel.from_grade("B500B")
    sd = check_rc_span_to_depth(
        6.0, 300.0, 450.0, as_prov_mm2=1256.6, as_req_mm2=1020.0, concrete=c30, rebar=b500
    )
    assert sd.passed is True

    cw = check_rc_crack_width(
        m_qp_knm=95.0,
        b_mm=300.0,
        h_mm=500.0,
        d_mm=450.0,
        as_prov_mm2=1256.6,
        bar_dia_mm=20.0,
        cover_c_mm=35.0,
        concrete=c30,
        rebar=b500,
    )
    assert cw.passed is True
    assert 0.05 < cw.demand < 0.30

    # End-to-end load-to-beam solver (EN 1990 -> ULS + SLS auto-selection)
    beam_rep = design_steel_beam_from_loads(
        span_m=6.5, g_knm=10.0, q_knm=12.0, unbraced_ltb=True, na=UK_NA
    )
    assert beam_rep.all_passed is True
    assert len(beam_rep.results) == 4


def test_gen1_vs_gen2_ec2_2023_comparator(capsys: pytest.CaptureFixture[str]) -> None:
    cmp = compare_ec2_shear_generations(
        v_ed_kn=75.0,
        b_w_mm=300.0,
        d_mm=450.0,
        as_l_mm2=1256.6,
        concrete=Concrete.from_class("C30/37"),
        d_lower_mm=16.0,
    )
    assert cmp.gen1_2004.standard == "EN 1992-1-1"
    assert cmp.gen2_2023.standard == "EN 1992-1-1:2023"
    assert "EN 1992-1-1:2023" in cmp.to_markdown()
    assert "<div " in cmp._repr_html_()

    assert (
        main(["compare-gen2", "--v-ed", "75", "--b-w", "300", "--d", "450", "--as-l", "1256.6"])
        == 0
    )
    assert "2nd-Gen" in capsys.readouterr().out
