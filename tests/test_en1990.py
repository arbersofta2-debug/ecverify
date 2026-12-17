"""Unit tests for EN 1990 load combinations and National Annex handling."""

from __future__ import annotations

import pytest

from ecverify.core import DE_NA, EN_RECOMMENDED, UK_NA, get_national_annex
from ecverify.en1990 import Action, generate_sls_combinations, generate_uls_combinations


def test_national_annex_lookup() -> None:
    assert get_national_annex("uk") == UK_NA
    assert get_national_annex("DE") == DE_NA
    with pytest.raises(ValueError, match="Unknown National Annex"):
        get_national_annex("XX")


def test_uls_eq_6_10_governing_combination() -> None:
    g = [Action("Dead", 10.0, kind="G")]
    q = [
        Action("Imposed", 6.0, kind="Q", category="A"),  # psi_0 = 0.7
        Action("Wind", 4.0, kind="Q", category="wind"),  # psi_0 = 0.6
    ]
    env = generate_uls_combinations(g, q, method="6.10", na=EN_RECOMMENDED)
    # Lead Imposed: 1.35*10 + 1.5*6 + 1.5*0.6*4 = 13.5 + 9.0 + 3.6 = 26.1
    # Lead Wind:    1.35*10 + 1.5*4 + 1.5*0.7*6 = 13.5 + 6.0 + 6.3 = 25.8
    assert env.governing.value == pytest.approx(26.1, rel=1e-6)
    assert "Imposed" in env.governing.name


def test_uls_eq_6_10ab_reduction() -> None:
    g = [Action("Dead", 20.0, kind="G")]
    q = [Action("Imposed", 5.0, kind="Q", category="A")]
    env_610 = generate_uls_combinations(g, q, method="6.10", na=EN_RECOMMENDED)
    env_ab = generate_uls_combinations(g, q, method="6.10ab", na=EN_RECOMMENDED)
    # Eq. 6.10:  1.35*20 + 1.5*5 = 34.5
    # Eq. 6.10a: 1.35*20 + 1.5*0.7*5 = 32.25
    # Eq. 6.10b: 0.85*1.35*20 + 1.5*5 = 22.95 + 7.5 = 30.45
    assert env_610.governing.value == pytest.approx(34.5, rel=1e-6)
    assert env_ab.governing.value == pytest.approx(32.25, rel=1e-6)


def test_sls_combinations() -> None:
    g = [Action("Dead", 10.0, kind="G")]
    q = [Action("Imposed", 5.0, kind="Q", category="A")]  # psi_0=0.7, psi_1=0.5, psi_2=0.3
    char = generate_sls_combinations(g, q, sls_type="characteristic")
    freq = generate_sls_combinations(g, q, sls_type="frequent")
    qp = generate_sls_combinations(g, q, sls_type="quasi-permanent")
    assert char.governing.value == pytest.approx(15.0)
    assert freq.governing.value == pytest.approx(12.5)
    assert qp.governing.value == pytest.approx(11.5)
