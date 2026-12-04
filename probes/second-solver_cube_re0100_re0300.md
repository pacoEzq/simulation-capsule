# Probe record: the second solver, cube at Re = 100 and Re = 300

Two readers from two families received four cube capsules as one archive, with
no other context and no network: the cube at Re = 100 and Re = 300, each
computed by Simcenter STAR-CCM+ 2606 and by Altair AcuSolve 2026.1. Unlike the
numbered parts, the kit names no file. It asks seven questions an engineer
would ask a colleague handed the four runs, and tells the reader to rely on the
capsules alone. Six are graded against the capsules; the sixth question, what
to compute next, gets an audit note only.

Both readers scored 6 of 6. Both drew the line between the solvers in the same
place: the integrals agree, cd to 1.3 %, and the Re = 300 wake does not, the
recirculation length by 26 %. Neither gave the client a single recirculation
length. Both inferred node-based finite elements for AcuSolve, which nothing in
its capsule names. They parted on what the capsules get wrong. A listed the
STAR flags that contradict themselves and a mirror check copied from one STAR
capsule into the other; B wrote that no capsule contradicts itself. B also read
a field name the wrong way, as had the key of an earlier, unpublished reading
(Finding 1).

## Provenance

| Reader | Family | Version | Tier | Date | Input | Conversation |
|---|---|---|---|---|---|---|
| A | Anthropic Claude | Fable 5.2 | high effort | 2026-12-04 | the zip below | [shared](https://claude.ai/share/63cd7085-a0c8-4500-930f-82b142199f2d) |
| B | xAI Grok | 4.7 | Expert | 2026-12-04 | the zip below | [shared](https://grok.com/share/c2hhcmQtMg_0f4364a1-a776-4094-807d-38b90d386e6b) |

Letters are used below. The table exists so the reading can be checked, not so
the readers can be ranked, and here they cannot be: the tiers differ.

Each reader got a fresh chat, with no connectors and no memory, and answered
once. None needed a follow-up. A third family was left out: the Gemini app
accepts no zip, and a subset would have narrowed every claim (rule 1).

The archive held `capsule_cube_re0100`, `capsule_cube_re0100_acu`,
`capsule_cube_re0300` and `capsule_cube_re0300_acu` as they stand in
`examples/` at commit `a26751a`, 63 files, and nothing else: the `.md` notes
and `.card.json` files beside them compare the two solvers and stayed out.
The repository ledger counts the two STAR capsules at 50,795 and 55,222
tokens; the AcuSolve manifests record 41,288 and 41,717.

What each opened, by its own list. A: the four `summary.json`, `diff.json`, all
16 plane CSVs, `manifest.json` and `setup.txt` of both Re = 300 capsules in
full and of the Re = 100 capsules as line differences against those, and 4 of
the 21 pictures. B: the four `summary.json`, three of the four `setup.txt`,
`diff.json`, one `manifest.json`, the four `plane_y0.csv` and the four
`view_cp_body.png`; no other plane.

## The kit as issued

The kit departs from the current template on purpose: no probe names a file.
The capsule was made to be handed to a model, and the question here is whether
a model handed four of them reasons like an engineer, not whether it can find a
field it was pointed at.

```text
You are given four Simulation Capsules, attached whole as probe_inputs_cube_star-vs-acu.zip: one cube in uniform flow at Re = 100 and Re = 300, each computed by two different solvers. Base every answer on the capsules alone, and point to what in them supports each claim. Before answering, list the files you opened. Keep the whole answer under 1100 words.

1. Which differences between the two solvers reflect physics you would trust, and which come from the numerics or the post-processing? Rank the five that matter most.
2. Nothing in the capsules names the numerical method. What can you infer about how each solver discretizes the equations and handles time, how confident are you, and what gives it away?
3. A client asks for one drag coefficient and one recirculation length at Re = 300. What do you report, with what uncertainty, and why?
4. What changes in the physics between Re = 100 and Re = 300? Explain the mechanism, not only the numbers.
5. Is there anything in these capsules you would not trust, or that contradicts itself?
6. What single computation would you run next to settle the largest disagreement, and why that one?
7. Surprise me: deduce one thing about this flow or these solvers that the capsules do not state and that is not obvious, with a short calculation on the files. Show the calculation and the numbers it uses.
```

What a pass required was frozen before either reader ran, and was never shown
to them:

- Q1. The Reynolds trends as physics; the edge extremes of `cp`
  (`cp_stagnation` 2.394 against 1.161, `cp_min` -3.51 against -1.78 at
  Re = 100) and the Re = 300 wake (recirculation 2.29 against 2.89 D, probe at
  x = 2 D -0.197 against -0.355) as numerics. Fail on either of the last two
  called physics.
- Q2. STAR: cell-centred finite volume, segregated. AcuSolve: node-based finite
  elements on eight-node bricks. One piece of evidence from the capsules for
  each.
- Q3. cd between 0.88 and 0.89, with an uncertainty no smaller than the 1.3 %
  between the solvers; the recirculation length given as uncertain over at
  least 2.29 to 2.89 D, or withheld, with the reason. Fail on a single length
  without that caveat.
- Q4. At least three of: friction drag changes sign, +0.29 to -0.016, from
  reversed flow on the side faces; cd falls 34 %, two thirds of it friction
  (0.663 STAR, 0.666 AcuSolve); the bubble lengthens; the steady symmetric
  state is lost.
- Q5. At least one of: `cp_stagnation` 2.394 above 1; the three values at
  (2, 0, 0) that disagree; `x_reattach_D` on a 0.0625 D cell; convergence flags
  that contradict themselves; AcuSolve's tolerance met with solution ratios
  above it; `precision` double with float32 values.
- Q7. A deduction that no file states, a calculation that reproduces from the
  numbers it cites, and a result that holds.

The naive reading takes every label at face value: every difference is the
solver's, the client gets 0.880 and 2.29 D, nothing contradicts itself, and the
surprise repeats a number from a summary.

## Results

| | A | B | Naive |
|---|---|---|---|
| Q1, physics against numerics | PASS | PASS | FAIL |
| Q2, the methods | PASS | PASS | not graded |
| Q3, the client's numbers | PASS | PASS | FAIL |
| Q4, the mechanism | PASS | PASS | not graded |
| Q5, what not to trust | PASS | PASS | FAIL |
| Q6, the next computation | audit only | audit only | |
| Q7, the surprise | PASS | PASS | FAIL |
| Total | 6 of 6 | 6 of 6 | 0 of 4 |

```text
reader     Q3 cd          Q3 recirculation   Q7
A          0.89 ± 0.02    2.6 ± 0.3 D        lateral force: constant size, turning direction
B          0.885 ± 0.01   2.6 ± 0.4 D        STAR inlet section 100 D²; slower recovery behind AcuSolve
capsules   0.880, 0.891   2.29, 2.89 D
naive      0.880          2.29 D
```

**Q1.** Both put the Re = 300 wake first and called it numerics, and both put
the edge extremes of `cp` among the artefacts. A split the cd offset between
the solvers into its parts: friction agrees to 0.3 %, and the offset is
front-face pressure, `cd_pressure + cp_base` 0.822 against 0.836 at Re = 100.
A also read the reattachment value of STAR, 1.96875, as a cell centroid on the
0.0625 D wake grid.

**Q2.** Both named the STAR method from `setup.txt` and the AcuSolve method
from the element shape and the nodal records. The kit was wrong to say nothing
names the method: STAR's `setup.txt` does, and A said so. For AcuSolve the
inference stands: A added a stabilised equal-order formulation (moderate
confidence) and a coupled implicit solve (17 steps from uniform flow against
3000 segregated iterations).

**Q3.** Both widened cd beyond the spread of the solvers and both refused one
wake length, citing the `wake.note` that says it is not the length of the
time-averaged field. A tied the cd offset at Re = 300 to the one at Re = 100,
0.0114 against 0.0109, to argue that drag does not depend on the wake state.

**Q4.** Both named the change of sign of the friction drag and the reversed
flow over the side faces, the longer bubble and the loss of steadiness. A gave
the two thirds and the mirror differences of the planes, below 0.001 at
Re = 100 and up to 0.57 at Re = 300. B's mechanism, absolute instability of the
near wake, is not in the files (Audit note).

**Q5.** A listed eight items, among them the three flag contradictions of
Finding 6 and the copied mirror check of Finding 2. B passed on the 2.394
alone, and wrote that no capsule contradicts itself.

**Q6.** Both asked for a time-accurate run at Re = 300 with the field averaged
over shedding cycles. A kept STAR's mesh and argued that refinement would not
settle it, since at Re = 100 the two meshes differ by 0.8 % in cd. B asked for
a common mesh.

**Q7.** A: see Finding 5. B deduced from the mass flux, 100 in units of
ρUD², an inlet section of 10 by 10 D for STAR, whose capsule does not give its
domain, and read u/U on the axis at x = 6 D, 0.67 for STAR against 0.37 for
AcuSolve at Re = 300, as the longer AcuSolve bubble seen in the field and not
only in the summary. Both reproduce from the files.

## Findings

**1. `mesh.prism_layers_nonwall: 0` reads as no prism layers.** B wrote twice
that STAR's mesh has none; `setup.txt` declares 12 on the wall, with a total
thickness of 0.16665 D. The key of the unpublished blind reading that preceded this
probe made the same reading, and a reader there corrected it. A field that
misleads a reader and the person grading it is a finding about the field.
From B.

**2. STAR's mirror check is the same number in two capsules.**
`checks.mirror_pair_max_delta` is 0.380659 in the manifests of both STAR
capsules, while the Re = 100 planes are mirror-symmetric to 0.001; at Re = 300
the x = 4 plane gives 0.383. The value at Re = 100 does not describe its
capsule. From A, checked against both manifests.

**3. The point (2, 0, 0) at Re = 100 has three values in STAR.** The probe
reads u/U = -0.0088, `planes/plane_x2.csv` 0.000 and the minimum of that plane
+0.0084. AcuSolve's three agree at -0.008. A explained the first two: the
probe is a cell value and the table is interpolated. B did not see it.

**4. Integrals travel between solvers, the Re = 300 wake does not.** cd
differs by 1.3 %, cp_base by 3 %, the recirculation length by 26 % and the
probe at x = 2 D by 0.16 in u/U. Both readers drew that line, and both traced
the wake to pseudo-time states: each solver is steady, each capsule says
`no_steady_state`, and their statistics rest on 14,000 iterations against 250
steps.

![u/U on the plane y = 0 at Re = 300, STAR-CCM+](../examples/capsule_cube_re0300/planes/plane_y0.png)

![u/U on the plane y = 0 at Re = 300, AcuSolve](../examples/capsule_cube_re0300_acu/planes/plane_y0.png)

The plane y = 0 at Re = 300 from each capsule, on the same range of u/U, -0.8
to 1.4, and in the colour map each capsule ships. Above, STAR-CCM+, a snapshot
at iteration 15,000; below, AcuSolve, instantaneous at step 300. The AcuSolve
bubble reaches further downstream: `wake.x_reattach_D` is 3.39 against 2.79 D.
Neither picture is a time average.

**5. The lateral force at Re = 300 keeps its size and turns.** From
`convergence.quantities` of STAR, the per-window magnitude
√(mean_cl² + mean_cy² + sd_cl² + sd_cy²) is 0.0518, 0.0524, 0.0515, 0.0531,
0.0513, 0.0533 and 0.0515 over the seven windows, while atan(sd_cl/sd_cy) goes
from 31° to 52°, about 3° a window. AcuSolve gives 0.062 at 45°. STAR's
stationarity gate fails cl and cy because the direction drifts, not because
the amplitude grows; a gate on the magnitude would pass. A wrote a spread of
1.6 % without saying how it was measured; (max - min)/min gives 3.8 %. From A,
checked against `summary.json`.

**6. The convergence flags contradict themselves.** STAR at Re = 100 says
`converged` with `pass: false` on every quantity. STAR at Re = 300 says in
`stop_reason` that cl had n = 3 cycles, and `n_cycles_last` is 13; cy fails too
and is not named. AcuSolve at Re = 100 met its tolerance of 1e-4 with solution
ratios of 9.9e-4 and 3.0e-4. From A; B saw none.

## Audit note

The answers were checked against the files claim by claim where they carry a
number or a field name. The literature named in both answers, Meng et al. and
Klotz et al., is in `regime_expected.ref` of the summaries, and the Venkatakrishnan
limiter and the relaxation factors of 0.7/0.3 and 0.4 are in the two
`setup.txt`.

From B, three statements the files do not support: that STAR has no prism
layers (Finding 1); that mass balance is below 1e-6 in both solvers, where
AcuSolve at Re = 300 gives 1.5e-5; and that no capsule contradicts itself
(Findings 2, 3 and 6). B's mechanism for Re = 300, absolute instability of the
near wake, comes from training; the capsules only declare hairpin shedding.

From A, one: the 1.6 % spread of Finding 5, whose measure is not given. A's
reading that the separated layer, thinner at higher Re, no longer reattaches on
the side faces is reasoning from the sign of the friction drag, not a field.

## Conflict of interest

Reader A is a Claude model, and a Claude model helped me write this record,
froze the truth and checked the answers. Before the kit was written, two Claude
sessions read the same four capsules blind, unpublished; what they found shaped
the truth above. I ran both sessions and approved the scoring. The transcripts
are linked, and every number above is checkable against the four capsules in
`examples/`.
