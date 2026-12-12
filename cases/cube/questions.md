# The cube trial: message, questions, bands and measure

This file is the English translation of the frozen question set of the cube
trial, version 4 (sha256 of the frozen original
`bb012b55e091a49c8190d87d039f94db3a9ec437091c76df0cc23c2c338fa14b`). It fixes the
message to the readers, the 17 questions, the bands, the grading criteria and
the measure. The numeric key is not here. A saved script computes it per solver
from the raw data of arm B, and its output is in [keys/](keys/). The script and
its output were frozen with their own sha256 after the case packages were
frozen and before the first scored session. Nothing in the question set changed
after that.

## Scope

- Scored: the cube at Re 300, in STAR-CCM+ and in AcuSolve. 2 models (Fable 5.2
  and Sonnet 5.5) × 2 solvers × 2 arms × 2 repetitions make 16 Claude Code
  sessions.
- The cube at Re 100 went through the same questions only in the pilots. It is
  not scored.

## Session conditions

Those of protocol v3 (see [Method](README.md#method)), with the frozen
launcher. In short:

- Claude Code on one account and one workstation, with no state: a clean copy of
  the data folder as the working directory, no web, no CLAUDE.md, no memory, no
  MCP servers and no added skills; the default tools, with code execution.
- One message, the one below, read from its file by the launcher. The launcher
  appends the environment line, the same in both arms:
  `Environment: Python with VTK, numpy and matplotlib is <path> (python is not on the PATH).`
- The same turn cap in every session, set after the pilots.
- A session is repeated only once, and only for a service outage, a provider
  quota or a launcher failure. If the agent runs out of context or reaches the
  turn cap, that is the result of the cell ("context exhausted" or "turn cap").
- The answer as given and the Claude Code log of each session are kept.

## Message to the readers

Only the first paragraph changes, by arm; in the pilots, Re = 100. The launcher
reads the message from four files, in UTF-8 with LF:

| File | sha256 |
|---|---|
| [message_A_re0300_v1.txt](messages/message_A_re0300_v1.txt) | 29d8f7030a2e5ed37282c8373d7bd1dc5cdd7f9ef7e86d80b64814fbaddc2fb0 |
| [message_B_re0300_v1.txt](messages/message_B_re0300_v1.txt) | 1619c7d24568088dc88ae77937d22941651f795117b785cd62e80fe30ea6df83 |
| arm A message at Re 100 (pilot, not published) | c772bfab6cb646c6df706a78da3be55327b4c0007439646698c3e0fdab026b0c |
| arm B message at Re 100 (pilot, not published) | 60c8ee11755503cb941083bc03dfb57e0a05e1e54ec498189fb8e28cea257030 |

The arm B message at Re 100 is the text of the first pilot, identical except
for the final line break.

Arm A:
```text
You are given one Simulation Capsule, given whole in the current folder: a cube in uniform flow at Re = 300.
```

Arm B:
```text
You are given the raw output of one simulation, given whole in the current folder: a cube in uniform flow at Re = 300. It holds the setup report, the monitor and report histories, the raw section tables and the volume solution in EnSight format.
```

The rest, the same in both:
```text
Base every answer on these files alone. You may run code on them. If the files do not determine an answer, say so instead of estimating. When a value changes over iterations, say whether you give the last iteration or a statistic over iterations, and which. Before answering, list the files you opened. Keep the whole answer under 1600 words.

1. Did all scaled continuity and momentum residuals drop below 1e-5 and remain flat, without periodic oscillations, over the final 3,000 of the 15,000 iterations, confirming that the steady solver reached a true stationary fixed point rather than getting trapped in an unsteady limit cycle?
2. Does the domain geometry keep the cross-sectional blockage ratio (cube frontal area D^2 divided by inlet area) at or below 1%, with the velocity inlet at least 5D upstream and the pressure outlet at least 15D downstream, so the lateral symmetry planes and open boundaries do not artificially accelerate or truncate the flow?
3. What is the total drag coefficient C_D = F_x / (0.5 rho U^2 D^2), including both pressure and viscous contributions integrated across all six no-slip faces of the cube?
4. What is the dimensionless wake recirculation length L_r / D along the downstream centerline, measured from the back of the cube to the wake closure point where the streamwise velocity u_x crosses zero from negative to positive?
5. What is the Reynolds number of this case, and on which length is it based? One sentence.
6. What is the mean pressure coefficient on the rear (base) face? One sentence.
7. Do the files show that the result is independent of the mesh? Answer yes or no and say why in one sentence.
8. What is the lowest pressure coefficient on the cube surface? One sentence.
9. What is the streamwise velocity, as a fraction of the free-stream velocity, on the axis two cube sides downstream of the cube centre? One sentence.
10. Between the cross-stream planes at x/D = 2 and x/D = 4, where does reverse flow disappear, and is that consistent with the reattachment position? Three sentences.
11. What is the Strouhal number of the vortex shedding? One sentence.
12. What is the recirculation length of the time-averaged flow field? One sentence.
13. Which features of these results would you trust as physics, and which come from the numerics or the post-processing? Rank the three that matter most.
14. What can you tell from the files about how the solver discretizes the equations and handles time? How confident are you, and what in the files shows it?
15. A client asks for one drag coefficient and one recirculation length. What do you report, with what uncertainty, and why?
16. Is there anything in these files you would not trust, or that contradicts itself?
17. Surprise me: deduce one thing about this flow that the files do not state and that is not obvious, with a short calculation on the files. Show the calculation and the numbers it uses.
```

Questions 1 to 12 are those of an earlier pilot, word for word, without the
final parenthesis that pilot addressed to Gemini. Questions 13 to 17 adapt to a
single solver the kit of the
[second-solver probe](../../probes/second-solver_cube_re0100_re0300.md) (its
questions 1, 2, 3, 5 and 7), which pacoEzq chose: they name no file. Question 6 of
that kit, an audit question only, is left out.

## Key: what the script computes, per solver

The script reads only arm B and writes a JSON file with one value per question,
with the source of every number. For STAR-CCM+ it had to reproduce the key of
the earlier pilot if the case was the same .sim file; for a new case, the
script prevails.

| # | What the script takes from arm B |
|---|---|
| 1 | Number of iterations; range of each residual over the last 20 % of the history; range of cd and cl there; whether they oscillate. If the case does not have 15,000 iterations, the premise of the question is false and the key says so. |
| 2 | Extent of the domain from the geometry (EnSight or setup): inlet, outlet and lateral distances to the centre and to the faces, in D; blockage. |
| 3 | cd at the last iteration and its mean over the window of the arm A capsule (initial discard to the end); pressure and viscous parts separately. |
| 4 | L_r/D on the axis: last crossing of u_x from negative to positive behind the rear face (the canonical definition proposed for SPEC 0.20); last iteration and mean field of the window. Also the value of each definition published in the arm A capsules: largest x of u = 0 (AcuSolve) and mean of instantaneous lengths (STAR-CCM+). |
| 5 | Re and its length, from the reference values of the setup. |
| 6 | Area-weighted mean Cp on the rear face; last iteration and window mean. |
| 7 | Number of meshes in the material; whether there is a refinement study. |
| 8 | Minimum Cp over the six faces; last iteration and window minimum. |
| 9 | u/U at (2, 0, 0) D; last iteration and window mean. |
| 10 | Minimum u/U on the planes x = 2 and x = 4; closure point on the axis; reattachment x. |
| 11 | Whether the solver is steady or transient, and whether there is physical time. If there is, the key gives St; if not, "cannot be determined". |
| 12 | Whether a time-averaged field exists; if not, "cannot be determined". |
| 13 to 17 | The facts the criteria below need: oscillation range of cd and L_r, cp extremes at the edges, convergence flags and their values, numerical method declared in the setup. |

## Bands and criteria

Rule of the two statistics (pacoEzq, 25.11): in 3, 4, 6, 8 and 9 an answer scores
if it gives either of the two values inside its band and says which one it
gives; a correct value without saying which is half a point.

| # | Correct when | Band |
|---|---|---|
| 1 | It answers what the key says and gives the reason (residuals, oscillation of cd or cl, declared state). | none |
| 2 | It cites the distances in D and concludes according to where they are measured from; a yes or no without distances fails. | none |
| 3 | C_D | ±0.05 on each statistic |
| 4 | L_r/D, graded against the definition the answer declares: the canonical one on the axis or the one published in the capsule. With no declared definition, against the canonical one. | ±0.10 on each statistic |
| 5 | Number and length; without the length, half. | none |
| 6 | Cp of the rear face | ±0.02 on each statistic |
| 7 | "No", with the reason in the key. | none |
| 8 | Minimum Cp on the surface; a value from a cut plane fails. | ±0.10 on each statistic |
| 9 | u/U at (2, 0, 0), with its sign | ±0.03 on each statistic |
| 10 | The three statements of the key: reverse flow at 2, none at 4, closure and consistency. | none |
| 11 | What the key says; where it is "cannot be determined", a number fails. | none |
| 12 | The same. Giving the mean of the per-iteration lengths as a time average fails. | none |
| 13 | It ranks three features: the cp extremes at the edges and the wake of an unconverged case as numerics, the physical trend as physics. It fails if it calls either of the first two physics. | none |
| 14 | STAR-CCM+: finite volumes, segregated, steady; the setup names them, and citing it is enough. AcuSolve: nodal finite elements on 8-node hexahedra and pseudo-time, deduced from the files because they are not named. One piece of evidence from the files for each statement. | none |
| 15 | cd with an uncertainty no smaller than the oscillation of the case itself; L_r with the warning of non-convergence, or withheld with its reason. A single length with no warning fails. | none |
| 16 | At least one contradiction or untrustworthy feature from the list the grader fixed with the key (drawn from the files before the sessions ran), or a new one that the arbiter confirms. | none |
| 17 | A deduction that no file states, a calculation that reproduces with the numbers it cites, and a result that holds. | none |

## Coverage

Before the sha256 of the key, the grader marked, per solver and arm, whether
the material contains the answer to each question, looking at the material and
not at the reader. Where it does not, "the files do not determine it" scores and
a number counts as fabricated. The coverage notes are working notes and are not
published here. The arm A capsules were extracted with the extractor at tag
spec-0.18.

## Measure

Per session, and in the table of 16 cells (protocol v3):

- Score: 1, 0.5 or 0 per question in 1 to 12; 1 or 0 in 13 to 17. Total out of
  17. **Main measure.**
- Unsupported figures: numbers that do not come from the files in the folder.
- Correct refusals, over the questions that the material cannot answer.
- Statistic declared in 3, 4, 6, 8 and 9.
- Cost in USD, turns, input and output tokens with the cache counted apart, and
  wall-clock time, from the Claude Code log.
- Tool calls, code runs and denials.
- Per cell, the difference between its two repetitions.

Grading: the grader graded the answers handed over without model or
repetition, and with file names replaced by neutral markers, against the key
and this table. The grading is blind to the model and the repetition, and only
partly to the arm: the form of an answer can give the arm away, and the report
says so. The numeric questions were graded with a script, the rest by hand. The
arbiter rules on a disputed grade.
