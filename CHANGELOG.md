# Changelog

All notable changes to `ecverify` will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.10.0] - 2026-12-21

- Added a portable Windows x64 app with a sample project, drag-and-drop RFEM table batches and editable member and load case labels.
- Show missing pairs, section changes, mismatched stations and signed My and Vz differences. Block comparisons with different lengths or end nodes.
- Export a complete PDF with source rows and file hashes. Desktop dependencies stay separate from the Python package.

## [0.9.0] - 2026-12-20

- Added `ecverify diff` with independent scopes, explicit one-to-one renumbering, source lines, actions and text or JSON output.
- Added optional signed force comparisons and RFEM member lists with receipt checks and source row lookup. Incompatible declared conventions block affected force comparisons.
- Kept numerical review strict and independent of inventory comparison.

## [0.8.0] - 2026-12-19

- RFEM imports reject reused source files and ambiguous length metadata. Output receipts protect unrelated files and manually edited schedules, including failed-run diagnostics.

### Added
- **Independent Result Coverage Validation (`coverage.py`, `ecverify coverage`):** Validate baseline and revised steel force CSV schedules against an independent versioned JSON scope (`examples/review-scope.json`) without deriving expected keys from either input. Reports missing members, missing load cases, missing stations, unexpected rows (with reason and source line numbers), duplicate equivalent decimal stations (preserving all source lines), and omissions shared by both revisions (`--format text` and `--format json`), with no false structural verdict.
- **Dlubal RFEM 6 Member Internal-Forces TSV Importer (`rfem_table.py`, `ecverify import-rfem`):** Import single-member, single-static-case RFEM 6 `Results by Member -> Internal Forces` tab-separated tables via explicit versioned manifests (`mapping.json`). Includes SI unit conversion (`m`/`cm`/`mm`, `kN`/`N`/`MN`, `kNm`/`Nm`/`Nmm`/`kNcm`/`MNm`), column-10 section/length and end-node cross-checks, mandatory non-zero signed preview verification, recognition and audited exclusion of extrema/envelope/separator rows, explicit rejection of blank force cells, duplicate stations, second-member boundaries, and non-zero `N`/`Vy`/`MT`/`Mz`, SHA-256 row-level traceability (`audit.json`, `mapping_audit.csv`), and pre-promotion scope coverage gating with isolated `<out>/failed/` diagnostics.
- Added [`docs/RFEM.md`](docs/RFEM.md), [`examples/review-scope.json`](examples/review-scope.json), and the two-member synthetic end-to-end demo [`examples/rfem_import_demo.py`](examples/rfem_import_demo.py).
- Improved CLI `--help` examples, exit-code documentation, and structured input-validation error diagnostics across `ecverify` subcommands. Runtime dependencies remain empty.

## [0.7.0] - 2026-12-19

- Compare mapped major-axis steel force schedules with `ecverify review`.
- Filter standalone HTML by status, inspect governing cases and export JSON with `--format json`.
- Generate an optional synthetic eight-beam DXF using the same statuses as the report.
- Reject duplicate or unmatched stations, unsupported actions and ambiguous numeric input.
- Show the installed version with `ecverify --version`. Runtime dependencies remain empty.

## [0.6.0] - 2026-12-18

### Added
- **Full 54-Profile European Steel Catalog & Auto-Optimizer (`en1993.py`):** All standard `IPE 80–600`, `HEA 100–600`, and `HEB 100–600` profiles (`list_sections`, `make_rolled_isection`), plus `optimize_steel_section` (`ecverify optimize`) to select the lightest passing profile automatically.
- **CSV / ETABS / Robot Bulk Runner & `anaStruct` 2D Frame Bridge (`csv_runner.py`):** `ecverify csv examples/sample_forces.csv` verifies and auto-sizes entire member schedules (`AUTO:IPE`, `AUTO:HEB`) and `check_anastruct_system` verifies solved `anaStruct` frame models directly.
- **SLS Deflection, RC Crack Width & Load-to-Beam Solver (`sls.py`):** `check_steel_beam_deflection`, `check_timber_beam_deflection` (with creep $k_{\text{def}}$), `check_rc_span_to_depth` (§7.4.2 Eq. 7.16), `check_rc_crack_width` (§7.3.4 Eq. 7.8–7.11), and `design_steel_beam_from_loads`.
- **1st-Gen (`2004`) vs. 2nd-Gen (`EN 1992-1-1:2023`) Comparator (`gen2.py`):** `compare_ec2_shear_generations` (`ecverify compare-gen2`) compares 2004 empirical shear (§6.2.2) against 2023 CSCT shear (§8.2.2 Eq. 8.27/8.28).
- **Jupyter Rich HTML (`_repr_html_()`) & LaTeX Export (`to_latex()` / `save_latex()`):** Inline notebook rendering, LaTeX appendix output, and `handcalcs`-style step substitutions.
- Added `CODE_OF_CONDUCT.md` (Contributor Covenant v2.1) and `.github/dependabot.yml`.

