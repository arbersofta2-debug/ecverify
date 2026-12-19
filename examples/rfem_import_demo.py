"""Synthetic end-to-end demo: RFEM 6 TSV import -> scope coverage -> steel revision review.

Generates synthetic single-member, single-case RFEM 6 Results-by-Member Internal Forces
tables from closed-form static beam equations for two structural steel beams:

- B01: 5.0 m HEA 280 (S355), uniform loads ULS-1 = 38 kN/m, ULS-2 = 40 -> 44 kN/m (WITHIN)
- B02: 6.0 m IPE 300 (S355), uniform loads ULS-1 = 42 kN/m, ULS-2 = 36 -> 54 kN/m (NEW)

No proprietary RFEM model or vendor installation is required to run this synthetic demo.
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

from ecverify.cli import main


def _synthetic_rfem_tsv(
    *,
    section_label: str,
    length_m: Decimal,
    stations_count: int,
    load_kn_per_m: Decimal,
    start_node: str,
    end_node: str,
) -> str:
    description = (
        f'Beam | $:{{link text="{section_label}" data="Section,1" icon=""}} | '
        f"L : {format(length_m.quantize(Decimal('0.001')), 'f')} m"
    )
    step = length_m / Decimal(stations_count - 1)
    z5 = "0.00000"
    lines: list[str] = []

    for idx in range(stations_count):
        x = step * Decimal(idx)
        node = start_node if idx == 0 else (end_node if idx == stations_count - 1 else " ")
        vz = load_kn_per_m * (length_m / Decimal(2) - x)
        my = load_kn_per_m * x * (length_m - x) / Decimal(2)
        lines.append(
            "\t".join(
                [
                    node,
                    format(x.quantize(Decimal("0.001")), "f"),
                    " ",
                    z5,
                    z5,
                    format(vz.quantize(Decimal("0.00001")), "f"),
                    z5,
                    format(my.quantize(Decimal("0.00001")), "f"),
                    z5,
                    description,
                ]
            )
        )

    v_max = format((load_kn_per_m * length_m / Decimal(2)).quantize(Decimal("0.00001")), "f")
    v_min = format((-load_kn_per_m * length_m / Decimal(2)).quantize(Decimal("0.00001")), "f")
    m_max = format(
        (load_kn_per_m * length_m * length_m / Decimal(8)).quantize(Decimal("0.00001")), "f"
    )
    x0 = "0.000"
    x_mid = format((length_m / Decimal(2)).quantize(Decimal("0.001")), "f")
    x_end = format(length_m.quantize(Decimal("0.001")), "f")

    lines.append(
        "\t".join([start_node, x0, "V<sub>z</sub>", z5, z5, v_max, z5, z5, z5, description])
    )
    lines.append(
        "\t".join([end_node, x_end, "V<sub>z</sub>", z5, z5, v_min, z5, z5, z5, description])
    )
    lines.append("\t".join([" ", x_mid, "M<sub>y</sub>", z5, z5, z5, z5, m_max, z5, description]))
    lines.append("\t".join([" ", " ", " ", z5, z5, v_max, z5, m_max, z5, description]))
    lines.append("\t".join([" ", " ", " ", z5, z5, v_min, z5, z5, z5, description]))
    lines.append("\t" * 9)
    lines.append("\t".join([" ", " ", " ", z5, z5, v_max, z5, m_max, z5, " "]))
    lines.append("\t".join([" ", " ", " ", z5, z5, v_min, z5, z5, z5]))
    return "\n".join(lines) + "\n"


def run_demo(workspace: Path) -> None:
    exports_dir = workspace / "exports"
    out_dir = workspace / "imported"
    exports_dir.mkdir(parents=True, exist_ok=True)

    b01_stations = [str(Decimal(i) / Decimal(2)) for i in range(11)]  # 0 .. 5.0 m
    b02_stations = [str(Decimal(i) / Decimal(2)) for i in range(13)]  # 0 .. 6.0 m

    scope = {
        "version": 1,
        "members": [
            {
                "member_id": "B01",
                "cases": [
                    {"combination": "ULS-1", "stations_m": b01_stations},
                    {"combination": "ULS-2", "stations_m": b01_stations},
                ],
            },
            {
                "member_id": "B02",
                "cases": [
                    {"combination": "ULS-1", "stations_m": b02_stations},
                    {"combination": "ULS-2", "stations_m": b02_stations},
                ],
            },
        ],
    }
    scope_path = workspace / "scope.json"
    scope_path.write_text(json.dumps(scope, indent=2), encoding="utf-8")

    b01_meta = ("1", "1 - HEA 280", Decimal("5"), 11, "1", "2")
    b02_meta = ("2", "3 - IPE 300", Decimal("6"), 13, "3", "4")
    table_specs = [
        ("A", "B01_A_LC1.txt", "LC1", "ULS-1", Decimal("38"), *b01_meta),
        ("A", "B01_A_LC2.txt", "LC2", "ULS-2", Decimal("40"), *b01_meta),
        ("B", "B01_B_LC1.txt", "LC1", "ULS-1", Decimal("38"), *b01_meta),
        ("B", "B01_B_LC2.txt", "LC2", "ULS-2", Decimal("44"), *b01_meta),
        ("A", "B02_A_LC1.txt", "LC1", "ULS-1", Decimal("42"), *b02_meta),
        ("A", "B02_A_LC2.txt", "LC2", "ULS-2", Decimal("36"), *b02_meta),
        ("B", "B02_B_LC1.txt", "LC1", "ULS-1", Decimal("42"), *b02_meta),
        ("B", "B02_B_LC2.txt", "LC2", "ULS-2", Decimal("54"), *b02_meta),
    ]

    manifest_tables: list[dict[str, object]] = []
    for rev, fname, src_c, comb, load_w, src_m, sec_lbl, length, count, n1, n2 in table_specs:
        (exports_dir / fname).write_text(
            _synthetic_rfem_tsv(
                section_label=sec_lbl,
                length_m=length,
                stations_count=count,
                load_kn_per_m=load_w,
                start_node=n1,
                end_node=n2,
            ),
            encoding="utf-8",
        )
        entry: dict[str, object] = {
            "revision": rev,
            "path": f"exports/{fname}",
            "source_member": src_m,
            "source_case": src_c,
            "combination": comb,
        }
        if fname == "B01_B_LC2.txt":
            # At x = 1.0 m on 5 m beam (44 kN/m): My = 88 kNm, Vz = 66 kN
            entry["preview"] = {
                "x_m": "1",
                "raw_my": "88.00000",
                "raw_vz": "66.00000",
                "mapped_my_knm": "-88",
                "mapped_vz_kn": "66",
            }
        elif fname == "B02_B_LC2.txt":
            # At x = 1.5 m on 6 m beam (54 kN/m): My = 182.25 kNm, Vz = 81 kN
            entry["preview"] = {
                "x_m": "1.5",
                "raw_my": "182.25000",
                "raw_vz": "81.00000",
                "mapped_my_knm": "-182.25",
                "mapped_vz_kn": "81",
            }
        manifest_tables.append(entry)

    manifest = {
        "version": 1,
        "format": "rfem6_member_internal_forces_tsv",
        "scope": "scope.json",
        "units": {"station": "m", "force": "kN", "moment": "kNm"},
        "members": [
            {
                "source_member": "1",
                "member_id": "B01",
                "section": "HEA 280",
                "grade": "S355",
                "length_m": "5.000",
                "axes": {
                    "local_x": "start_to_end",
                    "local_z": "down",
                    "start_node": "1",
                    "end_node": "2",
                },
                "sign_convention": {"my": "-My", "vz": "+Vz"},
            },
            {
                "source_member": "2",
                "member_id": "B02",
                "section": "IPE 300",
                "grade": "S355",
                "length_m": "6.000",
                "axes": {
                    "local_x": "start_to_end",
                    "local_z": "down",
                    "start_node": "3",
                    "end_node": "4",
                },
                "sign_convention": {"my": "-My", "vz": "+Vz"},
            },
        ],
        "tables": manifest_tables,
    }
    manifest_path = workspace / "mapping.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print("=== Step 1: Import RFEM 6 TSV tables ===")
    rc_import = main(["import-rfem", "--manifest", str(manifest_path), "--out", str(out_dir)])
    if rc_import != 0:
        raise SystemExit(rc_import)

    print("\n=== Step 2: Independent coverage validation ===")
    rc_cov = main(
        [
            "coverage",
            str(out_dir / "A.csv"),
            str(out_dir / "B.csv"),
            "--scope",
            str(scope_path),
        ]
    )
    if rc_cov != 0:
        raise SystemExit(rc_cov)

    print("\n=== Step 3: Paired steel revision review ===")
    html_report = out_dir / "review.html"
    rc_rev = main(
        [
            "review",
            str(out_dir / "A.csv"),
            str(out_dir / "B.csv"),
            "--html",
            str(html_report),
        ]
    )
    print(f"\nReview exit code: {rc_rev} (1 = intentional exceedance detected in B02)")
    print(f"HTML report written to: {html_report}")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("build/rfem-demo")
    run_demo(target)
