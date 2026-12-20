# Mapped steel revision review

Install the checkout and optional drawing dependency in a fresh virtual environment.
Run from the repository root. The generator replaces its own files in build/review.

```sh
python -m pip install . -r integrations/review/requirements.txt
python integrations/review/build.py
python integrations/review/test_review.py
ecverify review build/review/A.csv build/review/B.csv --html build/review/comparison.html
```

The demo intentionally exits 1 on the last command. Exit 0 means all supplied B
rows are within the checked limits. Exit 1 means at least one exceeds them.
Exit 2 indicates invalid inputs or output failure. Discard stale reports on error.

Use `--format json` for machine-readable stdout. Each member includes its paired
row count, status, and governing `a` and `b` records. Utilization is a ratio
(1.0 is 100%). When high shear exhausts bending resistance, utilization is
`null` and `passed` is false. HTML changes are in percentage points. Ties
use the first combination in lexical order, then the smallest station.
The HTML filter runs locally. Printing includes all members.

Use comma-separated UTF-8 with decimal points and this exact header.
Do not use thousands separators, underscores or embedded control characters.
Numbers must round-trip through Python float without decimal value loss.

```csv
member_id,combination,x_m,section,grade,na,edition,axis,n_kn,vy_kn,t_knm,mz_knm,my_knm,vz_kn
B02,ULS-1,3,IPE 300,S355,EN,EN1993-1-1:2005,major-y,0,0,0,0,-189,0
```

Match unique member, case and station keys across revisions. Keep section and grade
constant per member. Only the indicated preset, edition and axis are supported.
N, Vy, T and Mz must be explicitly zero. Keep signed My and Vz together at the
same station. The existing cross-section check uses their magnitudes. Each revision
takes the highest utilization independently. NEW crosses above the limit, OPEN stays
above it, RESOLVED returns within it and WITHIN stays within it.

Verify source units, signs, local axes and station coverage independently.
Matching files can both omit critical rows unless checked against an independent
scope declaration with `ecverify coverage A.csv B.csv --scope scope.json` before
running `ecverify review`. For manifest-driven import of single-member,
single-static-case Dlubal RFEM 6 member internal-force TSV tables, see
[`docs/RFEM.md`](../../docs/RFEM.md). Stability, load combinations and full
member safety remain outside scope. No direct binary CAD or `.rf6` archive reader
is included.

The synthetic example uses closed-form forces for eight independent six-metre
beams. B02 uses 42 kN/m in case 1 and 36 then 54 kN/m in case 2. Other loads
illustrate status changes. The schematic uses metres and has no building coordinates.
The formula files contain B02 alone. Check separate mapped B02 exports or an ASCII
R2010 round-trip of this generated drawing with the following command.

```sh
python integrations/review/test_review.py --pair mapped/A.csv mapped/B.csv --dxf roundtrip.dxf
```

The fixture check permits 0.000501 kN or kNm and compares drawing entities to
six decimals. It cannot assess visual appearance, plotting or source provenance.

## Inventory comparison

Run from the repository root after installing 0.9.0.

```sh
ecverify diff examples/diff-A.csv examples/diff-B.csv
ecverify diff examples/diff-A.csv examples/diff-B.csv --scope-a examples/diff-scope-A.json --scope-b examples/diff-scope-B.json --map examples/diff-map.json --format json
```

Both commands return 1. The first finds B01 only in A, B03 only in B, B02 resized and B02 missing ULS-2 in B. An absent mark may be an export omission. The second uses independent declarations in their original IDs and a confirmed B01 to B03 rename. Its JSON includes this subset.

```json
{"coverage":"complete","affected_members":2,"counts":{"case_only_a":1,"renumbered":1,"section_changed":1}}
```

Use a version 1 map with a nonempty `pairs` list. Each entry maps a unique A-only `from` mark to a unique B-only `to` mark. Splits, merges and collisions are rejected. The map only affects observed findings. Compare `planned` with `findings` to distinguish declared changes from missing data. Each observed item gives CSV lines and a suggested check. One-sided members and cases are grouped. Without both scopes a shared omission can be invisible.

The same 14-column input rules apply. Section and grade are compared as labels without calculating resistance. Signed [My in kNm, Vz in kN] pairs are compared only with `--forces`, at identical mapped keys without interpolation or tolerance. Confirm equivalent loading, units, origin and axes first. Use [RFEM trace mode](../../docs/RFEM.md#trace-revision-changes) with intact import outputs.

Exit 0 means no observed differences in the selected fields. Exit 1 means observed changes. Exit 2 takes priority for invalid data, incomplete scope coverage or blocked force comparisons. Parseable coverage gaps still produce findings. Numerical review remains a separate strict command.
