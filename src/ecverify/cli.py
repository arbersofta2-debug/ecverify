"""Command-line interface for ecverify."""

from __future__ import annotations

import argparse
import csv
import dataclasses
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from ecverify import __version__
from ecverify.batch import get_batch_json_schema, run_batch_spec
from ecverify.core import CheckResult, get_national_annex
from ecverify.coverage import coverage
from ecverify.csv_runner import run_csv_member_schedule, write_csv_results
from ecverify.en1992 import Concrete, RebarSteel, check_rc_beam_flexure, check_rc_beam_shear
from ecverify.en1993 import (
    SteelGrade,
    check_steel_beam_bending_shear,
    get_section,
    optimize_steel_section,
)
from ecverify.en1998 import elastic_response_spectrum
from ecverify.gen2 import compare_ec2_shear_generations
from ecverify.mcp_server import serve_stdio
from ecverify.review import review
from ecverify.revision_diff import run_diff
from ecverify.rfem_table import import_rfem


def _emit_check(result: CheckResult, fmt: str) -> int:
    if fmt == "json":
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(result.to_markdown())
    return 0 if result.passed else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ecverify",
        description="Compare Dlubal RFEM 6 steel exports offline and run selected Eurocode checks.",
        epilog=(
            "Start with two steel CSV schedules or use import-rfem for supported TSV tables. "
            "Use diff to locate changes, coverage to check expected rows and review for "
            "paired bending and shear checks. "
            "Run 'ecverify <command> --help' for command-specific arguments and exit codes."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    # rc-beam
    rc = sub.add_parser("rc-beam", help="Check RC rectangular beam flexure (EN 1992-1-1 §6.1)")
    rc.add_argument("--m-ed", type=float, required=True, help="Design bending moment M_Ed [kNm]")
    rc.add_argument("--b", type=float, required=True, help="Section width b [mm]")
    rc.add_argument("--d", type=float, required=True, help="Effective depth d [mm]")
    rc.add_argument(
        "--as-prov", type=float, required=True, help="Provided tension steel A_s [mm^2]"
    )
    rc.add_argument("--concrete", default="C30/37", help="Concrete class (default: C30/37)")
    rc.add_argument("--rebar", default="B500B", help="Rebar grade (default: B500B)")
    rc.add_argument("--na", default="EN", help="National Annex code: EN, UK, DE, FR, IT")
    rc.add_argument("--format", choices=("markdown", "json"), default="markdown")

    # rc-shear
    rcs = sub.add_parser(
        "rc-shear", help="Check RC beam shear without stirrups (EN 1992-1-1 §6.2.2)"
    )
    rcs.add_argument("--v-ed", type=float, required=True, help="Design shear force V_Ed [kN]")
    rcs.add_argument("--b-w", type=float, required=True, help="Web width b_w [mm]")
    rcs.add_argument("--d", type=float, required=True, help="Effective depth d [mm]")
    rcs.add_argument("--as-l", type=float, required=True, help="Anchored tension steel A_sl [mm^2]")
    rcs.add_argument("--concrete", default="C30/37", help="Concrete class (default: C30/37)")
    rcs.add_argument("--na", default="EN", help="National Annex code: EN, UK, DE, FR, IT")
    rcs.add_argument("--format", choices=("markdown", "json"), default="markdown")

    # steel-beam
    sb = sub.add_parser("steel-beam", help="Check steel I/H-beam bending & shear (EN 1993-1-1)")
    sb.add_argument("--section", required=True, help="Section name, e.g. 'IPE 300' or 'HEB 200'")
    sb.add_argument("--grade", default="S355", help="Steel grade (default: S355)")
    sb.add_argument("--m-ed", type=float, required=True, help="Design moment M_Ed [kNm]")
    sb.add_argument("--v-ed", type=float, default=0.0, help="Design shear V_Ed [kN]")
    sb.add_argument("--na", default="EN", help="National Annex code: EN, UK, DE, FR, IT")
    sb.add_argument("--format", choices=("markdown", "json"), default="markdown")

    # spectrum
    sp = sub.add_parser("spectrum", help="Evaluate EN 1998-1 horizontal response spectrum")
    sp.add_argument("--t", type=float, required=True, help="Vibration period T [s]")
    sp.add_argument("--agr", type=float, required=True, help="Reference PGA a_gR [m/s^2]")
    sp.add_argument("--ground", choices=("A", "B", "C", "D", "E"), default="C")
    sp.add_argument("--type", type=int, choices=(1, 2), default=1, dest="spec_type")
    sp.add_argument("--q", type=float, default=None, help="Optional behavior factor q for S_d(T)")
    sp.add_argument("--format", choices=("markdown", "json"), default="markdown")

    # batch
    bt = sub.add_parser("batch", help="Run a multi-check JSON project specification")
    bt.add_argument("spec_path", help="Path to JSON project specification file")
    bt.add_argument("--html", default=None, help="Optional path to write print-ready HTML report")
    bt.add_argument("--md", default=None, help="Optional path to write Markdown report")
    bt.add_argument("--format", choices=("markdown", "json"), default="markdown")

    # schema
    sub.add_parser("schema", help="Emit JSON Schema for batch specs & AI-agent tool calls")

    # mcp
    sub.add_parser(
        "mcp", help="Start stdio Model Context Protocol (MCP) server for Codex/AI agents"
    )

    # csv
    cs = sub.add_parser("csv", help="Bulk-check or auto-size normalized member schedules from CSV")
    cs.add_argument("csv_path", help="Input CSV schedule path")
    cs.add_argument("--out", default=None, help="Optional output CSV summary path")
    cs.add_argument("--html", default=None, help="Optional printable HTML report path")
    cs.add_argument("--latex", default=None, help="Optional LaTeX report path")
    cs.add_argument("--na", default="EN", help="Default National Annex (EN, UK, DE, FR, IT)")
    cs.add_argument("--format", choices=("markdown", "json"), default="markdown")

    # optimize
    op = sub.add_parser("optimize", help="Select lightest passing IPE/HEA/HEB steel section")
    op.add_argument("--series", choices=("IPE", "HEA", "HEB", "ALL"), default="IPE")
    op.add_argument("--grade", default="S355")
    op.add_argument("--m-ed", type=float, default=0.0, help="Design moment M_Ed [kNm]")
    op.add_argument("--v-ed", type=float, default=0.0, help="Design shear V_Ed [kN]")
    op.add_argument("--n-ed", type=float, default=0.0, help="Design axial N_Ed [kN]")
    op.add_argument("--l-cr", type=float, default=None, help="Unbraced LTB/buckling length [mm]")
    op.add_argument("--na", default="EN")
    op.add_argument("--format", choices=("markdown", "json"), default="markdown")

    # compare-gen2
    g2 = sub.add_parser("compare-gen2", help="Compare 1st-Gen (2004) vs 2nd-Gen (2023) EC2 shear")
    g2.add_argument("--v-ed", type=float, required=True, help="Design shear V_Ed [kN]")
    g2.add_argument("--b-w", type=float, required=True, help="Web width b_w [mm]")
    g2.add_argument("--d", type=float, required=True, help="Effective depth d [mm]")
    g2.add_argument("--as-l", type=float, required=True, help="Tension rebar A_sl [mm^2]")
    g2.add_argument("--concrete", default="C30/37")
    g2.add_argument("--d-lower", type=float, default=16.0, help="Max aggregate size D_lower [mm]")

    diff = sub.add_parser(
        "diff",
        help="List steel schedule changes without resistance checks",
        description="Find changed members, sections, grades, cases and stations in two CSVs.",
        epilog="Exit codes: 0 no changes, 1 differences, 2 incomplete or invalid input.",
    )
    diff.add_argument("first", type=Path, help="Baseline steel schedule CSV (A)")
    diff.add_argument("second", type=Path, help="Revised steel schedule CSV (B)")
    diff.add_argument(
        "--scope-a",
        type=Path,
        help="Expected A members, cases and stations in JSON. Supply both scopes.",
    )
    diff.add_argument(
        "--scope-b",
        type=Path,
        help="Expected B members, cases and stations in JSON. Supply both scopes.",
    )
    diff.add_argument("--map", dest="mapping", type=Path, help="Explicit one-to-one ID changes")
    diff.add_argument(
        "--forces", action="store_true", help="Compare signed My and Vz at matching keys"
    )
    diff.add_argument(
        "--rfem", action="store_true", help="Verify import receipts and trace source members"
    )
    diff.add_argument("--format", choices=["text", "json"], default="text")

    rev = sub.add_parser(
        "review",
        help="Compare paired steel force CSVs",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Compare mapped EN 1993-1-1:2005 major-y bending and shear schedules across "
            "baseline (A) and revised (B) exports. Run 'ecverify coverage' first with an "
            "independent scope file so shared omissions do not pass undetected."
        ),
        epilog=(
            "Example:\n"
            "  ecverify review examples/review-A.csv examples/review-B.csv --html review.html\n\n"
            "Exit codes:\n"
            "  0  All supplied B rows are within the checked cross-section limits\n"
            "  1  At least one member exceeds the checked limits in B (NEW or OPEN)\n"
            "  2  Invalid input, unmatched keys, section change, or output path error"
        ),
    )
    rev.add_argument("first", type=Path, help="Baseline CSV schedule (A)")
    rev.add_argument("second", type=Path, help="Revised CSV schedule (B)")
    rev.add_argument("--html", type=Path, help="Write a standalone HTML comparison report")
    rev.add_argument("--format", choices=["text", "json"], default="text", help="Console output")

    cov = sub.add_parser(
        "coverage",
        help="Validate paired steel force CSVs against an independent expected-results scope",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Check whether baseline (A) and revised (B) steel force schedules contain every "
            "independently declared member, load combination, and station without unexpected "
            "or duplicate rows. Coverage does not evaluate structural capacity."
        ),
        epilog=(
            "Example:\n"
            "  ecverify coverage examples/review-A.csv examples/review-B.csv "
            "--scope examples/review-scope.json\n\n"
            "Exit codes:\n"
            "  0  Both schedules match the declared scope completely\n"
            "  2  Missing, unexpected, or duplicate rows, or invalid input/scope file"
        ),
    )
    cov.add_argument("first", type=Path, help="Baseline CSV schedule (A)")
    cov.add_argument("second", type=Path, help="Revised CSV schedule (B)")
    cov.add_argument(
        "--scope",
        type=Path,
        required=True,
        help="Independent expected-results scope JSON (e.g. examples/review-scope.json)",
    )
    cov.add_argument("--format", choices=["text", "json"], default="text", help="Console output")

    rfem = sub.add_parser(
        "import-rfem",
        help="Import verified RFEM 6 member internal-force TSV tables via an explicit manifest",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Convert single-member, single-static-case RFEM 6 Results-by-Member Internal Forces "
            "tab-separated tables into normalized ecverify CSV schedules with SHA-256 source "
            "traceability, signed row preview verification, and pre-promotion coverage checks."
        ),
        epilog=(
            "Example:\n"
            "  ecverify import-rfem --manifest mapping.json --out imported\n\n"
            "Exit codes:\n"
            "  0  Tables imported, signed previews & scope coverage verified, CSVs promoted\n"
            "  2  Invalid manifest/table, unit or sign preview mismatch, or incomplete coverage"
        ),
    )
    rfem.add_argument(
        "--manifest",
        type=Path,
        required=True,
        help="Path to explicit RFEM mapping manifest JSON (e.g. mapping.json)",
    )
    rfem.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Target output directory for normalized CSV schedules and audit files",
    )
    rfem.add_argument("--format", choices=["text", "json"], default="text", help="Console output")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "diff":
        try:
            return run_diff(
                args.first,
                args.second,
                args.scope_a,
                args.scope_b,
                args.mapping,
                forces=args.forces,
                rfem=args.rfem,
                as_json=args.format == "json",
            )
        except (OSError, ValueError, csv.Error, ArithmeticError) as error:
            print(f"Invalid diff: {error}", file=sys.stderr)
            return 2

    if args.command == "review":
        try:
            return review(args.first, args.second, args.html, as_json=args.format == "json")
        except (OSError, ValueError, csv.Error) as error:
            print(f"Invalid review: {error}", file=sys.stderr)
            return 2

    if args.command == "coverage":
        try:
            return coverage(args.first, args.second, args.scope, as_json=args.format == "json")
        except (OSError, ValueError, csv.Error, json.JSONDecodeError) as error:
            print(f"Invalid coverage: {error}", file=sys.stderr)
            return 2

    if args.command == "import-rfem":
        try:
            return import_rfem(args.manifest, args.out, as_json=args.format == "json")
        except (OSError, UnicodeDecodeError, ValueError, csv.Error, json.JSONDecodeError) as error:
            print(f"Invalid RFEM import: {error}", file=sys.stderr)
            return 2

    try:
        return _dispatch_check_command(args)
    except (OSError, ValueError, KeyError, csv.Error, json.JSONDecodeError) as error:
        print(f"Invalid {args.command} input: {error}", file=sys.stderr)
        return 2


