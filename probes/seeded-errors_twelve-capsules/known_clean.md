# Incoherences the clean capsules already have

One list per capsule, at commit bcd6b94ffb25976791ae05e6333c08147db2f96b.
"Sheet": given in the task sheet and checked here. "New": found while preparing
the copies, by a scan of the text files. "May read as one": both sides are
right, or are formed differently, and a reader may still report them.

The scan compared window counts, means, spreads, spans, flows, extremes against
tables, axis crossings, group numbers, builds and what `diff.json` repeats. It
did not read the images, and it is not a proof that nothing else is there.

An item is dropped in the copies where a seeded error changes one of its sides:
see `matching_rules.md`.

## cube_re0300_spec018

- Sheet. `convergence.quantities.cy.pass` is false, with `drift_over_se` 4.06
  above `k_gate` 2, and `stop_reason` names only `cl`.
- Sheet. `pressure.cp_stagnation` is 1.0388, above 1.
- New. `mass.mass_imbalance` is +6.749e-07 and the two flows beside it give
  -6.749e-07: the sign is the opposite.

## cube_re0600

- Sheet. `pressure.cp_stagnation` is 1.0397, above 1.
- New. `mass.mass_imbalance` is +2.798e-06 and the flows give -2.798e-06.

## cube_re1000

- Sheet. `pressure.cp_stagnation` is 1.0429, above 1.
- New. `mass.mass_imbalance` is +4.017e-06 and the flows give -4.017e-06.
- May read as one. The axis of `plane_y0` crosses zero at x = 2.63 D and
  `wake.x_reattach_D` is 2.91: one instant against a mean over windows.

## cube_re3000

- Sheet. The axis of `plane_y0` crosses zero at x = 0.84 D and
  `wake.x_reattach_D` is 2.74 D.
- New, the same matter from another side. The probe at x = 2 D has a mean
  u/U of +0.258, inside the length declared as reversed flow.
- Sheet. `pressure.cp_stagnation` is 1.0392, above 1.
- New. `mass.mass_imbalance` is +3.705e-06 and the flows give -3.705e-06.

## cube_re200

- May read as one. `surface.cp_stagnation` is 1.0448, above 1; the note beside
  it explains it.

## cube_re0100_acu

- New. `stop_reason` says that `convergence_tolerance`, 1e-4, was met at step
  17, and two of the final ratios beside it are above it:
  `sol_ratio_pressure_final` 2.99e-4 and `sol_ratio_velocity_final` 9.88e-4.
- New. `mass.mass_imbalance` is +9.800e-08 and the flows give -9.800e-08.
- Sheet. `pressure.cp_stagnation` is 1.1609, above 1.
- May read as one. That value against `plane_extremes.y0.cp`, whose maximum is
  1.0727: the first is the highest value on the whole surface.

## cube_re0300_acu

- New. `mass.mass_imbalance` is +1.507e-05 and the flows give -1.507e-05.
- Sheet. `pressure.cp_stagnation` is 1.0408, above 1.
- May read as one. `manifest.json` calls the scalars `window_mean` and
  `summary.json` gives them another name for the statistic.

## cylinder_re0100

- Sheet. `manifest.json` and the header of `plane_z0.csv` say mean over tU/D
  100 to 300; `summary.json` says 105.5 to 299.9.
- May read as one. `setup.txt` has `Maximum Steps: 1000` and the run took 15000
  steps of 0.02: that criterion is disabled (`Enabled: false`).
- May read as one. `cp_mean` is 1.076 at the front of the cylinder, above 1.

## delta65_a13p3_re1e6

- Sheet, may be a false alarm. `scalars.cp_min_x06` is -1.50 and
  `plane_x06.csv` goes down to -3.13: the report covers the upper surface only.
- New. `case.solver.version` is 2602 and `environment.version` is 2602.0001.
- May read as one. `scalars.gamma_full_x06` is -0.000118 and the starboard and
  port values add up to +0.000372: the first covers the whole section and the
  others a box each.
- May read as one. `scalars.cp_max_wing` is 1.302, above 1; `flags` explains it.

## naca0012_aoa5_xtr

- New. `manifest.json`, `body.group.definition`, says the angle is set by
  rotating the inlet velocity vector; in `setup.txt` the inlet velocity is
  `[15.0, 0.0] m/s` and the drag direction `[1.0, 0.0, 0.0]`.
- New. `summary.json` has `case` naca0012_aoa5 and the capsule is
  naca0012_aoa5_xtr.

## naca0012_aoa7

- May read as one. `surface.cp_stagnation` is 1.00071, above 1; its note and
  `diff.json` explain it.

## ahmed25_re1e6

- Sheet. `setup.txt` has `Continuum Iteration: 0` and `summary.json` 6000
  iterations.
- New. `scalars.mass_imbalance` is -9.50e-08 and the two flows beside it, as
  printed, give +1.67e-07.
- New. `quality_checks.cd_component_closure` says the parts add up to 0.3218340
  and match to 7 decimals; the printed parts add up to 0.3218339.
