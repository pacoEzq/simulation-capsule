# Changelog

What changed in the Simulation Capsule, newest first: the specification, the validator, the extractor and the example capsules. Each release is a version of `SPEC.md`, tagged `spec-0.N`; tools, macros and capsules are listed under the version they were written for. Until 1.0 a version may change what counts as a valid capsule. When it does, section 6 of `SPEC.md` says how, and `tools/check_capsule.py` counts each new check from the version a capsule declares, so a capsule published earlier stays valid as published.

## 0.30 (2027-01-02)

### The field a colorbar shows

3.3 has asked since 0.19 that a colorbar be labelled with the key of its field, and nothing checked it. From 0.30 every image with a `colorbar` has its `field` in `manifest.json`, in one of the entries that describe it. `check_capsule.py` 1.31 declares SPEC 0.30 and runs forty-nine checks; the new one, `colorbar_field`, warns on an image with a colorbar and no `field`, on two entries of one image that disagree, on a `field` that is not a column of the table beside the image and, where no table stands beside it, on a `field` that is not written as a key or that a table of the capsule writes otherwise. It counts where the declared version is 0.30 or later, so no capsule in `examples/` changes its result. No key is added for the label: the label is in the image, and `tools/read_colorbar_label.py` reads it there with Tesseract and answers `match`, `differs` or `unread`. Over the 26 images of `examples/` that declare a field it finds 8 that differ, the planes of the two AcuSolve cubes, which draw `u/U`; they were built to 0.18 and stay as published.

### What a sign, a source and a standard error assume

3.3: a velocity component across the stream is a signed field, and every component in a box with no stream; the component along the stream and a magnitude are not. 4.2: an expected value whose source forms it with other reference quantities is converted to those of the key, and `ref` gives the number of the source, the equation or table it came from, and the conversion. 4.2.3: the standard error of the gate takes the cycles as independent, and the text now says so and what follows where a slower mode makes the window means move together; a program that drives the solver to its fixed point writes `fixed_point_residual`. No formula and no threshold changes.

### `tools/audit_capsule.py`, and the Ahmed body audited and cleared (2026-12-31)

`tools/audit_capsule.py` does what 4.10 describes. `audit` lists what each file of a capsule exposes and what nobody has decided to send, `resolve` records a person's decision on a finding, `sanitize` writes a copy without the accidental exposure, `clear` signs the clearance and refuses while a finding is open, and `check` holds `disclosure.json` against the files it clears. `examples/capsule_ahmed25_re1e6_audited` is the capsule of Part 6 with its audit, 12 findings and all of them open; `examples/capsule_ahmed25_re1e6_cleared` is the same capsule after the decisions, 7 removed and 5 accepted with a reason. `tools/test_audit_capsule.py` rebuilds both byte for byte and runs in CI. They are the capsules of Parts 10a and 10b.

## 0.29 (2026-12-28)

### What a capsule exposes

`disclosure.json` is specified (4.10). It lists every file of the capsule with its sha256 and which of five kinds of thing each exposes, the findings of the audit and how each was resolved, and whether the capsule is cleared to leave, and for whom. It says where a thing was found and never repeats its value. A published capsule that is given an audit takes `_audited` or `_cleared` in its name (2.1), and section 5 asks one question more. A finding may name a layer, written as its folder with the slash. A PNG carries no `tIME` chunk, which holds a date (3.3).

### A gate that can be formed again

`n_cycles_gate` is the cycle count that `drift_over_se` and `sd_log_ratio_over_tol` are formed with, and 4.2.3 gives both formulas. In two published cubes the last window holds one cycle more than the one before it, and a reader who used `n_cycles_last` did not arrive at the number written. `solver_regime_mismatch` is now `fixed_point_against_regime_expected`: the value was right and the name was read as an error, and the new one names the key it is compared with. Both came out of the seeded errors below.

### What 0.28 asked for and then reported

0.28 defined a block `numerics` for a transient run, and `check_capsule.py` 1.29 went on reporting any `numerics` as a leftover of before 0.4. A transient capsule that declared 0.28 could not pass `--strict`, with the block or without it. No published capsule declares 0.28. 1.30 reports the old block and accepts the new one.

### Checks the seeded errors asked for

`check_capsule.py` 1.30 declares SPEC 0.29 and runs forty-eight checks. The three new ones are `window_gate`, `plane_rows` and `disclosure`. The first two, and the precision of the manifest against that of `environment`, catch errors that were planted in copies of the capsules and that 1.29 let through. No capsule in `examples/` changes its result.

