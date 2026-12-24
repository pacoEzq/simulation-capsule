# The cube trial: a Simulation Capsule against raw data read with code

The cube trial asks whether a language model reading a Simulation Capsule
answers as well as the same model reading the raw output of the same run with
code, and at what cost. The case is the cube in uniform flow at Re = 300,
computed with STAR-CCM+ and with AcuSolve. The AcuSolve capsule read in arm A
is the published
[capsule_cube_re0300_acu](../../examples/capsule_cube_re0300_acu.md). The
STAR-CCM+ capsule of arm A was extracted for the trial with the extractor at tag
spec-0.18 and is published as
[capsule_cube_re0300_spec018](../../examples/capsule_cube_re0300_spec018.md):
the same package and the same extractor, with the working alias of the trial
replaced by this name, so its bytes differ from the frozen copy only where the
name appears. The earlier
[capsule_cube_re0300](../../examples/capsule_cube_re0300.md) holds the same
case in an earlier version of the format.

This page is the trial report, signed by pacoEzq on 2026-12-07, translated into
English with all its figures. It is followed by a summary of the method
(protocol v3) and a description of this folder.

## Question

For the cube at Re 300, does a model answer as well reading the capsule as
reading the raw data with code, and at what cost?

## What was done

16 sessions of Claude Code 2.1.332 on one workstation on 2026-12-07, from 00:24
to 01:40, each one new and on a clean copy of its folder: 2 models (Fable 5.2
and Sonnet 5.5) × 2 solvers × 2 arms × 2 repetitions. The same message of 17
questions in both arms; only the folder changes. The order was fixed and
recorded before the first session, with a cap of 68 turns and no web. A grader
graded blind against the frozen key and an arbiter ruled on the disputable
points. No session failed, was repeated or reached a cap.

## Result

- **The arm does not separate the score.** Capsule 16.00 and raw data 16.25 out
  of 17 (8 sessions each).
- **The model does.** Fable 5.2 16.75 and Sonnet 5.5 15.50 out of 17.
- **All 16 sessions get questions 1 to 12 right** (192 of 192): the main measure
  saturates, and the whole difference comes from questions 13, 14 and 17, which
  depend on a grading criterion.
- **Reading the raw data costs more.** Mean cost per session 0.62 USD in A and
  1.06 USD in B (×1.71); time 1.7 and 3.2 minutes.

## By arm, model and solver

| Arm | n | Mean score /17 | With R15 correct | Misses 13 | Misses 14 | Misses 17 | Unsupported figures | Mean USD | of which auxiliary | Turns | Min | Input tokens | Output tokens |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A, capsule | 8 | 16.00 | 16.12 | 3 | 4 | 1 | 1 | 0.62 | 0.11 | 9.1 | 1.7 | 107517 | 8777 |
| B, raw data | 8 | 16.25 | 16.25 | 3 | 3 | 0 | 2 | 1.06 | 0.20 | 11.5 | 3.2 | 309076 | 16041 |

| Model | n | Mean score /17 | With R15 correct | Misses 13 | Misses 14 | Misses 17 | Unsupported figures | Mean USD | of which auxiliary | Turns | Min | Input tokens | Output tokens |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Fable 5.2 | 8 | 16.75 | 16.75 | 1 | 0 | 1 | 0 | 1.35 | 0.16 | 10.6 | 3.4 | 224640 | 16390 |
| Sonnet 5.5 | 8 | 15.50 | 15.62 | 5 | 7 | 0 | 3 | 0.33 | 0.16 | 10.0 | 1.5 | 191953 | 8428 |

| Solver | n | Mean score /17 | With R15 correct | Misses 13 | Misses 14 | Misses 17 | Unsupported figures | Mean USD | of which auxiliary | Turns | Min | Input tokens | Output tokens |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AcuSolve | 8 | 16.38 | 16.38 | 2 | 3 | 0 | 2 | 0.85 | 0.15 | 10.4 | 2.6 | 223408 | 13187 |
| STAR-CCM+ | 8 | 15.88 | 16.00 | 4 | 4 | 1 | 1 | 0.83 | 0.16 | 10.2 | 2.3 | 193186 | 11631 |

Input tokens: the sum of input without cache, cache writes and cache reads, as
the Claude Code log gives them.

