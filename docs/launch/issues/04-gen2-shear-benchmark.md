## Scope

Find an independent source for the no-stirrup shear check used by `compare_ec2_shear_generations` and implemented in `check_rc_beam_shear_ec2_2023`. The latter reports EN 1992-1-1:2023 8.2.2, Eqs. (8.27/8.28). Do not reuse the first-generation JRC beam worked example as second-generation validation.

## Target paths

`src/ecverify/gen2.py`; new `tests/verification/test_gen2_shear_benchmark.py`.

## Acceptance criteria

- [ ] Cite the independent second-generation example, edition and page; map the inputs without changing the reference assumptions.
- [ ] Assert the reported second-generation resistance in kN with a tolerance justified by the source precision.
- [ ] Only pin a first-generation result if separately sourced. The difference between the methods is not a pass criterion.

## Run the proposed test

After adding the named test from the repository root:

```console
python -m pytest tests/verification/test_gen2_shear_benchmark.py -q
```

See the [contributor guide](https://github.com/arbersofta2-debug/ecverify/blob/main/CONTRIBUTING.md) and [worked benchmark suite](https://github.com/arbersofta2-debug/ecverify/tree/main/tests/verification).