### Two cards, two names

The card a simulation is built from is the build card, and the one that says what the capsule shows is the extraction card, which the SPEC called the case card. `manifest.json` may cite the build card and the builder in an optional block `case` (4.8). `card.json` keeps its name in the package. The page beside an example, `<capsule_name>.md`, is not a card.

### `probes/`: seeded errors in twelve capsules (2026-12-28)

`probes/seeded-errors_twelve-capsules.md` asks which contradictions a capsule lets a reader see. 153 errors were planted in copies of twelve public capsules, each with the datum that contradicts it left in place, and every copy was read whole by four readers. 512 of 612 readings point the error out; `check_capsule.py --strict` fails on 10 of the 153, reports 6 as information and is silent on 137. Five defects of the clean capsules that were not listed before are now in `probes/README.md`. The script, the seed, the rules and the code of the scoring are published with the record, and the code in `probes/` is MIT, like the rest: `README.md` and `LICENSE-DOCS` say so.

## 0.28 (2026-12-27)

### A run read at instants, against a source, in a box with no body

A run that neither repeats nor settles had no place for what it is read by. It is now read at instants declared before it runs, `instants` in `summary.json`, each with a token such as `t9` that its scalars and its tables carry (4.2). A scalar may carry beside it the value of a source, `<name>_expected`, with the difference; where the source is a history, the distance to it and no curve. A box periodic in its three directions may carry its energy spectrum at an instant in `spectra/` (4.9.4). The profile `fluids` names the quantities of a box with no body in a block `energy`, and a transient run says what it was solved with in `numerics` and what it cost in `cost` (4.2, 4.8). Five new checks read them: `instants`, `expected_values`, `spectra`, `energy_block` and `numerics_cost`. They count in a capsule that declares 0.28 and report as information below.

### What the vocabulary names

The Reynolds number is `reference.re`, and a capsule of the `fluids` profile that declares 0.28 carries it. `frame` is a block of its own. An extreme may say where it was read, and `cp_stagnation` is the value at the stagnation point. `mesh.wall.edge_layers` says what the layers do at the sharp edges of the body, and `time_mean_check` and `tau_max_at` are named (4.2). 4.11 names the keys of `adapter.json`. A run that did not settle names in its `stop_reason` every quantity that failed, not the first alone (4.2.3).

### The questions a capsule answers

Section 5 says a capsule is finished when a model answers a fixed set of questions from it alone, and did not say which. It now lists them: ten for any field solved on a mesh and six for the profile `fluids`, each with the place that answers it.

### A transient run without `signals/`

`time_step` was not asked of a transient run that wrote no `signals/`, though 4.2 asks it of every transient run. It now is. `time_step` may say how many steps the run took and when it ended, `steps` and `end_tU_over_L`; a run that says when it ended may leave `convergence` out, and an instant the manifest gives as a time is checked against it (3.6). `check_capsule.py` 1.29 declares SPEC 0.28 and runs forty-five checks; no capsule in `examples/` or `examples/as-published/` changes its result.

### `adapters/acusolve/`: mesh families and transient decks (2026-12-26)

`acu_mesh_cube.py` takes `--scale`, which refines or coarsens a preset into a family of meshes for a grid convergence study, and `--unsteady`, which writes a transient deck on the same mesh. Without them the mesh and the `.inp` are the ones of before, byte for byte. The packager of the folder still reads steady runs only. The two AcuSolve capsules name the earlier scripts by sha256, and `adapters/acusolve/README.md` gives the commit that holds them.

## 0.27 (2026-12-25)

### What the manifest says about the values, checked

The manifest says in words how the values of a capsule were formed, and until now nothing read whether that was so: a capsule built with the card of another run passed `--strict` with the span of that run in it. The new check `formation_agrees` reads `formation` and `regime` in the `body` of `manifest.json` against `summary.json`: the span of the scalars, the iteration of an instant, and the state of the run (3.6, 4.8). It counts in a capsule that declares 0.27 and reports as information below. `capsule_cylinder_re0100` is told that its manifest gives tU/D 100 to 300 where `summary.json` gives 105.521 to 299.886, and stays as it is.

### Two rules the validator let through

