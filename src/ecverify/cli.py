"""Command-line interface for ecverify."""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from ecverify.batch import get_batch_json_schema, run_batch_spec
from ecverify.core import CheckResult, get_national_annex
from ecverify.en1992 import Concrete, RebarSteel, check_rc_beam_flexure, check_rc_beam_shear
from ecverify.en1993 import SteelGrade, check_steel_beam_bending_shear, get_section
from ecverify.en1998 import elastic_response_spectrum
from ecverify.mcp_server import serve_stdio


def _emit_check(result: CheckResult, fmt: str) -> int:
    if fmt == "json":
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(result.to_markdown())
    return 0 if result.passed else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ecverify",
        description="National-Annex-aware Eurocode structural verification CLI.",
    )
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

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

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
