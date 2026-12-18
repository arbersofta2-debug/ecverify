## Scope

The worked timber benchmark is a resistance case. Find a worked example for the action and creep assumptions used by `check_timber_beam_deflection`, whose trace cites EN 1995-1-1 7.2 and 2.2.3, Eq. (2.2).

## Target paths

`src/ecverify/sls.py`; new `tests/verification/test_timber_creep_benchmark.py`.

## Acceptance criteria

- [ ] Record the section, span, load components, timber grade, service class and relevant action combination from the example.
- [ ] Assert the published instantaneous and final deflections in mm where provided; state the reference and tolerance.
- [ ] Do not infer a creep factor solely from the material grade.

## Run the proposed test

After adding the named test from the repository root:

```console
python -m pytest tests/verification/test_timber_creep_benchmark.py -q
```

See the [contributor guide](https://github.com/arbersofta2-debug/ecverify/blob/main/CONTRIBUTING.md) and [worked benchmark suite](https://github.com/arbersofta2-debug/ecverify/tree/main/tests/verification).