def _dispatch_check_command(args: argparse.Namespace) -> int:
    if args.command == "rc-beam":
        res = check_rc_beam_flexure(
            m_ed_knm=args.m_ed,
            b_mm=args.b,
            d_mm=args.d,
            as_prov_mm2=args.as_prov,
            concrete=Concrete.from_class(args.concrete),
            rebar=RebarSteel.from_grade(args.rebar),
            na=get_national_annex(args.na),
        )
        return _emit_check(res, args.format)

    if args.command == "rc-shear":
        res = check_rc_beam_shear(
            v_ed_kn=args.v_ed,
            b_w_mm=args.b_w,
            d_mm=args.d,
            as_l_mm2=args.as_l,
            concrete=Concrete.from_class(args.concrete),
            na=get_national_annex(args.na),
        )
        return _emit_check(res, args.format)

    if args.command == "steel-beam":
        res = check_steel_beam_bending_shear(
            section=get_section(args.section),
            grade=SteelGrade.from_name(args.grade),
            m_ed_knm=args.m_ed,
            v_ed_kn=args.v_ed,
            na=get_national_annex(args.na),
        )
        return _emit_check(res, args.format)

    if args.command == "spectrum":
        pt = elastic_response_spectrum(
            t_s=args.t,
            a_gr_ms2=args.agr,
            ground_type=args.ground,
            spectrum_type=args.spec_type,
            behavior_factor_q=args.q,
        )
        if args.format == "json":
            print(json.dumps(dataclasses.asdict(pt), indent=2))
        else:
            print(f"### EN 1998-1 Type {pt.spectrum_type} Spectrum (Ground {pt.ground_type})")
            print(f"- **Period T:** `{pt.t_s:.3f} s` ({pt.branch})")
            print(f"- **Elastic Se(T):** `{pt.se_ms2:.4f} m/s^2`")
            if pt.sd_ms2 is not None:
                print(f"- **Design Sd(T):** `{pt.sd_ms2:.4f} m/s^2`")
        return 0

    if args.command == "schema":
        print(json.dumps(get_batch_json_schema(), indent=2))
        return 0

    if args.command == "mcp":
        return serve_stdio()

    if args.command == "csv":
        rows, rep = run_csv_member_schedule(args.csv_path, default_na=args.na)
        if args.out:
            write_csv_results(rows, args.out)
        if args.html:
            rep.save_html(args.html)
        if args.latex:
            rep.save_latex(args.latex)
        if args.format == "json":
            print(json.dumps({"all_passed": rep.all_passed, "rows": rows}, indent=2))
        else:
            print(rep.to_markdown())
        return 0 if rep.all_passed else 1

    if args.command == "optimize":
        opt = optimize_steel_section(
            series=args.series,
            grade=SteelGrade.from_name(args.grade),
            m_ed_knm=args.m_ed,
            v_ed_kn=args.v_ed,
            n_ed_kn=args.n_ed,
            l_cr_ltb_mm=args.l_cr if args.m_ed > 0 else None,
            l_cr_buckling_mm=args.l_cr if args.n_ed > 0 else None,
            na=get_national_annex(args.na),
        )
        if args.format == "json":
            print(
                json.dumps(
                    {
                        "selected_section": opt.selected.name,
                        "mass_kg_per_m": opt.mass_kg_per_m,
                        "max_utilization": round(opt.max_utilization, 4),
                        "candidates_tested": opt.candidates_tested,
                    },
                    indent=2,
                )
            )
        else:
            print(f"Selected lightest section: **{opt.selected.name}** ({opt.mass_kg_per_m} kg/m)")
            print(opt.governing_check.to_markdown())
        return 0

    if args.command == "compare-gen2":
        cmp = compare_ec2_shear_generations(
            v_ed_kn=args.v_ed,
            b_w_mm=args.b_w,
            d_mm=args.d,
            as_l_mm2=args.as_l,
            concrete=Concrete.from_class(args.concrete),
            d_lower_mm=args.d_lower,
        )
        print(cmp.to_markdown())
        return 0

    if args.command == "batch":
        spec_data = json.loads(Path(args.spec_path).read_text(encoding="utf-8"))
        report = run_batch_spec(spec_data)
        if args.html:
            report.save_html(args.html)
        if args.md:
            report.save_markdown(args.md)
        if args.format == "json":
            payload = {
                "title": report.title,
                "project": report.project,
                "all_passed": report.all_passed,
                "results": [r.to_dict() for r in report.results],
            }
            print(json.dumps(payload, indent=2))
        else:
            print(report.to_markdown())
        return 0 if report.all_passed else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
