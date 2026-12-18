"""End-to-end multi-Eurocode calculation report (EN 1990, 1992, 1993, 1997, 1998)."""

from pathlib import Path

from ecverify import (
    UK_NA,
    Action,
    Concrete,
    RebarSteel,
    ReportBuilder,
    SteelGrade,
    check_rc_beam_flexure,
    check_rc_punching_shear,
    check_shallow_foundation_bearing,
    check_steel_beam_bending_shear,
    check_steel_beam_ltb,
    check_steel_column_buckling,
    design_rc_beam_stirrups,
    elastic_response_spectrum,
    generate_uls_combinations,
    get_section,
)


def main() -> None:
    uls = generate_uls_combinations(
        permanent=[Action("Dead", 120.0, kind="G")],
        variable=[
            Action("Imposed (Cat B)", 80.0, kind="Q", category="B"),
            Action("Wind", 35.0, kind="Q", category="wind"),
        ],
        na=UK_NA,
    )

    c30 = Concrete.from_class("C30/37")
    b500 = RebarSteel.from_grade("B500B")
    s355 = SteelGrade.from_name("S355")

    report = ReportBuilder(
        title="Multi-Eurocode Structural Verification Report",
        project=f"Demo Frame (Governing ULS: {uls.governing.value:.1f} kN)",
        engineer="ecverify",
    )
    report.add(check_rc_beam_flexure(180.0, 300.0, 450.0, 1256.6, c30, b500, na=UK_NA))
    report.add(design_rc_beam_stirrups(210.0, 300.0, 450.0, c30, b500, na=UK_NA))
    report.add(
        check_rc_punching_shear(
            420.0,
            d_mm=220.0,
            rho_ly=0.008,
            rho_lz=0.008,
            concrete=c30,
            c1_mm=400.0,
            c2_mm=400.0,
            na=UK_NA,
        )
    )
    report.add(check_steel_beam_bending_shear(get_section("IPE 300"), s355, 165.0, 120.0, na=UK_NA))
    report.add(
        check_steel_beam_ltb(get_section("IPE 300"), s355, 110.0, l_cr_mm=4500.0, c1=1.13, na=UK_NA)
    )
    report.add(
        check_steel_column_buckling(
            get_section("HEB 200"), s355, n_ed_kn=1200.0, l_cr_mm=4000.0, axis="z", na=UK_NA
        )
    )
    report.add(
        check_shallow_foundation_bearing(
            v_ed_kn=950.0,
            b_m=2.0,
            l_m=2.5,
            phi_deg=32.0,
            gamma_knm3=19.0,
            embedment_d_m=1.2,
            na=UK_NA,
        )
    )

    spec = elastic_response_spectrum(0.45, 2.45, ground_type="C", spectrum_type=1)
    print(report.to_markdown())
    print(f"### EN 1998-1 Seismic Spectrum: `Se(0.45s) = {spec.se_ms2:.3f} m/s^2` ({spec.branch})")

    out_html = Path(__file__).with_suffix(".html")
    report.save_html(out_html)
    print(f"\nSaved printable HTML calc sheet to: {out_html}")


if __name__ == "__main__":
    main()
