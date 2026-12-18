# Contributing to ecverify

## Add a National Annex preset in about 10 minutes

This is the edit-and-test loop **after** you have the applicable National Annex and an independently worked example. Source discovery and engineering verification take longer. A preset covers only the parameters represented in `NationalAnnex`; it is not a full implementation of a country’s Annex. `EN`, `UK`, `DE`, `FR`, and `IT` already exist.

1. In [`src/ecverify/core.py`](src/ecverify/core.py), add a `NationalAnnex` instance beside the existing presets and register it in `NATIONAL_ANNEXES`. Give it an uppercase code and a descriptive name. Explicitly enter every verified non-default value; note the exact publication, edition, standard part and clause/table next to those values. Verify any inherited EN defaults relevant to your change. Do not silently imply support for parameters you did not check.
2. In [`tests/verification/`](tests/verification/), copy the shape of an existing benchmark. Test name lookup and run at least one calculation that actually uses a changed parameter. Assert the independent expected result in the correct units with a justified tolerance; cite the example and use only material you can share.
3. If you expose the preset at package level, add it to the imports and `__all__` in [`src/ecverify/__init__.py`](src/ecverify/__init__.py). Check [`src/ecverify/cli.py`](src/ecverify/cli.py) for help text enumerating the available preset codes. Open a PR describing the exact supported scope and any unverified parameters.

From the repository root, run this PowerShell setup and check the existing UK baseline before changing the preset code:

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -e ".[dev]"
& $py -c "from ecverify import get_national_annex; assert get_national_annex(' uk ').code == 'UK'"
& $py -m ecverify.cli rc-beam --m-ed 50 --b 300 --d 450 --as-prov 804 --na UK --format json
& $py -m pytest tests/verification -q
```

After the edit, repeat the lookup and CLI check with your new code in place of `UK`, using inputs valid for the check you added. Run the complete CI checks before opening the PR:

```powershell
& $py -m ruff check src tests
& $py -m mypy src
& $py -m pytest -v
```

For other calculation changes, use explicit SI engineering units in parameter names, source nationally determined values from `NationalAnnex` where supported, and cite the edition, clause and equation where applicable. Never rely on a self-derived output as the only benchmark. For bugs and requests, use the [issue forms](.github/ISSUE_TEMPLATE/).
