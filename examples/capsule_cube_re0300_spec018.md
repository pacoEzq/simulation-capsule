# capsule_cube_re0300_spec018

Files: [`capsule_cube_re0300_spec018/`](capsule_cube_re0300_spec018/)

Flow around a cube at $Re_D = 300$, the case of
[`capsule_cube_re0300`](capsule_cube_re0300.md), run again in Simcenter
STAR-CCM+ 2606 on the published mesh of 501,860 cells and built by the adapter
in [`adapters/starccm/`](../adapters/starccm/README.md) with the extractor at
tag `spec-0.18`. It is the STAR-CCM+ capsule that the readers of arm A were
given in [the cube trial](../cases/cube/README.md), published under this name
so that the trial can be repeated: the package and the extractor are the ones
the trial used, and only the working alias was replaced by this name.

The steady solver reaches no steady state. `convergence.status` is
`no_steady_state`: the run stopped at 15,000 iterations and the published
values are means over iterations, not time averages, as
`convergence.time_basis` says. `cd` is 0.880 and `x_reattach_D` 2.79, as in
the AcuSolve capsule's comparison.

## Known issues

- Built to SPEC 0.18: what later versions add (the drift of a period, how a
  value was taken in space, the background of an image) is reported by the
  validator as information.
- `planes/plane_y0.csv` keeps 11 nodes on the surface of the cube that SPEC
  4.3 omits: its header counts 14 nodes in the body, and the rule gives 25, as
  in the AcuSolve capsule. The rows are where |x| or |z| is 0.5 D and the other
  no more than 0.5 D; a reader that compares planes drops them.
- `convergence.stop_reason` names `cl` as the quantity that failed the gate in
  the last two windows. `cy` failed it too, with a drift of 4.06 standard
  errors against a gate of 2, as its entry in `quantities` says.
- The files stay as the readers of the trial were given them, so neither is
  corrected there.
- No mesh-independence study for this case; the trial's report says how its
  questions dealt with that.