A `courant_definition` that begins `UNRESOLVED` is read as missing; `time_step` took any text that was not empty (4.2). The minimum of section 2 now names `manifest.json` for a capsule that declares 0.23 or later, as 4.8 has asked since then, and the title of `required_files` follows. `tools/README.md` lists `extract_capsule.py` and `propose_card.md`. `check_capsule.py` 1.28 declares SPEC 0.27 and runs forty checks; no capsule in `examples/` or `examples/as-published/` changes its result.

### `adapters/starccm/`: the card, the package, and the macro of the cube case (2026-12-24)

`adapters/starccm/star_package.py` gathers the folder of a run into the package `pkg_<alias>` of SPEC 4.11, and `star_card.py` builds its `card.json` from the signed case specification, with `card_source` `user` and the origin of every field the specification does not give. `output_exporter.java` reads the precision of `environment` from the solver, not from the name of the build, and it and `TrimReportForAI.java` collapse a long input table of the report into three lines and list it under `Collapsed Nodes`. `cases/cube/case/` gains `run_macro.java`, the STAR-CCM+ macro of the cube case (prepare, run and unsteady), and `case_to_props.py`, which writes the properties file the macro reads from a case specification. The macro starts from a template `.sim` that is not in this repository, and the script stops on the two specifications published next to it, which lack keys it asks for; `cases/cube/README.md` says which. The code in `adapters/` and `cases/` is MIT, like `tools/` and `macros/`, and what is not code there is CC BY 4.0: `README.md` and `LICENSE-DOCS` now say so.

## 0.26 (2026-12-23)

### Friction at a point of a closed body, by mesh face

`tau_over_max` in `wall_topology` is now the mean of the friction over the mesh faces that meet at the point, over the largest on the surface; `tools/wall_topology.py` averaged the triangles it cuts the faces into, and gave equal corners unequal values, so the example of 4.5.1 is corrected. On a body with sharp edges the ratio is not compared between meshes, and a count with `cancelled_pairs` above zero is read again with a smaller distance; the tool warns when that distance is not below half the spacing of the points left (4.5.1). `check_capsule.py` 1.27 declares SPEC 0.26; no check changes, and no capsule in the repository carries the block.

### The span of a periodic run, written once

The `window` block of a periodic run takes the keys of `signals.json`, and every scalar of `temporal` its span as `_window_tU_over_L` with `_n_periods`. The ends `_t_start` and `_t_end` and the count `_n_cycles`, which stated the same span a second time and which no check read, are no longer written (4.2.2). The two cylinders were built to an earlier version and stay as they are.

## 0.25 (2026-12-23)

### Which number goes in the tolerance of a residual

A solver may check a residual against a multiple of the tolerance it was given. The `tolerance` of an entry of `residuals` is now said to be the bound the solver compared it against, with that factor in it, and `residual_basis` names the factor; a residual the solver checks at all is gated, whichever settled last (4.2.3). `check_capsule.py` 1.26 declares SPEC 0.25; no check changes, and no capsule in the repository changes its result.

## 0.24 (2026-12-20)

### Who writes convergence, the blocks of a periodic run, and the pack

A run solved by iterations writes `convergence`, whether or not it reached a fixed point, so that a reader can tell a value at a fixed point from the last iterate of a run that never reached one; a time-accurate run, with its spans in tU/L, may leave it out (4.2.3). `convergence_residuals` reports a capsule built to 0.24 without the block. The `window` and `temporal` blocks that the time-accurate cylinders carry are now named in the SPEC (4.2.2, Periodic content). The pack (4.12, provisional) is a reading form of a capsule in one text file, each file closed by a mark taken from its hash, so that a reader can give a read receipt of what reached it; `tools/capsule_pack.py` writes the pack and checks a receipt against the capsule. `check_capsule.py` 1.25 declares SPEC 0.24 and still runs thirty-nine checks; no capsule in the repository changes its result.

## 0.23 (2026-12-20)

### Where the friction on a body vanishes, and what a capsule declares

`features.json` may carry `wall_topology` (4.5.1): the points where the friction on a closed body vanishes, each with its kind, role, index and place, and the sum of indices that the surface fixes, so that a reader can count what a picture of friction lines only shows. `tools/wall_topology.py` writes the block from a surface table; its test needs numpy, and the workflow now runs it. `summary.json` declares `spec_version` (4.2) and the manifest repeats it; a capsule that declares 0.23 carries a manifest whose file hashes, row counts and token totals are true (4.8). `summary.json` may also carry `profile`, the list of the vocabularies the capsule is written in; the one defined is `fluids`, and a capsule without the key is read as `["fluids"]` (4.2). JSON is strict: `NaN` is not a number (3.2). The digits of a value claim no accuracy (3.6). The volume sample is an inventory, not a quadrature, and gives its effective size `n_eff` (4.4). New checks `wall_topology` and `manifest_integrity`: `check_capsule.py` 1.24 declares SPEC 0.23 and runs thirty-nine. No capsule in the repository declares 0.23, so none changes its result.

