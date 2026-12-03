# capsule_cube_re0300_acu

Files: [`capsule_cube_re0300_acu/`](capsule_cube_re0300_acu/)

Flow around a cube at $Re_D = 300$, the case of
[`capsule_cube_re0300`](capsule_cube_re0300.md) solved with a second solver:
Altair AcuSolve 2026.1, steady, on 508,096 hexahedra of its own
block-structured mesh. The capsule was built by the adapter in
[`adapters/acusolve/`](../adapters/acusolve/README.md), which writes the
neutral package that `tools/extract_capsule.py` reads; the extractor and the
validator are the ones the STAR-CCM+ capsules use, at commit `b1c1e38`.
`manifest.json` lists the scripts of the chain by path and sha256.

The steady solver reaches no steady state here either. `convergence.status` is
`no_steady_state`: the run stopped at the cap of 300 steps, and the published
values are means over five windows of 50 steps after a discard of 50. They are
step means, not time averages, as `convergence.time_basis` says. Against the
STAR-CCM+ capsule of the same case, `cd` is 0.891 against 0.880, and
`x_reattach_D` 3.39 against 2.79.

## Known issues

- The mesh is the adapter's own, not the mesh of the STAR-CCM+ capsule, and
  there is no mesh-independence study.
- `cp_min` and `cp_stagnation` are nodal extremes on the cube faces, so they
  depend on the resolution at the edges.
