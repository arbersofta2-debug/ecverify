# Validation evidence

This page separates **published worked-example comparisons** from the
repository's own hand calculations and regression tests. Agreement on these
examples does not establish Eurocode compliance, coverage of a complete
design, suitability for a project, or validation of every National Annex.

## Mapped steel revision pilot

On 19 December 2026, a Windows pilot used RFEM Student Demo 6.14.0002.188
with one 6 m IPE 300 S355 member. The model used first-order linear analysis,
a pin and roller, torsional restraint, no self-weight and two independent
uniform loads. The second load changed from 36 to 54 kN/m. The first stayed
at 42 kN/m. These case names are teaching labels.

Four internal-force tables were copied manually at five decimal places.
At 13 stations per case, from 0 to 6 m in 0.5 m steps, all 52 rows matched the
teaching equations to the recorded precision. For this orientation, RFEM's
positive sagging My was negated and Vz retained. In the mapped convention,
My = −wx(6−x)/2 and Vz = w(3−x). The governing case switched at 3 m from
ULS-1 (189 kNm) to ULS-2 (243 kNm). The ecverify resistance was 223.082 kNm.

The [public example](../integrations/review/README.md) and [RFEM table importer tests](../tests/test_rfem_table.py)
regenerate analytical inputs independently. In version 0.8.0, `ecverify import-rfem`
and `ecverify coverage` were also re-run locally against SHA-256-verified copies
of the four recorded RFEM 6.14.0002.188 Demo clipboard tables (`A1.tsv`, `A2.tsv`,
`B1.tsv`, `B2.tsv`), excluding 124 recognized extrema/envelope/separator rows and
reproducing all 52 detail rows with zero deviation (`0.00000 kNm`, `0.00000 kN`)
against $M_y = -wx(6-x)/2$ and $V_z = w(3-x)$, yielding `84.7222%` in Revision A
(`ULS-1 @ 3 m`) and `108.9286%` in Revision B (`ULS-2 @ 3 m`) against
$M_{Rd} = 223.082\text{ kNm}$.

Private models and copied tables remain excluded from Git and published packages.
The importer covers only the documented single-member, single-static-case RFEM 6
clipboard TSV layout with explicit user-supplied manifests and signed preview checks
([`docs/RFEM.md`](RFEM.md)). Live RFEM gRPC/WebService automation, multi-member
combined tables, RSTAB, stability design, and complete structural design are not
validated. AutoCAD 2026.1.1 Core Console reproduced the synthetic drawing geometry
after an R2010 DXF round-trip. Plot appearance and production drawing placement were
outside that comparison.

## Published worked examples: first-generation EN 1992-1-1

Source: European Commission Joint Research Centre,
[Eurocode 2: Background & Applications. Design of Concrete Buildings. Worked examples](https://eurocodes.jrc.ec.europa.eu/publications/eurocode-2-background-appications-design-concrete-buildings-worked-examples)
(2014), chapter 3, J. Walraven and S. Gmainer. The comparisons below use the
published [report PDF](https://eurocodes.jrc.ec.europa.eu/sites/default/files/2022-06/1110_WS_EC2.pdf).
Page references are to the numbers printed in the report. Inputs are mapped
to the package's EN recommended preset to match the factors used on those
pages. Signed difference is `100 * (actual - published) / published`, using
the reference values as printed; small differences include report rounding.

| Published case | Quantity | Published | ecverify 0.6.0 | Signed difference |
| --- | --- | ---: | ---: | ---: |
| Beam at support A, §3.2.1.4, p. 59 | Concrete shear resistance without stirrups | 47.90 kN | 47.902365 kN | +0.0049% |
| Same beam, p. 60 | Concrete strut resistance | 259.8 kN | 259.758621 kN | −0.0159% |
| Same beam, p. 60 | Required stirrup area per metre | 317 mm²/m | 317.438471 mm²/m | +0.1383% |
| Interior column B2, §3.2.2.3, pp. 71–73 | Punching demand at the basic control perimeter | 1.22 MPa | 1.217370 MPa | −0.2156% |
| Same column, p. 73 | Concrete punching resistance without reinforcement | 0.66 MPa | 0.659504 MPa | −0.0752% |

Both the support A beam shear check without stirrups and the column B2
punching check without reinforcement fail, matching the worked examples.
The beam strut limit passes. These comparisons do not cover detailing,
the provided stirrup configuration, or punching reinforcement design.

### Reproduce locally

Install the checkout with `python -m pip install .`. Save and run the
following snippet with the same interpreter:

```python
from ecverify import (
    Concrete,
    EN_RECOMMENDED,
    RebarSteel,
    check_rc_beam_shear,
    check_rc_punching_shear,
    design_rc_beam_stirrups,
)

concrete = Concrete.from_class("C25/30")

# Support A: reduced design shear 115.52 kN, web 250 mm, effective
# depth 372 mm, and anchored longitudinal steel area 565 mm².
beam = check_rc_beam_shear(
    v_ed_kn=115.52,
    b_w_mm=250,
    d_mm=372,
    as_l_mm2=565,
    concrete=concrete,
    na=EN_RECOMMENDED,
)
stirrups = design_rc_beam_stirrups(
    115.52,
    250,
    372,
    concrete,
    RebarSteel.from_grade("B500B"),
    cot_theta=2.5,
    na=EN_RECOMMENDED,
)

# B2: 500 × 500 mm interior column, mean effective depth 164 mm,
# 0.83% reinforcement in each direction, β = 1.15 and shear 705 kN.
punch = check_rc_punching_shear(
    v_ed_kn=705,
    d_mm=164,
    rho_ly=0.0083,
    rho_lz=0.0083,
    concrete=concrete,
    c1_mm=500,
    c2_mm=500,
    beta=1.15,
    na=EN_RECOMMENDED,
)

rows = [
    ("Beam concrete shear resistance [kN]", beam.capacity, 47.90),
    ("Beam strut resistance [kN]", stirrups.capacity, 259.8),
    ("Stirrup area [mm²/m]", next(s.value for s in stirrups.steps if s.symbol == "A_sw/s"), 317),
    ("Punching demand [MPa]", punch.demand, 1.22),
    ("Punching concrete resistance [MPa]", punch.capacity, 0.66),
]
for name, actual, published in rows:
    difference = 100 * (actual - published) / published
    print(f"{name}: {actual:.6f} vs {published:g} ({difference:+.4f}%)")
    assert abs(difference) < 0.3, name
assert not beam.passed and stirrups.passed and not punch.passed
```

The 0.3% threshold here is a reproducibility check for these rounded
published values, not a general engineering acceptance criterion.

## Repository tests

Run the [published-example regression tests](../tests/verification/test_jrc_worked_examples.py) with:

```sh
python -m pytest tests/verification/test_jrc_worked_examples.py
```

The automated tests use half the last printed decimal place as the absolute tolerance.

The [benchmark suite](../tests/verification/test_eurocode_benchmarks.py)
contains selected hand-calculation checks and report/diagram regressions.
The [v0.6.0 tests](../tests/test_v060_features.py) cover behavior including
the steel catalog, CSV handling, serviceability, and the generation
comparator. Neither suite is an external certification or evidence of
published worked-example matches for all its cases.
