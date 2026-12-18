# ecverify

Use `ecverify review A.csv B.csv --html review.html` for paired, mapped steel
force schedules. See the [input format and limitations](https://github.com/arbersofta2-debug/ecverify/tree/main/integrations/review).

ecverify runs selected Eurocode structural checks in Python and records calculation traces. It has no runtime dependencies and requires Python 3.10 or newer.

```sh
pip install ecverify
ecverify rc-beam --m-ed 180 --b 300 --d 450 --as-prov 1256.6 --concrete C30/37 --rebar B500B --na UK --format json
```

For this flexure check the reported input demand is 180.0 kNm, the resistance is 216.59 kNm, and the utilization is 83.1%. This is not a complete beam design.

See the [source repository and usage examples](https://github.com/arbersofta2-debug/ecverify) for the implemented scope, National Annex factor presets, and printable HTML reports (with SVG diagrams where supported).

The checks and factor presets are limited to their documented scope. Review inputs and assumptions with a qualified engineer before relying on results. Licensed under MIT.
