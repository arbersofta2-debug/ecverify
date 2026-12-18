## Scope

Find a separate worked example for `check_rc_crack_width`: direct crack width for the implemented rectangular RC case under a quasi-permanent moment. The code trace refers to first-generation EN 1992-1-1 7.3.4, Eqs. (7.8–7.11). This is distinct from the JRC beam shear and punching regressions.

## Target paths

`src/ecverify/sls.py`; new `tests/verification/test_rc_crack_width_benchmark.py`.

## Acceptance criteria

- [ ] Record the reference edition, page, inputs, bar diameter, cover, and load-duration assumptions if supplied.
- [ ] Assert independently reported crack width in mm, and relevant intermediate values only when available, with a justified rounding tolerance.
- [ ] Keep this a verification PR unless a mismatch reproduces a separate documented bug.

## Run the proposed test

After adding the named test from the repository root:

```console
python -m pytest tests/verification/test_rc_crack_width_benchmark.py -q
```

See the [contributor guide](https://github.com/arbersofta2-debug/ecverify/blob/main/CONTRIBUTING.md) and [worked benchmark suite](https://github.com/arbersofta2-debug/ecverify/tree/main/tests/verification).
