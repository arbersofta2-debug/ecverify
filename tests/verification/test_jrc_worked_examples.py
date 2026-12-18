"""Selected first-generation EC2 subchecks against public JRC worked examples.

Source: J. Walraven and S. Gmainer, chapter 3, JRC's 2014 Eurocode 2
worked examples, https://eurocodes.jrc.ec.europa.eu/sites/default/files/2022-06/1110_WS_EC2.pdf.
Page numbers are those printed in the report. Absolute tolerances match
half of the final decimal place published for each comparison value.
"""

from __future__ import annotations

import pytest

from ecverify import (
    EN_RECOMMENDED,
    Concrete,
    RebarSteel,
    check_rc_beam_shear,
    check_rc_punching_shear,
    design_rc_beam_stirrups,
)


def test_jrc_ec2_support_a_beam_shear_and_stirrups() -> None:
    """Section 3.2.1.4, pp. 59–60: concrete resistance and required shear steel."""
    concrete = Concrete.from_class("C25/30")
    beam = check_rc_beam_shear(
        v_ed_kn=115.52,
        b_w_mm=250,
        d_mm=372,
        as_l_mm2=565,
        concrete=concrete,
        na=EN_RECOMMENDED,
    )
    stirrups = design_rc_beam_stirrups(
        115.52,
        250,
        372,
        concrete,
        RebarSteel.from_grade("B500B"),
        cot_theta=2.5,
        na=EN_RECOMMENDED,
    )

    assert not beam.passed
    assert beam.capacity == pytest.approx(47.90, abs=0.005)
    assert stirrups.passed
    assert stirrups.capacity == pytest.approx(259.8, abs=0.05)
    required_area = next(step.value for step in stirrups.steps if step.symbol == "A_sw/s")
    assert required_area == pytest.approx(317, abs=0.5)


def test_jrc_ec2_column_b2_punching_without_reinforcement() -> None:
    """Section 3.2.2.3, pp. 71–73: demand and concrete resistance at u1 only."""
    result = check_rc_punching_shear(
        v_ed_kn=705,
        d_mm=164,
        rho_ly=0.0083,
        rho_lz=0.0083,
        concrete=Concrete.from_class("C25/30"),
        c1_mm=500,
        c2_mm=500,
        beta=1.15,
        na=EN_RECOMMENDED,
    )

    assert not result.passed
    assert result.demand == pytest.approx(1.22, abs=0.005)
    assert result.capacity == pytest.approx(0.66, abs=0.005)
