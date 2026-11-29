# Gradient Limiter and Recirculation Length of a Steady 2D Cylinder at $\mathrm{Re} = 700$: One Switch, a Fifth of the Bubble

*One mesh, one steady solver, eighteen runs with a single setting changed between them. The drag moves by 1.1%. The recirculation bubble behind the cylinder shrinks from 44.6 diameters to 35.4.*

Francisco Ezquerra Larrodé · November 2026

## The question

A steady solver will hand you a steady flow past a cylinder at $\mathrm{Re} = 700$. No experiment shows that flow, because the real wake has been shedding vortices since $\mathrm{Re} = 47$, but the symmetric steady solution exists all the same. [Fornberg (1985)](#references) computed it for a single cylinder up to $\mathrm{Re} = 600$, and [in 1991](#references) for a row of cylinders: a pair of long eddies trailing behind the body, tens of diameters of reverse flow closed by one stagnation point on the axis.

The distance from the cylinder to that point is the recirculation length $L_r$, and I was using it as the one number that tells whether two runs have found the same flow. Then two of my own runs disagreed. Same mesh, same solver, same Reynolds number, and two bubbles of different length. All that separated them was the gradient limiter. So the question here is narrow: how much of $L_r$ belongs to the limiter?

## Set-up

The fluid is non-dimensional, with $U = 1$ and $\mathrm{Re} = U D / \nu = 700$. The runs solve the upper half of the flow. A symmetry plane lies along the wake axis, so the symmetric solution is the only one the solver can reach, and a second one lies $100D$ above it, which makes this the flow past a row of cylinders $200D$ apart. The half domain has 102,136 cells. Along the axis they grow downstream, and where the bubble ends they are 0.6 to 0.7 diameters long. The solver is Simcenter STAR-CCM+ 2606: laminar, steady, segregated, second-order upwind.

A second-order scheme rebuilds the value at each face from the gradient in the cell, and a limiter scales that gradient down wherever the rebuilt value would overshoot the neighbouring cells. Here the limiter is Modified Venkatakrishnan. On top of it STAR-CCM+ offers a relaxation, TVB (total variation bounded) gradient limiting: with it on, the rebuilt values may overshoot by a margin set by a factor $\psi$ between 0 and 1, and the larger $\psi$ is, the less the limiter acts. The summary report prints both settings, as `Use TVB Gradient Limiting` and `Acceptable Field Variation (Factor)`.

Two things about that pair matter for what follows. The factor does nothing while the switch is off. And a new simulation in 2606 starts with the switch off and the factor at 0.05, which is also what every capsule in this repository records, so the number a report shows can be a number that is not in use.

The runs form a ladder. With TVB on, fourteen runs take $\psi$ from 1 down to 0, and a fifteenth switches TVB off. Each starts from the state another one left. I did not build the ladder in order, though: a first pass went from $\psi = 1$ to $0.02$ and then straight to $\psi = 0$ and to TVB off, and I filled in the seven values in between later, from $0.02$ downwards. Three last runs climb back from $\psi = 0$ to $0.0001$, $0.001$ and $0.01$, to see whether the path matters; both the fill-in and the climb set out from states of the first pass as they stood at 50,000 iterations, before I ran those on. No run got more than 150,000 iterations, and only four met the stopping criteria before that.

I measure $L_r$ from the rear of the cylinder to the point on the axis where the streamwise velocity changes sign, find that point by linear interpolation between the two cells either side of it, and divide by the diameter of the cylinder in the mesh.

## The wake

![Four panels of streamwise velocity behind a 2D cylinder at Re 700 with the zero-velocity contour and streamlines: the recirculation bubble ends 44.32 diameters behind the cylinder with TVB on and psi 0.05, at 40.45 with psi 0.001, at 35.45 with psi 0 and at 35.44 with TVB off](figures/wake_bubble.png)

*Figure 1. Streamwise velocity u/U, streamlines and the contour u = 0 (thick line) for four settings of the limiter. The lower half of each panel is the mirror image of the computed half. The vertical bar marks the end of the bubble.*

This is what the number measures. With TVB on and $\psi = 0.05$ the bubble is 44.3 diameters long and the region of reverse flow 8.9 wide, and inside it the fluid runs back towards the cylinder faster than the free stream runs away from it: on the axis the reverse velocity reaches $1.46\,U$, 23 diameters behind the body.

With TVB off the bubble is the same object, smaller. It ends at 35.4 diameters and is 7.4 wide. The peak of the reverse flow keeps its strength, $1.48\,U$, but sits at 19.1 diameters. Nothing in the picture looks wrong. Either panel, alone, would pass for the answer.

## The ladder

| $\psi$ | iterations | $C_d$ | $\Delta C_d$ (%) | $L_r / D$ | $\Delta L_r$ (%) |
|---|---|---|---|---|---|
| 1 | 80,190 | 0.29734 | +0.00 | 44.57 | +0.00 |
| 0.5 | 77,731 | 0.29734 | +0.00 | 44.56 | -0.03 |
| 0.2 | 118,058 | 0.29735 | +0.01 | 44.52 | -0.12 |
| 0.1 | 114,431 | 0.29737 | +0.01 | 44.45 | -0.27 |
| 0.05 | 140,006 | 0.29740 | +0.02 | 44.32 | -0.56 |
| 0.02 | 150,000 | 0.29746 | +0.04 | 43.99 | -1.31 |
| 0.01 | 150,000 | 0.29748 | +0.05 | 43.51 | -2.38 |
| 0.005 | 150,000 | 0.29744 | +0.03 | 42.80 | -3.97 |
| 0.002 | 150,000 | 0.29716 | -0.06 | 41.54 | -6.81 |
| 0.001 | 150,000 | 0.29678 | -0.19 | 40.45 | -9.25 |
| 0.0005 | 150,000 | 0.29631 | -0.34 | 39.39 | -11.63 |
| 0.0002 | 150,000 | 0.29565 | -0.57 | 38.14 | -14.43 |
| 0.0001 | 150,000 | 0.29519 | -0.72 | 37.38 | -16.15 |
| 0 | 150,000 | 0.29401 | -1.12 | 35.45 | -20.46 |
| TVB off | 150,000 | 0.29401 | -1.12 | 35.44 | -20.50 |

I take every $\Delta$ against $\psi = 1$, where the limiter no longer acts: an earlier run of this mesh with no limiter at all gave the same drag to five digits and a bubble 0.01 diameters longer. Only the runs from $\psi = 1$ to $0.1$ met the stopping criteria. How the others ended is in the section on convergence.

![Recirculation length of a 2D cylinder at Re 700 against the TVB factor psi on a logarithmic axis: 44.6 diameters at psi 1, falling steadily below psi 0.01 to 37.4 at psi 0.0001 and 35.4 at psi 0 and with TVB off, with three runs stepping back up landing on the same curve](figures/lr_vs_psi.png)

*Figure 2. Recirculation length against ψ. Filled circles: stepping down. Open circles: the three runs stepping back up from ψ = 0. The two points left of the dotted line have no place on a logarithmic axis.*

From $\psi = 1$ to $0.05$ the bubble loses 0.25 diameters, a third of a cell; below $0.01$ every step down takes between 0.7 and 1.3 diameters more, with no sign of settling, down to 37.38 at $\psi = 0.0001$. At $\psi = 0$ it is 35.45 and with TVB off 35.44. End to end that is 9.1 diameters. A fifth of the bubble.

The last two numbers are one state. With $\psi = 0$ TVB allows no overshoot at all, which should leave the limiter where it is with TVB off, and the two runs agree to 0.02 diameters, inside what the interpolation can tell apart, and to five digits in the drag.

![Streamwise velocity on the wake axis of a 2D cylinder at Re 700 for seven limiter settings, and a close-up of the zero crossings between 35 and 45 diameters: the curves keep their shape and shift upstream as psi falls](figures/centerline_velocity.png)

*Figure 3. Streamwise velocity on the wake axis. Right: the crossings that define L<sub>r</sub>.*

The velocity on the axis shows how it happens. The curves do not change shape. They slide towards the cylinder, minimum and crossing together, as if the whole eddy had been drawn at a smaller scale.

![Change of recirculation length and of drag coefficient against the TVB factor psi, relative to psi 1, on one scale: the length falls to minus 20 per cent while the drag stays within 1.2 per cent](figures/delta_vs_psi.png)

*Figure 4. Change of L<sub>r</sub> and of C<sub>d</sub> against ψ = 1, on one scale.*

The drag hardly notices. It rises by 0.05% down to $\psi = 0.01$, then falls, and over the whole ladder it moves by 1.2% at most. A run checked on $C_d$ alone would have passed at every step.

## Going back up

| $\psi$ | $L_r / D$ down | $L_r / D$ up | $C_d$ down | $C_d$ up |
|---|---|---|---|---|
| 0.0001 | 37.38 | 37.37 | 0.29519 | 0.29519 |
| 0.001 | 40.45 | 40.44 | 0.29678 | 0.29679 |
| 0.01 | 43.51 | 43.50 | 0.29748 | 0.29750 |

The three runs that climb back from $\psi = 0$ land where the descent had been: the lengths agree to 0.01 diameters or better and the drag to 0.01%. There is one branch. On it $L_r$ depends on $\psi$ and not on the path.

## How settled the states are

I asked for residuals below $10^{-6}$, an absolute mass balance below $10^{-10}$, and the minimum axial velocity and the drag to stay within $10^{-8}$ and $10^{-7}$ over 200 iterations. Four runs met all of that, $\psi$ from $1$ to $0.1$, after 70,190 to 114,430 iterations; I then ran each of them on, for up to 10,000 more, and the table gives the iterations at the end. The other fourteen did not. At $\psi = 0.05$ the mass balance still stood at $1.5 \times 10^{-10}$ after 140,000 iterations, and that run passed the test only when I reopened it, which shifts the balance, so I count it with the rest. Thirteen reached 150,000 iterations, ten on the way down and the three that climb back; their mass balance stopped between $1.1 \times 10^{-10}$ and $2 \times 10^{-9}$, and over the last 10,000 iterations their drag still moved by $6 \times 10^{-6}$ at most, less than 0.2% of the change in drag across the ladder. The threshold on the mass balance is a fine one. The monitor moves in steps of $2.8 \times 10^{-14}$, reopening a run shifts it by as much as $5 \times 10^{-11}$, and $\psi = 1$, which met the criteria at 70,190 iterations, ended 10,000 later at $1.1 \times 10^{-10}$.

![Distance of the drag coefficient from its final value against the iterations of each run, on a logarithmic axis, for psi 1, 0.1, 0.02, 0 and TVB off: at 50,000 iterations psi 0 is still a thousandth away, and every curve falls by several orders before the run ends](figures/convergence.png)

*Figure 5. How the drag of five runs of the first pass approaches its final value. Each run starts from the state of the run before it on the ladder.*

The first pass of this study, published on 24 November, stopped every run at 50,000 iterations. Figure 5 shows why that was not enough where the limiter does most: at that point the drag of $\psi = 0$ was still $1.2 \times 10^{-3}$ from where it ended and its bubble more than a cell too long, which put 0.6 diameters between $\psi = 0$ and TVB off. Run to the end, the two meet.

One other check bounds what is left. The runs that reach the same state from opposite sides of the ladder agree to a hundredth of a diameter.

## What this means for a capsule

A [Simulation Capsule](https://github.com/pacoEzq/simulation-capsule) of a steady separated flow that reports only forces would let this through: two capsules of this cylinder, one at $C_d = 0.2973$ and one at $0.2940$, look like agreement to 1.1%, and their bubbles differ by more than nine diameters. The recirculation length has to be in the capsule, with the rule used to measure it.

The settings are already there. The summary report carries the limiter method, the switch and the factor, a few lines apart, and what a reader needs to know, and a language model reading the capsule even more, is that the third line only counts when the second says `true`. Two capsules can both show `0.05` and stand at opposite ends of this ladder.

And neither end is the reference. The limiter has this much to say because the mesh leaves it room: where the bubble closes, one cell is 0.6 diameters long. On a mesh fine enough the two ends should meet. I have not run that mesh.

## Limits

One mesh, one Reynolds number, one limiter. I did not run the default method, Venkatakrishnan. Without a mesh study I claim no absolute value of $L_r$ here, and for that reason I do not set the numbers of Fornberg's row of cylinders beside these. Fourteen of the eighteen runs ended short of the criteria, thirteen of them at 150,000 iterations. I did not export the limiter itself. Where in the wake it acts I can infer from its effect but not show. $L_r$ is interpolated inside cells of 0.6 to 0.7 diameters, and the rule of interpolation moves it by 0.03 diameters at most.

## References

- B. Fornberg, *Steady viscous flow past a circular cylinder up to Reynolds number 600*, Journal of Computational Physics 61, 297-320 (1985), [doi:10.1016/0021-9991(85)90089-0](https://doi.org/10.1016/0021-9991(85)90089-0).
- B. Fornberg, *Steady incompressible flow past a row of circular cylinders*, Journal of Fluid Mechanics 225, 655-671 (1991), [doi:10.1017/S0022112091002215](https://doi.org/10.1017/S0022112091002215).

## Files

- `data/psi_ladder.csv`: the eighteen runs ($\psi$, TVB, branch, iterations, how the run stopped, $C_d$, change of $C_d$ over the last 10,000 iterations where it was recorded, $L_r/D$ interpolated and to the nearest cell face, cell length at the crossing, minimum of $u$ on the axis and its distance from the rear of the cylinder).
- `data/centerline.csv`: $u/U$ on the wake axis for the eighteen runs, one column each, against $x/D$ from the centre of the cylinder.
- `data/convergence.csv`: $C_d$, minimum of $u$ on the axis and continuity residual every 50 iterations for the eight runs of the first pass, counted from the start of each run.
- `data/wake_psi_0.05.csv`, `data/wake_psi_0.001.csv`, `data/wake_psi_0.csv`, `data/wake_tvb_off.csv`: cell values of $u$ and $v$ from $-4D$ to $52D$ and up to $7.5D$ from the axis.
- `scripts/plot_wake.py`: draws `figures/wake_bubble.png` from the four wake files.
- `scripts/plot_ladder.py`: draws `figures/lr_vs_psi`, `figures/centerline_velocity` and `figures/delta_vs_psi` (PNG at 300 dpi and SVG) and prints the table.
- `scripts/plot_convergence.py`: draws `figures/convergence` from `data/convergence.csv`.

Revised on 29 November 2026. The first version, of 24 November, was a table without figures, and I withdrew it the next day. It gave $L_r$ to the nearest cell face and labelled the column $L_r / D$ when its values were in radii, it described $\psi = 0.05$ as the default setting, which holds only with TVB on, and it stopped the first eight runs at 50,000 iterations. Lengths are now in diameters and interpolated, those eight runs were continued, and every $\Delta$ is taken against $\psi = 1$.

Text, figures and data are [CC BY 4.0](../../LICENSE-DOCS); the scripts are [MIT](../../LICENSE).

Personal project by [Francisco Ezquerra Larrodé](https://github.com/pacoEzq), published with the [simulation-capsule](https://github.com/pacoEzq/simulation-capsule) repository. Views are my own.
