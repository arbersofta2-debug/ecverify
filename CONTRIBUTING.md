# Contributing to ecverify

## Five-minute National Annex scaffold

Start from the repository root. The five-minute target is for getting oriented and scaffolding a change **once the development environment is set up**. Finding the applicable Annex, confirming the publication edition and independently checking the engineering values take longer. A preset covers only the fields in `NationalAnnex`, not a complete national implementation. The existing codes are `EN`, `UK`, `DE`, `FR`, and `IT`.

### One-time Windows setup

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -e ".[dev]"
```

### Start with a working example

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -c "from ecverify import get_national_annex; assert get_national_annex(' uk ').code == 'UK'"
& $py -m ecverify.cli rc-beam --m-ed 50 --b 300 --d 450 --as-prov 804 --na UK --format json
& $py -m pytest tests/verification/test_eurocode_benchmarks.py -k flexure_benchmark_uk_na -q
```

The CLI baseline reports `passed: true`, demand `50.0` kNm and capacity `145.324363` kNm. This small smoke check is not a new independent benchmark.

1. In [`src/ecverify/core.py`](src/ecverify/core.py), use an existing preset as the shape for a `NationalAnnex` instance, then register the uppercase code in `NATIONAL_ANNEXES`. Do not register placeholder numbers. For a concrete flexure issue, for example, start by confirming `alpha_cc`, `gamma_c`, and `gamma_s` for the chosen edition and scope. Record the publication, edition, clause/table and rationale for any inherited EN values used by the example. Do not imply coverage of unverified fields.
2. Add a benchmark in [`tests/verification/`](tests/verification/) with a lookup assertion and an independently obtained expected result for a check that uses those parameters. State the units, source and tolerance. The [validation page](docs/VALIDATION.md) shows how the published comparisons are separated from internal regression tests.
3. If exposing the preset at package level, update imports and `__all__` in [`src/ecverify/__init__.py`](src/ecverify/__init__.py). Update [`src/ecverify/cli.py`](src/ecverify/cli.py) if it enumerates preset codes. After changing the code, repeat the CLI baseline with your own sourced inputs and new preset code.

For any calculation change, use explicit SI engineering units in input names, cite the applicable edition and clause/equation, and include an independent reference for benchmark claims. Run the same lint, type and full test checks as CI before asking for review:

```powershell
& $py -m ruff check src tests
& $py -m mypy src
& $py -m pytest -v
```

Use the [issue forms](.github/ISSUE_TEMPLATE/) to report a bug or request a check.