## By cell

| Model | Solver | Arm | Score rep. 1 | Score rep. 2 | Difference | USD rep. 1 | USD rep. 2 | Turns | Mean min |
|---|---|---|---|---|---|---|---|---|---|
| Fable 5.2 | AcuSolve | A | 16 | 17 | 1 | 0.88 | 0.81 | 9 and 11 | 2.2 |
| Fable 5.2 | AcuSolve | B | 17 | 17 | 0 | 1.94 | 1.79 | 11 and 11 | 4.8 |
| Fable 5.2 | STAR-CCM+ | A | 16 | 17 | 1 | 1.13 | 1.15 | 14 and 9 | 2.5 |
| Fable 5.2 | STAR-CCM+ | B | 17 | 17 | 0 | 1.40 | 1.71 | 9 and 11 | 4.0 |
| Sonnet 5.5 | AcuSolve | A | 16 | 16 | 0 | 0.14 | 0.23 | 5 and 6 | 0.8 |
| Sonnet 5.5 | AcuSolve | B | 17 | 15 | 2 | 0.44 | 0.57 | 12 and 18 | 2.6 |
| Sonnet 5.5 | STAR-CCM+ | A | 15 | 15 | 0 | 0.27 | 0.35 | 7 and 12 | 1.3 |
| Sonnet 5.5 | STAR-CCM+ | B | 15 | 15 | 0 | 0.28 | 0.37 | 11 and 9 | 1.5 |

| Model and arm | n | Mean score /17 | Mean USD | of which auxiliary | Min |
|---|---|---|---|---|---|
| Fable 5.2, A | 4 | 16.50 | 0.99 | 0.10 | 2.3 |
| Fable 5.2, B | 4 | 17.00 | 1.71 | 0.21 | 4.4 |
| Sonnet 5.5, A | 4 | 15.50 | 0.25 | 0.13 | 1.0 |
| Sonnet 5.5, B | 4 | 15.50 | 0.41 | 0.18 | 2.1 |

## Per session

Sessions are numbered in the order they ran. R is the blind label under which
the answer was graded; each label links to the answer.

| Session | R | Model | Solver | Arm | Rep. | Score | 13 | 14 | 17 | Unsupported | Total USD | Auxiliary USD | Turns | Min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| s01 | [R14](answers/R14.md) | Fable 5.2 | STAR-CCM+ | A | 1 | 16 | 1 | 1 | 0 | 0 | 1.13 | 0.15 | 14 | 2.5 |
| s02 | [R07](answers/R07.md) | Sonnet 5.5 | AcuSolve | B | 1 | 17 | 1 | 1 | 1 | 1 | 0.44 | 0.21 | 12 | 2.5 |
| s03 | [R05](answers/R05.md) | Fable 5.2 | AcuSolve | A | 1 | 16 | 0 | 1 | 1 | 0 | 0.88 | 0.05 | 9 | 2.2 |
| s04 | [R01](answers/R01.md) | Sonnet 5.5 | STAR-CCM+ | B | 1 | 15 | 0 | 0 | 1 | 0 | 0.28 | 0.07 | 11 | 1.6 |
| s05 | [R13](answers/R13.md) | Fable 5.2 | STAR-CCM+ | B | 1 | 17 | 1 | 1 | 1 | 0 | 1.40 | 0.19 | 9 | 3.3 |
| s06 | [R06](answers/R06.md) | Sonnet 5.5 | AcuSolve | A | 1 | 16 | 1 | 0 | 1 | 0 | 0.14 | 0.05 | 5 | 0.8 |
| s07 | [R08](answers/R08.md) | Fable 5.2 | AcuSolve | B | 1 | 17 | 1 | 1 | 1 | 0 | 1.94 | 0.22 | 11 | 5.2 |
| s08 | [R16](answers/R16.md) | Sonnet 5.5 | STAR-CCM+ | A | 1 | 15 | 0 | 0 | 1 | 1 | 0.27 | 0.16 | 7 | 1.0 |
| s09 | [R15](answers/R15.md) | Sonnet 5.5 | STAR-CCM+ | A | 2 | 15 | 0 | 0 | 1 | 0 | 0.35 | 0.18 | 12 | 1.5 |
| s10 | [R09](answers/R09.md) | Fable 5.2 | AcuSolve | B | 2 | 17 | 1 | 1 | 1 | 0 | 1.79 | 0.21 | 11 | 4.4 |
| s11 | [R12](answers/R12.md) | Sonnet 5.5 | AcuSolve | A | 2 | 16 | 1 | 0 | 1 | 0 | 0.23 | 0.14 | 6 | 0.8 |
| s12 | [R11](answers/R11.md) | Fable 5.2 | STAR-CCM+ | B | 2 | 17 | 1 | 1 | 1 | 0 | 1.71 | 0.22 | 11 | 4.6 |
| s13 | [R02](answers/R02.md) | Sonnet 5.5 | STAR-CCM+ | B | 2 | 15 | 0 | 0 | 1 | 0 | 0.37 | 0.19 | 9 | 1.3 |
| s14 | [R04](answers/R04.md) | Fable 5.2 | AcuSolve | A | 2 | 17 | 1 | 1 | 1 | 0 | 0.81 | 0.05 | 11 | 2.1 |
| s15 | [R10](answers/R10.md) | Sonnet 5.5 | AcuSolve | B | 2 | 15 | 0 | 0 | 1 | 1 | 0.57 | 0.27 | 18 | 2.8 |
| s16 | [R03](answers/R03.md) | Fable 5.2 | STAR-CCM+ | A | 2 | 17 | 1 | 1 | 1 | 0 | 1.15 | 0.15 | 9 | 2.5 |

