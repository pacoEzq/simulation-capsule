# capsule_cylinder_re0100_modes

Files: [`capsule_cylinder_re0100_modes/`](capsule_cylinder_re0100_modes/)

The cylinder of [`capsule_cylinder_re0100`](capsule_cylinder_re0100.md) with two
more layers, `modes/` and `snapshots/`. Same case and same run: flow past a
circular cylinder at $Re_D = 100$, laminar, constant density, 2D, solved with
the implicit unsteady solver at $\Delta t\, U/D = 0.02$ on 179,040 cells, run to
$tU/D = 300$. The capsule is assembled by `tools/extract_capsule.py` and the
macros in `macros/extractor/` from the extraction card beside this file,
[`capsule_cylinder_re0100_modes.card.json`](capsule_cylinder_re0100_modes.card.json).

It carries its own name because it holds more than the capsule it starts from.
The suffix names the layer the base lacks (SPEC 2.1).

Time is factored, not sampled, and this capsule does it three ways over the same
32 whole periods of `cl`.

`signals/` folds the history of `cd`, `cl` and the probe velocities onto 32
phases of one shedding cycle in `phase_average.csv`, and gives its frequency
content in `spectrum.csv`. The shedding line of the spectrum falls on bin 32, at
St 0.1646.

`modes/` holds a proper orthogonal decomposition of the fluctuation of `u` and
`v`, from 1,943 snapshots of a region around the wake. Modes 1 and 2 are a pair
at the shedding frequency and carry 95% of the fluctuation energy between them;
`modes_z0.csv` tabulates both on the nodes of the plane, `coefficients.csv`
gives their coefficients over the 32 phases, and modes 1 and 3 are drawn.
`modes.json` states the inner product, the normalisation and what two modes
leave out.

`snapshots/` holds two images of the phase-mean vorticity, at phases 0 and
0.25 of the cycle.

Both layers are post-processing of the solution, made outside the extractor by
the three tools in `macros/t9/`; `manifest.json` names them in
`postprocess.chain`, by path and sha256 at `f924e37`. `RenderXyzTable.java` is
the file that drew the four images. `ExportSnapshots.java` and `pod_modes.py`
differ from the files that produced the snapshots and the modes only in
comments.

The scalars in `summary.json` are time statistics over that window: `cd` is a
`time_mean`, `cl` carries its `time_rms`, and the `window` block compares the first
16 periods with the last 16. The plane `plane_z0` and the view `view_u_rms_z0` hold
the mean and RMS fields.

## Against capsule_cylinder_re0100

The layers the two share were extracted again for this capsule, assembled on
2026-11-30 with the extractor at `f924e37` and under SPEC 0.16, and their
numbers are close but not identical.
The window is `tU/D 105.523 to 299.899` here and `105.521 to 299.886` in the
base, St is 0.164629 against 0.164639, the mean `cd` 1.32086 against 1.32087,
and the RMS of `cl` 0.22138 against 0.22146. The line of `cd` in the spectrum is
on bin 64 in both, at St 0.329258 here and 0.329278 there.

The Part 8a and 8b probe records read the base, not this capsule. This one
shipped with the [Part 9a post](https://community.sw.siemens.com/s/question/0D5Vb00001obWbeKAE/preparing-cfd-output-for-large-language-models-9a10-transient-fields-ii-modes-a-field-as-patterns-and-coefficients), and its probe record is
[part-9a](../probes/part-9a_cylinder_re0100_modes.md). The capsule as attached
to the post is kept under
[`as-published/`](as-published/capsule_cylinder_re0100_modes/), the same
bytes.

## Known issues

- The plane and the view are statistics over `tU/D 100 to 300`, as their header
  and title say, while `summary.json`, `signals/` and `modes/` use the 32 whole
  periods from `tU/D 105.523 to 299.899`. SPEC 4.9.1 asks one window per
  capsule; the field statistics were accumulated by the solver from a fixed
  start, so they could not follow the period window.
- The capsule declares SPEC 0.16, the version it was built to. The three blocks
  of `manifest.json` that record the two new layers, `modes`, `snapshots` and
  `postprocess`, and the suffix in the name are described from SPEC 0.17 on
  (2.1, 4.8); the capsule meets both.
- Within the pair of modes 1 and 2 the first carries less energy than the
  second, 45.9% against 49.1%. The order is that of the gauge, not of the
  energy (SPEC 4.9.2).
