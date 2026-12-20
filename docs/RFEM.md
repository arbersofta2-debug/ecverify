# Importing Dlubal RFEM 6 member internal-force tables

`ecverify import-rfem` converts one verified Dlubal RFEM 6 tab-separated clipboard table layout into normalized `ecverify` CSV schedules, verifies completeness against an independent scope declaration before promoting outputs, and writes a SHA-256 row-level audit trail.

It remains dependency-free and operates offline on saved UTF-8 text files. It does **not** connect to a running RFEM instance, read binary `.rf6` model archives directly, or imply full member design approval.

---

## 1. Supported RFEM 6 export procedure

Verified against **Dlubal RFEM 6.14.0002.188 (English)** static analysis tables:

1. In RFEM 6, solve the static load cases and open **Static Analysis → Results by Member → Internal Forces**.
2. Filter or select **one structural member** and **one named static load case** at a time.
3. Copy the grid cells to the clipboard and save each table as a UTF-8 text file (for example `A_LC1.txt` or `A1.tsv`) without adding a custom header row. Use period decimal separators (`.`) with no thousands separators (standard RFEM English / SI formatting).

### Expected 10-column clipboard layout

RFEM 6 copies headerless tab-separated rows with 10 columns in the following exact order:

| Column | Content | Pilot units | Notes |
| ---: | --- | --- | --- |
| 1 | Node number | — | Present at start/end nodes (and intermediate nodes); blank (`" "`) at interior stations |
| 2 | Station `x` | `m` (`cm`, `mm`) | Distance from member start node along local `+x`; strictly increasing across detail rows |
| 3 | Extrema label | — | Blank on detail rows; `N`, `V<sub>y</sub>`, `V<sub>z</sub>`, `M<sub>T</sub>`, `M<sub>y</sub>`, `M<sub>z</sub>` on extrema rows |
| 4 | `N` | `kN` (`N`, `MN`) | Must be explicitly zero on all detail rows |
| 5 | `Vy` | `kN` (`N`, `MN`) | Must be explicitly zero on all detail rows |
| 6 | `Vz` | `kN` (`N`, `MN`) | Major-plane transverse shear force |
| 7 | `MT` | `kNm` (`Nm`, `Nmm`, `kNcm`, `MNm`) | Must be explicitly zero on all detail rows |
| 8 | `My` | `kNm` (`Nm`, `Nmm`, `kNcm`, `MNm`) | Major-axis bending moment |
| 9 | `Mz` | `kNm` (`Nm`, `Nmm`, `kNcm`, `MNm`) | Must be explicitly zero on all detail rows |
| 10 | Description | — | Section and member length string, e.g. `Beam \| $:{link text="3 - IPE 300" ...} \| L : 6.000 m` |

### Summary, extrema, and boundary rules

- **Contiguous detail block first:** Detail rows (non-empty `x`, blank column 3, non-empty column 10) must appear at the top of the file in strictly increasing `x` order.
- **Recognized summary rows excluded and audited:** Per-member and global component extrema rows, max/min envelope rows (blank node, blank `x`, blank extrema label — including final 9-column global summary rows where RFEM omits the trailing empty tab), and blank separator rows are excluded and counted in `audit.json`. Envelope rows place non-coincident maxima on the same line and are never imported into station checks.
- **Rejected layouts:** Header text rows, wrong column counts, unrecognized extrema labels, blank force cells (never replaced with zero), duplicate or decreasing stations, mid-table section changes, cross-revision node reversals, detail rows appearing after a summary block (**second member boundary**), and non-zero `N`, `Vy`, `MT`, or `Mz` values on detail, extrema, or envelope rows block conversion immediately with exit code `2`.

---

## 2. Explicit mapping manifest (`mapping.json`)

Because a headerless clipboard file cannot prove its member mark, active load case, steel grade, force units, or local axis orientation, every assumption must be declared explicitly in a versioned JSON manifest:

```json
{
  "version": 1,
  "format": "rfem6_member_internal_forces_tsv",
  "scope": "scope.json",
  "revisions": ["A", "B"],
  "units": {
    "station": "m",
    "force": "kN",
    "moment": "kNm"
  },
  "members": [
    {
      "source_member": "1",
      "member_id": "B02",
      "section": "IPE 300",
      "grade": "S355",
      "length_m": "6.000",
      "axes": {
        "local_x": "start_to_end",
        "local_z": "down",
        "start_node": "1",
        "end_node": "2"
      },
      "sign_convention": {
        "my": "-My",
        "vz": "+Vz"
      }
    }
  ],
  "tables": [
    {
      "revision": "A",
      "path": "exports/A_LC1.txt",
      "source_member": "1",
      "source_case": "LC1",
      "combination": "ULS-1"
    },
    {
      "revision": "A",
      "path": "exports/A_LC2.txt",
      "source_member": "1",
      "source_case": "LC2",
      "combination": "ULS-2"
    },
    {
      "revision": "B",
      "path": "exports/B_LC1.txt",
      "source_member": "1",
      "source_case": "LC1",
      "combination": "ULS-1"
    },
    {
      "revision": "B",
      "path": "exports/B_LC2.txt",
      "source_member": "1",
      "source_case": "LC2",
      "combination": "ULS-2",
      "preview": {
        "x_m": "1.5",
        "raw_my": "182.25000",
        "raw_vz": "81.00000",
        "mapped_my_knm": "-182.25",
        "mapped_vz_kn": "81"
      }
    }
  ]
}
```

