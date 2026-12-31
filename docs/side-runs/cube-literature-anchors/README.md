# Cube Drag Coefficient from $\mathrm{Re} = 100$ to $\mathrm{Re} = 3000$: Six Simulation Capsules Against the Literature

*CFD drag, recirculation length and Strouhal number of a cube in laminar flow, checked against two numerical studies and two drag correlations, with the definition of every number next to the number.*

Francisco Ezquerra Larrodé · October 2026, revised December 2026

## The question

A Simulation Capsule of the cube reports drag coefficient, recirculation length and base pressure as plain scalars, and whoever opens one asks first: are these numbers right? The capsule cannot answer that. It can say how it measured each number, which is a different question, and the answer to the first one has to come from outside. For a cube held face-on in uniform laminar flow two numerical studies cover the range. [Meng, An, Cheng and Kimiaei (2021)](https://doi.org/10.1017/jfm.2021.406) run direct numerical simulations from $\mathrm{Re} = 1$ to 400. [Khan, Sharma and Agrawal (2020)](https://doi.org/10.1115/1.4044821) use a lattice Boltzmann method from 84 to 770, and check themselves against simulations by [Saha (2004)](https://doi.org/10.1063/1.1688324) and experiments by [Klotz et al. (2014)](https://doi.org/10.1017/jfm.2014.236).

This note sets the six published cube capsules of the [simulation-capsule repository](https://github.com/pacoEzq/simulation-capsule) beside them. It is not a validation. It is a table, two figures, and one hypothesis that I tested and then dropped.

**What changed in December 2026.** The first version took Khan et al. as its only reference and found our drag at $\mathrm{Re} = 100$ 34% too high. It also evaluated Haider and Levenspiel with the side of the cube, when that correlation is written for the sphere of equal volume, and it compared recirculation lengths measured from different origins. With Meng et al. in the table and the definitions converted, the conclusion at $\mathrm{Re} = 100$ reverses.

## The reference values

Meng et al. are the reference for this note up to $\mathrm{Re} = 400$. They simulate the same case with the same definitions: a fixed cube with one face normal to the stream, Reynolds number on the side, drag over $\tfrac{1}{2}\rho U^2 D^2$. Their box is 37.5D by 15D by 15D with the cube 7.5D from the inlet, blockage 0.44%. They tabulate $C_d$ only at $\mathrm{Re} = 400$, so I took the other values from the coordinates of the markers in their figure 26(a), which is a vector drawing. The same procedure returns 0.873 at $\mathrm{Re} = 400$, where their table says 0.873.

Khan et al. simulate the cube on a cubic lattice, 12 nodes per side, inside a box of 25D by 15D by 15D. Their grid study moves $C_d$ by 1 to 2% between 12 and 20 nodes. Four regimes emerge. Steady and axisymmetric up to $\mathrm{Re} = 200$; steady but no longer axisymmetric from 215 to 250; unsteady with one symmetry plane kept from 276 to 300; unsteady with none beyond 339. To their own points they fit a drag correlation valid for $\mathrm{Re} \le 900$,

$$C_d = \frac{24}{\mathrm{Re}}\left(1 + 1.059\,\mathrm{Re}^{0.09412}\right) + \frac{1.106}{1 + 237.4\,\mathrm{Re}^{-1}}.$$

[Haider and Levenspiel (1989)](https://doi.org/10.1016/0032-5910(89)80008-7) give coefficients for the cube in the same functional form, $a = 0.2734$, $b = 0.5510$, $c = 1.406$, $d = 762.39$, $e = -1$. Their correlation describes freely falling particles, whatever way they turn, and both its Reynolds number and its reference area belong to the sphere with the volume of the particle. For a cube that sphere has diameter $D_{eq} = (6/\pi)^{1/3} D = 1.2407\,D$ and cross-section $1.2090\,D^2$. To compare with a capsule, evaluate the correlation at $1.2407\,\mathrm{Re}$ and multiply the result by 1.2090. At $\mathrm{Re} = 100$ that turns 1.233 into 1.382, and a capsule 9% above into a capsule 3% below. I have not read the 1989 paper itself; the definition is the one that later authors state when they use it.

[Taborda and van Wachem (2026)](https://arxiv.org/abs/2608.18890), a preprint, fit a correlation to simulations of a fixed cube in known orientation, with the same equivalent sphere as reference. Face-on it reduces to $C_d = 28\,(1 + 0.15\,\mathrm{Re}_p^{0.687})/\mathrm{Re}_p$ up to $\mathrm{Re}_p = 300$, which is $\mathrm{Re} = 242$ on the side. Converted, it gives 1.396 at $\mathrm{Re} = 100$.

Three definitions decide which numbers can be compared at all.

| quantity | the literature | the capsules |
|---|---|---|
| $C_d$ | Meng and Khan: force over $\tfrac{1}{2}\rho U^2 D^2$, time mean where unsteady. The two correlations: equivalent sphere, converted here | `forces.cd` from the force coefficient report, over $\tfrac{1}{2}\rho U^2 D^2$; where the steady run never converged, an iteration mean over the stationarity windows, and `cd_statistic` says so |
| $L_r\text{/}D$ | Meng: from the centre of the cube to the farthest point where $u$ changes sign; 0.5 subtracted here. Khan: along the wake axis, origin not stated | `wake.recirculation_length_D`, from the centre of the rear face, criterion $u\text{/}U < 0$; in the sweep, the mean of instantaneous lengths and not the length of the mean field |
| $\mathrm{St}$ | $fD\text{/}U$ of the side force in a transient simulation | in no capsule; a steady run has no clock, see below |

The origin of $L_r$ matters more than any solver setting: half a cube is between a fifth and a third of the bubble at these Reynolds numbers. Khan et al. compare their lengths directly with Saha's, and Saha measures from the centre of the cube ([Saha 2006](https://doi.org/10.1016/j.ijheatfluidflow.2005.05.002)), so theirs probably start there too. Since they do not say it, I leave their lengths out of the table.

## The sweep against the literature

Five capsules of the Part 7 sweep share one Simcenter STAR-CCM+ mesh of 501,860 cells, generated once and reused at every Reynolds number, so any change from one row to the next comes from the Reynolds number and from nothing else.

| $\mathrm{Re}$ | capsule | $C_d$ | Meng DNS | Khan correlation | Haider and Levenspiel, converted | $L_r\text{/}D$ | Meng $L_r\text{/}D$ |
|---|---|---|---|---|---|---|---|
| 100 | `capsule_cube_re0100`, converged | 1.342 | 1.32 (+2%) | 0.960 (+40%) | 1.382 (-3%) | 1.47 | 1.50 |
| 300 | `capsule_cube_re0300`, no steady state | 0.880 | 0.851 (+3%) | 0.842 (+4%) | 1.192 (-26%) | 2.29 ± 0.15 | 2.28 |
| 600 | `capsule_cube_re0600`, stationary | 0.987 | | 0.910 (+8%) | 1.286 (-23%) | 2.40 ± 0.30 | |
| 1000 | `capsule_cube_re1000`, stationary | 1.071 | | 0.967 (+11%, extrapolated) | 1.400 (-23%) | 2.41 ± 0.46 | |
| 3000 | `capsule_cube_re3000`, stationary | 1.129 | | 1.051 (+7%, extrapolated) | 1.616 (-30%) | 2.24 ± 0.62 | |

Percentages are capsule against source. The ± on our $L_r$ is the standard deviation across windows that each file reports.

![Drag coefficient of a cube against Reynolds number: six Simulation Capsules, the DNS points of Meng et al. 2021, the LBM points of Khan et al. 2020, Saha 2004, and the Khan and Haider-Levenspiel drag correlations, the second converted to the side of the cube](cube-anchors-cd.png)

Figure 1. C<sub>d</sub> against Re. Filled circles: the sweep capsules. Open diamond: the Part 3 capsule on another mesh. Open circle: the transient run at Re = 300. Crosses: Meng et al. Squares: Khan et al. Triangles: Saha, 2004 filled and 2006 open. The Haider and Levenspiel curve is converted to the side and the face of the cube.

At $\mathrm{Re} = 100$ the capsule agrees with the simulations of Meng et al.: drag 2% high, bubble 2% short. Khan's "around 1" is the value that stands apart. It sits 24% below Meng et al., and the gap closes as the Reynolds number grows, to 12% at 200 and 2% at 300. Saha (2006) tabulates 1.23, 7% below Meng et al., on a grid of 142 by 78 by 78 cells. So the published simulations still disagree at this Reynolds number, and our capsule is above all of them. I take Meng et al. as the reference because their definitions are the capsule's and because an independent spectral-element study ([Schuh Frantz et al. 2025](https://doi.org/10.1017/jfm.2025.10469)) comes within 1% of their curve at $\mathrm{Re} = 270$. The two converted correlations also land near the capsule, 3 and 4% above it.

At $\mathrm{Re} = 300$ the capsule is 3% above Meng et al. The transient run of the [steady-versus-transient study](../cube-re300/README.md) gives $C_d = 0.883$ and $\mathrm{St} = 0.099$ against 0.83 and 0.098 in Khan et al., and reproduces the signature of their regime 3 too: one side force constant, the other oscillating, one symmetry plane kept.

From $\mathrm{Re} = 600$ upwards I have no simulation with the same definition to compare with. The capsules run 7 to 11% above Khan's fit, two of the three beyond its range, and 23 to 30% below Haider and Levenspiel. That second distance says little about the capsules: a falling cube tumbles and shows the stream its edges and corners, ours never moves. The agreement of that correlation at $\mathrm{Re} = 100$ may be luck for the same reason.

## The hypothesis I dropped

Mesh was the first suspect, and the [corner refinement study](../cube-re100/README.md) had already cleared it: four meshes at $\mathrm{Re} = 100$, $C_d$ between 1.335 and 1.342 on every one. The second suspect was the box. Our sweep inherits the Part 3 domain, 10D wide and 10D high with the inlet 5D upstream, so blockage is 1% against the 0.44% of Khan et al., and walls sit at 5D against their 7.5D. Free-slip walls closing in on a body at low Reynolds number raise its drag, viscous displacement of a cube at $\mathrm{Re} = 100$ reaches far, and the test was cheap: a line probe on the symmetry plane at cube height, $x\text{/}D = -0.5$, running from the wall at $z\text{/}D = 0.5$ to the boundary at 5, exported from saved solutions of three sweep points without solving anything.

![Lateral profile of streamwise velocity beside a cube at Re 100, 300 and 3000, from the cube wall to the free-slip lateral boundary at z/D = 5, with the 1% blockage level and the lateral boundary of Khan et al. at z/D = 7.5 marked](cube-anchors-lateral.png)

Figure 2. u/U against z/D along the line x/D = -0.5, y = 0. Dashed: u/U = 1. Dotted: the 1% that mass conservation already demands as a section average. Red: the lateral boundary of this domain at z/D = 5 and of Khan et al. at 7.5.

Beyond $z\text{/}D$ of about 2 the three curves are one curve. At the boundary $u\text{/}U$ reads 1.0075 at $\mathrm{Re} = 100$, 1.0078 at 300 and 1.0083 at 3000, under the 1% that blockage alone accounts for, and with no trend. A wall at 5D squeezes the flow at $\mathrm{Re} = 100$ exactly as little as at 3000. Whatever separates our drag from Khan's, it is not confinement by the lateral walls, and I deleted the paragraph I had written about it.

The first version of this note left two candidates open, the inlet and the reference itself. The inlet is now measured. With the inlet moved from 5D to 15D upstream, $C_d$ at $\mathrm{Re} = 100$ goes from 1.342 to 1.330, less than 1%, and towards the 1.32 of Meng et al. That leaves the reference. A lattice Boltzmann cube with 12 nodes per side resolves the shear on its faces coarsely, and at $\mathrm{Re} = 100$ friction is 22% of our drag, 0.29 of 1.34. That may be the reason; I have not tested it, and it is their simulation, not mine.

## The Part 3 mesh

`capsule_cube_re200`, from Part 3, is a different simulation: 405,673 cells, two prism layers against twelve, built three months earlier on another release. It has no place in the table above. It belongs here because $\mathrm{Re} = 200$ is the best documented Reynolds number in the literature, the top of the steady symmetric regime, where three simulations give both drag and recirculation length.

| source | $C_d$ | $L_r\text{/}D$ from the rear face |
|---|---|---|
| `capsule_cube_re200` | 0.967 | 2.16 |
| Meng et al. (2021) | 0.947 | 2.18 |
| Saha (2004) | 0.87 | 2.15 |
| Khan et al. (2020) | 0.832 | 2.54, origin not stated |
| Taborda and van Wachem (2026), converted | 1.040 | |
| Haider and Levenspiel (1989), converted | 1.201 | |

Same pattern as the sweep: 2% above Meng et al., 16% above Khan, on a different mesh in the same box. Saha's length is 2.65, and he defines it from the centre of the cube in his 2006 paper; I subtracted half a side. The first version of this note compared it with ours as if both started at the rear face, and called our bubble 15% short. It is not.

## What the capsules did not carry

Building this table required three pieces of information that no capsule contains.

Domain extents. Only `capsule_cube_re200` declares them in `summary.json`; sweep files carry 501,860 cells and nothing about the box around them. The comparison depended on that quantity, if only to rule it out, and five files out of six lacked it.

Strouhal number and side-force phase. Khan et al. draw their regime boundaries from force histories: whether side forces stay constant, whether one oscillates while the other holds, whether they correlate at all. A steady run has no physical time, so none of that exists in its capsule, and the transient row for $\mathrm{Re} = 300$ comes from the companion study instead.

The symmetry class of the wake. Our chain already checks mirror-image pairs of points on one plane and reports the largest difference; the classification of Khan et al. is that same check on two planes plus a steadiness flag. The ingredients of a regime label are all there; nobody has assembled them yet.

Each is a line in `summary.json`, not a new artifact. Whether they belong in the specification is the specification's question; what this note shows is that they are the first things a reader looks for when comparing a capsule with the literature.

## What to take away

A scalar in a capsule can only be compared when its definition travels with it, and definitions are where these files did well: `recirculation_length_D` says where it starts and what it thresholds, `cd_statistic` says what kind of mean it is. Definitions are also where the first version of this note went wrong, twice. A correlation written for the sphere of equal volume was read with the side of the cube, and a length measured from the centre of the cube was set beside one measured from its rear face. Neither mistake was in a capsule. Both were in the way I read the papers, and both pushed towards the same false conclusion, that our wake closed too soon and our drag was too high.

With the definitions converted, the capsules sit 2 to 3% above the simulations of Meng et al. between $\mathrm{Re} = 100$ and 300. From 600 upwards the question stays open until there is a simulation of the fixed cube to compare with. The comparison also exposed a line that `summary.json` should carry and does not, the domain extents. No self-test in the chain had caught that.

## References

- Meng, Q., An, H., Cheng, L., Kimiaei, M. (2021). Wake transitions behind a cube at low and moderate Reynolds numbers. *Journal of Fluid Mechanics* 919, A44. [doi:10.1017/jfm.2021.406](https://doi.org/10.1017/jfm.2021.406)
- Khan, M. H., Sharma, A., Agrawal, A. (2020). Simulation of flow around a cube at moderate Reynolds numbers using the lattice Boltzmann method. *Journal of Fluids Engineering* 142(1), 011301. [doi:10.1115/1.4044821](https://doi.org/10.1115/1.4044821)
- Saha, A. K. (2004). Three-dimensional numerical simulations of the transition of flow past a cube. *Physics of Fluids* 16(5), 1630. [doi:10.1063/1.1688324](https://doi.org/10.1063/1.1688324)
- Saha, A. K. (2006). Three-dimensional numerical study of flow and heat transfer from a cube placed in a uniform flow. *International Journal of Heat and Fluid Flow* 26, 80. [doi:10.1016/j.ijheatfluidflow.2005.05.002](https://doi.org/10.1016/j.ijheatfluidflow.2005.05.002)
- Schuh Frantz, R. A., Mimeau, C., Salihoglu, M., Loiseau, J.-C., Robinet, J.-C. (2025). Bifurcation sequence in the wakes of a sphere and a cube. *Journal of Fluid Mechanics* 1018, A30. [doi:10.1017/jfm.2025.10469](https://doi.org/10.1017/jfm.2025.10469)
- Klotz, L., Goujon-Durand, S., Rokicki, J., Wesfreid, J. E. (2014). Experimental investigation of flow behind a cube for moderate Reynolds numbers. *Journal of Fluid Mechanics* 750, 73. [doi:10.1017/jfm.2014.236](https://doi.org/10.1017/jfm.2014.236)
- Haider, A., Levenspiel, O. (1989). Drag coefficient and terminal velocity of spherical and nonspherical particles. *Powder Technology* 58(1), 63. [doi:10.1016/0032-5910(89)80008-7](https://doi.org/10.1016/0032-5910(89)80008-7)
- Taborda, M. A., van Wachem, B. (2026). Orientation-dependent drag, lift, and torque correlations for regular Platonic polyhedral particles. Preprint. [arXiv:2608.18890](https://arxiv.org/abs/2608.18890)
- Companion notes in this repository: [Steady vs Transient CFD of Vortex Shedding: a Cube at Re = 300](../cube-re300/README.md) and [Pressure Singularity at a Sharp Corner: Mesh Refinement of a Cube at Re = 100](../cube-re100/README.md).

---

Khan et al. values are quoted from the text and tables of their article; no figure or table of theirs is reproduced, and the note column of the CSV says which values are read from a figure. The values of Meng et al. below $\mathrm{Re} = 400$ are digitised from their figure 26. The capsule values come from the `main` branch of this repository on 17 October 2026. The figures are drawn by [`fig_cube_anchors_cd.py`](fig_cube_anchors_cd.py) from [`cube_anchors_cd.csv`](cube_anchors_cd.csv) and by [`fig_cube_anchors_lateral.py`](fig_cube_anchors_lateral.py) from `lateral_re0100.csv`, `lateral_re0300.csv` and `lateral_re3000.csv`, exported by [`lateral_probe.java`](lateral_probe.java); all in this folder. Text, figures and data are [CC BY 4.0](../../../LICENSE-DOCS); the scripts and the macro are [MIT](../../../LICENSE).

Personal project by [Francisco Ezquerra Larrodé](https://github.com/pacoEzq), published with the [simulation-capsule](https://github.com/pacoEzq/simulation-capsule) repository. Views are my own.
