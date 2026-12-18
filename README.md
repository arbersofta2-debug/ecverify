# ecverify

<p align="center">
  <img src="docs/hero.svg" alt="ecverify — Eurocode Verification Engine for Python & AI Agents" width="100%">
</p>

[![PyPI version](https://img.shields.io/pypi/v/ecverify.svg)](https://pypi.org/project/ecverify/)
[![PyPI Downloads](https://static.pepy.tech/badge/ecverify)](https://pepy.tech/projects/ecverify)
[![CI](https://github.com/arbersofta2-debug/ecverify/actions/workflows/ci.yml/badge.svg)](https://github.com/arbersofta2-debug/ecverify/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![MCP Server](https://img.shields.io/badge/MCP-stdio%20server-7c3aed.svg)](#openai-codex--mcp-agent-integration)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**Zero-dependency, National-Annex-aware Eurocode structural verification engine & MCP server for Python and AI coding agents.**

`ecverify` provides deterministic, strongly typed, clause-cited civil and structural engineering checks across **seven Eurocode parts** (**EN 1990**, **EN 1992-1-1**, **EN 1993-1-1**, **EN 1993-1-8**, **EN 1995-1-1**, **EN 1997-1**, and **EN 1998-1**). Every check returns a structured `CheckResult` with intermediate formula steps, exact clause citations, embedded vector SVG engineering diagrams, and one-command export to **print-ready HTML5**, **Markdown**, or **JSON**.

- **Interactive Browser Playground:** [https://arbersofta2-debug.github.io/ecverify/](https://arbersofta2-debug.github.io/ecverify/)
- **Sample Multi-Eurocode SVG Report:** [https://arbersofta2-debug.github.io/ecverify/report.html](https://arbersofta2-debug.github.io/ecverify/report.html)

> **Engineering Disclaimer:** `ecverify` is an open-source calculation and verification engine. All structural designs must be independently reviewed and approved by a licensed structural engineer in accordance with local regulations and the applicable National Annex.

---

## Eurocode Coverage Matrix

| Standard | Domain | Implemented Verifications & Clauses |
| :--- | :--- | :--- |
| **EN 1990** | Basis of Design | ULS combinations Eq. `(6.10)` & `(6.10a/b)`, SLS Characteristic/Frequent/Quasi-Permanent, Table A1.1 $\psi$ factors |
| **EN 1992-1-1** | Reinforced Concrete | Beam flexure (`§6.1`, `§9.2.1.1`), shear (`§6.2.2`), stirrups (`§6.2.3`), flat-slab punching (`§6.4`), **column $N$–$M$ interaction + inline SVG (`§6.1`)**, **crack width (`§7.3.4`) & span/depth (`§7.4.2`)**, **2nd-Gen `EN 1992-1-1:2023` (`§8.2.2`) comparator** |
| **EN 1993-1-1** | Structural Steel | **54 European `IPE 80–600` / `HEA 100–600` / `HEB 100–600` profiles**, **lightest-section auto-optimizer**, Table 5.2 classification, bending & shear (`§6.2`), column buckling (`§6.3.1`), LTB (`§6.3.2`), SLS deflection (`§7.2`) |
| **EN 1993-1-8** | Steel Connections | Non-preloaded bolted shear & plate bearing (`Table 3.4`, `M12`–`M30`, Classes `4.6`–`10.9`), fillet weld resistance (`§4.5.3.3`) |
| **EN 1995-1-1** | Timber Structures | Solid (`C16`–`C30`) & Glulam (`GL24h`–`GL32h`) beam bending & shear (`§6.1.6`, `§6.1.7`), **SLS final creep deflection $u_{\text{fin}}$ (`§7.2`, $k_{\text{def}}$)** |
| **EN 1997-1** | Geotechnical | Drained & undrained shallow foundation bearing resistance (`Annex D`, eccentricity $B'/L'$, DA2 $\gamma_{R,v}$) |
| **EN 1998-1** | Seismic | Type 1 & Type 2 horizontal elastic $S_e(T)$ and design $S_d(T)$ response spectra (`§3.2.2.2`, `§3.2.2.5`, Ground A–E) |

Built-in **National Annex (NDP)** presets: `EN` (Recommended), `UK` (BS EN), `DE` (DIN EN), `FR` (NF EN), `IT` (UNI EN / NTC), plus custom `NationalAnnex(...)` overrides.

---

## Why `ecverify`? (For Practicing Engineers & AI Agents)

- **Zero runtime dependencies:** Pure Python 3.10+ (`py.typed`, `mypy --strict`) — installs in milliseconds anywhere (`pip install ecverify`).
- **Print-ready HTML5 calculation sheets:** `ReportBuilder` generates clean PDF-ready HTML calculation packages with PASS/FAIL badges, utilization bars, and inline vector SVG interaction diagrams.
- **Deterministic guardrail for AI coding agents:** LLMs frequently hallucinate partial safety factors and arithmetic in safety-critical structural design. `ecverify schema` emits a strict JSON Schema and `ecverify batch project.json` executes deterministic, clause-cited verifications from declarative JSON specs.

---

## Installation

```bash
pip install ecverify
```

## Quickstart

### 1. Bulk CSV Schedule Verification, Section Auto-Sizing & Gen-2 EC2 Comparison

```bash
# Auto-size & verify an exported ETABS / Robot / Excel member schedule
ecverify csv examples/sample_forces.csv --out results.csv --html report.html --latex report.tex

# Find the lightest IPE section passing M_Ed = 165 kNm, V_Ed = 120 kN with 4.5 m unbraced LTB
ecverify optimize --series IPE --grade S355 --m-ed 165 --v-ed 120 --l-cr 4500 --na UK

# Side-by-side 1st-Gen (EN 1992-1-1:2004) vs. 2nd-Gen (EN 1992-1-1:2023) shear comparison
ecverify compare-gen2 --v-ed 80 --b-w 300 --d 450 --as-l 1256.6 --concrete C30/37

# Declarative JSON batch runner & AI-agent JSON Schema
ecverify batch examples/sample_project.json --html calc_sheet.html
ecverify schema > ecverify.schema.json
```

### 2. Python API + Printable HTML Report with Inline SVG $N$–$M$ Diagram

```python
from ecverify import (
    Concrete,
    RebarSteel,
    ReportBuilder,
    SteelGrade,
    TimberGrade,
    UK_NA,
    check_rc_column_nm,
    check_rc_punching_shear,
    check_shallow_foundation_bearing,
    check_steel_beam_ltb,
    check_timber_beam,
    get_section,
)

c30 = Concrete.from_class("C30/37")
b500 = RebarSteel.from_grade("B500B")
s355 = SteelGrade.from_name("S355")

report = ReportBuilder(
    title="Multi-Material Eurocode Verification Package",
    project="Mixed-Use Frame Building",
    engineer="Lead Structural Engineer",
)
report.add(check_rc_column_nm(950.0, 145.0, 400.0, 400.0, 50.0, 2513.3, c30, b500, na=UK_NA))
report.add(check_rc_punching_shear(420.0, 220.0, 0.008, 0.008, c30, c1_mm=400.0, c2_mm=400.0, na=UK_NA))
report.add(check_steel_beam_ltb(get_section("IPE 300"), s355, 110.0, l_cr_mm=4500.0, c1=1.13, na=UK_NA))
report.add(check_timber_beam(140.0, 360.0, 32.0, 28.0, TimberGrade.from_class("GL28h"), service_class=1))
report.add(check_shallow_foundation_bearing(950.0, 2.0, 2.5, phi_deg=32.0, embedment_d_m=1.2, na=UK_NA))

report.save_html("structural_report.html")
print(report.to_markdown())
```

### 3. Single-Member CLI Checks

```bash
ecverify rc-beam --m-ed 180 --b 300 --d 450 --as-prov 1256.6 --concrete C30/37 --rebar B500B --na UK
ecverify steel-beam --section "IPE 300" --grade S355 --m-ed 165 --v-ed 120
ecverify spectrum --t 0.4 --agr 2.45 --ground C --type 1 --format json
```

---

## OpenAI Codex & MCP Agent Integration

`ecverify` ships with a built-in, zero-dependency **Model Context Protocol (MCP)** stdio server (`ecverify mcp`) exposing `verify_eurocode_member`, `verify_eurocode_batch`, and `evaluate_en1998_spectrum` as deterministic guardrails so AI coding agents never hallucinate safety-critical structural math.

**OpenAI Codex CLI (`~/.codex/config.toml`):**

```toml
[mcp_servers.ecverify]
command = "ecverify"
args = ["mcp"]
```

**Claude Code / Cursor / MCP JSON config:**

```json
{
  "mcpServers": {
    "ecverify": {
      "command": "ecverify",
      "args": ["mcp"]
    }
  }
}
```

## Contributing & Benchmark Verification

Every calculation module is tested against hand-calculated Eurocode benchmarks in `tests/verification/`. Contributions of new clauses, National Annexes, and worked examples are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## License

MIT — see [LICENSE](LICENSE).
