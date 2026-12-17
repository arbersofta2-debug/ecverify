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
    design_rc_beam_flexure,
)
from ecverify.en1993 import (
    SteelGrade,
    check_steel_beam_bending_shear,
    classify_section_bending,
    get_section,
)
from ecverify.en1998 import elastic_response_spectrum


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
