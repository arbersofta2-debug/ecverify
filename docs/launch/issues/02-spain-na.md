## Scope

The registry has no Spain preset code (`ES`). Start with one implemented first-generation EN 1992-1-1 beam flexure case and source `alpha_cc`, `gamma_c`, and `gamma_s` for the exact adopted edition. The trace points to 3.1.6 and 3.2.7 for the design strengths; confirm the relevant Spanish documents rather than assuming their values.

## Target paths

`src/ecverify/core.py`; new `tests/verification/test_national_annex_es.py`; update CLI help if needed.

## Acceptance criteria

- [ ] Cite the edition and exact Spanish source for each value used by the example; document applicable inherited values too.
- [ ] Resolve `ES` in the registry and pin independent flexure output in kNm, stating the tolerance and inputs.
- [ ] Do not claim an unverified value differs from EN, and do not present the preset as complete country coverage.

## Run the proposed test

After adding the named test from the repository root:

```console
python -m pytest tests/verification/test_national_annex_es.py -q
```

See the [contributor guide](https://github.com/arbersofta2-debug/ecverify/blob/main/CONTRIBUTING.md) and [worked benchmark suite](https://github.com/arbersofta2-debug/ecverify/tree/main/tests/verification).
