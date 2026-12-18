"""Regression coverage for the National Annex comparison wrapper."""

from dataclasses import replace

import pytest

from ecverify import (
    EN_RECOMMENDED,
    UK_NA,
    CheckResult,
    Concrete,
    NationalAnnex,
    RebarSteel,
    check_rc_beam_flexure,
    compare_national_annexes,
)


def _beam(na: NationalAnnex) -> CheckResult:
    return check_rc_beam_flexure(
        180.0, 300.0, 450.0, 1256.6,
        Concrete.from_class("C30/37"), RebarSteel.from_grade("B500B"), na=na,
    )


def test_compares_same_member_with_full_results_in_input_order() -> None:
    en, uk = compare_national_annexes(_beam, " en ", "UK")
    assert en == _beam(EN_RECOMMENDED)
    assert uk == _beam(UK_NA)
    assert en.demand == uk.demand == 180.0
    assert en.capacity > uk.capacity
    assert uk.capacity == pytest.approx(216.592213)


def test_supports_custom_factors_without_mutating_original_preset() -> None:
    custom = replace(UK_NA, code="CUSTOM", name="Project factors", alpha_cc=0.9)
    original, changed = compare_national_annexes(_beam, UK_NA, custom)
    assert changed == _beam(custom)
    assert changed.national_annex.startswith("CUSTOM")
    assert changed.capacity > original.capacity
    assert UK_NA.alpha_cc == 0.85


def test_unknown_preset_rejected_before_running_either_check() -> None:
    def must_not_run(na: NationalAnnex) -> CheckResult:
        raise AssertionError(f"Unexpected calculation for {na.code}")

    with pytest.raises(ValueError, match="Unknown National Annex"):
        compare_national_annexes(must_not_run, "EN", "UNKNOWN")
