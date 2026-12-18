## Scope

The registry has no Netherlands preset code (`NL`). Scope a first contribution to the parameters for the implemented first-generation EN 1992-1-1 rectangular flexure check: confirm `alpha_cc`, `gamma_c`, and `gamma_s` before creating the preset. Use the Dutch Annex that applies to the chosen reference example. The check’s trace identifies the design concrete strength under 3.1.6 and design rebar yield strength under 3.2.7; these are starting points for research, not claims about Dutch values.

## Target paths

`src/ecverify/core.py`; new `tests/verification/test_national_annex_nl.py`; update CLI help if needed.

## Acceptance criteria

- [ ] Cite the primary Dutch publication, edition and precise source for each parameter used by the test. Avoid guessing differences from EN defaults.
- [ ] Resolve `NL` in the registry and check a published or independently calculated flexure case with expected resistance in kNm and a justified tolerance. If the selected values equal the EN defaults, document that verified parity.
- [ ] State the narrow verified scope; leave unsourced fields out of coverage claims.

## Run the proposed test

After adding the named test from the repository root:

```console
python -m pytest tests/verification/test_national_annex_nl.py -q
```

See the [contributor guide](https://github.com/arbersofta2-debug/ecverify/blob/main/CONTRIBUTING.md) and [worked benchmark suite](https://github.com/arbersofta2-debug/ecverify/tree/main/tests/verification).
