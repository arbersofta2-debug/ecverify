# Contributing to `ecverify`

Thank you for contributing to `ecverify`!

## Engineering Standards for Pull Requests

Every new Eurocode calculation or National Annex preset must meet these requirements:

1. **Clause citations:** Cite the exact Eurocode part, section, and equation number (e.g., `EN 1992-1-1 §6.2.2 Eq. (6.2a)`).
2. **Explicit units:** Name all numeric parameters with SI engineering unit suffixes (`_mm`, `_mm2`, `_mpa`, `_kn`, `_knm`, `_s`, `_ms2`).
3. **National Annex awareness:** Never hardcode nationally determined parameters (NDPs); read them from `NationalAnnex`.
4. **Verification test:** Add at least one benchmark test in `tests/verification/` checked against a published Eurocode worked example or textbook with the citation in the docstring.

## Local Setup

```bash
pip install -e ".[dev]"
pytest
ruff check src tests
mypy src
```

## Reporting Bugs

Please open a GitHub issue with:
- Input parameters and National Annex used
- Expected result (with Eurocode clause or worked-example reference)
- Actual `ecverify` output (`.to_dict()` or `.to_markdown()`)
