# ecverify

Run selected Eurocode checks in Python, trace the inputs and calculations, and export printable HTML calculation sheets, with no runtime dependencies.

[![CI](docs/assets/badge-ci.png)](https://github.com/arbersofta2-debug/ecverify/actions/workflows/ci.yml)
[![PyPI](docs/assets/badge-pypi.png)](https://pypi.org/project/ecverify/)
[![MIT license](docs/assets/badge-mit.png)](LICENSE)
[![Live playground](docs/assets/badge-playground.png)](https://arbersofta2-debug.github.io/ecverify/)

## Quick start

Requires Python 3.10 or newer. This example also works with the current PyPI release.

```sh
pip install ecverify
ecverify rc-beam --m-ed 180 --b 300 --d 450 --as-prov 1256.6 --concrete C30/37 --rebar B500B --na UK --format json
```

The result reports a demand of **180.0 kNm**, a resistance of **216.59 kNm**, and **83.1% utilization** for this flexure check (`passed: true`). It is not a complete beam design.

<p><img src="docs/assets/calc-sheet-preview.png" width="760" alt="Generated ecverify calculation sheet with a reinforced-concrete column axial load–bending moment interaction diagram"></p>

### Generate the sample calculation sheet

The full example below uses **0.6.0** features that are not present in **0.3.0**. To use the repository version, run this from the checkout:

```sh
python -m pip install .
ecverify batch examples/sample_project.json --html calc-sheet.html
```

Open `calc-sheet.html` in a browser to view or print it. HTML reports include SVG diagrams when a check provides them. For normalized CSV input and other tested examples, see [Use cases](USE_CASES.md).

### Compare National Annex factor sets

This example uses the 0.6.0 source. It holds the beam inputs constant and returns both original calculation traces.

```python
from ecverify import Concrete, RebarSteel, check_rc_beam_flexure, compare_national_annexes

concrete = Concrete.from_class("C30/37")
rebar = RebarSteel.from_grade("B500B")

def check(na):
    return check_rc_beam_flexure(180, 300, 450, 1256.6, concrete, rebar, na=na)

for result in compare_national_annexes(check, "EN", "UK"):
    print(f"{result.national_annex}: {result.capacity:.2f} kNm")
```

The example gives **220.98 kNm (EN)** and **216.59 kNm (UK)**. The comparison can also take a caller-supplied `NationalAnnex` object. It does not fill in missing national factors.

## Why ecverify?

Useful when you want a small Python/CLI check you can run in CI and hand to a reviewer as a readable calculation sheet. The comparison below describes features evidenced in public source, not engineering accuracy or overall coverage. See the [source-linked comparison](docs/COMPETITIVE_POSITIONING.md).

| Project | License | Runtime dependencies | Calculation output | National Annexes | Browser / CI |
| --- | --- | --- | --- | --- | --- |
| **ecverify** | MIT | None | Printable HTML with SVG on selected checks; JSON/Markdown | Selected EN/UK/DE/FR/IT factors; comparison helper | Python CLI and CI; separate JavaScript demo |
| EurocodePy | LGPL-3.0-or-later | Includes NumPy and pandas | Calculation trace as dict/Markdown | Country JSON patches and custom registration | Python API and automated tests |
| Blueprints | MIT | Includes NumPy and SciPy | LaTeX, PDF and Word reporting | Selected Dutch Annex formulas | Python CI and coverage checks |
| mento | MIT | Includes Pint, NumPy and pandas | Word reports and Excel schedules | Separate Annex presets not verified | Hosted calculators and CI |
| cecode | Apache-2.0 | Includes marimo, Matplotlib and NumPy | Interactive calculation notebooks | Preset mechanism not verified | Runs in a browser via marimo |
| FoundationDesign | GPL-3.0 | Includes NumPy and Plotly | Python foundation examples; companion PDF workflow described upstream | UK Annex assumptions in selected examples | Companion web app and GitHub Actions |

## Supported Eurocodes, verified benchmarks, and known limitations

| Eurocode family | Selected checks in the source |
| --- | --- |
| EN 1990 | Ultimate and serviceability load combinations |
| EN 1992-1-1 | RC beam flexure and shear, stirrups, punching shear, column axial force–bending interaction, crack width and span/depth |
| EN 1992-1-1:2023 | A separate beam-shear comparison example, not general second-generation coverage |
| EN 1993-1-1 | Steel I/H sections: bending and shear, column buckling, lateral-torsional buckling and deflection |
| EN 1993-1-8 | Selected non-preloaded bolt shear and plate bearing checks, and fillet weld resistance |
| EN 1995-1-1 | Selected solid timber and glulam beam bending, shear and deflection checks |
| EN 1997-1 | Selected drained and undrained shallow-foundation bearing checks |
| EN 1998-1 | Horizontal elastic and design response spectra |

- The built-in `EN`, `UK`, `DE`, `FR`, and `IT` presets supply selected factors only. They are not complete National Annex implementations. Check the relevant edition, assumptions, and factors for your project.
- ecverify checks inputs you supply. It does not analyze an entire structure or import native Excel, ETABS, or Robot files. CSV inputs must first be mapped to the [documented column format](USE_CASES.md).
- The [browser playground](https://arbersofta2-debug.github.io/ecverify/) runs separate, simplified JavaScript examples. It does not run the Python engine or establish that a member is safe. See also the [generated Pages sample report](https://arbersofta2-debug.github.io/ecverify/report.html).
- Use the calculated results as an aid, not a substitute for an independent review by a qualified engineer.

<p><img src="docs/assets/playground-preview.png" width="760" alt="Browser playground showing a simplified example, its inputs, and a calculation trace"></p>

## Verification and contributions

Two [published JRC worked examples](docs/VALIDATION.md) cover selected first-generation concrete beam shear/stirrups and punching checks. The documented differences versus the printed values are within 0.22% for these five comparisons.

The [worked-example and regression tests](tests/verification/test_eurocode_benchmarks.py) cover selected calculations, not every check or national factor. See [0.6.0 feature tests](tests/test_v060_features.py) and [Contributing](CONTRIBUTING.md) for how to add a sourced preset or reproducible example.

[Changelog](CHANGELOG.md) · [Security policy](SECURITY.md) · [MIT license](LICENSE)
