## Scope

The existing worked spectrum test exercises Type 1. Select a Type 2 example for the elastic branch of `elastic_response_spectrum`. The implementation identifies EN 1998-1 Table 3.3 and the elastic curve equations (3.2–3.5); make sure the source uses compatible ground type and damping.

## Target paths

`src/ecverify/en1998.py`; new `tests/verification/test_type2_spectrum_benchmark.py`.

## Acceptance criteria

- [ ] Declare the reference edition, ground class, damping, period and acceleration units.
- [ ] Pin independently reported spectral ordinates in the supported regions covered by the source; add a boundary case if documented.
- [ ] Do not use ecverify to compute the expected values.

## Run the proposed test

After adding the named test from the repository root:

```console
python -m pytest tests/verification/test_type2_spectrum_benchmark.py -q
```

See the [contributor guide](https://github.com/arbersofta2-debug/ecverify/blob/main/CONTRIBUTING.md) and [worked benchmark suite](https://github.com/arbersofta2-debug/ecverify/tree/main/tests/verification).
