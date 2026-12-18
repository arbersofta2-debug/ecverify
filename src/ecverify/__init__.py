"""ecverify: Zero-dependency, National-Annex-aware Eurocode verification engine."""

from ecverify.batch import get_batch_json_schema, run_batch_spec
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
    check_rc_column_nm,
    check_rc_punching_shear,
    design_rc_beam_flexure,
    design_rc_beam_stirrups,
)
from ecverify.en1993 import (
    ISection,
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
from ecverify.en1998 import SpectrumPoint, elastic_response_spectrum
from ecverify.report import ReportBuilder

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
    "ReportBuilder",
    "SpectrumPoint",
    "SteelGrade",
    "TimberGrade",
    "UK_NA",
    "check_bolted_shear_connection",
    "check_fillet_weld",
    "check_rc_beam_flexure",
    "check_rc_beam_shear",
    "check_rc_column_nm",
    "check_rc_punching_shear",
    "check_shallow_foundation_bearing",
    "check_steel_beam_bending_shear",
    "check_steel_beam_ltb",
    "check_steel_column_buckling",
    "check_timber_beam",
    "classify_section_bending",
    "design_rc_beam_flexure",
    "design_rc_beam_stirrups",
    "elastic_response_spectrum",
    "generate_sls_combinations",
    "generate_uls_combinations",
    "get_batch_json_schema",
    "get_national_annex",
    "get_section",
    "run_batch_spec",
]

__version__ = "0.5.0"
