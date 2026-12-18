"""Benchmark verification tests against canonical Eurocode worked examples."""

from __future__ import annotations

import math

import pytest

from ecverify.core import EN_RECOMMENDED, UK_NA
from ecverify.en1992 import (
    Concrete,
    RebarSteel,
    check_rc_beam_flexure,
    check_rc_beam_shear,
    check_rc_column_nm,
    check_rc_punching_shear,
    design_rc_beam_flexure,
    design_rc_beam_stirrups,
)
from ecverify.en1993 import (
    SteelGrade,
    check_steel_beam_bending_shear,
    check_steel_beam_ltb,
    check_steel_column_buckling,
    classify_section_bending,
    get_section,
)
from ecverify.en1993_connections import check_bolted_shear_connection, check_fillet_weld
from ecverify.en1995 import TimberGrade, check_timber_beam
from ecverify.en1997 import check_shallow_foundation_bearing
from ecverify.en1998 import elastic_response_spectrum
from ecverify.report import ReportBuilder


def test_en1992_flexure_benchmark_uk_na() -> None:
    """Verify singly-reinforced rectangular beam flexure against standard UK EC2 benchmark.

    Parameters: C30/37, B500B, UK NA (alpha_cc=0.85, gamma_c=1.5, gamma_s=1.15),
    b = 300 mm, d = 450 mm, M_Ed = 180 kNm.
    Hand calculation:
      f_cd = 0.85 * 30 / 1.5 = 17.0 MPa
      f_yd = 500 / 1.15 = 434.7826 MPa
      K = 180e6 / (300 * 450^2 * 17.0) = 0.174292
      z = 450 * (0.5 + sqrt(0.25 - 0.174292 / 2)) = 406.56 mm
      A_s,req = 180e6 / (434.7826 * 406.56) = 1018.3 mm^2
    """
    c30 = Concrete.from_class("C30/37")
    b500 = RebarSteel.from_grade("B500B")

    design = design_rc_beam_flexure(180.0, 300.0, 450.0, c30, b500, na=UK_NA)
    assert design.needs_compression_steel is False
    assert design.lever_arm_z_mm == pytest.approx(406.56, abs=0.2)
    assert design.as_req_mm2 == pytest.approx(1018.3, abs=0.5)

    # Check provided 4 Ø20 = 1256.64 mm^2
    check = check_rc_beam_flexure(180.0, 300.0, 450.0, 1256.64, c30, b500, na=UK_NA)
    assert check.passed is True
    assert check.capacity > 210.0
    assert check.utilization < 0.85


def test_en1992_shear_without_stirrups_benchmark() -> None:
    """Verify V_Rd,c per EN 1992-1-1 §6.2.2 Eq. (6.2a)/(6.2b).

    Parameters: C30/37, b_w = 300 mm, d = 450 mm, A_sl = 1256.6 mm^2, N_Ed = 0.
    Hand calculation:
      C_Rd,c = 0.18 / 1.5 = 0.12
      k = 1 + sqrt(200/450) = 1.6667 <= 2.0
      rho_l = 1256.6 / (300 * 450) = 0.009308
      V_Rd,c = 0.12 * 1.6667 * (100 * 0.009308 * 30)^(1/3) * 300 * 450 / 1e3 = 81.89 kN
    """
    c30 = Concrete.from_class("C30/37")
    res = check_rc_beam_shear(
        v_ed_kn=80.0,
        b_w_mm=300.0,
        d_mm=450.0,
        as_l_mm2=1256.6,
        concrete=c30,
        na=EN_RECOMMENDED,
    )
    assert res.capacity == pytest.approx(81.89, abs=0.2)
    assert res.passed is True


