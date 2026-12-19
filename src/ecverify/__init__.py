"""ecverify: Zero-dependency, National-Annex-aware Eurocode verification engine."""

from ecverify.annex import compare_national_annexes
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
from ecverify.csv_runner import check_anastruct_system, run_csv_member_schedule, write_csv_results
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
    SteelOptimizationResult,
    check_steel_beam_bending_shear,
    check_steel_beam_ltb,
    check_steel_column_buckling,
    classify_section_bending,
    get_section,
    list_sections,
    make_rolled_isection,
    optimize_steel_section,
)
from ecverify.en1993_connections import check_bolted_shear_connection, check_fillet_weld
from ecverify.en1995 import TimberGrade, check_timber_beam
from ecverify.en1997 import check_shallow_foundation_bearing
from ecverify.en1998 import SpectrumPoint, elastic_response_spectrum
from ecverify.gen2 import (
    GenerationComparison,
    check_rc_beam_shear_ec2_2023,
    compare_ec2_shear_generations,
)
from ecverify.report import ReportBuilder
from ecverify.sls import (
    check_rc_crack_width,
    check_rc_span_to_depth,
    check_steel_beam_deflection,
    check_timber_beam_deflection,
    design_steel_beam_from_loads,
)

__all__ = [
    "Action",
    "CalcStep",
    "CheckResult",
    "Concrete",
    "DE_NA",
    "EN_RECOMMENDED",
    "FR_NA",
    "GenerationComparison",
    "ISection",
    "IT_NA",
    "NATIONAL_ANNEXES",
    "NationalAnnex",
    "RebarSteel",
    "ReportBuilder",
    "SpectrumPoint",
    "SteelGrade",
    "SteelOptimizationResult",
    "TimberGrade",
    "UK_NA",
    "check_anastruct_system",
    "check_bolted_shear_connection",
    "check_fillet_weld",
    "check_rc_beam_flexure",
    "check_rc_beam_shear",
    "check_rc_beam_shear_ec2_2023",
    "check_rc_column_nm",
    "check_rc_crack_width",
    "check_rc_punching_shear",
    "check_rc_span_to_depth",
    "check_shallow_foundation_bearing",
    "check_steel_beam_bending_shear",
    "check_steel_beam_deflection",
    "check_steel_beam_ltb",
    "check_steel_column_buckling",
    "check_timber_beam",
    "check_timber_beam_deflection",
    "classify_section_bending",
    "compare_ec2_shear_generations",
    "compare_national_annexes",
    "design_rc_beam_flexure",
    "design_rc_beam_stirrups",
    "design_steel_beam_from_loads",
    "elastic_response_spectrum",
    "generate_sls_combinations",
    "generate_uls_combinations",
    "get_batch_json_schema",
    "get_national_annex",
    "get_section",
    "list_sections",
    "make_rolled_isection",
    "optimize_steel_section",
    "run_batch_spec",
    "run_csv_member_schedule",
    "write_csv_results",
]

__version__ = "0.7.0"
