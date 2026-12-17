"""ecverify: Zero-dependency, National-Annex-aware Eurocode verification engine."""

from ecverify.core import (
    DE_NA,
    EN_RECOMMENDED,
    FR_NA,
    IT_NA,
    NATIONAL_ANNEXES,
    UK_NA,
    CalcStep,
    CheckResult,
    NationalAnnex,
    get_national_annex,
)
from ecverify.en1990 import Action, generate_sls_combinations, generate_uls_combinations
from ecverify.en1992 import (
    Concrete,
    RebarSteel,
    check_rc_beam_flexure,
    check_rc_beam_shear,
    design_rc_beam_flexure,
)
from ecverify.en1993 import (
    ISection,
    SteelGrade,
    check_steel_beam_bending_shear,
    classify_section_bending,
    get_section,
)
from ecverify.en1998 import SpectrumPoint, elastic_response_spectrum

__all__ = [
    "Action",
    "CalcStep",
    "CheckResult",
    "Concrete",
    "DE_NA",
    "EN_RECOMMENDED",
    "FR_NA",
    "ISection",
    "IT_NA",
    "NATIONAL_ANNEXES",
    "NationalAnnex",
    "RebarSteel",
    "SpectrumPoint",
    "SteelGrade",
    "UK_NA",
    "check_rc_beam_flexure",
    "check_rc_beam_shear",
    "check_steel_beam_bending_shear",
    "classify_section_bending",
    "design_rc_beam_flexure",
    "elastic_response_spectrum",
    "generate_sls_combinations",
    "generate_uls_combinations",
    "get_national_annex",
    "get_section",
]

__version__ = "0.1.0"
