# ecverify use cases

These examples show how to run the checks that ecverify implements. They are not
complete structural designs. Verify the project inputs, applicable standard and
National Annex, and have the results independently reviewed before relying on
them for a real project.

## Locate a revised steel beam

From the source folder run `python -m pip install .` and then `ecverify diff examples/diff-A.csv examples/diff-B.csv`. Look for B02 on lines 2 and 3 of A. Its section changes to IPE 330 in B and ULS-2 disappears. Verify the case selection before treating the change as intentional.

For RFEM 6, [import each revision](docs/RFEM.md#compare-a-resize-or-changed-rfem-number) to preserve its own member numbers. Add `--rfem --forces --format json` to the comparison to trace a changed force pair back to the saved table. The command runs locally without an RFEM connection.

## Check one concrete beam

With ecverify 0.9.0 and Python 3.10 or newer:

```sh
ecverify rc-beam --m-ed 180 --b 300 --d 450 --as-prov 1256.6 --concrete C30/37 --rebar B500B --na UK --format json
```

The bundled calculation returns `passed: true`, a demand of 180.0 kNm, a
capacity of 216.592213 kNm, and a utilization of 0.831055. This is a rectangular
beam flexure check, not a shear, serviceability, detailing, or fire check. `UK`
selects the package's UK-labeled set of factors, not the entire National Annex.

## Build a printable multi-check calculation sheet

From the root of a checkout containing the [sample project](examples/sample_project.json):

```sh
ecverify batch examples/sample_project.json --html calc-sheet.html --md calc-sheet.md
```

The sample runs six checks and the HTML includes an axial force–moment (N–M)
diagram for the rectangular RC column. Open the HTML in a browser and use its
Print or Save as PDF command if needed; ecverify writes HTML, not a PDF.
Use `ecverify schema` to see the batch structure and supported check names, and
see the [sample](examples/sample_project.json) for per-check inputs. The schema
does not validate every required input for every type.

## Check a CSV schedule or screen candidate steel sections

Start with the column names and units in the [sample CSV](examples/sample_forces.csv).
Manually map exported values to that layout. There is no native workbook reader
or direct ETABS, Robot, or SAP2000 integration.

```sh
ecverify csv examples/sample_forces.csv --out results.csv --html csv-report.html --latex csv-report.tex
ecverify optimize --series IPE --grade S355 --m-ed 165 --v-ed 120 --l-cr 4500 --na UK --format json
```

The sample CSV has five rows. The optimizer example selects IPE 360, with a
maximum utilization of 0.8557 across the checks it runs. It searches only the
bundled catalog and is not a complete member interaction or system analysis.
In CSV, an RC beam row checks flexure only. A fixed steel beam row with a
positive bending moment and a supplied unbraced length reports the
lateral-torsional buckling check; it does not independently certify shear.
Supply the demands, effective lengths, section and units explicitly.

## Import RFEM 6 member tables, check scope coverage, and review steel revisions

Before comparing two steel revision exports, validate both CSV schedules against an independent JSON scope file so missing members, load cases, or stations (including omissions shared by both revisions) are caught explicitly:

```sh
ecverify coverage examples/review-A.csv examples/review-B.csv --scope examples/review-scope.json
ecverify review examples/review-A.csv examples/review-B.csv --html review.html --format json
```

If exporting single-member, single-static-case Dlubal RFEM 6 `Results by Member -> Internal Forces` tab-separated tables, use `ecverify import-rfem` with an explicit manifest (`docs/RFEM.md`), or run the self-contained two-beam synthetic demo:

```sh
python examples/rfem_import_demo.py build/rfem-demo
```

`ecverify coverage` confirms only that declared rows are present (`0` complete, `2` incomplete/invalid) and never certifies structural safety. `ecverify review` checks only selected EN 1993-1-1:2005 `major-y` cross-section bending and shear resistances under the `EN` preset (`0` within checked limits, `1` exceedance in revision B, `2` invalid input).

## Evidence and limits

The [benchmark test file](tests/verification/test_eurocode_benchmarks.py)
contains selected hand-calculation comparisons and report or diagram
regressions. The [v0.6.0 feature tests](tests/test_v060_features.py)
cover the catalog, CSV, serviceability and concrete-shear comparator behavior.
These tests do not independently certify all calculations, tables, national
parameters, or combinations of inputs.

The [browser playground](https://arbersofta2-debug.github.io/ecverify/) is a
separate, simplified JavaScript demo. It does not run the Python package and
should not be used as a design verification. The Python and CLI examples above
run the actual engine.