### Which SPEC each capsule in examples/ follows (2026-12-17)

`examples/README.md` gives the version each capsule declares, and the workflow lists in the summary of every run how many findings of later versions each capsule carries: how far it stands from the current SPEC. The step is informational and never fails the run. No capsule changes.

## 0.22 (2026-12-17)

### The residuals a run stopped on

The convergence block gives the residuals a key (4.2.3). `residuals` holds one entry per residual the solver reports, in the solver's own terms, with its `value` and, when the run was stopped on it, its `tolerance`; `residual_basis` says what the residuals are and how they are scaled. A run stopped on `residual_tolerance` shows every residual the rule read, and a residual is not compared across capsules. Until now the residual appeared only in the sentence of `stop_reason`, and each chain wrote its own: five bare numbers from STAR-CCM+, four keys of its own from AcuSolve. A capsule that declares 0.22 no longer writes the block of before 0.4: its `convergence` has a `status` and a criterion named in 4.2.3. New check `convergence_residuals`: `check_capsule.py` 1.23 declares SPEC 0.22 and runs thirty-seven. No capsule in the repository declares 0.22, so none changes its result.

### Part 9b: its probe record (2026-12-14)

`probes/part-9b_cylinder_re0100_modes.md` records the probe of Part 9b. Three readers were given the capsule of Part 9a whole, with a prompt that names no file and sets none aside, and were asked for the lag of the wave between two probes and the swing of u at one of them, each by two routes of their own choosing, for the vortices on the axis at peak lift, checked against the picture the capsule carries, and for a pair written without the convention. Two read the capsule. Both found the lag in `signals/` and in the pair, and saw that the two agree; both saw that the pair misses the second harmonic of u that `signals/` records; every graded field passed. The third never received the capsule, and the record says so.

## 0.21 (2026-12-13)

### The wavelength of a pair of modes

`wavelength_L` is taken on the nodes of the decomposition, and `modes.json` declares in `wavelength` the component whose phase it follows, by its column suffix, the nodes and the amplitude fraction (4.9.2). The text said the tabulated nodes; the chain never used them. On the published cylinder the median over the 620 nodes of the station gives 4.92 D, and the chain's 28,856 nodes give the published 5.065: the calculation and the capsule stay as they are, and the text now says what the chain does. New check `mode_wavelength`: `check_capsule.py` 1.22 declares SPEC 0.21 and runs thirty-six. No capsule in the repository declares 0.21, so none changes its result.

### The cube trial, and two capsules built by the chain (2026-12-13)

`cases/cube/` holds the cube trial: on the cube at Re 300, solved in STAR-CCM+ and in AcuSolve, two models read either the capsule or the raw data with code, 16 sessions with the same questions, a key frozen beforehand and blind scoring. The report, the questions, the keys, the messages, the anonymous answers, the scoring, the arbitration and the measures are there in English. The STAR-CCM+ capsule the readers of the capsule arm were given is published as `examples/capsule_cube_re0300_spec018`, and the Part 2 aerofoil built again from its card by the public chain as `examples/capsule_naca0012_aoa5_xtr`; the capsules published before keep their names and contents.

## 0.20 (2026-12-08)

### The package an adapter leaves, the time step, and two definitions

The SPEC describes the one interface between a solver and the extractor, the package an adapter leaves, `pkg_<alias>` (4.11): what it holds, from `adapter.json` and `card.json` to the raw tables of the planes and `staleness.json`, that what is normative is the package and not the steps that made it, that the extractor draws every plane with one template, and that an input table travels as its structure, origin and sha256. The manifest repeats who wrote the card, and a card a model proposed carries its model, its inputs and corrections signed by a person (4.8). A transient run declares its time step in reference times and its Courant number with the definition the solver uses (4.2). `recirculation_length_D` is defined from the rear face of the body along the wake centreline of the mean field, and a value read at the solver's own nodes is written as such, `"node"` (3.6, 4.2). New checks `card_source`, `published_card` and `time_step`: `check_capsule.py` 1.21 declares SPEC 0.20 and runs thirty-five. No capsule in the repository declares 0.20, so none changes its result.