def test_en1993_ipe300_s355_bending_and_high_shear() -> None:
    """Verify IPE 300 S355 classification, M_c,Rd, V_pl,Rd, and §6.2.8 shear interaction.

    Hand calculation (EN 1993-1-1, gamma_M0 = 1.0):
      W_pl,y = 628.4e3 mm^3, f_y = 355 MPa -> M_c,Rd = 223.082 kNm
      A_v = 2568 mm^2 -> V_pl,Rd = 2568 * (355 / sqrt(3)) / 1e3 = 526.33 kN
    """
    sec = get_section("IPE 300")
    s355 = SteelGrade.from_name("S355")
    assert classify_section_bending(sec, s355) == 1

    low_shear = check_steel_beam_bending_shear(sec, s355, m_ed_knm=165.0, v_ed_kn=120.0)
    assert low_shear.passed is True
    assert low_shear.capacity == pytest.approx(223.082, abs=0.05)

    # High shear: V_Ed = 400 kN > 0.5 * 526.33 = 263.17 kN triggers §6.2.8 reduction
    high_shear = check_steel_beam_bending_shear(sec, s355, m_ed_knm=165.0, v_ed_kn=400.0)
    assert high_shear.capacity < low_shear.capacity
    assert any("High shear" in note for note in high_shear.notes)


def test_en1998_type1_ground_c_spectrum_branches() -> None:
    """Verify EN 1998-1 §3.2.2.2 Type 1, Ground C (S=1.15, T_B=0.20, T_C=0.60, T_D=2.00)."""
    agr = 2.5
    # Plateau (T_B <= T <= T_C): Se = a_g * S * 2.5 = 2.5 * 1.15 * 2.5 = 7.1875 m/s^2
    p_plateau = elastic_response_spectrum(0.4, agr, ground_type="C", spectrum_type=1)
    assert p_plateau.se_ms2 == pytest.approx(7.1875, rel=1e-6)

    # Descending 1/T branch (T = 1.2s): Se = 7.1875 * (0.6 / 1.2) = 3.59375 m/s^2
    p_desc = elastic_response_spectrum(1.2, agr, ground_type="C", spectrum_type=1)
    assert p_desc.se_ms2 == pytest.approx(3.59375, rel=1e-6)

    # Constant displacement branch (T = 3.0s > T_D): Se = 7.1875 * (0.6 * 2.0 / 9.0)
    p_long = elastic_response_spectrum(3.0, agr, ground_type="C", spectrum_type=1)
    assert p_long.se_ms2 == pytest.approx(7.1875 * (0.6 * 2.0 / 9.0), rel=1e-6)

    # Design spectrum with q = 3.0 on plateau: Sd = a_g * S * (2.5 / q)
    p_design = elastic_response_spectrum(
        0.4, agr, ground_type="C", spectrum_type=1, behavior_factor_q=3.0
    )
    assert p_design.sd_ms2 == pytest.approx(agr * 1.15 * (2.5 / 3.0), rel=1e-6)
    assert math.isclose(p_design.eta, 1.0)


def test_en1992_stirrup_design_benchmark() -> None:
    """Verify EN 1992-1-1 §6.2.3 V_Rd,max and A_sw/s with cot(theta) = 2.5.

    C30/37, B500B, EN NA (f_cd=20 MPa, f_ywd=434.783 MPa), b_w=300 mm, d=450 mm, V_Ed=200 kN:
      z = 405 mm, nu_1 = 0.6*(1 - 30/250) = 0.528
      V_Rd,max = 300 * 405 * 0.528 * 20 / (2.5 + 0.4) / 1e3 = 442.428 kN
      A_sw/s = 200e3 / (405 * 434.7826 * 2.5) * 1000 = 454.32 mm^2/m
    """
    res = design_rc_beam_stirrups(
        200.0, 300.0, 450.0, Concrete.from_class("C30/37"), RebarSteel.from_grade("B500B")
    )
    assert res.passed is True
    assert res.capacity == pytest.approx(442.428, abs=0.2)
    gov_step = [s for s in res.steps if s.symbol == "A_sw/s"][0]
    assert gov_step.value == pytest.approx(454.32, abs=0.5)


