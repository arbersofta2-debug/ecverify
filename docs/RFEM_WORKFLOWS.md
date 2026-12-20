# RFEM 6 revision review

Start with engineers who issue steel beam revisions from RFEM and currently compare two spreadsheets. The useful question is “Which members should I reopen, and which rows explain why?” A forum question indicates a task someone found difficult. It does not establish a software defect, prevalence or willingness to pay.

## Evidence and proposed responses

| Reported task | Response and test | Status |
|---|---|---|
| [Compare sections in Excel and collect changed member numbers](https://community.dlubal.com/t/versionsvergleich-von-modellen/2950) | Report section changes with both line sets and separate A and B selection lists. Verify the IPE 300 to 330 example. | 0.9 on schedules or separate imports |
| [Locate load redistribution across many members](https://community.dlubal.com/t/wie-vergleicht-man-effizient-modelle/1911) | Show signed My and Vz pairs at common stations. Next group absolute changes by component and show the governing rows for each group. Test sign reversals and zero baselines. | 0.9 pairs only |
| [Choose output spacing](https://community.dlubal.com/t/ergebnisausgabe-abstand-definieren/2741) | List unmatched stations and independently expected stations. Test a missing midpoint on both sides. Never interpolate. | 0.9 |
| [Interpret local coordinate systems](https://community.dlubal.com/t/read-coordinates-of-local-x-y-z-axes-of-a-member/2211) | Skip force comparisons for conflicting axis or sign declarations. Next capture actual orientation vectors and end IDs. Test a rotated section with unchanged nodes. | 0.9 declarations only |
| [Reconcile extreme rows with raw results](https://community.dlubal.com/t/derive-total-rows-from-get-results-data/3945) | Keep summary rows separate from station samples. Compare GUI extrema against the same case and station selection before adding an API path. | Limited TSV support |
| [Identify missing metadata across result methods](https://community.dlubal.com/t/columns-differ-in-results-from-get-results-and-get-result-table-methods/3598) | Preserve stable object numbers and case metadata separately. Test two cases sharing the same display name. | Proposed |
| [Reduce repeated result requests](https://community.dlubal.com/t/reducing-number-of-requests-for-get-result-table/883) | Fetch one selected set per result type where possible. Measure requests, elapsed time and missing keys against a manual export. | Proposed |
| [Filter support reactions by combination](https://community.dlubal.com/t/retrieving-support-forces-of-load-combinations-only/2053) | Build a separate node and combination register. Test CO1 versus CO10 and exclude load cases. Keep reaction signs explicit. | Proposed |
| [Calculate foundation tilt from nodal results](https://community.dlubal.com/t/further-processing-of-results/2174) | Pair nodal displacements for the same combination, units and reference system. Reject zero separation and unrelated extrema. | Later, separate module |
| [Find nearly coincident nodes](https://community.dlubal.com/t/merge-identical-nodes-in-rfem/2360) | List nearby node pairs with distances and connectivity under a user-specified tolerance. Include intentional releases in tests. Never merge automatically. | Later |
| [Resolve Tekla section conversion trouble](https://community.dlubal.com/t/issues-with-export-from-tekla-to-rfem/2423) | Compare source and imported section designations with a reviewed conversion table. Flag collisions and unmapped profiles. | Later |
| [Export forces along one member in RFEM 5](https://community.dlubal.com/t/como-exportar-a-excel-valores-de-solicitaciones-a-lo-largo-de-una-barra/4339) | Explain the difference between a station series and extrema in the export checklist. Require separate RFEM 5 fixtures before supporting it. | Older-version signal only |

## Existing tools and lessons

| Tool | What to learn | Choice for ecverify |
|---|---|---|
| [Dlubal CALC Compare RFEM Models](https://calc.dlubal.com/en/skill/000154-rfem-model-compare) | Compares inputs in two open models and ranks differences. | Complement input checking with reproducible result comparisons from saved files. |
| [rfem-dashboard](https://github.com/bradleycarver/rfem-dashboard) | Steel bridge iteration history, metrics and joint forces. | Keep snapshots useful outside a dashboard. Provide the exact case and row behind each change. |
| [VIKTOR RFEM integration](https://github.com/viktor-platform/sample-RFEM-integration) | A truss application connects to RFEM through a worker. | Separate extraction from review so a colleague can repeat the comparison without running RFEM. |
| [Tekton](https://github.com/gramaziokohler/tekton) | A common structural model across analysis tools with timber workflows. | Keep a small data contract for steel results and validate each adapter independently. |
| [Dlubal RFEM Python Client](https://github.com/dlubal-software/RFEM_Python_Client) | SOAP examples show how to automate model operations. | Evaluate the [current results API](https://apidocs.dlubal.com/source/rst_examples/rfem/results/results_access.html) and [filters](https://apidocs.dlubal.com/source/rst_examples/rfem/results/results_filtering.html) against a named RFEM build before choosing an adapter. |

These are documented capabilities. No comparative benchmark or code audit was performed. The search did not establish that any one tool covers this entire workflow.

## Next experiment for 0.10

1. **Simplify independent imports.** Version 0.9 already compares two independently imported schedules. Start with the [resize example](RFEM.md#compare-a-resize-or-changed-rfem-number). Test a read-only batch workflow that takes two manifests, stamps the model revisions and verifies both receipts before comparing. Prevent reuse of stale successful outputs after a failed export. Label incomplete exports and make gaps inspectable without promoting them to numerical review.
2. **Reduce preparation time.** Try a supported multi-member export on a synthetic three-beam model before building an optional API adapter. Capture raw and normalized rows. Test swapped files, changed member numbers, repeated headers, mixed units, opposite node order, partial exports and a changed section. Reject unknown layouts. Require independent confirmation of source identity. Keep installation of the core offline and dependency-free.
3. **Make large reports usable.** Group by member, list largest absolute changes separately for My and Vz with signed pairs, and retain all rows in JSON. Include copyable RFEM numbers, scope gaps and a printable report. Avoid percentages near zero. Make blocked cases prominent. A file difference alone cannot establish a load path or a design conclusion.
4. **Pilot before extending to reactions or drawings.** Give three RFEM reviewers two equivalent synthetic exercises in alternating order, manual and assisted. Plant a resize, documented renumbering, omitted case and unexplained absence. Time export preparation through locating the last row. Require all four found, zero false resolutions and at least two reviewers saving 25% each. Record time spent exporting separately. If preparation dominates, prioritize extraction. If locating changes dominates, prioritize the report. These are targets, not measured savings.

See the [import limits](RFEM.md) and [working examples](../integrations/review/README.md).
