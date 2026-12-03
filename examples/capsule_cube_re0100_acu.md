# capsule_cube_re0100_acu

Files: [`capsule_cube_re0100_acu/`](capsule_cube_re0100_acu/)

Flow around a cube at $Re_D = 100$, the case of
[`capsule_cube_re0100`](capsule_cube_re0100.md) solved with a second solver:
Altair AcuSolve 2026.1, steady, on 508,096 hexahedra of its own
block-structured mesh. The capsule was built by the adapter in
[`adapters/acusolve/`](../adapters/acusolve/README.md), which writes the
neutral package that `tools/extract_capsule.py` reads; the extractor and the
validator are the ones the STAR-CCM+ capsules use, at commit `b1c1e38`.
`manifest.json` lists the scripts of the chain by path and sha256.

The solver converged at step 17, so `convergence.status` is `converged` and the
values are instantaneous at the last step. Against the STAR-CCM+ capsule of the
same case, `cd` is 1.353 against 1.342 and `x_reattach_D` 2.03 against 1.97.

## Known issues

- The mesh is the adapter's own, not the mesh of the STAR-CCM+ capsule, and
  there is no mesh-independence study.
- `cp_min` and `cp_stagnation` are nodal extremes on the cube faces, so they
  depend on the resolution at the edges.
