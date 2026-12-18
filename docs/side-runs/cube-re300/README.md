# Steady vs Transient CFD of Vortex Shedding: a Cube at $\mathrm{Re} = 300$

*Same mesh, two solvers, and a side force that only one of them gets right.*

Francisco Ezquerra Larrodé · October 2026

## The question

Run a steady solver on a flow that is not steady and it will still hand you numbers: monitors fall into some kind of rhythm, residuals stop dropping, and sooner or later somebody averages the last few thousand iterations and calls that the answer. How far off is it? The test case had to be small enough to repeat: a cube in uniform flow at $\mathrm{Re} = 300$, close to where the literature places the onset of vortex shedding, between $\mathrm{Re} = 255$ and 305. On the same mesh a transient run at $\mathrm{Re} = 270$ already sheds. Its shedding is periodic, at $\mathrm{St} = 0.098$, and keeps one symmetry plane while breaking the other, so at 300 the wake is well past onset. I ran it twice on one mesh. Once with the steady segregated solver in Simcenter STAR-CCM+ and once with an implicit unsteady run that started where the steady one stopped.

## Same mesh, two runs

The cube has side $D$ and sits in a uniform stream $U$. The flow is laminar, with $\mathrm{Re} = UD\text{/}\nu = 300$. The inlet is $5D$ upstream of the cube. The mesh has 501,860 cells, a base size of $0.5D$ and surface cells down to $0.05D$, and it is the mesh of the Reynolds sweep in [Part 7b](https://community.sw.siemens.com/s/question/0D5Vb00001dtHuCKAU/preparing-cfd-output-for-large-language-models-7b10-four-reynolds-numbers-the-cube-that-would-not-sit-still) of my series on preparing CFD output for language models. Two more meshes and a longer inlet came later. What they change is at the end of the setup section, and the two steady runs on a half and a quarter of the domain, which came last, get a section of their own.

The steady run stopped at 15,000 iterations. From its last iterate the transient run switched the time model to implicit unsteady, second order in time, with $\Delta t = 0.05D\text{/}U$ and ten inner iterations per step, and covered 725 time units: 14,500 steps, or 145,000 more iterations.

## What the steady solver reports

Drag behaves. Seven windows of 2,000 iterations give $C_d$ between 0.8796 and 0.8802, a mean of 0.880.

The side force does something else. Its two components, $C_l$ and $C_y$, swing slowly a quarter turn apart, so the force vector, about 0.05 in magnitude, turns around the stream axis once every 3,870 iterations or so, 3.6 turns in all; [Part 7b](https://community.sw.siemens.com/s/question/0D5Vb00001dtHuCKAU/preparing-cfd-output-for-large-language-models-7b10-four-reynolds-numbers-the-cube-that-would-not-sit-still) shows that loop in detail. Averaged over iterations, it comes out as $C_l = -0.007$ and $C_y = +0.001$: according to the steady solver, the cube feels no mean side force.

The fast flutter has a shape in the wake. I let the same steady run continue past 15,000 iterations and, from iteration 31,703 on, saved a frame every 7 iterations: the surface where $u\text{/}U = 0.5$ trails behind the cube, bends, and pinches off a blob at its tail; the next blob leaves about 63 iterations later, the same period as the flutter in $C_l$. Each frame is an iteration, not an instant.

![Four views of the u/U = 0.5 isosurface behind a cube at Re 300 over 120 iterations of a steady solver, its tail bending and pinching off](cube-re300-steady-wake-iterations.gif)

*Steady solver, iterations 32,123 to 32,242, one frame every 7 iterations. Isosurface u/U = 0.5 coloured by x/D from 0.5 to 5, seen from downstream, in isometric view, from above and from the side.*

![Ninety side views of the wake isosurface of a cube at Re 300, one every 7 steady-solver iterations, with blobs leaving the tail at regular intervals](cube-re300-steady-wake-mosaic.jpg)

*Ninety frames of the same isosurface, one every 7 iterations from 31,703 to 32,326. A blob leaves the tail about every 63 iterations.*

## What the flow does

The transient run disagrees. Within the first 75 time units the force stops turning. $C_y$ falls from 0.04 to below 0.002 and stays there, under 0.0005 after $t \cdot U\text{/}D = 150$ and under 0.00002 after 300, while $C_l$ climbs and settles around a positive mean. The $C_l$ swings keep growing until about $t \cdot U\text{/}D = 300$, so I take the statistics after that: over $t \cdot U\text{/}D = 300$ to 725 the time means are $C_d = 0.883$ (rms 0.009), $C_l = 0.081$ (rms 0.034) and $C_y = 0.0000$; split that window in two and its halves agree to 0.0005 in $C_l$ and 0.0001 in $C_d$. Not once does $C_l$ cross zero. For 425 time units it stays between 0.028 and 0.145.

![Side-force vector of a cube at Re 300 in the cl-cy plane: the steady solver's iterates trace a ring around the origin, the transient run settles on the cl axis at 0.081](cube-re300-steady-vs-transient-side-force.png)

*The steady iterates circle the origin; the transient force leaves the ring and stays on one axis.*

In the cross-flow plane the two runs look like different cases. The steady iterates trace a ring of radius about 0.05. Their mean sits in the middle of it, 0.012 or more from every iterate after the first thousand. The flow, given a clock, picks a plane, here the plane of $C_l$, and keeps pushing the cube towards one side of it, although nothing in the geometry prefers $+C_l$ over the other three lateral directions, so a different starting state would probably pick a different one with the same magnitude.

| | steady, iterations 1,000 to 15,000 | transient, $t \cdot U\text{/}D$ 300 to 725 |
|---|---|---|
| $C_d$ | 0.880 | 0.883 |
| $C_l$ | -0.007 | 0.081 |
| $C_y$ | 0.001 | 0.000 |
| side force | about 0.05, turning | 0.081, fixed |
| time scales | 3,870 and 63 iterations (pseudo-time) | $\mathrm{St} = 0.099$ and 0.028, locked 7:2 |

Drag came out of the steady run 0.3% low. Nobody would reject a drag value for that. The side force came out as zero instead of 0.081, and that is no rough estimate of the time mean: it is a different quantity, the average over a rotation the real wake never performs.

## Two clocks

Iterations are pseudo-time. Their 3,870 per turn is not a frequency. Only the transient run can say how fast anything happens. Its $C_l$ history carries two time scales. They lock together. A fast oscillation at $\mathrm{St} = fD\text{/}U = 0.099$, a period of about 10 time units, rides on a slow modulation at $\mathrm{St} = 0.028$, about 35 time units. Seven fast periods fit into exactly two slow ones, so once the wake has settled the whole signal repeats every 71 time units, and every peak of its spectrum sits on a multiple of $1/71$. The slow modulation holds 90% of the $C_l$ fluctuation energy.

![Lift coefficient of a cube at Re 300 in the transient run, repeating every 71 time units after settling, and its spectrum with every peak on a multiple of 1/71](cube-re300-transient-period.png)

*Top: C<sub>l</sub> against t·U/D, with the settling phase shaded and a dashed line every 71 time units. Bottom: spectrum of C<sub>l</sub> over t·U/D 300 to 725.*

That repeat decides the run length. A mean is only clean over whole repeats. The 425 time units after settling hold six. A first version of this article used 225 time units that still included the settling; its spectrum was too coarse to separate the two scales cleanly, and it put the slow one at $\mathrm{St} = 0.031$, a factor of about three below the shedding.

![cl and cy of a cube at Re 300 against iteration in a steady run and against time in a transient run on the same mesh](cube-re300-steady-vs-transient-histories.png)

*Top: C<sub>l</sub> and C<sub>y</sub> against iteration in the steady run. Bottom: the same coefficients against t·U/D in the transient run.*

Others have reported the same locking. [Schuh Frantz et al. (2025)](https://doi.org/10.1017/jfm.2025.10469) find a cube wake at $\mathrm{Re} = 282$ whose pattern repeats every seven shedding periods and two modulation cycles, with $\mathrm{St} = 0.0975$ and 0.0281, and [Meng et al. (2021)](https://doi.org/10.1017/jfm.2021.406) call the range from $\mathrm{Re} = 289$ to 305 high-order synchronised shedding. That makes physics the likely explanation here too. The lock survives two more meshes and a halved time step.

## What the steady answer is close to

A steady solver that does not converge is still heading somewhere. There are two candidates for where. One is the base flow, the steady solution that keeps both symmetry planes of the cube: it solves the equations at $\mathrm{Re} = 300$, but it is unstable, and the real wake has left it. The other is the transient run's time mean. I computed both. On a quarter domain, with both planes imposed, the steady solver does converge, to the base flow: 130,888 cells, and $C_d$ moves by less than $10^{-5}$ over the last 500 iterations. The time mean comes from the transient run over $t \cdot U\text{/}D$ 725 to 867, two repeats of 71. In between I ran the same solver on half the domain, with one symmetry plane, the one kind of symmetry the transient wake keeps; it does not converge either, so I ran it twice, once on CPU and once on GPU.

| | base flow, quarter domain, converged | steady, half domain, CPU / GPU | steady, full domain | transient, time mean |
|---|---|---|---|---|
| $C_d$ | 0.833 | 0.879 / 0.877 | 0.879 | 0.883 |
| recirculation length $L_r\text{/}D$ | 2.63 | 2.07 / 1.93 | 2.37 | 2.19 |
| base pressure $C_{p,\mathrm{base}}$ | -0.144 | -0.193 / -0.183 | -0.185 | -0.192 |
| strongest reverse flow on the axis, $u\text{/}U$ | -0.506 | -0.361 / -0.246 | -0.312 | -0.242 |

*For the runs that do not converge, C<sub>d</sub> is the mean of the last 500 iterations and the other rows come from the last iterate. L<sub>r</sub> is measured from the rear face.*

![Streamwise velocity on the wake axis behind a cube at Re 300: the steady run follows the transient time mean, the base flow has a longer and stronger recirculation](cube-re300-base-vs-mean-axis.png)

*u/U on the wake axis from the rear face, x/D = 0.5, to 5: base flow on a quarter domain, steady run on the full domain at its last iterate, and the time mean of the transient run over t·U/D 725 to 867.*

The steady run lands next to the time mean. Not next to the base flow. Its drag is 0.4% below that mean and 5.6% above the base flow, and along the wake axis, from $x\text{/}D = 0.5$ to 5, its velocity differs from the time mean by 0.050 rms and from the base flow by 0.165. The base flow is a different flow altogether. Its recirculation bubble is 20% longer, its reverse flow twice as strong and its base suction a quarter weaker. One symmetry plane does not change the picture. The two half-domain runs differ from each other by 0.088 rms on the axis, more than the full-domain run differs from the time mean, so within its own scatter the steady run cannot be told apart from the time mean.

That makes the steady run a rough estimate of the time mean for drag and the near wake, on this case. Not for the side force, as shown above. Nothing in the run itself tells you which quantities are which.

## Setting up the transient run

Starting from the steady solution spares the spin-up from uniform flow, and the switch in the STAR-CCM+ GUI takes a few minutes:

- Physics continuum, Models: deselect Steady, select Implicit Unsteady.
- Solvers, Implicit Unsteady: Time-Step 0.05 s and Temporal Discretization 2nd-order. With $D = 1$ m and $U = 1$ m/s, a second is one $D\text{/}U$.
- Stopping Criteria: Maximum Inner Iterations 10, Maximum Physical Time on, Maximum Steps off.
- Report monitors: trigger on Time Step. Left on Iteration, they log every inner iteration and the history mixes converged and unconverged values.
- Save under a new name and run in batch. Raising Maximum Physical Time on the saved state extends the run.

The step gives about 200 samples per fast period.

Ten inner iterations do not drive residuals down three orders within a step, but the forces do not care: rerunning 10 time units with 20 and 40 inner iterations moved $C_d$ and $C_l$ by less than 0.0001, about a hundredth of the mesh uncertainty below.

Two more meshes check the rest. They have 255,952 and 902,232 cells, cell size scaled by about 1.25 each way, with the time step scaled along so that the Courant number stays put. Every run locks 7:2. Each repeats every 70.5 to 71.6 time units. To separate step from mesh, I also ran every mesh at the medium mesh's step of 0.05, the medium mesh at half that step and the fine mesh at half its own. On every mesh the step moves $C_d$ by $5 \times 10^{-5}$ at most, some 250 times less than the mesh uncertainty, and the mesh study run at a fixed step of 0.05 extrapolates to the same drag.

| | 255,952 cells | 501,860 cells | 902,232 cells | extrapolated |
|---|---|---|---|---|
| $C_d$ | 0.891 | 0.883 | 0.878 | 0.869 ± 0.012 |
| $C_l$ | 0.083 | 0.081 | 0.080 | n/a |
| $\mathrm{St}$, shedding | 0.0993 | 0.0987 | 0.0977 | 0.096 ± 0.002 |
| $\mathrm{St}$, modulation | 0.0284 | 0.0282 | 0.0280 | 0.0275 ± 0.0006 |

$C_d$ and both Strouhal numbers converge at second order. The extrapolated drag lands inside the 0.83 to 0.87 that other studies report at this Reynolds number ([Cheng et al. 2024](https://doi.org/10.1017/jfm.2024.690), table 2), while $C_l$ falls too evenly to extrapolate, so the 0.081 above belongs to the medium mesh; that the side force exists, stays in one plane and sits near 0.08 holds on all three.

An inlet $5D$ upstream is short. I moved it to $15D$ in a steady run at $\mathrm{Re} = 100$, where the wake is steady and the solver converges, on 509,873 cells against 501,860. Drag fell by 0.85%, from 1.342 to 1.330. With the short inlet the stream reaches $x\text{/}D = -5$ at $0.9997U$; with the long one it has already slowed to $0.9974U$ there, so the short inlet holds the approach flow a little too fast. I have not repeated the test at $\mathrm{Re} = 300$. If it carries over, every drag in this article is high by about one percent, less than the mesh uncertainty, and the extrapolated value moves to the lower half of the literature range.

> [!NOTE]
> The uncertainties follow [Celik et al. (2008)](https://doi.org/10.1115/1.2960953). The refinement ratios of 1.22 and 1.25 sit below the 1.3 they recommend, and each run averages over two to five repeats of 71 time units. With the observed order iterated for the two unequal ratios, the drag extrapolates to 0.868 ± 0.013, inside the rounding of the value in the table. Only the medium-mesh histories are published in this folder; the other runs enter through the tables.

## What to take away

When the two side-force monitors of a steady run swing out of phase and never settle, the solver is telling you that the wake is unsteady. Its iteration means then mix two kinds of number: some survive the averaging, like drag here, and some do not, like the side force. Nor is the drag safe everywhere: on this mesh the steady solver matches the transient drag exactly at $\mathrm{Re} = 100$ and 230, where the wake itself is steady, comes out 0.3% low at 300 and 6.8% high at 1000, where the wake is chaotic. The steady run alone cannot tell you which is which. A transient run on that mesh, started from the steady solution, can. Here the wake took about 300 time units to settle and repeats every 71, so a clean answer needed about 450. That is 90,000 iterations, six times the steady run. What that run does report sits near the flow's time mean, not near the symmetric steady solution the equations also allow.

I published the steady run as a Simulation Capsule, [`capsule_cube_re0300`](https://github.com/pacoEzq/simulation-capsule/blob/b7828d370c11cdf8729ab29db553e452d35763b0/examples/capsule_cube_re0300/manifest.json), in the `examples/` folder of the [simulation-capsule repository](https://github.com/pacoEzq/simulation-capsule). Its [`summary.json`](https://github.com/pacoEzq/simulation-capsule/blob/b7828d370c11cdf8729ab29db553e452d35763b0/examples/capsule_cube_re0300/summary.json) already marks the run `no_steady_state` and warns that iteration means are not time averages. This article is the measurement behind that warning.

---

| files | what they do |
|---|---|
| [`fig_cube_re300_side_force.py`](fig_cube_re300_side_force.py), [`fig_cube_re300_histories.py`](fig_cube_re300_histories.py), [`fig_cube_re300_period.py`](fig_cube_re300_period.py) | draw the figures from [`cube_re300_steady_monitors.csv`](cube_re300_steady_monitors.csv) and [`cube_re300_transient_monitors.csv`](cube_re300_transient_monitors.csv) |
| [`fig_cube_re300_base_vs_mean.py`](fig_cube_re300_base_vs_mean.py) | draws the wake-axis figure from [`cube_re300_axis_base.csv`](cube_re300_axis_base.csv), [`cube_re300_axis_steady.csv`](cube_re300_axis_steady.csv) and [`cube_re300_axis_mean.csv`](cube_re300_axis_mean.csv) |
| [`cube_re300_extend_t300.java`](cube_re300_extend_t300.java), [`cube_re300_extend_t725.java`](cube_re300_extend_t725.java) | raise Maximum Physical Time to 300 and 725 and run on |
| [`cube_re300_ii10.java`](cube_re300_ii10.java), [`cube_re300_ii20.java`](cube_re300_ii20.java), [`cube_re300_ii40.java`](cube_re300_ii40.java) | repeat 10 time units from $t = 300$ with 10, 20 and 40 inner iterations |
| [`cube_re300_run_G.java`](cube_re300_run_G.java), [`cube_re300_run_F.java`](cube_re300_run_F.java), [`cube_re300_run_X.java`](cube_re300_run_X.java) | run the mesh and time-step study, with time steps of 0.065, 0.038 and 0.025; the cross-checks of the time step reuse run G at a step of 0.05, and run F at 0.05 and at 0.019, each with only the step and the case name changed |
| [`cube_re300_ext_F.java`](cube_re300_ext_F.java) | carries run F on to $t = 1150$ |
| [`cube_re100_inlet15.java`](cube_re100_inlet15.java) | runs the inlet test on the steady case at $\mathrm{Re} = 100$ |
| [`cube_re300_quarter.java`](cube_re300_quarter.java), [`cube_re300_half.java`](cube_re300_half.java) | build and run the steady cases on a quarter and a half of the domain |
| [`cube_re300_mean.java`](cube_re300_mean.java) | takes the time mean of the transient run from a copy of the case saved at $t = 725$ |

Scripts, data and macros are all in this folder. Except for the inlet test and the time mean, the macros open `cube_re0300.sim`, the steady case, which is not in this repository. The set-up they apply is the one listed under Setting up the transient run above. Text, figures and data are [CC BY 4.0](../../../LICENSE-DOCS); the scripts and the macros are [MIT](../../../LICENSE).

Revised on 11 October 2026: the transient run was extended from 300 to 725 time units. The slow modulation is $\mathrm{St} = 0.028$, locked 7:2 to the shedding (first published as 0.031), and the mean side force is 0.081 (first published as 0.082). Revised again on 12 October 2026 with the mesh and time-step study. Revised on 18 December 2026 with transient runs at $\mathrm{Re} = 100$ to 1000, the time step checked on all three meshes, a test of the inlet distance at $\mathrm{Re} = 100$ and the comparison with the base flow and the time mean.

Personal project by [Francisco Ezquerra Larrodé](https://github.com/pacoEzq), published with the [simulation-capsule](https://github.com/pacoEzq/simulation-capsule) repository. Views are my own.