## [0.5.0] - 2026-12-18

### Added
- **Built-in Model Context Protocol Server (`ecverify mcp`):** Zero-dependency JSON-RPC 2.0 stdio MCP server exposing deterministic Eurocode verification tools (`verify_eurocode_member`, `verify_eurocode_batch`, `evaluate_en1998_spectrum`) for OpenAI Codex, Claude Code, and Cursor.
- **EN 1993-1-8 (Steel Connections):** Bolted shear & plate bearing checks (`check_bolted_shear_connection`, M12–M30, Classes 4.6–10.9, Table 3.4) and fillet weld resistance (`check_fillet_weld`, §4.5.3.3).
- **Interactive Web Playground (`web/index.html`) & README Hero SVG (`docs/hero.svg`):** Zero-install browser Eurocode calculator auto-deployed via GitHub Pages alongside the full multi-Eurocode SVG report.

## [0.4.0] - 2026-12-18

### Added
- **EN 1992-1-1 (§6.1 Column $N$–$M$ Interaction + SVG Diagram):** `check_rc_column_nm` computes strain-compatibility axial-moment interaction envelopes, enforces §6.1(4) minimum eccentricity, and embeds zero-dependency inline vector SVG $N$–$M$ diagrams in HTML reports.
- **EN 1995-1-1 (Timber Structures):** `TimberGrade` (`C16`–`C30`, `GL24h`–`GL32h`) and `check_timber_beam` (§6.1.6 bending & §6.1.7 shear with $k_{\text{mod}}$, $k_h$, $k_{cr}$).
- **Declarative JSON Batch Engine & AI Guardrail Schema (`ecverify batch`, `ecverify schema`):** Run multi-member JSON project specifications directly from the CLI or AI coding agents.
- Live GitHub Pages demo report workflow (`.github/workflows/pages.yml`) and `examples/sample_project.json`.

## [0.3.0] - 2026-12-18

### Added
- **ReportBuilder (`ecverify.report`):** Multi-check Markdown and print-ready HTML5 engineering calculation sheets (`to_html()`, `to_markdown()`, `save_html()`, `save_markdown()`) with PASS/FAIL badges and utilization bars.
- **EN 1992-1-1 (§6.4):** Flat-slab punching shear check (`check_rc_punching_shear`) for rectangular and circular columns at control perimeter $u_1 = 2d$ and column-face strut crushing $v_{Rd,\max}$ at $u_0$.
- **EN 1993-1-1 (§6.3.2.3):** Rolled steel beam Lateral-Torsional Buckling (`check_steel_beam_ltb`) with $I_t$ / $I_w$ section properties, $M_{cr}$, and rolled-section LTB curves.

## [0.2.0] - 2026-12-17

### Added
- **EN 1997-1 (Annex D):** Drained and undrained shallow foundation bearing resistance (`check_shallow_foundation_bearing`) with eccentricity effective area ($B'$, $L'$) and DA2 $\gamma_{R,v}$ support.
- **EN 1993-1-1 (§6.3.1):** Steel column flexural buckling (`check_steel_column_buckling`) with automatic Table 6.2 buckling curve selection (`a0`–`d`) and minor-axis inertia $I_z$ for all catalog profiles.
- **EN 1992-1-1 (§6.2.3):** RC beam shear stirrup design & concrete strut crushing check (`design_rc_beam_stirrups`).
- End-to-end multi-Eurocode worked example in `examples/building_frame_check.py`.
- GitHub Issue templates and CI/license badges.

## [0.1.0] - 2026-12-17

### Added
- Core `NationalAnnex` presets (`EN`, `UK`, `DE`, `FR`, `IT`), `CalcStep`, and `CheckResult` with Markdown and JSON export.
- **EN 1990:** ULS (Eq. 6.10, 6.10a/b) and SLS (Characteristic, Frequent, Quasi-Permanent) load combination generator with Table A1.1 $\psi$ factors.
- **EN 1992-1-1:** Concrete (C12/15–C50/60) and rebar (B500A/B/C, B450C) models, rectangular RC beam flexure design/check (§6.1), and shear resistance without shear reinforcement (§6.2.2).
- **EN 1993-1-1:** Steel grades (S235–S460), European IPE/HEA/HEB section catalog, Table 5.2 cross-section classification, and bending/shear interaction checks (§6.2.5, §6.2.6, §6.2.8).
- **EN 1998-1:** Type 1 and Type 2 horizontal elastic and design response spectra (§3.2.2.2, §3.2.2.5).
- CLI entrypoint (`ecverify`) and benchmark verification test suite.
