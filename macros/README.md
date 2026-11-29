# macros

Simcenter STAR-CCM+ Java macros that produce capsule artifacts. Run them from
inside the simulation; they write files, they do not read the capsule back.

Macros here are reusable across cases. `t7/`, `t8/` and `t9/` are the exceptions:
each holds the chain that builds the capsules of one Part, for that Part's
case. No capsule carries a copy of them; a capsule's `manifest.json` names
what built it.

## TrimReportForAI.java

Turns the STAR-CCM+ Summary Report into `setup.txt`, the first artifact of
every capsule.

The Summary Report (File, Export, Summary Report) captures the whole
configuration: physics models, materials, boundary conditions, mesh counts,
solvers, field functions. It was written for a browser, not for a model, and
arrives as 400 to 900 KB of HTML, most of it styling. The macro keeps the
sections a reviewer audits, removes the ones that only style the scene
(rendering materials, palettes, layouts), and lands 90 to 95% lighter. Save
the resulting `*_AI.txt` as `setup.txt`.

Usage notes:

1. Export and trim in the same session. The macro picks the newest `.html` in
   the working directory, and a stale report would hand the model two
   versions of the truth.
2. The section lists are editable at the top of the file. Cut more if your
   case ships models you do not want described.
3. `setup.txt` is the one artifact that stays in solver native units,
   verbatim. That is deliberate: it is the audit record of what the solver
   was told, and the capsule contract flags it as dimensional.
4. Verify against your STAR-CCM+ version before trusting the output. The Java
   API drifted between 2602 and 2606 in this project, and a macro that
   compiled against one build is not guaranteed against the next.

5. Where a published `setup.txt` shows `<path>` and `<host>`, the report named
   the folder of the `.sim` file and the machine that ran it. Both values were
   removed by hand before publication. They are redactions, not placeholders
   waiting for a value, and nothing else in the capsule depends on them.
   This macro redacts nothing: on your own case it copies both as the report
   gives them, so remove them before the capsule leaves your machine.
6. Depth in the tree tables is read from the column of each node's connector.
   The version attached to the article counted `|` marks only and lost one
   level under every ancestor that is a last child; `setup.txt` files already
   published keep that indentation.

Origin: published with
[Making AI Understand Your Simulations](https://community.sw.siemens.com/s/question/0D5Vb0000181bwjKAA/making-ai-understand-your-simulations)
and attached to Part 1 of the series.

## t7/

The chain behind the Part 7 capsules: one cube, swept over Reynolds number.
`run_macro.java`, `output_exporter.java`, `manifest_writer.java` and
`object_audit.java` run inside Simcenter STAR-CCM+, one macro per batch
session. `sweep_driver.sh` launches those sessions over the points of a
sweep file; `sweep.example.json` shows its shape. `check_window_stats.py`
guards the window statistics, and `build_capsule.py` assembles the capsules
with the tools in `../tools/`.

The chain starts from `cube_re200.sim`, the cube of
[Part 3](https://community.sw.siemens.com/s/question/0D5Vb00001QuRzDKAV/preparing-cfd-output-for-large-language-models-310-sections-and-planes-the-csv-plus-image-pair),
which `run_macro.java` turns once into the sweep template. Part 3 attaches
the `.sim`; neither it nor the template is in this repository, and no `.sim`
will be: a capsule is meant to be read without its simulation. The `.sim`
names in a capsule's `manifest.json` are file names, not paths into this
repository.

`setup.txt` comes out of `output_exporter.java` already redacted: the folder
of the `.sim` and the host name read `(redacted)`. The earlier capsules show
`<path>` and `<host>` instead, removed by hand (note 5 under
`TrimReportForAI.java`). Same fact, two spellings; neither is a value
waiting to be filled in.

## t8/

The chain behind the Part 8 capsule: a circular cylinder at Re 100 that sheds
a Kármán vortex street. `build_karman.java` builds a thin 3D domain and its
mesh, which Mesh, Convert to 2D turns into the 2D case. `setup_monitors.java`
adds the force coefficients, two point probes and the field statistics,
`run_karman.java` runs the unsteady solver, and `export_signals.java` and
`export_stats.java` write the histories and the mean and RMS fields.

`tools/build_summary.py` turns the histories into `summary.json`, with the
scalars as time statistics over whole periods of `cl`, and
`tools/build_signals.py` writes `signals/` over the same window, as SPEC 0.11
4.9.1 defines it. Both have a test beside them on synthetic signals. The plane
and the view come from the extractor below, with the card in `examples/`.

## t9/

The post-processing chain behind `modes/` and `snapshots/` of the cylinder at
Re 100, the Part 8 case. Three tools, in this order:

1. `ExportSnapshots.java` continues the unsteady run and writes one CSV of
   `u_over_U`, `v_over_U` and `omega_D_over_U` every 0.1 D/U on a fixed grid
   of 241 by 121 nodes, with `snapshot_index.csv` beside them. The cadence,
   the window and the grid are set by `T9_SNAP_*` keys, read from the
   environment or from `t9_snapshots.properties`; the input `.sim` is never
   overwritten.
2. `tools/pod_modes.py` reads the snapshots and decomposes the velocity
   fluctuation over the whole periods that `signals/signals.json` declares.
   It writes `modes/` (the energies, the temporal coefficients and the modes
   on a station) and the tables of the modes and of the phase-averaged
   vorticity that the third step draws. It needs numpy.
   `tools/check_snapshot.py` checks one snapshot against its grid, and
   `tools/test_pod_modes.py` runs the decomposition on a synthetic travelling
   wave.
3. `RenderXyzTable.java` draws a table of X, Y, Z and scalar columns on the
   region of a `.sim`, one PNG per column, with a fixed symmetric range. The
   colormap is viridis unless `t9_render.properties` names another, and is
   imported from `colormap_dir` when the `.sim` lacks it; the files are in
   `extractor/colormaps/`. The `.sim` is never saved.

The capsule records these three in `manifest.postprocess.chain`. Planes,
views and `signals/` come from `t8/` and from the extractor.

---

## extractor/

The Simulation Capsule extractor's adapter for Simcenter STAR-CCM+: four macros that read a solved
`.sim` and its extraction card and leave the neutral package that `tools/extract_capsule.py` turns
into `capsule_<alias>/`. Order, inputs and v0 limitations are in `extractor/README.md`.

## Terms

The macros in this directory ask you to operate Simcenter STAR-CCM+, and they
were produced by pointing an AI tool at Siemens documentation. Readers who set
this up with their own AI tooling are responsible for their own plan and
settings.

Use of Siemens documentation and AI tools remains subject to your applicable Siemens terms.