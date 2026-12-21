# ecverify Desktop 0.10.0 for Windows x64

[**Download ecverify-0.10.0-win64.exe**](https://github.com/arbersofta2-debug/ecverify/releases/download/v0.10.0/ecverify-0.10.0-win64.exe) · [View the sample PDF](https://github.com/arbersofta2-debug/ecverify/releases/download/v0.10.0/example.pdf) · [Checksums and notices](https://github.com/arbersofta2-debug/ecverify/releases/tag/v0.10.0)

Save the EXE and double-click it. The source archives are for developers. This preview is unsigned. If your office blocks unsigned software, ask IT to review the release and its SHA-256 checksum before running it.
The portable application bundles its runtime and works offline. No Python setup, administrator rights, RFEM connection or mapping files are needed. Allow a few seconds for first launch.

## 1. Load the built-in project

Click **Try sample project**. The eight synthetic tables cover two members and two cases per revision. Look for **4 pairs** and **0 one-sided**. Tick the confirmation box at the lower left to enable **Compare revisions**, then click it.

![Four matched pairs with editable member and case labels and confirmation box](inputs.png)

## 2. Trace a change to its source

Expect 48 paired stations and 24 changes. Sort by **Largest |Δ My|**. Beam B02, LC2 at 3 m changes from 162 to 243 kN·m. Desktop retains the original signs. The earlier CLI example explicitly reversed My in its manifest.

![Sample results with B02 LC2 at the top and row numbers at the right](results.png)

Select the first result. **Rows A / B** reads **7 / 7**. Open row 7 in each of the two files named below the table to check the values. Choose **Save full PDF** to share the comparison, then **Edit inputs** and **Reset** to leave the sample.

## 3. Compare your own files

1. In RFEM 6.14, open **Results by Member → Internal Forces**. Select one member and one static load case. Copy the ten data columns without headings, including the end nodes, all stations and the section description with length. Use the English layout, decimal points and m, kN, kN·m. Save each table as UTF-8 tab-separated TXT or TSV. See [a sample](demo/A/B02_A_LC2.txt).
2. Save the first revision in one folder and the second in another. Use the same member mark and case in both, such as `B02_LC2.tsv`. Optional A/B markers also work, for example `A_B02_LC2.txt` and `B02_B_LC2.txt`.
3. Drag files or folders onto **Baseline** and **Revision**. Each folder includes only top-level TXT and TSV files. Other extensions in folders are ignored. Each drop adds its entire batch or shows the first error and adds nothing. Limits are 1,000 files, 8 MB per file and 50,000 detail rows across both sides.
4. Double-click the member or case cell to correct a suggestion or supply missing labels. Labels are case-sensitive. Check the pairing in RFEM. Equal labels must refer to the same physical beam and loading. Verify units, local axes, origin, sign convention and station sampling. Check the confirmation box and select **Compare revisions**.
5. Filter by member or case, sort by absolute force change and select any row to inspect the source tables. **Save full PDF** writes all results, including hidden rows, plus a file register with SHA-256 hashes. Check file names before sharing. **Edit inputs** returns to the tables. **Reset** clears the session without changing source files.

## Interpret the results

- **Changed** and **Same** compare signed My and Vz at identical stations. Δ is B minus A. No interpolation, rounding tolerance or sign normalization is applied.
- **Only A / Only B** means a member and case pair appears on just one side. **Station A / Station B** indicates an unmatched station within a shared pair. Check export completeness and renumbering.
- **Section** flags a profile change. **Blocked** means length or ordered end node IDs differ. Forces are skipped for that pair.
- This is a file comparison. A shared omission, silently rotated local axes, incorrect units or mislabeled cases can go undetected. The CLI retains its separate independent scope and preview checks. Desktop does not run structural resistance checks or approve a design.
- Accepted profiles follow the ecverify section catalog. N, Vy, MT and Mz must be zero. Multiple members and cases are imported as separate tables in a batch. Combined result blocks, Excel sheets, envelopes, other export layouts and binary RF6 models are unsupported.

## If a comparison stalls

| What you see | What to check |
| --- | --- |
| Compare button disabled | Load both sides, fill blank member and case cells, then reconfirm after editing. |
| Unexpected one-sided pair | Compare both filenames and case labels. Correct a typo only after checking the original RFEM tables. |
| Batch skipped | Fix the named file and drop the batch again. Check tabs, decimal points, end nodes and units against the sample. |
| Zero changed stations | Inspect the flags and paired count. Check the expected member and case list independently. |

## Developer build

Use 64-bit Python 3.12 on Windows in a fresh virtual environment, from the repository root.

```powershell
python -m pip install -e . -r desktop/requirements.txt
python -m pytest desktop
python desktop/package_windows.py
```

The script builds a windowed executable in `dist/windows` and runs its bundled example and PDF self-test from a temporary working directory with Python directories removed from PATH. The GUI dependencies are isolated from the Python package. For release distribution include the applicable third-party notices and review signing requirements.
