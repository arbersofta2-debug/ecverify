# ecverify

**Which steel beams changed since the last RFEM revision?** ecverify lists changed sections, grades, load cases and stations with the source rows you need to investigate. It also runs selected Eurocode checks and generates printable calculation sheets.

## Windows app without Python

[**Download for Windows x64 (.exe, 38 MB)**](https://github.com/arbersofta2-debug/ecverify/releases/download/v0.10.0/ecverify-0.10.0-win64.exe) · [Illustrated guide](https://github.com/arbersofta2-debug/ecverify/blob/v0.10.0/desktop/README.md) · [Sample PDF](https://github.com/arbersofta2-debug/ecverify/releases/download/v0.10.0/example.pdf)

Open the EXE and click **Try sample project**. Confirm the sample settings, compare revisions and sort by largest change in My. For your own projects, drop two folders of supported RFEM tables and check the suggested labels. Export the full comparison as a PDF.

![RFEM revision comparison showing the largest change and source rows](https://raw.githubusercontent.com/arbersofta2-debug/ecverify/v0.10.0/desktop/results.png)

## What pip installs

The Windows desktop app is packaged separately. This install provides the library and command line only.

You get a Python library and the `ecverify` command for your terminal. Both run offline with Python 3.10 or newer and no runtime dependencies. You can review saved files without running Dlubal RFEM. The package runs outside RFEM and cannot open or modify `.rf6` models.

```sh
python -m pip install ecverify
ecverify --version
ecverify diff --help
```

## Try a revision in two files

Download [diff-A.csv](https://raw.githubusercontent.com/arbersofta2-debug/ecverify/v0.10.0/examples/diff-A.csv) and [diff-B.csv](https://raw.githubusercontent.com/arbersofta2-debug/ecverify/v0.10.0/examples/diff-B.csv) into one folder. Example data is separate from the wheel. Open a terminal there and run

```sh
ecverify diff diff-A.csv diff-B.csv
```

Expect four findings. Beam B02 changes from IPE 300 to IPE 330 and loses case ULS-2. B01 appears only in A and B03 only in B. Exit 1 means differences were found. Confirm a renumbering before pairing those marks. Add `--format json` to save structured output through shell redirection. Supply both independent scopes to detect omissions shared by both exports.

For your own data use the [steel CSV format](https://github.com/arbersofta2-debug/ecverify/tree/v0.10.0/integrations/review#inventory-comparison) or import supported English RFEM 6 tables. After a successful import, `ecverify diff imported/A.csv imported/B.csv --rfem --forces` lists affected RFEM numbers and signed My and Vz pairs. Check case identity, units and axes yourself. Differences alone say nothing about structural adequacy.

## Steel revision coverage, RFEM 6 table import, and review

Verify completeness against an independent scope declaration first (so omissions shared by both exports cannot pass silently), then compare paired EN 1993-1-1:2005 major-axis schedules to identify new, continuing, and resolved exceedances. Download the [baseline CSV](https://raw.githubusercontent.com/arbersofta2-debug/ecverify/v0.10.0/examples/review-A.csv), [revision CSV](https://raw.githubusercontent.com/arbersofta2-debug/ecverify/v0.10.0/examples/review-B.csv), and [scope JSON](https://raw.githubusercontent.com/arbersofta2-debug/ecverify/v0.10.0/examples/review-scope.json) into the same folder.

```sh
python -m pip install ecverify
ecverify coverage review-A.csv review-B.csv --scope review-scope.json
ecverify review review-A.csv review-B.csv --html review.html --format json
```

`coverage` exits `0` when all declared members, load cases, and stations exist without unexpected or duplicate rows (and `2` on gaps or invalid input; it issues no structural capacity verdict). `review` exits `1` on the example because `B02` moves from `84.7222%` to `108.9286%` (`0` means no exceedance among supplied rows; `2` means an invalid review).

For single-member, single-static-case Dlubal RFEM 6 `Results by Member -> Internal Forces` TSV tables, `ecverify import-rfem --manifest mapping.json --out imported` checks declared units and axes, signed row previews, summary-row exclusion, and scope coverage before promoting normalized CSVs and a SHA-256 audit trail. Read the [RFEM import guide](https://github.com/arbersofta2-debug/ecverify/blob/v0.10.0/docs/RFEM.md) and [CSV contract and limitations](https://github.com/arbersofta2-debug/ecverify/tree/v0.10.0/integrations/review) before mapping your own results.

## Reinforced concrete example

```sh
pip install ecverify
ecverify rc-beam --m-ed 180 --b 300 --d 450 --as-prov 1256.6 --concrete C30/37 --rebar B500B --na UK --format json
```

For this flexure check the reported input demand is 180.0 kNm, the resistance is 216.59 kNm, and the utilization is 83.1%. This is not a complete beam design.

See the [source repository and usage examples](https://github.com/arbersofta2-debug/ecverify) for the implemented scope, National Annex factor presets, and printable HTML reports (with SVG diagrams where supported).

The checks and factor presets are limited to their documented scope. Review inputs and assumptions with a qualified engineer before relying on results. Licensed under MIT.