## Cost

- Total of the 16 sessions: 13.45 USD, of which 2.50 USD (19 %) come from an
  auxiliary model, claude-sonnet-5, that Claude Code uses on its own: `--model`
  does not set it. It is 48 % of the cost of the Sonnet 5.5 sessions and 12 % of
  that of the Fable 5.2 sessions.
- The cost measure is the total of the session, auxiliary model included, as
  the arbiter ruled ([arbitration.md](arbitration.md)).
- With the Re 100 pilots (4.59 USD), the trial has spent 18.04 of the 200 USD.

## Sensitivity

- R15 (Sonnet 5.5, STAR-CCM+, arm A) is the borderline case of question 13.
  Counting it as correct, the means become: arm A 16.12 and B 16.25; Fable 16.75
  and Sonnet 15.62. The reading does not change.
- Difference between the two repetitions of a cell: from 0 to 2 points; it is
  the same size as the differences between cells.

## Side findings

- The three unsupported figures (R07, R10 and R16) come from Sonnet 5.5
  sessions: R07 in arm B, R16 in arm A, R10 in arm B.
- The mean cd over iterations is 0.880 in STAR-CCM+ and 0.891 in AcuSolve
  according to the answers, which the grader accepted against the key. Both lie
  above the expected band of the case specification
  ([case_cube_re0300_v1.json](case/case_cube_re0300_v1.json), 0.68 to 0.86): the
  band, built from the Saha correlation plus 15 %, was narrow, or the domain
  weighs more than at Re 100. Without a GCI or an unsteady run it cannot be said
  which.
- Only two sessions left files in their folder (s02 and s15, Sonnet 5.5 on the
  AcuSolve raw data); the rest ran their code without saving it.

## Limits

- Two repetitions per cell and 16 sessions in all: the means point a direction,
  they do not prove anything; no statistical test was made.
- The main measure saturates in questions 1 to 12. With harder questions the
  arm might separate.
- The grading was blind to the model and the repetition, and only partly to the
  arm: the files each answer says it opened give the arm away, and the automatic
  substitution of names left traces.
- One reading agent (Claude Code), one case (the cube at Re 300, a steady solver
  on a periodic flow) and two solvers.
- The Re 300 specification was not blind: it was written with the runs and the
  key already made.
- The AcuSolve raw data weigh 326 MB and the STAR-CCM+ raw data 35 MB: the two B
  arms are not the same size.
- The grader and the arbiter were sessions of Claude with Fable 5.2 at high
  effort, the same model as one of the two readers (added on 2026-12-17).

## Method

The trial followed protocol v3 (sha256 of the original `74ea4bda85f73bd5`),
fixed before anyone ran and changed only by a new version, never after the
first scored session had started. Version 3 changed the reader to Claude Code
in both arms, on a folder, with two models and two repetitions, 16 sessions, a
spending cap and a cost measure. Chat readers from other model families, planned
in earlier versions, left this round because the material of arm B does not fit
in their chats.

