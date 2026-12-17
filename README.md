# ecverify

[![CI](https://github.com/arbersofta2-debug/ecverify/actions/workflows/ci.yml/badge.svg)](https://github.com/arbersofta2-debug/ecverify/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**Zero-dependency, National-Annex-aware Eurocode structural verification and calculation trace engine for Python.**

`ecverify` provides strongly typed, clause-cited civil & structural engineering checks for **EN 1990**, **EN 1992-1-1** (reinforced concrete), **EN 1993-1-1** (structural steel), **EN 1997-1** (geotechnical shallow foundations), and **EN 1998-1** (seismic response spectra). Every check returns a structured `CheckResult` with intermediate calculation steps, exact Eurocode clause references, and one-line Markdown or JSON report export.

> **Engineering Disclaimer:** `ecverify` is an open-source calculation and verification library. All structural designs must be independently reviewed and approved by a qualified licensed structural engineer in accordance with local regulations and the applicable National Annex.

## Why `ecverify`?

- **Zero runtime dependencies:** Pure Python 3.10+ with `py.typed` — embeds cleanly in Jupyter notebooks, Streamlit apps, FreeCAD/BlenderBIM (Bonsai), or CI pipelines.
- **National Annex (NA) aware:** Built-in NDP presets (`EN`, `UK`, `DE`, `FR`, `IT`) plus custom `NationalAnnex` overrides (`alpha_cc`, `gamma_c`, `gamma_s`, `gamma_m0`, `xi`, etc.).
- **Auditable calculation traces:** Every check records formula steps and Eurocode clause citations and renders directly to Markdown or JSON.
- **Verified against worked examples:** Includes a dedicated `tests/verification/` suite checking formulas against published Eurocode benchmarks.

## Installation

```bash
pip install ecverify
```

For local development:

```bash
pip install -e ".[dev]"
pytest
```

## Quickstart

### 1. Reinforced Concrete Beam Flexure & Shear (EN 1992-1-1)

```python
from ecverify import Concrete, RebarSteel, UK_NA
from ecverify.en1992 import check_rc_beam_flexure, check_rc_beam_shear

concrete = Concrete.from_class("C30/37")
rebar = RebarSteel.from_grade("B500B")

flexure = check_rc_beam_flexure(
    m_ed_knm=180.0,
    b_mm=300.0,
    d_mm=450.0,
    as_prov_mm2=1256.6,  # 4 Ø20
    concrete=concrete,
    rebar=rebar,
    na=UK_NA,
)
print(flexure.to_markdown())

shear = check_rc_beam_shear(
    v_ed_kn=95.0,
    b_w_mm=300.0,
    d_mm=450.0,
    as_l_mm2=1256.6,
    concrete=concrete,
    na=UK_NA,
)
print(f"Shear utilization: {shear.utilization:.2%} (passed={shear.passed})")
```

### 2. Steel I-Section Bending & Shear (EN 1993-1-1)

```python
from ecverify.en1993 import SteelGrade, get_section, check_steel_beam_bending_shear

result = check_steel_beam_bending_shear(
    section=get_section("IPE 300"),
    grade=SteelGrade.from_name("S355"),
    m_ed_knm=165.0,
    v_ed_kn=120.0,
)
print(result.to_markdown())
```

### 3. Load Combinations (EN 1990) & Seismic Spectrum (EN 1998-1)

```python
from ecverify.en1990 import Action, generate_uls_combinations
from ecverify.en1998 import elastic_response_spectrum

uls = generate_uls_combinations(
    permanent=[Action("Self-weight", 12.0, kind="G")],
    variable=[
        Action("Imposed (Cat A)", 8.0, kind="Q", category="A"),
        Action("Wind", 5.0, kind="Q", category="wind"),
    ],
)
print(f"Governing ULS: {uls.governing.name} = {uls.governing.value:.2f}")

se = elastic_response_spectrum(t_s=0.4, a_gr_ms2=2.45, ground_type="C", spectrum_type=1)
print(f"Se(0.4s) = {se.se_ms2:.3f} m/s^2 ({se.branch})")
```

### 4. Command-Line Interface

```bash
ecverify rc-beam --m-ed 180 --b 300 --d 450 --as-prov 1256.6 --concrete C30/37 --rebar B500B --na UK
ecverify steel-beam --section "IPE 300" --grade S355 --m-ed 165 --v-ed 120
ecverify spectrum --t 0.4 --agr 2.45 --ground C --type 1 --format json
```

## Contributing & Verification

We welcome contributions of new Eurocode clauses, National Annex presets, and published benchmark verification tests. See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## License

MIT — see [LICENSE](LICENSE).
