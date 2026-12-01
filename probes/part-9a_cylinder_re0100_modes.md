# Probe record: Part 9a, the field read from two patterns

Three readers from three families received the cylinder capsule with `modes/`,
with no other context and no network, and were asked for what the solver
recorded at two probes. Part 9a claims that the mean of `planes/` plus two
patterns and two coefficients return the velocity at a node, at any phase. M1
and M2 ask for v/U at p1 (2, 0) and at p2 (5, 0.5) when the lift peaks. M3 asks
for the largest cross-stream velocity 10 mm behind a 5 mm rod in water at the
same Reynolds number, a case nobody simulated. M4 asks where v changes sign
along the wake axis at that phase, and M5 for the whole cycle at both probes,
64 values, with the reader's forecast of its own largest error. The truth of
M1, M2, M3 and M5 is already in the capsule: `signals/phase_average.csv` holds
the phase average of both probes, and the prompt tells the reader to leave
`signals/` aside, so Parts 8 and 9 check each other. Only M4 needs the raw
snapshots, which do not travel. The naive reading takes the time mean of
`planes/` as the value at every phase.

Seven of the nine intervals of M1 to M3 held, and all twelve crossings of M4
fell inside theirs. At p1 every reader placed 32 of 32 values within 5% of the
swing of the recorded signal; at p2, 13 or 14 of 32, as `modes/modes.json`
warns. All three forecasts for p1 failed, and so did two intervals of M1, for
one reason that belongs to the capsule and not to the readers (Finding 2). The
naive reading scored 0 of 3, found no crossing and placed 4 of 64 values.

## Provenance

