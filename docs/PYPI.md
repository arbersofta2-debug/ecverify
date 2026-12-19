# ecverify

ecverify runs selected Eurocode structural checks in Python and records calculation traces. It has no runtime dependencies and requires Python 3.10 or newer.

## Steel revision coverage, RFEM 6 table import, and review

Verify completeness against an independent scope declaration first (so omissions shared by both exports cannot pass silently), then compare paired EN 1993-1-1:2005 major-axis schedules to identify new, continuing, and resolved exceedances. Download the [baseline CSV](https://raw.githubusercontent.com/arbersofta2-debug/ecverify/v0.8.0/examples/review-A.csv), [revision CSV](https://raw.githubusercontent.com/arbersofta2-debug/ecverify/v0.8.0/examples/review-B.csv), and [scope JSON](https://raw.githubusercontent.com/arbersofta2-debug/ecverify/v0.8.0/examples/review-scope.json) into the same folder.

```sh
python -m pip install ecverify
ecverify coverage review-A.csv review-B.csv --scope review-scope.json
ecverify review review-A.csv review-B.csv --html review.html --format json
```

`coverage` exits `0` when all declared members, load cases, and stations exist without unexpected or duplicate rows (and `2` on gaps or invalid input; it issues no structural capacity verdict). `review` exits `1` on the example because `B02` moves from `84.7222%` to `108.9286%` (`0` means no exceedance among supplied rows; `2` means an invalid review).

For single-member, single-static-case Dlubal RFEM 6 `Results by Member -> Internal Forces` TSV tables, `ecverify import-rfem --manifest mapping.json --out imported` validates units, local axes, signed row previews, summary-row exclusion, and scope coverage before promoting normalized CSVs and a SHA-256 audit trail. Read the [RFEM import guide](https://github.com/arbersofta2-debug/ecverify/blob/v0.8.0/docs/RFEM.md) and [CSV contract and limitations](https://github.com/arbersofta2-debug/ecverify/tree/v0.8.0/integrations/review) before mapping your own results.

## Reinforced concrete example

```sh
pip install ecverify
ecverify rc-beam --m-ed 180 --b 300 --d 450 --as-prov 1256.6 --concrete C30/37 --rebar B500B --na UK --format json
```

For this flexure check the reported input demand is 180.0 kNm, the resistance is 216.59 kNm, and the utilization is 83.1%. This is not a complete beam design.

See the [source repository and usage examples](https://github.com/arbersofta2-debug/ecverify) for the implemented scope, National Annex factor presets, and printable HTML reports (with SVG diagrams where supported).

The checks and factor presets are limited to their documented scope. Review inputs and assumptions with a qualified engineer before relying on results. Licensed under MIT.