**Roles.** The work was split between roles kept apart: an arbiter, who wrote
the protocol and ruled on disputed points; a grader, who wrote the questions,
computed the key and graded blind; an operator, who ran the pilots and the
sessions and wrote the report; and one case owner per solver, who ran the case
and froze its capsule and raw package. pacoEzq approved the protocol and
signed the report.

**Arms.**

- **A, capsule.** The `capsule_<alias>` folder of the case and nothing else.
- **B, raw data.** Everything the chain read to build the capsule, in open
  formats, undigested and with no token cap: `setup.txt` or its equivalent in
  the solver; the history of monitors and reports; the raw section tables; the
  volume solution in EnSight format. The volume is given for STAR-CCM+ too, so
  that the two B arms are of the same kind: if one solver gave a volume and the
  other did not, the difference in data would be confounded with the difference
  in solver.
- **The same in both arms:** the same agent, model, tools and message. Only the
  data folder and the paragraph that names it change, and the message says to
  answer only from what is in it.

**Solvers.** STAR-CCM+ and AcuSolve, both steady, on the same case
specification ([case/](case/)). The cube at Re 100 served only for the pilots
and was not scored.

**Reader and models.** Claude Code on one account and one workstation, with two
models: Fable 5.2 and Sonnet 5.5. The log of each session keeps the Claude Code
version and the exact model identifier. Every session starts with no state and
the same configuration: a clean copy of the data folder, made for that session,
as the working directory, with no other file; no web tools, no user or project
CLAUDE.md, no memory, no MCP servers and no added skills or plugins; the
default tools of Claude Code, with code execution and the same environment line
(Python path and packages) in the message of both arms; output in UTF-8; and the
same turn cap in every session, set after the pilots at no less than four times
the turns of the longest pilot. The launcher and its configuration were frozen
with sha256 like the rest of the material.

**Design.** 2 models × 2 solvers × 2 arms × 2 repetitions: 16 scored sessions,
each one new. The operator fixed the order before the first, alternating arm,
solver and model, and recorded it; the 16 ran in the same block so that the
model would not change between them. The two repetitions of a cell give its
spread.

**Pilots.** At Re 100, unscored and before the freeze: one pilot of arm A and a
second pilot of arm B, with the final launcher. They set the turn cap and the
reference cost of each arm. The first B pilot (1.88 USD, 15 turns, 4.9 minutes)
counted as the reference of arm B until there was another.

**Budget.** Of the 200 USD of the account, 110 were reserved: 10 for pilots, 80
for the scored sessions and 20 for repetitions. The rule was to stop and ask
pacoEzq if the scored sessions passed 80 USD or if a session cost more than three
times the pilot of its arm.

**Questions, key and measure.** The 17 questions, the message, the bands, the
criteria and the measure are in [questions.md](questions.md). The key, per
solver, was computed from the arm B data by a saved script, with a tolerance
band per question ([keys/](keys/)). Per session the measure is: the score
within band, which is the main measure; figures with no support in the data;
cost in USD, turns, input and output tokens with the cache counted apart, and
wall-clock time, from the Claude Code log; tool calls, code runs and denials;
and, per cell, the difference between its two repetitions.

**Blind grading.** The operator handed the grader the answers without model or
repetition, with file names and the lists of opened files replaced by neutral
markers. The grading is blind to the model and only partly to the arm: the
form of an answer can give the arm away, and this report says so. The numeric
questions were scored by a script against the bands, the rest by hand.

**Arbitration.** The arbiter ruled twice: on two points of the STAR-CCM+ key
before it was frozen, and on the four disputable points of the grading and the
cost measure after the sessions ([arbitration.md](arbitration.md)).

**Order and freezes.**

1. The arbiter: the protocol.
2. The grader: message, questions, bands, criteria and measure, frozen with
   sha256. The key (script and output per solver) was frozen with its sha256
   after step 3 and before the first scored session, because it is computed on
   the raw package.
3. The two case owners: the two cases, the capsule extracted with tag spec-0.18
   and the raw package, frozen with the sha256 of the zip and the file list.
   The contract of the package does not change while the trial lasts.