def test_en1993_heb200_column_buckling_benchmark() -> None:
    """Verify HEB 200 S355 minor-axis (z-z) buckling per EN 1993-1-1 §6.3.1.

    HEB 200: A=7810 mm^2, I_z=20.03e6 mm^4, h/b=1.0 <= 1.2 -> curve 'c' (alpha=0.49).
    L_cr = 4000 mm, E = 210000 MPa, f_y = 355 MPa:
      N_cr = pi^2 * 210000 * 20.03e6 / 4000^2 = 2594.64 kN
      lambda_bar = sqrt(7810 * 355 / 2594640) = 1.0337
      Phi = 0.5 * (1 + 0.49*(1.0337 - 0.2) + 1.0337^2) = 1.2385
      chi = 1 / (1.2385 + sqrt(1.2385^2 - 1.0337^2)) = 0.5210
      N_b,Rd = 0.5210 * 7810 * 355 / 1e3 = 1444.4 kN
    """
    res = check_steel_column_buckling(
        get_section("HEB 200"), SteelGrade.from_name("S355"), n_ed_kn=1200.0, l_cr_mm=4000.0
    )
    assert res.passed is True
    assert res.capacity == pytest.approx(1444.4, abs=2.0)


def test_en1997_shallow_foundation_drained_and_undrained() -> None:
    """Verify EN 1997-1 Annex D drained (Eq. D.2) and undrained (Eq. D.1) bearing resistance."""
    # Undrained clay: B=2m, L=2m, c_u=100 kPa, D=1m, gamma=18 kN/m^3, gamma_R,v=1.40
    # s_c = 1.2, r_u = (pi+2)*100*1.2 + 18 = 634.99 kPa -> R_d = 4 * 634.99 / 1.4 = 1814.26 kN
    undrained = check_shallow_foundation_bearing(
        v_ed_kn=1500.0, b_m=2.0, l_m=2.0, embedment_d_m=1.0, undrained_cu_kpa=100.0
    )
    assert undrained.passed is True
    assert undrained.capacity == pytest.approx(1814.26, abs=1.0)

    # Drained sand: B=2m, L=3m, phi'=30 deg, c'=0, gamma=18, D=1m
    # N_q = 18.401, N_gamma = 20.093, s_q = 1.3333, s_gamma = 0.8
    # r_u = 18*18.401*1.3333 + 0.5*18*2*20.093*0.8 = 441.63 + 289.34 = 730.97 kPa
    # R_d = 6 * 730.97 / 1.4 = 3132.7 kN
    drained = check_shallow_foundation_bearing(
        v_ed_kn=2000.0,
        b_m=2.0,
        l_m=3.0,
        phi_deg=30.0,
        c_kpa=0.0,
        gamma_knm3=18.0,
        embedment_d_m=1.0,
    )
    assert drained.passed is True
    assert drained.capacity == pytest.approx(3132.7, abs=5.0)


def test_en1992_punching_shear_benchmark() -> None:
    """Verify EN 1992-1-1 §6.4 flat-slab punching shear (400x400 mm interior column, d=220 mm).

    C30/37, EN NA, rho_l = 0.008, V_Ed = 420 kN, beta = 1.15:
      u_0 = 1600 mm, u_1 = 1600 + 4*pi*220 = 4364.60 mm
      v_Ed = 1.15 * 420e3 / (4364.60 * 220) = 0.5030 MPa
      k = min(1 + sqrt(200/220), 2.0) = 1.9535
      v_Rd,c = 0.12 * 1.9535 * (100 * 0.008 * 30)^(1/3) = 0.6761 MPa
    """
    res = check_rc_punching_shear(
        v_ed_kn=420.0,
        d_mm=220.0,
        rho_ly=0.008,
        rho_lz=0.008,
        concrete=Concrete.from_class("C30/37"),
        c1_mm=400.0,
        c2_mm=400.0,
        beta=1.15,
    )
    assert res.passed is True
    assert res.demand == pytest.approx(0.5030, abs=0.005)
    assert res.capacity == pytest.approx(0.6761, abs=0.005)


def test_en1993_ipe300_s355_ltb_benchmark() -> None:
    """Verify EN 1993-1-1 §6.3.2.3 LTB for IPE 300 S355, L_cr = 4.5 m, C1 = 1.0."""
    sec = get_section("IPE 300")
    s355 = SteelGrade.from_name("S355")
    res = check_steel_beam_ltb(sec, s355, m_ed_knm=100.0, l_cr_mm=4500.0, c1=1.0)
    # Unreduced M_c,Rd = 223.08 kNm; LTB over 4.5m significantly reduces resistance
    assert 100.0 < res.capacity < 160.0
    assert res.passed is True

    # Short unrestrained length (0.8m) should yield chi_LT = 1.0 (full plastic moment)
    short = check_steel_beam_ltb(sec, s355, m_ed_knm=200.0, l_cr_mm=800.0, c1=1.0)
    assert short.capacity == pytest.approx(223.082, abs=0.1)


