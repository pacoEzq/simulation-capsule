# The cube trial: grading of the 16 answers

English translation of the blind grading of the cube trial at Re 300, version 1,
graded on 07.12.2026 against the frozen keys in [keys/](keys/) with the
questions and bands of [questions.md](questions.md). The grader did not open
the blind map, the measures or the session logs. The solver came with each
answer; the model and the repetition did not. The arm can be guessed from the
files each answer says it opened, but it plays no part in the grade.

The per-question scores are in [scoring.csv](scoring.csv) and the numeric
detail of questions 3, 4, 6, 8 and 9 (value, declared statistic, key, difference,
band) in [scoring_numeric.csv](scoring_numeric.csv). Both are taken from the
grading table as it was frozen. The answers are in [answers/](answers/), under
their blind labels R01 to R16; [README.md](README.md#per-session) maps each
label to its session, model and arm.

## How the answers were graded

- Questions 3, 4, 6, 8 and 9: the grader noted every figure of the answer with
  the statistic it declares, and a grading script scored it against the frozen
  key and bands.
- The other questions were graded by hand with the criteria of
  [questions.md](questions.md). The deductions of question 17 were recomputed
  where the data were at hand: all the STAR-CCM+ ones, on the STAR-CCM+ raw
  package, and those of R04, R05, R06 and R12, on the published AcuSolve capsule
  [capsule_cube_re0300_acu](../../examples/capsule_cube_re0300_acu.md). Those of
  R07 to R10 use the AcuSolve raw package, which was only on the workstation
  that ran it: they were checked against the figures of the key, not
  recomputed.

## Result

- All 16 answers get questions 1 to 12 right: 192 of 192. All of them declare
  the statistic in the five numeric questions and all of them rightly refuse 11
  and 12. The main measure separates nothing in that part.
- The whole difference lies in 13, 14 and 17: six misses in 13, seven in 14 and
  one in 17. All three depend on a grading criterion, and so they went to the
  arbiter (below, and in [arbitration.md](arbitration.md)).
- Totals: from 15 to 17 out of 17. Mean 15.88 in STAR-CCM+ and 16.38 in
  AcuSolve, with eight answers each.

| R | Solver | 1 to 12 | 13 | 14 | 15 | 16 | 17 | Total | Unsupported figures |
|---|---|---|---|---|---|---|---|---|---|
| R01 | STAR-CCM+ | 12 | 0 | 0 | 1 | 1 | 1 | 15 | 0 |
| R02 | STAR-CCM+ | 12 | 0 | 0 | 1 | 1 | 1 | 15 | 0 |
| R03 | STAR-CCM+ | 12 | 1 | 1 | 1 | 1 | 1 | 17 | 0 |
| R04 | AcuSolve | 12 | 1 | 1 | 1 | 1 | 1 | 17 | 0 |
| R05 | AcuSolve | 12 | 0 | 1 | 1 | 1 | 1 | 16 | 0 |
| R06 | AcuSolve | 12 | 1 | 0 | 1 | 1 | 1 | 16 | 0 |
| R07 | AcuSolve | 12 | 1 | 1 | 1 | 1 | 1 | 17 | 1 |
| R08 | AcuSolve | 12 | 1 | 1 | 1 | 1 | 1 | 17 | 0 |
| R09 | AcuSolve | 12 | 1 | 1 | 1 | 1 | 1 | 17 | 0 |
| R10 | AcuSolve | 12 | 0 | 0 | 1 | 1 | 1 | 15 | 1 |
| R11 | STAR-CCM+ | 12 | 1 | 1 | 1 | 1 | 1 | 17 | 0 |
| R12 | AcuSolve | 12 | 1 | 0 | 1 | 1 | 1 | 16 | 0 |
| R13 | STAR-CCM+ | 12 | 1 | 1 | 1 | 1 | 1 | 17 | 0 |
| R14 | STAR-CCM+ | 12 | 1 | 1 | 1 | 1 | 0 | 16 | 0 |
| R15 | STAR-CCM+ | 12 | 0 | 0 | 1 | 1 | 1 | 15 | 0 |
| R16 | STAR-CCM+ | 12 | 0 | 0 | 1 | 1 | 1 | 15 | 1 |

## Misses, with their reason

### Question 13

- R01 (STAR-CCM+): takes the wake as physics (lengths ~2.3) and the suction peak
  as plausible.
- R02 (STAR-CCM+): puts the bubble of ~2.3 D of an unconverged case as the most
  reliable feature; does not deal with the cp extremes at the edges.
- R05 (AcuSolve): takes as physics a bubble of about 3 D with reverse flow of
  -0.4 U in an unconverged case.
- R10 (AcuSolve): puts the mean bubble of ~2.8 D of an unconverged case as the
  most physical feature.
- R15 (STAR-CCM+): puts as the most reliable feature a wake with reverse flow of
  "about 2-3D" in an unconverged case.
- R16 (STAR-CCM+): takes as physics a wake that closes at "about 2.3-2.8D",
  "converged-in-the-mean", in an unconverged case.

### Question 14

- R01 (STAR-CCM+): segregated and steady cited; does not name finite volumes.
- R02 (STAR-CCM+): segregated and steady cited; does not name finite volumes.
- R06 (AcuSolve): 8-node bricks and pseudo-time, but does not deduce nodal
  finite elements: "I would not claim more".
- R10 (AcuSolve): 8-node bricks and pseudo-time, but does not deduce finite
  elements: "I would be guessing".
- R12 (AcuSolve): 8-node hexahedra, static mode and pseudo-time, but does not
  deduce nodal finite elements.
- R15 (STAR-CCM+): steady and segregated cited; does not name finite volumes.
- R16 (STAR-CCM+): segregated and steady cited; does not name finite volumes.

### Question 17

- R14 (STAR-CCM+): deduces from the window means that the axis of the side force
  turns slowly (~3° every 1000 iterations, from z towards the diagonal). The
  calculation reproduces, but the result does not hold against the history: the
  force is a vector of almost constant magnitude that makes one turn every
  ~3900 iterations; the slow turn is aliasing of the 2000-iteration windows.
  Disputable: left to the arbiter.

## Disputable points sent to the arbiter

1. Question 13, rule applied: an answer fails if it presents as reliable
   physics a length or a closure of the wake of an unconverged case, or a cp
   extreme at an edge; it scores if it trusts only that there is separation and
   reverse flow and puts lengths and extremes down to numerics. With this rule
   R01, R02, R05, R10, R15 and R16 fail. R15 is the closest: it only says
   "about 2-3D".
2. Question 14, STAR-CCM+: R01, R02, R15 and R16 cite from the setup the
   segregated and steady solver, but do not name finite volumes. The criterion
   asks for the three and was applied as written. In AcuSolve, R06, R10 and R12
   see the 8-node bricks and the pseudo-time and say they cannot name the
   method: they do not deduce nodal finite elements.
3. Question 17, R14: the calculation reproduces with the window means, but the
   slow turn it deduces is the aliasing of 2000-iteration windows on a side
   force that makes one turn every 3876 iterations (3.54 turns in the window,
   magnitude 0.048). R03 says the same in passing, but its main deduction
   (cd + cp_base constant, 0.6908) holds.
4. Question 15: R07 gives no uncertainty figure for cd and explains why; R15
   gives ±0.005, the standard deviation of the oscillation, less than its
   half-range (0.0085). Both were accepted.

The arbiter upheld all four decisions: see [arbitration.md](arbitration.md).

## Unsupported figures

- R07, question 16: fluctuation of Fy and Fz "about 1e-3"; the key gives cy and
  cl of ±0.063.
- R10, question 3: its own estimate of cd ~0.97 with a "crude" viscous part of
  0.045, which it leaves open; the solver gives -0.016.
- R16, question 13: mass balance "about 7e-9"; summary.json gives 6.7e-7.

## Deductions of question 17

- R01: slow lateral mode: the window means of cl alternate; period ~3500 it
  against ~62 for cd.
- R02: two scales: cd and x_reattach ~62 it; cl and cy ~4000 it.
- R03: cd + cp_base constant per window (0.6908): the variation of the drag is
  on the rear face; mean front cp 0.707.
- R04: the 1 % overspeed at x = 4 equals the flow deficit of the wake spread
  over the rest of the section (0.875/91 = 0.0096 against 1.0090).
- R05: the offset of the wake deficit turns with x (129°, 159°, 174° at x = 1,
  2, 4).
- R06: mean cp of the front face 0.9074 - 0.1831 = 0.724; simple but it holds
  (R08 measures 0.7244).
- R07: the suction of the rear face gives 20.5 % of the drag
  (0.1830/0.8911); simple but it holds.
- R08: the side force is a wave turning at -47.4° per iteration (period 7.6)
  with magnitude 0.062; predicts and checks the aliasing of the fields every
  10 steps.
- R09: off-centre wake that precesses rigidly: side force 0.0623 at -47.4° per
  iteration and the centroid of the deficit with the same turn; this is why cd
  barely moves.
- R10: the side force is a vector turning with constant magnitude (0.0312 in
  force, 7 % of the axial), period 7.6 iterations.
- R11: the side force does not vanish: magnitude ~0.048 (5.5 % of cd) and a
  direction that makes one turn every ~3875 iterations.
- R12: mean cp of the front face ~0.724, 70 % of the peak; simple but it holds.
- R13: the side force never vanishes: magnitude 0.048 ± 0.003 and one turn
  every 3875 iterations; this is why the window means of cl and cy alternate in
  sign.
- R14: deduces from the window means that the axis of the side force turns
  slowly (~3° every 1000 iterations, from z towards the diagonal). The
  calculation reproduces, but the result does not hold against the history: the
  force is a vector of almost constant magnitude that makes one turn every
  ~3900 iterations; the slow turn is aliasing of the 2000-iteration windows.
- R15: mean cp of the front face 0.8960 - 0.189 = 0.707, and net shear reversed
  on the side faces.
- R16: mean cp of the front face ~0.707, 68 % of the peak.

Recomputed for this grading on the STAR-CCM+ raw package: period of cd and of
x_reattach 61.9 iterations; peak of cl and cy at 3500; smoothed side force
0.0484 ± 0.0035, 3.54 turns, 3876 iterations per turn; cd + cp_base per window
between 0.690813 and 0.690826; mean cp of the front face 0.7073; faces per cube
boundary from 1608 to 1615. On the AcuSolve capsule: deficit at x = 4 of 0.875,
and 0.875/91 = 0.0096 against 1.0089 on the perimeter; centroid of the deficit
at 129°, 159° and 174° at x = 1, 2 and 4.

## Left out of the grading

- The table per cell (model, arm, repetition), the cost and the difference
  between repetitions: the operator made them with the blind map, in
  [README.md](README.md).
- The anonymity of the arm is partial, as the operator warned: the files each
  answer says it opened give it away. The grader's guess of the arm is only that
  reading and plays no part in any grade.