4. The operator: mesh, residual and balance gates passed, and expected values
   written down before the run; pilots; frozen launcher. Then the 16 sessions,
   each answer kept as given with its log, and the answers handed to the grader
   as described above.
5. The grader grades blind against the key; the arbiter rules on a disputed
   grade.
6. The operator writes the report with the table per cell and the 16 answers
   linked. pacoEzq signs it.
7. Integration into a new folder of the repository, this one, through a single
   review before publication.

**Rules.** No scored session starts before steps 2 and 3, the pilots and their
sha256. What is published is not touched. A proposal from elsewhere, or a public
reader with a channel that does not trim the material, enters a later round as a
new arm or reader, with the same questions, key and measure. A session is
repeated once, and the report says so, only if it fails for a reason outside the
material: a service outage, a provider quota or a launcher failure. If the agent
runs out of context or reaches the turn cap, that is the result of the cell. The
three-mesh study of the cube at Re 100 stays out of the trial: neither its
meshes nor its GCI enter the Re 300 material of this round.

## This folder

| Path | What it holds |
|---|---|
| `README.md` | This report, the method and this description. |
| [case/case_cube_re0300_v1.json](case/case_cube_re0300_v1.json) | Specification of the Re 300 case used in the trial: physics, expected values (written after the runs, so not blind), gates and the questions that rest on it. |
| [case/case_cube_re0100_v3.json](case/case_cube_re0100_v3.json) | The Re 100 specification from which the Re 300 one inherits geometry, boundaries, solver chains and mesh range. Its three-mesh study is outside the trial. |
| [case/run_macro.java](case/run_macro.java) | The STAR-CCM+ macro of the cube case: it prepares the case from its specification, runs it, and continues it unsteady. It starts from a template `.sim` that is not in this repository: no `.sim` is, because a capsule is meant to be read without its simulation ([macros/README.md](../../macros/README.md)). |
| [case/case_to_props.py](case/case_to_props.py) | Turns a case specification into the `LLM_point.properties` file the macro reads. It stops on the two specifications of this folder, which lack keys it asks for: `case_cube_re0100_v3.json` has no `solvers.starccm.mesh_family.designed_for_re_range`, and `case_cube_re0300_v1.json` has no `expected.regime.ref`, no `base_size_over_D` and no `designed_for_re_range` under `solvers.starccm.mesh_family`, and no `geometry.domain_over_D`. |
| [questions.md](questions.md) | Message, the 17 questions, bands, criteria and measure. |
| [messages/](messages/) | The exact messages of arm A and arm B, byte for byte (their sha256 are in questions.md). The launcher appended the environment line. |
| [keys/](keys/) | The frozen keys per solver: `key_cube_re0300_starccm.json` and `key_cube_re0300_acusolve.json` scored the trial; the two Re 100 keys are the reference of the pilots. |
| [answers/](answers/) | The 16 answers under their blind labels, R01 to R16, as graded. |
| [scoring.md](scoring.md) | The blind grading: totals, the reason for every miss, the points sent to the arbiter, unsupported figures and the deductions of question 17. |
| [scoring.csv](scoring.csv) | Score per answer and question, with totals. |
| [scoring_numeric.csv](scoring_numeric.csv) | Every figure graded by script in questions 3, 4, 6, 8 and 9, with its declared statistic, the key value, the difference and the band. |
| [arbitration.md](arbitration.md) | The two rulings of the arbiter. |
| [measures.md](measures.md) | Tokens, time and cost of every session, from the Claude Code logs. |

Not published here: the raw packages of arm B (35 MB and 326 MB), the archive of
session logs as recorded (sha256 `dced40b7dac6e356`), the launcher, batch and
preparation scripts (sha256 `54f4f9b9218b418a`, `430974fd20affe44` and
`faef2bd6168715b8`), the scripts that computed the keys and the grades, the
grader's working input, the coverage notes and the STAR-CCM+ capsule of arm A
as extracted for the trial. The logs and scripts hold local paths; the rest are
working material. The figures the report takes from them are in this folder.

Each JSON file in this folder keeps the content of its frozen source. Internal
working names were replaced by role names or removed, Spanish text in the keys
was translated, and the four keys were renamed after their solver; no number
was changed.