## 0.19 (2026-12-06)

### The drift of the period, how a value was taken in space, and how an image is laid out

Three additions to the SPEC, each with its check. The period of a periodic run is gated with its means: `signals.json` states its trend along the window (`slope_per_period`, `rel_change`), and `convergence.quantities` gains the entry `period_tU_over_L`, judged on `drift_over_mean` against a tolerance the capsule declares, because the drift over its standard error comes out near 9.5 whatever the size of the drift (4.2.3, 4.9.1). A value read at a point says whether it is the value of the cell that holds the point or one interpolated to it, a probe has its place and its sampling in `signals.json`, a quantity formed otherwise than the SPEC defines it carries its definition, and `mass_imbalance` follows from the two flows beside it (3.6, 4.2): the probes of the cylinder sit on the corner of four cells, and the probe read one of them where the plane gave the mean of the four. An image is three bands with nothing drawn over the field, fixed lettering and a background at least 20 CIEDE2000 from every colour of its bar, declared in `manifest.json`, and its title names the case as its folder (3.3). New checks `period_drift`, `point_values` and `image_layout`: `check_capsule.py` 1.20 declares SPEC 0.19 and runs thirty-two. No capsule in the repository declares 0.19, so none changes its result.

### `TrimReportForAI.java`: its own report, redacted, and what it left out (2026-12-04)

`adapters/starccm/TrimReportForAI.java` no longer trims the newest `.html` it finds next to the `.sim`, which could be another case's report or one older than the run: it writes its own Summary Report as `<sim name>_summary.html`, refuses it if the file predates the run, and trims that one (`REPORT_PATH_OVERRIDE` still trims a given report as it is). Absolute paths are cut to their last component, and host and user names, IPv4 addresses, licence servers and e-mail addresses are replaced by `(redacted)`, in the line where they appear. A `[Trim]` block lists the sections it omitted, so a reader knows what is not there. Names that hold a `<`, such as reversible reactions (`2O+M<=>O2+M`), are no longer cut at it. Tested on a reacting LES case with 309 reactions: the trimmed text differs from the old one only in the date, the `.sim` path, the hosts and the `[Trim]` block. `macros/TrimReportForAI.java` stays frozen.

### `adapters/starccm/`: the STAR-CCM+ adapter leaves `macros/` (2026-12-04)

`macros/extractor/` and `macros/TrimReportForAI.java` are frozen at `52c09db`: the published capsules name those macros by path and sha256, so they stay as they are. The adapter continues in `adapters/starccm/`, beside `adapters/acusolve/`, and `manifest_writer.java` names the chain under that path. Three changes come with the move, tested on a case nobody prepared for the chain (Sandia flame D, LES): the card can ask `station_builder` for dimensionless field functions (`derived_fields`); view cameras are given in units of the reference length, so a case whose length is not 1 m needs no rescaled mesh; and a plane station's probe has exactly the nodes of the card grid (its resolution counts intervals, `grid - 1`).

### Probe record: the second solver (2026-12-04)

Two readers from two families, Claude Fable 5.2 and Grok 4.7, read the four cube capsules at Re 100 and Re 300, two from Simcenter STAR-CCM+ and two from Altair AcuSolve, with no other context. Both scored 6 of 6 and drew the line between the solvers in the same place: the integrals agree, cd to 1.3%, and the Re 300 wake does not, the recirculation length by 26%. The record is `probes/second-solver_cube_re0100_re0300.md`.

### Capsules from a second solver: AcuSolve (2026-12-03)

`adapters/acusolve/` turns an Altair AcuSolve case of the cube into the neutral package that `tools/extract_capsule.py` reads, so the extractor and the validator stay the ones the STAR-CCM+ capsules use; `manifest.json` names the scripts of the chain by path and sha256. Two capsules come from it, `capsule_cube_re0100_acu` and `capsule_cube_re0300_acu`, the Re 100 and Re 300 cubes of Part 7 on the adapter's own mesh, and both pass `check_capsule.py --strict`. At Re 100 the solver converges and `cd` is 1.353 against 1.342 for the STAR-CCM+ capsule; at Re 300 it reaches no steady state, as STAR-CCM+ did, and `cd` is 0.891 against 0.880.

## 0.18 (2026-12-03)

### The budget in counted tokens