### Why the signed `preview` check is mandatory

In RFEM 6, when local `+z` points downward, sagging bending moment is reported as `+My` (tension on the `+z` face). In the 0.7.0/0.8.0 pilot convention (`My = -wx(L-x)/2`, `Vz = w(L/2-x)`), that specific member orientation mapped `-My` and `+Vz`. **Do not generalize `-My, +Vz` blindly:** a rotated cross-section, upward local `z`, or reversed member node order changes the exported signs.

To prevent silent unit or sign errors:

- `units`, `axes`, and `sign_convention` have **no defaults** and must be declared explicitly.
- Every imported member must have at least one `preview` entry on one of its tables checking a station with **non-zero** `My` (when the member carries bending) and **non-zero** `Vz` (when the member carries shear). For example, `x_m = "1.5"` in Revision B `LC2` simultaneously checks moment units, force units, station scaling, and both signs (`+182.25000 -> -182.25 kNm` and `+81.00000 -> +81 kN`).
- Column 10 metadata (`IPE 300`, `L : 6.000 m`) and optional `start_node` / `end_node` entries are cross-checked automatically against the manifest.

---

## 3. Running the three-step CLI workflow

Try the self-contained two-beam synthetic walkthrough from a checkout:

```sh
python examples/rfem_import_demo.py build/rfem-demo
```

Or run each CLI step directly on your own manifest and folder:

```sh
ecverify import-rfem --manifest mapping.json --out imported
ecverify coverage imported/A.csv imported/B.csv --scope scope.json
ecverify review imported/A.csv imported/B.csv --html imported/review.html --format json
```

### Output artifacts and failed-run isolation

Use a separate source file for each revision, member and case. Aliases and hard
links to the same file are rejected. Separate exports may contain identical values.
Check the case selector at export time because the clipboard omits the case ID.
Malformed or repeated length labels block import.

Choose a dedicated output directory. For each successful import (exit `0`),
the importer stages the following files and replaces them individually in `--out`.

- `A.csv` and `B.csv` (or single revision when `"revisions": ["A"]`): normalized 14-column schedules sorted deterministically by `(member_id, combination, x_m)`.
- `mapping_audit.csv`: row-by-row traceability table linking every target CSV line to its relative source file, SHA-256 digest, 1-based source line number, raw cell strings, declared units/axes/signs, and converted values.
- `audit.json`: structured summary of table digests, excluded row counts (`extrema`, `totals`, `separators`), verified column-10 metadata, explicit `user_supplied_assumptions`, and the full coverage report. Relative paths are recorded so personal host paths are not leaked into shared reports.

Keep the generated `.ecverify-rfem-v1.json` receipt with these files. A rerun
checks the previous file digests before replacing outputs or removing a stale
revision. A conflicting name without a matching receipt, including a manually
edited schedule, stops the import. Choose a new folder in that case.

Coverage failures (exit `2`) leave previous successful files in place. Candidate
files go into `<out>/failed/` under the same protection. Only use results from
a successful run. Avoid concurrent imports into the same directory.

---

## 4. Engineering scope and limitations

- Only selected `EN 1993-1-1:2005` major-axis (`major-y`) cross-section bending and shear checks under the `EN` preset are evaluated in `ecverify review`.
- `N`, `Vy`, `MT`, and `Mz` must be explicitly zero on every imported detail row.
- Lateral-torsional buckling, flexural/torsional buckling, member stability, load combination generation, deflections, connections, and fabrication detailing are **outside** this workflow.
- Coverage verification confirms only that the rows declared in `scope.json` exist; always verify `scope.json` and `mapping.json` independently against the structural analysis plan.

## Trace revision changes

After a successful import, run the following in the same working folder.

```sh
ecverify diff imported/A.csv imported/B.csv --rfem --forces --format json
```

Read `rfem_members` for affected RFEM numbers by side. For each finding use `lines_b` to look up the string line number under `source_by_line.B` and locate the file, source row, member and case. The same applies to A. Add paired `--scope-a` and `--scope-b` for coverage in this report. Without them coverage displays as unchecked.

Keep each original A.csv or B.csv beside its receipt, audit.json and mapping_audit.csv. The command checks those files against the receipt. This detects accidental edits. It cannot authenticate the exporter or verify the physical model, case identity or actual local axes. Conflicting recorded axes or signs block force comparisons for the affected case and produce exit 2 with `--forces`. Manually confirm correspondence even when declarations agree.

### Compare a resize or changed RFEM number

A paired manifest shares member metadata. Use two independent manifests when the section, grade, number or expected scope differs. Set `"revisions": ["A"]` in the first and `"revisions": ["B"]` in the second. Keep only the relevant tables in each, provide a verified preview per member on each side and use separate output folders. Reference the matching scope from each manifest. Keep the same verified schedule mark for a continuing beam, even if its source number changed.

```sh
ecverify import-rfem --manifest mapping-A.json --out first
ecverify import-rfem --manifest mapping-B.json --out second
ecverify diff first/A.csv second/B.csv --rfem --scope-a scope-A.json --scope-b scope-B.json
```

A synthetic test changes B02 from member 1 to 12 and IPE 300 to IPE 330. Expect `rfem_number_changed` and `section_changed`. Add `--map` for documented schedule mark changes. Use only successful imports from the intended revisions. Never alter the audit or force an import to match a changed model. See [the next RFEM experiment](RFEM_WORKFLOWS.md).
