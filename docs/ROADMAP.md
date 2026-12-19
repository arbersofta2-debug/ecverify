# From RFEM results to a drawing review

Roadmap status updated at [0.8.0](../README.md) ([changelog](../CHANGELOG.md)). Milestone **0.8 (PR 1 and PR 2)** is implemented and verified; versions **0.9 and later** remain proposed increments pending user pilot feedback.

## What the engineer gets

Before issuing a revision, answer three questions in one offline report.

1. Did both exports include every member, case and station I asked for?
2. Which checks changed, and can I trace each result back to the original row?
3. Which beam marks on the drawing disagree with the current member schedule?

For example, the model schedule changes B02 from IPE 300 to IPE 330. The drawing still says IPE 300. Show both values, the revision, the drawing reference and the source rows. If the new analysis is also missing a case, list that separately. The reviewer can correct the drawing and re-export the case. No structural verdict is available for the incomplete comparison.

## Evidence and limits

| What people reported | Product decision |
| --- | --- |
| An RFEM user exporting to Excel wanted [consistent output spacing](https://community.dlubal.com/t/ergebnisausgabe-abstand-definieren/2741) across members. [Dlubal's manual](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000481) describes configurable result locations and extremes. | Check actual locations against an independently declared set. Explain differences without inventing missing values. |
| RFEM users found [different columns](https://community.dlubal.com/t/columns-differ-in-results-from-get-results-and-get-result-table-methods/3598) and [different row counts and totals](https://community.dlubal.com/t/derive-total-rows-from-get-results-data/3945) between API methods. | Support one identified table layout first. Keep detail rows separate from totals and envelopes. |
| Structural engineers describe [repetitive size and dimension checks](https://www.reddit.com/r/StructuralEngineering/comments/1cbibcd/cumbersome_task_of_checking_shop_drawings/) and [different responsibilities in shop drawing review](https://www.reddit.com/r/StructuralEngineering/comments/1c4xwe8). | Compare explicit fields and show discrepancies. Leave interpretation, dimensions, connections and sign-off to the reviewer. |
| AutoCAD users describe [unmatched spreadsheet records](https://forums.autodesk.com/t5/autocad-forum/attin-doesn-t-like-excel-text-tab-delimited/td-p/7839103) and [duplicate device numbers](https://forums.autodesk.com/t5/autocad-lt-forum/lisp-routine/m-p/12019422). The latter is an analogy from another discipline. | Treat missing, repeated and ambiguous IDs as separate findings. Never update a drawing by guessing a match. |

These are examples of friction. They do not establish market size, willingness to pay or demand for a plug-in. [AutoCAD already extracts attributes](https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-Core/files/GUID-D1433C93-0E7F-46D0-8D05-78DF3626B146.htm) and [links spreadsheets](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-Core/files/GUID-EC74C0C3-22EA-4159-B43C-479102E4639B.htm). Reuse those features. The opportunity is to connect an unresolved drawing discrepancy to the exact engineering revision.

## Pilot before building a plug-in

Recruit three structural engineers or detailers who work on revisions. Ask each to demonstrate the last change they checked, the files they compared, how they identified the same beam and what they had to retype. Ask whether beam marks identify individual members or repeated types. Get permission before collecting any exports. Use synthetic equivalents in Git.

Time a manual review and a tool-assisted review on comparable, different examples. Alternate the order. Count export preparation, mapping, corrections and rereview. Plant a missing case, a duplicate ID, a changed section and a stale label. Record missed issues, false alarms and whether the reviewer can locate each source unaided.

Proposed decision rule: continue if every planted issue is surfaced, no incomplete example looks clean, and at least two of three reviewers save 25% or more including setup and want to reuse it. Treat this as a small pilot. If drawings mostly contain loose text or repeated type marks, prioritize a schedule-only workflow until a reliable mapping exists.

## 0.8 — Check RFEM exports before comparing them (Completed in 0.8.0)

### PR 1 · Check coverage on existing CSV files — Completed in 0.8.0

Reproduced on 0.7.0 using temporary copies of the two [example schedules](../examples/). With both cases, revision B shows NEW at 108.9286% and exits 1. Removing the ULS-2 row from each copy leaves WITHIN at 84.7222% and exits 0. The calculation is consistent with the remaining rows. The missing information is which rows were expected.

- Add `src/ecverify/coverage.py`, `tests/test_coverage.py` and `examples/review-scope.json`. Wire `ecverify coverage A.csv B.csv --scope scope.json` into `src/ecverify/cli.py`. Reuse parsing from `src/ecverify/review.py`. Preserve existing `review` behavior.
- Define scope independently of either export. Use a versioned JSON list of members, each with exact case IDs and decimal-string station lists in metres per case. Reject duplicate scope keys, empty lists and conflicting declarations.
- Report expected, observed, missing, unexpected and duplicate keys per side, including gaps shared by both sides. Collect all differences in deterministic order. Include source lines where present. Never interpolate or silently merge nearby stations.
- **First failing test** Remove B02 at 3 m in ULS-2 from both files. Existing pairing cannot see this. Coverage must name both gaps, exit 2 and issue no utilization verdict. Exercise a clean pair, shuffled rows, a missing whole member, two one-sided gaps and duplicate keys. A complete match exits 0 and confirms only the declared scope.
- Run `python -m pytest -q tests/test_coverage.py tests/test_review.py`. Roll back by reverting this isolated command. Existing CSV review remains available.

### PR 2 · Import one verified RFEM table format — Completed in 0.8.0

- Add `src/ecverify/rfem_table.py`, `tests/test_rfem_table.py`, `tests/fixtures/rfem/` and `docs/RFEM.md`. Register `ecverify import-rfem --manifest mapping.json --out new-folder` in `src/ecverify/cli.py`.
- Start with the RFEM 6.14 English tab-separated clipboard layout from the Windows pilot. One member and one named static load case per table. Document the exact table selection and required columns. The first column is the node. Member and case IDs are absent and require explicit manifest entries per file. Exclude recognized summary and extrema rows with an audit count. Reject unknown layouts, ambiguous station duplicates and unsupported force components. Never replace blank force fields with zero.
- Require declared units, axis direction, sign convention, source member to stable mark mapping, case, section, grade, revision and scope. Preview the conversion against a known signed row. The pilot reversed My only for its orientation. Do not generalize that choice. Cross-check available source metadata and identify any user-supplied assumptions.
- Write normalized CSV and an audit file linking each row to input file digest, line, original values and conversion. Validate coverage before promoting outputs. Keep failed runs separate. Preserve the original input and the last successful run.
- Run `python -m pytest -q tests/test_rfem_table.py tests/test_coverage.py tests/test_review.py`. Reproduce the 52 pilot rows, governing case switch and 84.7222% to 108.9286% result using an independent analytical fixture. Separately rerun on the private tables before claiming RFEM compatibility. Include wrong units, an inverted orientation, summary rows and a second member boundary. If the private rerun is unavailable, label support experimental. Fallback is manual mapping.

## 0.9 — Explain revisions that cannot be paired

- Add `src/ecverify/revision_diff.py` and `tests/test_revision_diff.py`. Extend `src/ecverify/cli.py` and `integrations/review/README.md` with an opt-in inventory comparison. Accept two revision schedules with stable ID, section and grade plus the coverage results.
- Distinguish added, removed, section changed, grade changed, case changed and station changed. Show before and after values. Accept renumbering only through an explicit one-to-one map. Unresolved splits or merges need review. Keep inventory findings separate from NEW, OPEN, RESOLVED and WITHIN. In 0.7 a changed section stops comparison. Retain that safeguard for numerical checks.
- Show all inventory findings even if numerical review is blocked. Give each finding a source reference and a corrective action. Never mark a removed member resolved. Run `python -m pytest -q tests/test_revision_diff.py tests/test_review.py` with a resize, renumber, deletion, case removal and ambiguous mapping. Revert the inventory command independently if necessary.

## 0.10 — Compare the current schedule with AutoCAD

- Add `src/ecverify/drawing_audit.py`, `tests/test_drawing_audit.py`, `examples/drawing-marks.csv` and `docs/AUTOCAD.md`. Wire `ecverify audit-marks schedule-B.csv drawing-marks.csv` into `src/ecverify/cli.py`. This works independently of force calculations.
- Use AutoCAD DATAEXTRACTION on a defined block selection. Export individual instances with identical rows uncombined. Map columns to drawing ID, revision, view or level, instance mark, section, optional grade and a locator such as coordinates or a block handle. Record drawing units and extraction scope. Reject grouped counts, ambiguous scopes and mismatched revisions. Match within an explicit scope that expects one occurrence per ID. Preserve leading zeros.
- Flag missing, drawing-only, repeated, blank and conflicting marks. Display raw values beside any explicitly configured aliases. A missing optional field is unchecked. Provide offline HTML and JSON with source rows and locators. Exit 0 for a complete match, 1 for discrepancies and 2 for invalid or incomplete input. Never modify source drawings.
- Run `python -m pytest -q tests/test_drawing_audit.py tests/test_revision_diff.py`. Test a stale B02 section, B02 on two valid levels, a duplicate on one level and an unrelated extra mark. Verify with a real AutoCAD extraction from a synthetic attributed drawing. Correct only the stale label and confirm only its finding disappears. If extraction is unreliable, keep the feature labelled as a CSV comparison.

## Later, only if the pilot identifies a bottleneck

- If reviewers spend most time locating findings, prototype a **separate DXF overlay** in `integrations/review/overlay.py` with `integrations/review/test_overlay.py`. Verify units, origin, rotation and control points. Refuse unknown transforms. Run `python -m pytest -q integrations/review/test_overlay.py` and check plotted alignment in AutoCAD. Keep the HTML list as fallback.
- If exporting dominates, prototype a **read-only RFEM API adapter** in `integrations/rfem/export.py` with `integrations/rfem/test_export.py`. Confirm available licensing and version first. Run `python -m pytest -q integrations/rfem/test_export.py` and compare every supported row against the same model's manual export. Retain file import if the API differs.
- If command-line setup dominates, test a local file picker and report preview before either integration. Do not start with native DWG editing, automatic model changes or expanded design formulas.

## Handoff to the next AI

Start with **0.9 (`revision_diff.py`)** when approved. Read [the CSV contract](../integrations/review/README.md), [RFEM import guide](RFEM.md), [validation scope](VALIDATION.md) and [comparison implementation](../src/ecverify/review.py). Keep runtime dependencies unchanged. Use synthetic data only. Escape source text in HTML, avoid absolute paths in shared reports and never upload project files.

For each PR run the targeted tests above and the following from a development checkout.

```sh
python -m pip install -e ".[dev]"
python -m pytest -q
python -m ruff check src tests integrations/review scripts
python -m mypy src
```

Review the diff, include a reproducible example, record which vendor checks ran and list remaining limitations. Keep the current selected cross-section scope. No complete design, stability, fabrication approval or drawing sign-off is implied.
