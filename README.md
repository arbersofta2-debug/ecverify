# ecverify

**Compare two steel beam revisions and see which members to reopen in Dlubal RFEM 6.** Find a resized section, a missing load case or a changed force and trace it to the source row.

## Windows desktop preview (0.10.0)

[**Download for Windows x64 (.exe, 38 MB)**](https://github.com/arbersofta2-debug/ecverify/releases/download/v0.10.0/ecverify-0.10.0-win64.exe) · [Illustrated guide](https://github.com/arbersofta2-debug/ecverify/blob/v0.10.0/desktop/README.md) · [Sample PDF](https://github.com/arbersofta2-debug/ecverify/releases/download/v0.10.0/example.pdf)

**No Python installation or code required.** Open the portable Windows x64 app and select **Try sample project**, or drop two folders of supported RFEM 6 TXT or TSV files. Confirm the suggested member and case labels, compare signed My and Vz at matching stations and save the full PDF with source rows. The app works offline with its own runtime. See the [Windows guide](desktop/README.md) for the exact table layout, limits and build steps.

![ecverify results sorted by largest change in My, with the original RFEM rows](desktop/results.png)

## What pip installs

ecverify is a Python library and the `ecverify` command for your terminal. It runs offline with Python 3.10 or newer and has no runtime dependencies. You can also run selected Eurocode checks and generate printable calculation sheets.

- **Input** — Two steel schedules in the [CSV format](integrations/review/README.md), or supported RFEM 6 English tab-separated tables with a mapping file. Each table covers one member and one static case.
- **Output** — A list of changes in text or JSON. With audited RFEM imports you also get RFEM member numbers and source rows. The separate numerical review can write an HTML report.
- **Limits** — The package runs outside RFEM. It cannot open `.rf6` models or edit them. You confirm case identity, units and local axes. An inventory comparison gives no structural approval.

[![CI](docs/assets/badge-ci.png)](https://github.com/arbersofta2-debug/ecverify/actions/workflows/ci.yml)
[![PyPI](docs/assets/badge-pypi.png)](https://pypi.org/project/ecverify/)
[![MIT license](docs/assets/badge-mit.png)](LICENSE)
[![Live playground](docs/assets/badge-playground.png)](https://arbersofta2-debug.github.io/ecverify/)

## Find changed steel members in 0.9.0

From the source folder, install the local version and run the included example. The sample files are in the repository and source archive. A wheel installation contains the library and command only.

```sh
python -m pip install .
ecverify diff examples/diff-A.csv examples/diff-B.csv
```

Expect four findings. B02 changes from IPE 300 to IPE 330 and loses ULS-2. B01 appears only in A and B03 only in B. Exit 1 means differences were found. [Compare separate scopes or map confirmed renumberings](integrations/review/README.md#inventory-comparison). For [Dlubal RFEM 6](docs/RFEM.md), use `--rfem --forces` on promoted schedules to get changed RFEM numbers and signed force pairs. See [RFEM workflows and next steps](docs/RFEM_WORKFLOWS.md).

## Check coverage and compare steel revisions

Before comparing two structural analysis revisions, verify that neither export omitted a declared member, load combination, or station—including omissions shared by both files—and then compare signed forces side by side:

```sh
python -m pip install .
ecverify coverage examples/review-A.csv examples/review-B.csv --scope examples/review-scope.json
ecverify review examples/review-A.csv examples/review-B.csv --html review.html --format json
```

To import single-member, single-static-case Dlubal RFEM 6 member internal-force TSV tables through an explicit manifest (with signed preview verification, summary-row exclusion, SHA-256 row traceability, and pre-promotion coverage checks), run:

```sh
python examples/rfem_import_demo.py build/rfem-demo
# or on your own manifest:
ecverify import-rfem --manifest mapping.json --out imported
```

| Member | Baseline A | Revision B | Change |
| --- | --- | --- | --- |
| B02 | ULS-1 · 84.7222% | ULS-2 · 108.9286% | NEW · +24.21 percentage points |

### Revision CLI commands and exit codes

| Command | Purpose | Exit `0` | Exit `1` | Exit `2` |
| --- | --- | --- | --- | --- |
| `ecverify diff` | List changes and optional signed force pairs | No observed differences | Differences found | Invalid input, incomplete scope or blocked force comparison |
| `ecverify import-rfem` | Convert RFEM 6 TSV tables via manifest, check preview & scope coverage, write normalized CSVs + audit files | Tables imported, coverage complete, outputs promoted | *Not used* | Invalid input/layout, preview mismatch, or incomplete coverage |
| `ecverify coverage` | Check baseline `A.csv` and revised `B.csv` against an independent `scope.json` (no structural verdict) | Every declared member, case, and station present without extras or duplicates | *Not used* | Missing, unexpected, or duplicate rows, or invalid CSV/scope |
| `ecverify review` | Compare paired EN 1993-1-1:2005 `major-y` bending & shear checks across `A.csv` and `B.csv` | All supplied `B` rows are within checked limits (`WITHIN` / `RESOLVED`) | At least one member exceeds checked limits in `B` (`NEW` / `OPEN`) | Invalid CSV, unmatched keys, section change, or output error |

**Exit 1 on `review` is intentional.** Open `review.html` to compare signed forces side by side.
`ecverify coverage` checks only whether declared rows exist; verify `scope.json` against your analysis plan.

See the [RFEM 6 TSV import guide](docs/RFEM.md), the [CSV contract and eight-beam DXF example](integrations/review/README.md),
and the [RFEM verification scope](docs/VALIDATION.md#mapped-steel-revision-pilot).

## Quick start

Requires Python 3.10 or newer. This example also works with the current PyPI release.

```sh
pip install ecverify
ecverify rc-beam --m-ed 180 --b 300 --d 450 --as-prov 1256.6 --concrete C30/37 --rebar B500B --na UK --format json
```

The result reports a demand of **180.0 kNm**, a resistance of **216.59 kNm**, and **83.1% utilization** for this flexure check (`passed: true`). It is not a complete beam design.

<p><img src="docs/assets/calc-sheet-preview.png" width="760" alt="Generated ecverify calculation sheet with a reinforced-concrete column axial load–bending moment interaction diagram"></p>

### Generate the sample calculation sheet

Run the full example from the checkout.

```sh
python -m pip install .
ecverify batch examples/sample_project.json --html calc-sheet.html
```

Open `calc-sheet.html` in a browser to view or print it. HTML reports include SVG diagrams when a check provides them. For normalized CSV input and other tested examples, see [Use cases](USE_CASES.md).

### Compare National Annex factor sets

This example holds the beam inputs constant and returns both original calculation traces.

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
- ecverify checks inputs you supply. `ecverify import-rfem` imports one verified single-member, single-static-case Dlubal RFEM 6 member internal-force TSV clipboard layout via an explicit manifest ([guide](docs/RFEM.md)). It does not analyze an entire structure or read binary `.rf6`, native Excel, ETABS, or Robot files directly. Other CSV inputs must first be mapped to the [documented column format](USE_CASES.md).
- The [browser playground](https://arbersofta2-debug.github.io/ecverify/) runs separate, simplified JavaScript examples. It does not run the Python engine or establish that a member is safe. See also the [generated Pages sample report](https://arbersofta2-debug.github.io/ecverify/report.html).
- Use the calculated results as an aid, not a substitute for an independent review by a qualified engineer.

<p><img src="docs/assets/playground-preview.png" width="760" alt="Browser playground showing a simplified example, its inputs, and a calculation trace"></p>

## Verification and contributions

Two [published JRC worked examples](docs/VALIDATION.md) cover selected first-generation concrete beam shear, stirrups, and punching checks. These five comparisons are not validation of a complete design.

| Published JRC check | Printed | ecverify | Difference |
| --- | ---: | ---: | ---: |
| Beam: concrete shear resistance | 47.90 kN | 47.902365 kN | +0.0049% |
| Beam: strut resistance | 259.8 kN | 259.758621 kN | −0.0159% |
| Beam: required stirrups | 317 mm²/m | 317.438471 mm²/m | +0.1383% |
| Column B2: punching demand | 1.22 MPa | 1.217370 MPa | −0.2156% |
| Column B2: concrete punching resistance | 0.66 MPa | 0.659504 MPa | −0.0752% |

**Spot a discrepancy? [Open a verification issue](https://github.com/arbersofta2-debug/ecverify/issues/new?template=eurocode_clause.yml).** Include the edition, Annex, inputs and a reproducible reference.

The [worked-example and regression tests](tests/verification/test_eurocode_benchmarks.py) cover selected calculations, not every check or national factor. See [0.6.0 feature tests](tests/test_v060_features.py) and [Contributing](CONTRIBUTING.md) for how to add a sourced preset or reproducible example.

**Missing your country's National Annex? Start the patch in five minutes.** Use the [copy-paste preset template](CONTRIBUTING.md) and browse the [open good first issues](https://github.com/arbersofta2-debug/ecverify/issues?q=is%3Aissue%20state%3Aopen%20label%3A%22good%20first%20issue%22). Verifying and citing national factors is a separate step.

[Changelog](CHANGELOG.md) · [Security policy](SECURITY.md) · [MIT license](LICENSE)
