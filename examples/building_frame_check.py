"""End-to-end multi-Eurocode calculation report (EN 1990, 1992, 1993, 1997, 1998)."""

from ecverify import (
    UK_NA,
    Action,
    Concrete,
    RebarSteel,
    SteelGrade,
    check_rc_beam_flexure,
    check_shallow_foundation_bearing,
    check_steel_beam_bending_shear,
    check_steel_column_buckling,
    design_rc_beam_stirrups,
    elastic_response_spectrum,
    generate_uls_combinations,
    get_section,
)


def main() -> None:
    # 1. EN 1990 Load Combinations
    uls = generate_uls_combinations(
        permanent=[Action("Dead", 120.0, kind="G")],
        variable=[
            Action("Imposed (Cat B)", 80.0, kind="Q", category="B"),
            Action("Wind", 35.0, kind="Q", category="wind"),
        ],
        na=UK_NA,
    )
    print(f"# Multi-Eurocode Verification Report ({UK_NA.name})\n")
    print(f"- **Governing ULS:** `{uls.governing.name}` = `{uls.governing.value:.2f} kN`\n")

    # 2. EN 1992-1-1 RC Beam Flexure + Stirrups
    c30 = Concrete.from_class("C30/37")
    b500 = RebarSteel.from_grade("B500B")
    rc_flex = check_rc_beam_flexure(180.0, 300.0, 450.0, 1256.6, c30, b500, na=UK_NA)
    rc_stir = design_rc_beam_stirrups(210.0, 300.0, 450.0, c30, b500, na=UK_NA)

    # 3. EN 1993-1-1 Steel Beam & Column Buckling
    s355 = SteelGrade.from_name("S355")
    st_beam = check_steel_beam_bending_shear(get_section("IPE 300"), s355, 165.0, 120.0, na=UK_NA)
    st_col = check_steel_column_buckling(
        get_section("HEB 200"), s355, n_ed_kn=1200.0, l_cr_mm=4000.0, axis="z", na=UK_NA
    )

    # 4. EN 1997-1 Shallow Pad Foundation
    footing = check_shallow_foundation_bearing(
        v_ed_kn=950.0, b_m=2.0, l_m=2.5, phi_deg=32.0, gamma_knm3=19.0, embedment_d_m=1.2, na=UK_NA
    )

    # 5. EN 1998-1 Seismic Spectrum
    spec = elastic_response_spectrum(0.45, 2.45, ground_type="C", spectrum_type=1)

    for res in (rc_flex, rc_stir, st_beam, st_col, footing):
        print(res.to_markdown())
        print()

    print(f"### EN 1998-1 Seismic Spectrum: `Se(0.45s) = {spec.se_ms2:.3f} m/s^2` ({spec.branch})")


if __name__ == "__main__":
    main()
