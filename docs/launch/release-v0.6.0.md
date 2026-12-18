# ecverify v0.6.0

Changes since v0.3.0, covering the v0.4.0, v0.5.0 and v0.6.0 changes in the repository.

- **Calculation reports:** Reinforced-concrete column axial force–moment checks can include an inline SVG interaction diagram. Report results also support LaTeX output and rich HTML display in Jupyter-compatible notebooks.
- **Member and connection checks:** Added selected timber beam checks, bolted shear and plate bearing, fillet weld resistance, beam deflection and selected reinforced-concrete serviceability checks.
- **Steel sizing:** Search the bundled 54 IPE, HEA and HEB sections for the lightest section that passes the implemented criteria. Load-to-beam calculations cover the idealized cases implemented by the solver.
- **Batch workflows:** Added JSON batch checks and a schema, member checks from a documented CSV layout, and a Python adapter for compatible solved anaStruct frame objects. The CSV input is not a native ETABS, Robot or Excel project reader.
- **Concrete shear comparison:** Compare the two implemented concrete shear calculations side by side. This is not coverage of the complete second-generation standard.
- **Interactive examples:** The repository includes a browser playground for selected checks and a stdio MCP interface for supported tools.

## Launch-branch additions

- **Compare National Annex factor sets:** Run the same supported check against two preset codes or caller-supplied National Annex objects with `compare_national_annexes`. Both full calculation traces are returned. The helper does not change the check formula or supply missing national parameters.
- **Published reference checks:** Added two JRC worked-example regression tests for selected first-generation Eurocode 2 checks: beam shear and stirrups, and interior-column punching shear. This is not validation of the full standard.


The library has no mandatory runtime dependencies. Coverage is limited to implemented checks and preset parameters. Review assumptions, applicable National Annex values and the calculation trace before relying on a result.