The design budget of a capsule is 95,000 tokens, counted and not estimated. Counted with `claude-fable-5-2` on every capsule of the repository, the files cost 1.58 times what the series had estimated, and the 60,000 of before moved by that factor; no capsule grew. `tools/capsule_ledger.py` 2.0 converts at the rates measured per kind of file, 2.06 characters per token for the setup report, 2.13 for JSON, 1.48 for numeric CSV and 1,000 tokens per image, and `--rates estimated` gives back the figures published before Part 9. `examples/token-ledger.md` sets the thirteen example capsules beside their count: twelve fall within 3% of it. No new check: `check_capsule.py` 1.19 declares SPEC 0.18 and runs twenty-nine.

### Part 9a: its probe record and its frozen capsule (2026-12-02)

Part 9a is published, with `capsule_cylinder_re0100_modes` attached. `probes/part-9a_cylinder_re0100_modes.md` records its probe: three readers were asked for the velocity the solver recorded at two probes, from the mean field and two modes, with `signals/` set aside as the truth. The recipe holds at the near probe and at the rod nobody simulated, and the record finds that the capsule states how a value was formed in time and not how it was taken in space. The capsule joins `examples/as-published/` as the post shipped it, the same bytes as under `examples/`, and `examples/frozen.sha256` lists its 16 files. The README table names Part 9a and Part 9b.

### `capsule_cylinder_re0100_modes`, the cylinder with `modes/` and `snapshots/` (2026-11-30)

A thirteenth example capsule, for Part 9. It is the cylinder of `capsule_cylinder_re0100` extracted again with the extractor at `f924e37`, under SPEC 0.16, with two more layers made by the tools in `macros/t9/`: `modes/`, a proper orthogonal decomposition of the wake over the 32 periods of `signals/`, and `snapshots/`, two images of the phase-mean vorticity. It costs 54,000 tokens, 90% of the budget. It carries its own name because it holds more than the capsule it starts from (SPEC 2.1); `capsule_cylinder_re0100` stays as Part 8 published it. The scalars of the two agree to three significant figures, and the note of the new capsule lists the differences.

## 0.17 (2026-11-30)

### A diff measured on tables, and layers on the record

Where the solver can export the field behind a view as a table, the number of a pair in `diff.json` comes from the two tables, subtracted before anything is rounded to the levels of a PNG; the grayscale diff stays as the figure of the pair. A capsule that adds layers to a published one takes a suffix naming the layer, `_modes`, and its manifest records `modes/` and `snapshots/` file by file, with the chain of the tools that produced them. Section 3.1 says what `examples/as-published/` holds since 2026-11-27: every published capsule. A `stop_reason` covers the run that passes its gate and is not flat, and within a pair of modes the order is the gauge's. One new check, `layers_recorded`: `check_capsule.py` 1.18 runs twenty-nine.

### The tools behind `modes/` and `snapshots/` (2026-11-28)

`macros/t9/` holds the three tools that produce the `modes/` and `snapshots/` layers of the cylinder at Re 100: `ExportSnapshots.java` writes the velocity and vorticity snapshots on a fixed grid, `tools/pod_modes.py` decomposes them over whole periods and writes `modes/` and the render tables, and `RenderXyzTable.java` draws those tables. `tools/check_snapshot.py` and `tools/test_pod_modes.py` come with them. A capsule that carries these layers can now name every step of `manifest.postprocess.chain` by path and commit in this repository. `macros/README.md` describes the order.

### Every published capsule is kept as published (2026-11-27)

`examples/as-published/` now holds every capsule exactly as its post shipped it, from Part 2 on, and `examples/frozen.sha256` guards 123 files instead of 39. Seven capsules joined the five of Parts 2 to 6: `capsule_naca0012_aoa7` as it stood when Part 6b was published on 2026-09-11, the five cubes of Parts 7 and 7a, and the cylinder of Part 8. The copies under `examples/` stay where they were, and from Part 7 on they are the same bytes.

### Why a Simulation Capsule, in Five Steps (2026-11-24)

`docs/why-a-capsule/` holds the article that argues for the format: the two halves of AI-assisted CFD, the token cost of the twelve example capsules against their mesh size, and what language models did with a capsule in the probe records, with the limits of that record. Figures, data and the scripts that draw them sit beside the text.

### Side Runs move to `docs/side-runs/` (2026-11-24)

The Side Runs moved from `docs/<name>/` to `docs/side-runs/<name>/`, and `docs/side-runs/README.md` lists them with the capsule each one starts from. A link to an old path no longer resolves.

