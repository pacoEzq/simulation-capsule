# adapters/acusolve

Solver adapter for Altair AcuSolve. It turns an AcuSolve case of a cube in a uniform stream into the neutral package `pkg_<alias>/` that `tools/extract_capsule.py` reads, the same package the STAR-CCM+ macros in `macros/extractor/` write. The extractor does not change: `adapter.json` lists these scripts in `chain`, each by path and sha256.

## Scripts, in the order they run

| Script | Reads | Writes |
|---|---|---|
| `acu_mesh_cube.py` | arguments (`--re`, `--preset`, `--steps`, `--scale`, `--unsteady`) | `MESH.DIR/` (coordinates, connectivity, surfaces), `<name>.inp`, `mesh.json` |
| AcuSolve | `<name>.inp` | `ACUSIM.DIR/`, `<name>.<run>.Log` |
| `acuTrans` (three calls, listed in `adapter.json`) | `ACUSIM.DIR/` | last-step EnSight `.case`, multi-step EnSight `.case` in `ens_all/`, surface integrals `<name>_srf<k>.osi` |
| `acu_plane.py` | last-step `.case`, `card.json` | `pkg/planes/plane_<stem>_raw.csv`, `.png`, `render_planes.json` |
| `acu_fields.py` | multi-step `.case`, `card.json` | `pkg/fields.json`, `pkg/views/view_cp_body.png` |
| `acu_forces.py` | `<name>.inp`, `.osi` files | force coefficients per step (called by `acu_package.py`) |
| `acu_package.py` | all of the above, newest `.Log` | `pkg_<alias>/` |

`acu_compare.py` is not part of the chain: it compares the `summary.json` of two capsules key by key.

The folder name of the case is the AcuSolve problem name. `card.json` in the case folder is the card of the capsule (body, stations, ranges).

## Mesh families and transient decks

`acu_mesh_cube.py` v3 adds two options. Without them it writes the same mesh and the same `.inp` as the first version, byte for byte; only `mesh.json` gains the keys `scale` and `run`.

- `--scale s` multiplies the lengths of the preset by `s` and raises its growth ratio to the power `s`. With 1.5, 1 and 1/1.5, the preset `ref` gives 171,953, 529,716 and 1,763,321 nodes, a family for a grid convergence study.
- `--unsteady` writes a transient deck on the same mesh: a fixed time increment `--dt`, a minimum and a maximum of stagger iterations per step, the forces on the cube at every step, and cumulative time averages. `--tol` and `--relax` act on the steady deck only. The rest of the chain in this folder packages steady runs: `acu_package.py` stops on a transient deck.

The capsules `capsule_cube_re0100_acu` and `capsule_cube_re0300_acu` name these scripts by path and sha256. The files with those hashes are the ones of commit `a26751a`.

## Dependencies

Python 3.10 or later. `acu_mesh_cube.py`, `acu_forces.py`, `acu_package.py` and `acu_compare.py` use the standard library only. `acu_plane.py` and `acu_fields.py` need VTK, numpy and matplotlib; the example capsules were made with Python 3.12.12, VTK 9.7.2, numpy 2.5.5 and matplotlib 3.11.2. AcuSolve and acuTrans 2026.1.

## What the package holds, and its limits

- Everything is nondimensional with the cube side D, the inflow speed U and rho = 1; `mu = 1/Re`.
- Forces come from the traction integrals of the six cube faces at every step. A run that does not meet the convergence criterion is reported over windows of 50 steps after a discard of 50; a converged run is reported at its last step (`instantaneous`).
- Pressure, wake, probe and plane-extreme statistics are taken at the nodal outputs of the same span, every `output_frequency` steps (10 by default). `windows_note` says so.
- `x_reattach_D` is the largest x of the u/U = 0 iso-surface behind the cube; `cp_min` and `cp_stagnation` are nodal extremes on the cube faces, so they depend on the resolution at the edges.
- The mesh is the adapter's own block-structured hexahedral mesh, not the mesh of the STAR-CCM+ capsule; there is no mesh-independence study.
- The AcuSolve Log is not copied into the package: `run_log.txt` keeps only the numbers read from it.
