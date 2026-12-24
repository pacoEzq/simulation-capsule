# adapters/starccm

The Simcenter STAR-CCM+ adapter of the Capsule Extractor. It continues `macros/extractor/`, which is
frozen at `52c09db` because the published capsules name its macros by path and sha256; new capsules
name these. `TrimReportForAI.java` comes along, so the adapter is complete in one folder. Run on an already solved `.sim` with its
extraction card (`card.json`) next to it, it leaves a neutral package under `work/<alias>/`: plane
tables and images, views, `render.json`, `object_audit.json` and `adapter.json`.
`tools/extract_capsule.py` builds, checks and measures the capsule from that package.
`star_card.py` writes `card.json` from the signed case specification, with the origin of each field, and
`star_package.py` gathers the folder of a run into the package `pkg_<alias>` of SPEC 4.11.

Order: `station_builder`, `output_exporter`, `object_audit`, `manifest_writer`, each as `starccm+ -batch <macro>.java <case>.sim`.
`station_builder` creates from the card what the other three need and the case lacks (length parameter, `x_D`, `y_D`, `z_D`,
station parts and tables) and saves `<name>_xtr.sim` next to the original, which it never overwrites; the other three run on that copy.
On a 2D region a station is a set of line probes `grid_<stem>_rNN` gathered in `LLM_table_<stem>`, with no `section_<stem>`.
`summary.json` is the case macro's, in the session directory, when it exists; otherwise the one in `work/<alias>/`.
`manifest_writer` hashes the chain macros it finds in the session directory, so copy the four `.java` next to the `.sim`; a macro it does not find there gets `sha256: null`.
`station_builder` leads `adapter.json`'s `chain` when `work/<alias>/station_builder.log` exists.

Two cards rebuild published capsules: `tools/fixtures/pkg_cube_re0300/card.json` (planes and one view)
and `examples/capsule_naca0012_aoa5.card.json` (views only, `stations: []`).

Optional card keys the adapter reads:
- `body.length.parameter`: the global parameter that holds the reference length; absent means `D`, `null` means none. View cameras are given in units of it and scaled to metres, so a case whose length is not 1 m needs no rescaled mesh; with a length other than 1 m, plane coordinates within a fraction of the spacing of their card node are written as that node.
- `derived_fields`: a list of `{name, definition}`, created by `station_builder` as dimensionless field functions when the `.sim` lacks them (for example a temperature or a speed over its reference); an existing one of that name is kept.
- `body.regime.kind`: `steady` or `unsteady`, written into every view title.
- `views[].orientation`: written into the view title.
- `views[].levels` (2 to 512), `views[].fill` (`node`), `views[].axes` (`true` or `false`): applied before the view is printed and recorded in `render.json`; without them the scene keeps what it has.
- `body.colormap`: a lookup table of the `.sim`, or `viridis`, `cividis`, `inferno` or `magma`, imported from `colormaps/` when the `.sim` lacks it (origin and licences in `colormaps/README.md`).
- `views[].question` is copied to `render.json`. The view title is `<alias>, <view>, <field>, <lo> to <hi> clamped, <orientation>, <regime>, <formation>`, broken in two at a separator when longer than 110 characters, in the font `SansSerif-Plain`.

v0 limitations:
- View scenes are named `view_<s>`, `disp_<s>`, `title_<s>`; plane scenes `LLM_plane_<field>`, `LLM_disp_plane_<field>`, `LLM_body_plane_<field>`, `LLM_title_plane_<field>`. The exporter creates in memory any that the `.sim` lacks, and never saves them.
- A station's image shows `image_field`, else `fields[0]`; the plane CSVs carry no comment line.
- `adapter.json` has a `mesh` block (`cells` only) only when `card.references` has `key: cells` with `from: "report <name>"`.
- `object_audit` lists Derived Parts, station tables, body boundaries and the fluid region; scenes are not on its list.