## 0.16 (2026-11-24)

### Symmetry, lines and the domain

A case computed on half or a quarter of a symmetric body says so in `symmetry` and lists what the symmetry leaves out. `lines/` holds a station of one dimension less, a CSV with no image; in a two-dimensional case the stations across the flow are lines. `domain` gives the extent of the computational domain and `discretization.domain` a study of it. In an alias the domain is the first suffix, and a suffix never reuses the letter of a parameter. One new check, `line_tables`: `check_capsule.py` 1.17 runs twenty-eight.

### The extractor builds its own stations (2026-11-23)

`station_builder.java` is now the first of the four STAR-CCM+ macros of the extractor. It creates from the card what the other three need and the case lacks (the length parameter, `x_D`, `y_D`, `z_D`, station parts and tables) and saves `<name>_xtr.sim` next to the original, which it never overwrites. On a 2D region a station is a set of line probes gathered in one table.

### Colormaps travel with the extractor (2026-11-23)

The card can ask for `viridis`, `cividis`, `inferno` or `magma`. When the `.sim` has no table of that name, `output_exporter.java` imports it from `macros/extractor/colormaps/`: 32 control points resampled from Matplotlib, licences in that folder. View titles are drawn in `SansSerif-Plain`.

### `TrimReportForAI` keeps the depth of every tree node (2026-11-23)

The version attached to the article counted `|` marks and lost one level under every ancestor that is a last child. Depth now comes from the column of each node's connector. `setup.txt` files already published keep their indentation.

## 0.15 (2026-11-22)

### The capsule states what a reader would otherwise guess

A station carries its token and its `candidates`. A duration names its basis in its key; a window is one span, or a `windows_note` says why not; angles are averaged on the circle. A run judged on a single window is gated on its two halves, and `solver_regime_mismatch` has a stated meaning. Three new checks: `plane_formation`, `window_consistency` and `candidates`.

### Names, levels and provenance

An alias can carry two parameters and a replica. A signed field is drawn in an odd number of levels, 255. `manifest.json` records `spec_version`, which the assembler reads from the validator.

### Maintenance

- 2026-11-17: the Part 4 card and probe record now say that the stray comma in `capsule_jet_r2_re100` was published with the capsule, found by the probe reader afterwards and fixed when the capsule entered this repository.

## 0.14 (2026-11-14)

### Modes and snapshots

`modes/` and `snapshots/` join `signals/`, and `signals.json` gives the period cycle by cycle. `phase_mean` is the eighth `_statistic`. A signed field is drawn on a range symmetric about zero, and the optional `mesh.wall` says what a reader needs to judge a wall quantity. Two new checks: `transient_layers` and `signed_range`.

## 0.13 (2026-11-13)

### A compact `setup.txt`, 20 percent fewer tokens

An optional notation for `setup.txt`, lossless and opened by a fixed header. On the cylinder at Re 100 the probe reader answered 72 of 72 questions from the compact form and 66 of 72 from the plain one (`probes/setup-notation_cylinder_re0100.md`). The plain form stays valid. New check: `setup_notation`.

### Articles and Side Runs

- 2026-11-09: Side Run on the cylinder Reynolds sweep, Strouhal and drag against Re (`docs/cylinder-re-sweep/`).
- 2026-11-11: Parts 8a and 8b indexed, with their probe records.

## 0.12 (2026-10-31)

### A view shows a field

A view is measured on its pixels to show the field it names. New check: `view_field`.

### The Kármán cylinder

`capsule_cylinder_re0100`, the Part 8 base, with its card and its macros under `macros/t8/`. The assembler copies `signals/` into the capsule and reads `spec_version` from the validator.

### Articles and Side Runs

- 2026-10-23: the cube at Re 300 cut by its symmetry plane, with its macros (`docs/cube-re300-symmetry-plane/`).
- 2026-10-31: the cube at Re 300, turned (`docs/cube-re300-turned/`).

## 0.11 (2026-10-27)

### Signals

`signals/` is specified: `phase_average.csv` and `spectrum.csv` over one window of whole periods of a reference signal, each column declaring how it was formed, and `signals.json` with the same facts.

## 0.10 (2026-10-20)

### Every convergence gets a status