def test_report_builder_html_and_markdown() -> None:
    """Verify ReportBuilder aggregates checks and escapes HTML safely."""
    report = ReportBuilder(title="Test <Report>", project="Demo & Co", engineer="Arber")
    report.add(
        check_steel_beam_bending_shear(get_section("IPE 300"), SteelGrade.from_name("S355"), 150.0)
    )
    md = report.to_markdown()
    html_out = report.to_html()
    assert report.all_passed is True
    assert "## Summary" in md
    assert "Test &lt;Report&gt;" in html_out
    assert "Demo &amp; Co" in html_out
    assert "ALL CHECKS PASSED" in html_out


def test_en1992_rc_column_nm_interaction_and_svg() -> None:
    """Verify 400x400 RC column N-M interaction check & inline SVG generation."""
    c30 = Concrete.from_class("C30/37")
    b500 = RebarSteel.from_grade("B500B")
    # 8 Ø20 = 2513.3 mm^2, N_Ed = 950 kN, M_Ed = 145 kNm
    res = check_rc_column_nm(950.0, 145.0, 400.0, 400.0, 50.0, 2513.3, c30, b500)
    assert res.passed is True
    assert res.capacity > 200.0
    assert "<svg " in res.svg_diagram and "</svg>" in res.svg_diagram

    # Excessive moment should fail cleanly
    fail = check_rc_column_nm(950.0, 450.0, 400.0, 400.0, 50.0, 2513.3, c30, b500)
    assert fail.passed is False


def test_en1995_glulam_timber_beam_benchmark() -> None:
    """Verify EN 1995-1-1 §6.1.6/§6.1.7 for 140x360 GL28h beam (SC1, medium-term).

    GL28h: f_m,k = 28 MPa, f_v,k = 3.5 MPa, gamma_M = 1.25, k_mod = 0.80
      k_h = min((600/360)^0.1, 1.1) = 1.0524
      f_m,d = 1.0524 * 0.80 * 28 / 1.25 = 18.859 MPa
      W_y = 140 * 360^2 / 6 = 3.024e6 mm^3 -> sigma_m,d(32 kNm) = 10.582 MPa
    """
    res = check_timber_beam(
        140.0,
        360.0,
        m_ed_knm=32.0,
        v_ed_kn=28.0,
        timber=TimberGrade.from_class("GL28h"),
        service_class=1,
        load_duration="medium-term",
    )
    assert res.passed is True
    assert res.demand == pytest.approx(10.582, abs=0.05)
    assert res.capacity == pytest.approx(18.859, abs=0.05)


def test_en1993_1_8_bolted_and_fillet_weld_benchmarks() -> None:
    """Verify EN 1993-1-8 Table 3.4 M20 8.8 bolt shear and §4.5.3.3 fillet weld resistance.

    Single M20 8.8 shear plane: F_v,Rd = 0.6 * 800 * 245 / 1.25 / 1e3 = 94.08 kN
    4 bolts -> 376.32 kN (when plate bearing >= 94.08 kN/bolt, e.g. t=16 mm S355).
    Fillet weld a=6 mm, l_eff=150 mm, S355 (f_u=490, beta_w=0.90, gamma_M2=1.25):
      f_vw,d = (490 / sqrt(3)) / (0.90 * 1.25) = 251.47 MPa
      F_Rd = 251.47 * 6 * 150 / 1e3 = 226.32 kN
    """
    bolts = check_bolted_shear_connection(
        250.0, n_bolts=4, bolt_size="M20", bolt_class="8.8", t_plate_mm=16.0
    )
    assert bolts.passed is True
    assert bolts.capacity == pytest.approx(376.32, abs=0.5)

    weld = check_fillet_weld(
        180.0, throat_a_mm=6.0, length_eff_mm=150.0, grade=SteelGrade.from_name("S355")
    )
    assert weld.passed is True
    assert weld.capacity == pytest.approx(226.32, abs=0.5)
