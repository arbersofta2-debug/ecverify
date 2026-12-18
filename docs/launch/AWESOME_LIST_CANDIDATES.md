# Engineering list candidates for ecverify

Checked 18 December 2026 against the current public default branches. These are **local drafts**, not submissions; no fork, pull request, issue, or message was created. Each candidate accepted a relevant external resource recently, has public contribution rules, and showed no minimum-star rule. Before submitting, recheck the current catalog for duplicates and confirm that the account holder can truthfully disclose their maintainership. Use the public repository URL, not the current local launch branch.

The entry wording describes the already-published product: ecverify is a public MIT-licensed Python library with selected Eurocode checks and printable HTML calculation reports. It does not imply native Excel or ETABS import, broad engineering verification, browser execution of the Python engine, or that v0.6.0 is public.

## 1. Awesome Structural Engineering (best fit)

- **Target:** [brhenri-mr/awesome-structuralengineering](https://github.com/brhenri-mr/awesome-structuralengineering). [EduBeam PR #5](https://github.com/brhenri-mr/awesome-structuralengineering/pull/5) and [PolyCalc PR #6](https://github.com/brhenri-mr/awesome-structuralengineering/pull/6) merged 29 November 2026; current README formatting was updated the following day.
- **Placement:** [README.md, Calculation Reports and Units](https://github.com/brhenri-mr/awesome-structuralengineering/blob/3ecad050018f3fcbb23a5248f01eadf08129066d/README.md#calculation-reports-and-units), append after `forallpeople`. This category fits better than its separate FEA or web-tool sections.
- **Rules:** [Contribution guidelines](https://github.com/brhenri-mr/awesome-structuralengineering/blob/3ecad050018f3fcbb23a5248f01eadf08129066d/contributing.md) require one working resource, a capitalized English description ending with a period, the language icon and a direct URL. Run the stated awesome-lint check in the target checkout before submitting. Leave off the browser icon: the published demo is not the Python engine.

```markdown
- [ecverify](https://github.com/arbersofta2-debug/ecverify) - Python library for selected Eurocode checks and printable HTML calculation reports. 🐍
```

Suggested PR title: `Add ecverify to Calculation Reports and Units`.

## 2. Awesome Civil Engineering (QuantumNovice)

- **Target:** [QuantumNovice/awesome-civil-engineering](https://github.com/QuantumNovice/awesome-civil-engineering). [CADground PR #94](https://github.com/QuantumNovice/awesome-civil-engineering/pull/94) and [HyGeoWorks PR #92](https://github.com/QuantumNovice/awesome-civil-engineering/pull/92) merged 17 December 2026.
- **Placement:** [data/resources.json](https://github.com/QuantumNovice/awesome-civil-engineering/blob/cb97b2d7f2c7bf9367625c0cbdaa8eaf3d514248/data/resources.json), `Programming Resources & Libraries` → `Python` → `items`. Append a single object with the appropriate comma. The [contribution guidelines](https://github.com/QuantumNovice/awesome-civil-engineering/blob/cb97b2d7f2c7bf9367625c0cbdaa8eaf3d514248/contributing.md) say not to hand-edit the generated README: install the target's listed requirements, run `python generate.py`, then `python generate.py --check` in that target checkout.

```json
{
  "name": "ecverify",
  "url": "https://github.com/arbersofta2-debug/ecverify",
  "description": "Python library for selected Eurocode checks and printable HTML calculation reports."
}
```

Suggested PR title: `Add ecverify to Python engineering libraries`.

## 3. Awesome Civil Engineering List (riponcm)

- **Target:** [riponcm/awesome-civil-engineering](https://github.com/riponcm/awesome-civil-engineering). [EduBeam PR #8](https://github.com/riponcm/awesome-civil-engineering/pull/8) merged 4 December 2026; [AgentFEM PR #7](https://github.com/riponcm/awesome-civil-engineering/pull/7) merged 10 November.
- **Placement:** [data/tools.json](https://github.com/riponcm/awesome-civil-engineering/blob/62da9c34000725fc29f95aef8b8228661cd2f1fb/data/tools.json), append one object to the root array using `structural-engineering`. The [rules](https://github.com/riponcm/awesome-civil-engineering/blob/62da9c34000725fc29f95aef8b8228661cd2f1fb/CONTRIBUTING.md) require public OSI-licensed code, an honest 140-character maximum description, recent maintenance and disclosure. The checked-in [generator](https://github.com/riponcm/awesome-civil-engineering/blob/62da9c34000725fc29f95aef8b8228661cd2f1fb/scripts/build_readme.py) also requires `language`. Run the README's documented `python scripts/build_readme.py` in its checkout to generate the matching listing; inspect the output diff and exclude unrelated cache or star-count churn.

```json
{
  "name": "ecverify",
  "repo": "arbersofta2-debug/ecverify",
  "homepage": "https://github.com/arbersofta2-debug/ecverify",
  "category": "structural-engineering",
  "description": "Python library for selected Eurocode checks and printable HTML calculation reports.",
  "license": "MIT",
  "language": "Python",
  "added": "2026-12-18"
}
```

Use the actual submission date for `added` if not submitted on 18 December. Suggested PR title: `Add ecverify to structural engineering`.

## Held back

- [tkoyama010/awesome-finite-elements](https://github.com/tkoyama010/awesome-finite-elements) is active but explicitly covers FEM; ecverify is not an FE solver.
- [brandonhimpfen/awesome-civil-engineering](https://github.com/brandonhimpfen/awesome-civil-engineering) is active and has relevant scope, but its [guidelines](https://github.com/brandonhimpfen/awesome-civil-engineering/blob/main/CONTRIBUTING.md) require a lengthy disclosure and maturity/validation assessment and have no fixed stars threshold. The three above are closer matches; do not submit a duplicate fourth pitch or imply independent validation merely to meet its rubric.