The band of observed order is declared (`order_band`). A fifth status, `above_order`, comes with `gci_order` and `gci_fs`. `behaviour` and `status` are separate statements, an oscillation that shrinks is `converged`, and an iteration error nobody measured is `null`. `cd` is the whole traction; its normal viscous part, when above 0.1 percent of `cd`, is carried as `cd_viscous_normal` so the split closes.

### Views from the card

The extractor draws the views the card asks for, with titles per SPEC 3.3 above the band so image differencing crops them away, and builds stations only when the card names them. The NACA 0012 card joins the examples.

### Maintenance

- 2026-10-23: `CITATION.cff` validated in CI; the author's family name keeps its accent.

## 0.9 (2026-10-19)

### Discretization declared

A capsule declares its discretization study in space, time or both: four states per quantity and the iteration error of each mesh, or `study: "none"` when nothing was measured. The decay of the slowest mode, `n_e`, comes with its source and window. A derived quantity states how it was sampled. One new check.

### A capsule can be built again

The README documents the extraction card, `card.json`: the body, its reference values, the stations and the views, each view with the question it answers. When there is no card, `extract_capsule.py --propose-card` lets a language model propose one, every entry marked `read` or `inferred`, and `manifest.json` records who wrote it and its sha256.

## 0.8 (2026-10-19)

### Time statistics

`time_mean`, `time_rms` and `_window_tU_over_L`, and one written form for a span. A colormap is a measurable property, named in `manifest.json` as the producing software names it. The Reynolds number is `re` in `reference`.

## 0.7 (2026-10-17)

### Naming a capsule, and the manifest as build record

The alias names what varies in the collection, with solver codes for the variant suffix. `manifest.json` is the build record, with the producing software under `recipe`; the scripts stay outside the capsule.

### Capsule Extractor v0

`tools/extract_capsule.py` assembles a capsule from a neutral package, and `macros/extractor/` is its STAR-CCM+ adapter: a solved `.sim` in, a capsule out. A frozen package of the cube at Re 300 serves as fixture.

## 0.6 (2026-10-14)

### How each value was formed

A file holding a field declares whether it is one instant or a statistic, and over which window. Planes carry their header with the nodes in the body. Force coefficients come with their pressure and friction split.

## 0.5 (2026-10-14)

### Definitions apart from recipes

Each artifact is defined in terms no solver owns, with the STAR-CCM+ steps under **Recipe**. A key names the quantity, never the instrument. The token budget is a design target, not a gate.

### Articles and Side Runs

- 2026-10-10: the cube at Re 300 as a Side Run; 2026-10-16: the corner singularity of the cube at Re 100.
- 2026-10-17: probe records for Parts 7a, 7b and 7c, and literature anchors for the cube from Re 100 to 3000.

## 0.4 (2026-09-30)

### Environment, window statistics and convergence

The root block `environment` records solver, version, build, platform and precision. A run not converged publishes window statistics for every scalar, and the `convergence` block says how the run was judged, with its `uncertainty`. `diff.json` signs every view and frame it measured, and `base.commit` is a full SHA. Validator 1.5.

### The Part 7 cube sweep (2026-10-01 to 2026-10-13)

Capsules of the cube at Re 100, 300, 600, 1000 and 3000 from one macro chain under `macros/t7/`, open to any sweep point. `tools/check_mirror.py` tests a mesh for mirror symmetry.

## 0.3 (2026-09-09)

### Declared extensions, and `diff`

A capsule may declare optional, additive extensions in `summary.json`. The first, `diff`, compares two capsules view by view on grayscale at 256 levels, with a threshold in physical units and a base declared by alias, repository, commit and path. `capsule_naca0012_aoa7` is the incidence variant with its diff against `aoa5`. Validator 1.4.

### Maintenance

- 2026-09-19: `llms.txt` and the series index; link to the Javadoc MCP server.

## 0.2 (2026-09-04)

### Frozen as published, migrated alongside

Capsules as published stay byte for byte under `examples/as-published/`; migrated copies live under `examples/`, and CI checks both. A dimensional quantity takes one form, a unit suffix on its key inside `reference`. Burned-in titles declare regime and span, and token figures come from the measured ledger. `tools/migrate_reference.py` moves a capsule to the new form; validator 1.1 to 1.3.

## 0.1 (2026-09-01)

First public draft, with the layers through `views/` settled. Example capsules for the Ahmed body, the NACA 0012, the cube at Re 200, the jet and the delta wing; `tools/check_capsule.py` with its self test, the token ledger with a budget gate, probe records for Parts 1 to 5 with the defect ledger, and CI that validates every example capsule.