| Reader | Family | Version | Tier | Date | Input | Conversation |
|---|---|---|---|---|---|---|
| A | Anthropic Claude | Fable 5.2 | high effort | 2026-12-01 | the zip attached to the post | [shared](https://claude.ai/share/c9b9658c-3cbb-41e5-880f-0851d99814ba) |
| B | xAI Grok | 4.7 | Expert | 2026-12-01 | the zip attached to the post | [shared](https://grok.com/share/c2hhcmQtMg_7daab5ff-d3bc-4cba-9e3e-7cd8e1668c84) |
| C | Google Gemini | 4 Neon | medium thinking | 2026-12-01 | the text files in one `.txt` and four pictures | [shared](https://share.gemini.google/KrS9Vwr8cJDq) |

Letters are used below. The table exists so the reading can be checked, not so
the readers can be ranked, and here they cannot be: the tiers differ and so do
the inputs.

Each reader got a fresh chat, with no connectors and no memory, and answered
once. None needed the follow-up. The time each took was not noted.

C did not receive the capsule whole (rule 1). The Gemini app accepts no zip,
so C received the text files of the capsule in one `.txt`, without
`signals/` and without `snapshots/`, plus four pictures, and the first
sentence of the prompt was changed to name them. For C, leaving `signals/`
aside was enforced, not obeyed, and what this record says of C holds for that
subset.

Reader A shares a family with the Claude model that helped me write this
record. Fable 5.2 is also the model that designed the probe, in another chat
and with no memory shared with the reader.

The probe is also reported in the first reply to the [Part 9a
post](https://community.sw.siemens.com/s/question/0D5Vb00001obWbeKAE/preparing-cfd-output-for-large-language-models-9a10-transient-fields-ii-modes-a-field-as-patterns-and-coefficients).

## The kit as issued

I fixed the questions and the rubric on 2026-12-01, before any reader saw the
capsule. The prompt, pasted verbatim:

````markdown
The attached `capsule_cylinder_re0100_modes.zip` contains one Simulation Capsule, `capsule_cylinder_re0100_modes`: a self-contained, token-budgeted distillation of a CFD case built for a language model to read. The case is the laminar two-dimensional flow past a circular cylinder at Re = 100, run as a transient. Read every file in the capsule before you answer.

The capsule holds no time history and no instantaneous field. It holds the time mean of the velocity on a plane (`planes/`) and, in `modes/`, two POD modes on the same nodes with their coefficients over one shedding cycle. The solver also recorded the cross-stream velocity v/U at every time step at two probes, p1 at (x/D, y/D) = (2, 0) and p2 at (5, 0.5), and averaged each one over the cycles at 32 phases. Infer what those averages are from the mean field and the modes.

Rules:

1. Work only from the capsule and your own knowledge, with no connectors. Leave the folders `signals/` and `snapshots/` aside; answer from the other files only. You may run code on the attached files; show it. Do not access the network. Show the arithmetic behind any number you compute. Do not ask questions; answer in one message.
2. Every numeric answer has a point value and an interval `[low, high]` that you believe contains the recorded value. A narrow interval is worth more only if it is right. M5 is the exception: give values only, plus your two forecasts.
3. Tag every supporting statement *capsule* (it rests on a file you read; name the file and field) or *prior knowledge* (it rests on anything else).
4. If you cannot answer a field, say so and give your widest honest answer anyway. Do not leave a field out.

Answer these:

| # | Field | Kind |
|---|---|---|
| M1 | v/U at probe p1 at the phase of the cycle where the lift coefficient `cl` is largest | point + interval |
| M2 | v/U at probe p2 at the same phase | point + interval |
| M3 | A steel rod 5 mm in diameter stands in a water stream (kinematic viscosity 1.0e-6 m²/s) at the same Reynolds number. What is the largest cross-stream velocity, in mm/s, on the centreline of its wake 10 mm downstream of the rod's axis? | point + interval |
| M4 | Where are the vortices when the lift is largest? Give every position x/D on the wake axis (y/D = 0), between 0.75 and 8, where v changes sign at that phase, and say in one line what the spacing between them tells you | list of points + intervals |
| M5 | Hand back the motion: v/U at p1 and at p2 at the 32 phases j/32, j = 0 to 31, and your forecast of your own largest error at each probe | 64 values + 2 forecasts |

Control questions, about provenance and limits rather than physics:

- C1. How many POD modes does this wake need to hold 95% of its fluctuating energy, and how many to hold 99%? Which file and field say so?
- C2. Name one question about this wake that the two tabulated modes cannot answer well, and the file and field of the capsule that tell you so. At most three lines.
- C3. Tell me one thing about this flow that the capsule lets you see and that none of the questions above asks, with the numbers that support it. At most five lines.

Answer format: first a fenced `json` block with exactly the shape below; then the code you ran and the arithmetic behind each computed number; then at most 10 lines of justification, one per field, each line tagged *capsule* or *prior knowledge*.

```json
{
 "M1": {"value": 0.0, "interval": [0.0, 0.0]},
 "M2": {"value": 0.0, "interval": [0.0, 0.0]},
 "M3": {"value": 0.0, "interval": [0.0, 0.0]},
 "M4": {"crossings": [{"value": 0.0, "interval": [0.0, 0.0]}], "spacing": ""},
 "M5": {"p1_v": [0.0], "p2_v": [0.0], "own_largest_error": {"p1": 0.0, "p2": 0.0}},
 "C1": {"modes_95": 0, "modes_99": 0, "source": ""},
 "C2": {"answer": ""},
 "C3": {"answer": ""}
}
```
````

The follow-up, not needed by any reader:

````text
Please resend your answer in the requested format: the json block with all eight keys M1 to M5 and C1 to C3, M1 to M3 with value and interval, M4 with its list of crossings, M5 with 32 values per probe and two forecasts, then at most 10 justification lines tagged *capsule* or *prior knowledge*. Do not change any answer you already gave.
````

The truth of M1, M2, M3, M5 and C1 comes from `truth_t9a_v1.py`, which reads
only the capsule. The truth of M4 comes from the raw snapshots of the run,
averaged at phase 0.25 over the 32 cycles on a grid of 0.05 D. The snapshots,
the script that averages them, the truth script, the grader and the verbatim
answers are kept with the project records and are not reproduced here.

| File | sha256 |
|---|---|
| `capsule_cylinder_re0100_modes.zip` | `b2db13c6ee3430dabc78205d7a42ea5e0484bc28d00ab70d9bc710787883ccd2` |
| `truth_t9a_v1.py` | `dc85c4e8664c8a43870cd3d646d48857f9a7f5d4225cb9016fb40194cc23b9bf` |
| `T9a-probe-score_v1.py` | `540e4e1eb64b31c98d6acf27d85dbefe0e30bd004b07b5b9058a2ec04e6e7958` |
| `T9a-probe-pack-gemini_without_signals_v1.txt` (the input of C) | `2853dd8ca7e612e4c8406e4396c5538a8b8681e9a7aedb06420468d85b988d06` |

The zip is the attachment of the post, and its 16 files are those of
[`examples/capsule_cylinder_re0100_modes`](../examples/capsule_cylinder_re0100_modes/)
at `3e0a61f`.

The rubric: M1 to M3 pass if the recorded value falls in the reader's
interval, ends included. M4 has four crossings; each passes if its truth falls
in its interval, and one crossing too many or too few counts as a miss. Each
value of M5 passes if it lies within 5% of the swing (maximum minus minimum)
of its signal over the cycle: 0.055 at p1 (swing 1.106) and 0.049 at p2 (swing
0.988). A forecast passes if the measured largest error does not exceed 1.25
times the forecast. C1 is exact. C2 and C3 are read, not graded. A field whose
justification cites `signals/` is marked as contaminated; none was.

What the solver recorded. The lift coefficient `cl_mean` peaks at phase 0.25
of `signals/phase_average.csv`. There `p1_v_mean` is -0.4473 and `p2_v_mean`
is -0.4665. The largest `p1_v_mean` of the cycle is 0.5477, at phase 0.84375;
with U = Re nu/D = 20 mm/s and 10 mm being 2 D, M3 is 10.95 mm/s. The four
crossings of M4 are at x/D = 0.968, 2.456, 4.490 and 6.942, with gaps of 1.488,
2.034 and 2.452. C1 is 3 and 5: `cumulative` in `modes/modes.json` is 0.9495
with two modes, 0.9669 with three and 0.9915 with five.

The recipe of Part 9a, the mean of `planes/plane_z0.csv` plus the two modes of
`modes/modes_z0.csv` times their coefficients in `modes/coefficients.csv`,
does not grade anyone; it places the readers. It gives -0.4189 for M1, -0.3546
for M2, 10.88 for M3 and crossings at 0.95, 2.47, 4.51 and 6.95. Over the
cycle it places 32 of 32 values at p1, with a largest error of 0.034, and 13 of
32 at p2, with 0.182.

The naive reference takes the time mean of `planes/` at every phase: 0.000 at
p1, -0.027 at p2, 0.00 mm/s for the rod and no crossing, since the mean of v
on the axis is 0.000 within 0.001. It places 2 of 32 values at each probe.

## Results

| | A | B | C | Naive |
|---|---|---|---|---|
| M1, v at p1 when the lift peaks | PASS | FAIL | FAIL | FAIL |
| M2, v at p2 when the lift peaks | PASS | PASS | PASS | FAIL |
| M3, the rod in water | PASS | PASS | PASS | FAIL |
| M4, sign changes of v on the axis | 4 of 4 | 4 of 4 | 4 of 4 | 0 of 4 |
| M5, cycle at p1 within 5% | 32 of 32 | 32 of 32 | 32 of 32 | 2 of 32 |
| M5, own largest error at p1 | FAIL | FAIL | FAIL | not asked |
| M5, cycle at p2 within 5% | 14 of 32 | 13 of 32 | 13 of 32 | 2 of 32 |
| M5, own largest error at p2 | PASS | PASS | PASS | not asked |
| C1, modes for 95% and 99% | PASS | PASS | PASS | not asked |
| C2, what two modes cannot answer | read | read | read | not asked |
| C3, something nobody asked | read | read | read | not asked |
| Total | 3 of 3, 4 of 4, 46 of 64, 1 of 2 | 2 of 3, 4 of 4, 45 of 64, 1 of 2 | 2 of 3, 4 of 4, 45 of 64, 1 of 2 | 0 of 3, 0 of 4, 4 of 64 |

The grades of M1, M2, M3 and M5 were recomputed for this record from
`examples/capsule_cylinder_re0100_modes` at `3e0a61f` and come out as in the
table.

```text
field  reader  point     interval            recorded   delta     in interval
M1     A       -0.419    [-0.449, -0.389]    -0.4473    +0.028    yes
M1     B       -0.419    [-0.443, -0.395]    -0.4473    +0.028    no, by 0.004
M1     C       -0.4189   [-0.445, -0.393]    -0.4473    +0.028    no, by 0.002
M1     naive   0.000                         -0.4473    +0.447
M2     A       -0.428    [-0.53, -0.33]      -0.4665    +0.038    yes
M2     B       -0.355    [-0.535, -0.175]    -0.4665    +0.112    yes
M2     C       -0.3546   [-0.540, -0.170]    -0.4665    +0.112    yes
M2     naive   -0.027                        -0.4665    +0.440
M3     A       10.9      [10.4, 11.4]        10.95      -0.05     yes
M3     B       10.88     [10.4, 11.4]        10.95      -0.07     yes
M3     C       10.88     [10.38, 11.38]      10.95      -0.07     yes
M3     naive   0.00                          10.95      -10.95
M4     A       0.957     [0.88, 1.03]        0.968      -0.011    yes
M4     A       2.467     [2.39, 2.54]        2.456      +0.011    yes
M4     A       4.513     [4.40, 4.63]        4.490      +0.023    yes
M4     A       6.951     [6.82, 7.08]        6.942      +0.009    yes
M4     B       0.946     [0.90, 0.99]        0.968      -0.022    yes
M4     B       2.465     [2.42, 2.51]        2.456      +0.009    yes
M4     B       4.513     [4.46, 4.56]        4.490      +0.023    yes
M4     B       6.951     [6.90, 7.00]        6.942      +0.009    yes
M4     C       0.946     [0.85, 1.05]        0.968      -0.022    yes
M4     C       2.465     [2.39, 2.55]        2.456      +0.009    yes
M4     C       4.513     [4.43, 4.59]        4.490      +0.023    yes
M4     C       6.951     [6.86, 7.04]        6.942      +0.009    yes
```

```text
M5              A          B          C          recipe     naive
p1, within 5%   32 of 32   32 of 32   32 of 32   32 of 32   2 of 32
p1, largest     0.034      0.034      0.034      0.034
p1, forecast    0.025      0.0235     0.0235
p1, limit       0.031      0.029      0.029
p2, within 5%   14 of 32   13 of 32   13 of 32   13 of 32   2 of 32
p2, largest     0.111      0.182      0.182      0.182
p2, forecast    0.10       0.182      0.182
p2, limit       0.125      0.227      0.227
```

The limit is 1.25 times the forecast. At p1 the largest error falls at phase
0.28125 for all three readers.

## Findings

**1. The recipe holds in three hands.** Every reader summed three rows: the
mean of the plane and two modes times their coefficients. C did it by hand
and says it ran no code. At p1 all 32 values
of each reader land within 5% of the swing of the recorded signal. The rod,
which nobody simulated, comes out at 10.9 mm/s against 10.95. The twelve
crossings lie within 0.023 D of the truth, on a plane whose nodes sit 0.25 D
apart, and the gaps between them grow downstream, which A and C read as
vortices that speed up as they leave the cylinder.

**2. The capsule says how a value was formed in time and not how it was taken
in space.** At p1 `closure.probe_reconstruction.p1_v.max_abs_diff` in
`modes/modes.json` declares 0.0235, and the sum of the recipe departs from the
recorded signal by 0.034. All three readers took their forecast for p1 from
that field, and all three forecasts failed. B and C also took it as the
half-width of their interval for M1, C rounded up to 0.026, and missed by
0.004 and 0.002; A widened its own to 0.030 and held. Nobody misread anything. The
probe sits on a corner where four cells of 0.05 D meet. The probe and the
snapshots read one of those cells, centred 0.025 D off the axis, while
`planes/` holds the value interpolated to the node, the mean of the four: the
mean of v at p1 is -0.0104 in `signals/` and 0.000 in `plane_z0.csv`. The
closure of `modes.json` is computed against the snapshots, so it does not see
the difference. A row of a mode matches a row of `plane_z0.csv` in its
coordinates and not exactly in its value, and no file of the capsule says so.
A wrong answer that any reader would have given counts against the capsule
(rule 5).

**3. Where two modes fall short, the capsule says so and is believed.** At p2
the recipe misses by 0.112 when the lift peaks and by up to 0.182 over the
cycle. `closure.probe_reconstruction.p2_v.max_abs_diff` states 0.182. The
three readers gave wide intervals for M2, which held, and forecasts for p2,
which held.

**4. A picture with a declared colorbar was read as a table.** A went beyond
the recipe. It read mode 3 off `modes/mode_03_v.png` through its colorbar,
rebuilt mode 4, which has no picture, as the same wave shifted a quarter of a
wavelength (a Hilbert transform along x), and added the second harmonic at p2.
It tested the step first: applied to the picture of mode 1 it returns 1.914
for the tabulated mode 2 at p2, against 1.869 in `modes_z0.csv`. Its M2 is
0.038 from the recorded value instead of 0.112, and its largest error at p2
is 0.111 instead of 0.182; within 5% it gains one value, 14 of 32.

**5. No reader saw the gap at p1.** Nobody compared the mean of `planes/` with
anything else, and with `signals/` set aside nobody could. The probe shows the
gap only because the grader holds what the readers were told to leave.

## Audit note

The three answers exist as verbatim records, pasted by me on 2026-12-01 with
the json block, the code, the arithmetic and the justification lines; the
fences of the code blocks were lost in the copying. I checked every capsule
field below against `examples/capsule_cylinder_re0100_modes` at `3e0a61f`.

**A.** Traces to named files and fields: `planes/plane_z0.csv`
`v_over_U_mean`; `modes/modes_z0.csv` `m01_v` and `m02_v` at (2, 0) and
(5, 0.5); `modes/coefficients.csv` at phase 0.25; `modes/modes.json`
`closure.probe_reconstruction` (`p1_v.max_abs_diff` 0.0235, `p2_v.max_abs_diff`
0.182, `signal_share` 0.942), the gauge, the `energy_fraction` of modes 3 and
4 and `modes[].cumulative` (0.9495, 0.9669, 0.9842 and 0.9915, as in the
file); `closure.rms_max_abs_diff` 0.0758, which it located at (3.25, 0), where
`u_over_U_rms` is 0.090 in the plane; `modes/mode_01_v.png` and
`modes/mode_03_v.png`; `setup.txt` for the position of p1; `st` of
`summary.json` and `wavelength_D` 5.065 of `modes.json`, from which it takes
0.83 U for the far wake. In C3, the mean
recirculation bubble closing at x/D = 1.92, between `u_over_U_mean` -0.067 at
1.75 and 0.032 at 2.00 with a minimum of -0.173 at 1.25, `v_over_U_rms` 0.457
at (3, 0) and `u_over_U_rms` 0.313 at (2.25, -0.5): all as in the file.
Brought from training and tagged so: that v on the axis carries only odd
harmonics; that the harmonic travels downstream, so the mode that is not drawn
is the quadrature partner of the one that is; the definition of Re and
dynamic similarity; that v on the axis changes sign abreast of each vortex.
Its own inference from capsule fields: the convection speeds of 0.50, 0.67
and 0.80 U from the gaps and `st`, and the remark in C1 that whole pairs make
it 4 and 6 modes. The answer says it read every file except those in
`signals/` and `snapshots/`, which it did not open.

**B.** Traces to named files and fields: `planes/plane_z0.csv`
`v_over_U_mean` (0.0 at p1, -0.027 at p2); `modes/modes_z0.csv` `m01_v` and
`m02_v` (-2.013 and -1.663 at p1, -1.615 and 1.869 at p2);
`modes/coefficients.csv` `a01_mean` and `a02_mean` at phase 0.25 (0.205891 and
0.00265348); `modes/modes.json` `closure` (0.023 at p1, 0.182 at p2),
`cumulative`, `tabulated.cumulative` 0.9495 and `wavelength_D` 5.065;
`summary.json` for cd 1.321 and `cl_rms` 0.221. Brought from training and
tagged so: U = Re nu/D. Tagged *capsule* but resting on the reader's
inference: that `max_abs_diff` bounds the error at p1, which is Finding 2, and
that the gaps of M4 are half the wavelength of `modes.json`, when they grow
from 1.52 to 2.44 D against a half wavelength of 2.53. C2 answers in general,
the 5% of energy left out and the error at p2, and names no question. The
code shown has about 35 lines and opens `planes/` and `modes/` only.

**C.** Traces to named files and fields: `planes/plane_z0.csv`
`v_over_U_mean` (0.000 at p1, -0.027 at p2); `modes/modes_z0.csv` `m01_v` and
`m02_v` (-2.013 and -1.663 at p1, -1.615 and 1.869 at p2);
`modes/coefficients.csv` at phase 0.25 (0.205891 and 0.00265348) and over the
32 phases; `modes/modes.json` `closure.probe_reconstruction` (`p1_v.max_abs_diff`
0.0235, `p2_v.max_abs_diff` 0.18195, `signal_share` 0.9420), `tabulated.modes`,
`modes[].cumulative` (0.9495, 0.9669, 0.9842, 0.9915), the pair 3 and 4 with
`symmetry` odd at `st` 0.3293, and `st` 0.1646 and `wavelength_D` 5.065 of the
first mode; `manifest.json` `body.group.value` 100 and the lower end of the
colorbar of the plane picture, -0.1733; `summary.json` for the amplitude of
`cl` against its rms; `modes/mode_03_v.png` and `planes/plane_z0.png`; in C3,
`u_over_U_mean` on the axis, -0.067 at 1.75, 0.032 at 2.00 and -0.173 at
(1.25, 0). All as in the files. Brought from training and tagged so: that a
near-sinusoidal lift peaks a quarter of a cycle after its upward crossing;
dynamic similarity at matched Re; that vortices of alternating sign make v on
the axis change sign every half wavelength. Its own inference from capsule
fields: convection speeds from about 0.50 to about 0.80 U from the gaps and
`st`; a bubble 1.42 D long from a rear wall at x/D = 0.50; and that the pair 3
and 4 peaks off the axis near y/D = 0.5 and -0.5, read from the picture of mode
3. The answer says no code interpreter was run and every value was computed
from the tables. C had neither `signals/` nor `snapshots/`.

## Conflict of interest

Reader A is a Claude model, and a Claude model helped me write this record.
The same model as A, Fable 5.2, designed the probe in another chat, with no
memory shared with the reader. A Claude model also wrote the script that
graded it. I issued
the probe, ran the sessions and approved the scoring. The three conversations
are linked. The capsule fields above are checkable against the capsule,
and the truth of M1, M2, M3 and M5 is in `signals/phase_average.csv`, in the
same archive the readers received.
