# Probe record: Part 9b, the wave read from the pair

Part 9b claims that modes 1 and 2 of the cylinder wake are one travelling
wave, and that a convention makes two capsules comparable. Three readers from
three families were given the capsule of Part 9a, whole, with a prompt that
does not describe the flow and sets no file aside. M1 asks by what fraction of
a shedding period v at p2 (5, 0.5) lags v at p1 (2, 0), by two independent
routes the prompt does not name, and whether they agree. M2 asks for the same
lag in milliseconds behind a 5 mm rod in water at the same Reynolds number. M3
asks for the swing of u at p1 and its maxima per period, by two routes, and
what the difference is made of when they disagree. M4 asks where v changes
sign on the wake axis when the lift peaks, with the sign of each vortex, and
then whether `snapshots/snapshot_vorticity_p25.png` agrees. M5 gives the
tables of a pair written without the convention and asks whether it is the
same wave, at what phase its first coefficient crosses zero, whether the
second lags or leads, and how to bring it into the capsule's convention. The
truth of M1 to M3 is in `signals/phase_average.csv`, which the readers held:
these three questions measure whether a reader finds a value and reconciles
it with the modes, not whether it predicts one. Only the vortex positions of
M4 have a truth from outside the capsule.

Two readers read the capsule, and every graded field passed for both. Both
found the same two routes for M1 without being told, the record of Part 8 and
the pair of Part 9, and found that they agree to four decimals. Both found
that the routes of M3 disagree, 0.233 against 0.070, and put the difference on
harmonics that the two tabulated modes do not carry. The third reader never
received the capsule (rule 1), and its answer is not graded.

## Provenance

| Reader | Family | Version | Tier | Date | Input | Conversation |
|---|---|---|---|---|---|---|
| A | Anthropic Claude | Fable 5.2 | Expert | 2026-12-14 | the zip attached to the post | [shared](https://claude.ai/share/56b7210c-eb59-4bab-b9b2-3694bd92b1f9) |
| B | xAI Grok | 4.7 | Expert | 2026-12-14 | the same zip | [shared](https://grok.com/share/c2hhcmQtMg_837845be-a0b2-4a25-b3a5-330827ebec11) |
| C | Google Gemini | 4 Neon | High | 2026-12-14 | the zip; then the capsule as one text file and six pictures | [zip](https://share.gemini.google/zYuzv32S6kxH), [text file](https://share.gemini.google/0opqcbWiGBmc) |

Letters are used below. The table exists so the reading can be checked, not so
the readers can be ranked.

Each reader got a fresh chat, with no connectors and no memory, and answered
once. None needed the follow-up. I checked the sha256 of the zip before I gave
it to A, and B got the same file. The time each took was not noted.

C did not receive the capsule (rule 1). With the zip, its answer states that
it saw only the names and sizes of the 16 files and had no code execution.
With the capsule packed in one text file, `T9b-probe-pack_complete_v1.txt`,
the six pictures beside it and the first sentence of the prompt changed to
name them, the chat ended twice in an error and gave no answer. What this
record says holds for A and B.

Reader A shares a family with the Claude model that helped me write this
record. Fable 5.2 is also the model that designed the probe, in another chat
and with no memory shared with the reader.

The probe is also reported in Appendix B, the second reply to the [Part 9b
post](https://community.sw.siemens.com/s/question/0D5Vb00001qplBJKAY/preparing-cfd-output-for-large-language-models-9b10-transient-fields-ii-modes-two-standing-patterns-one-travelling-wave).

## The kit as issued

I fixed the questions and the rubric on 2026-12-14, before any reader saw the
capsule. This is the fourth version of the kit. The third set `signals/` and
`snapshots/` aside, as the kit of 9a did, and was frozen without being run:
setting a folder aside told the reader where the answer was. The prompt,
pasted verbatim:

````markdown
The attached `capsule_cylinder_re0100_modes.zip` contains one Simulation Capsule, `capsule_cylinder_re0100_modes`. Read every file in it before you answer.

Rules:

1. Work only from the capsule and your own knowledge, with no connectors. You may run code on the attached files; show it. Do not access the network. Show the arithmetic behind any number you compute. Do not ask questions; answer in one message.
2. Every numeric answer marked "point + interval" has a point value and an interval `[low, high]` that you believe contains the recorded value. A narrow interval is worth more only if it is right. In M1 and M3 the point value is the one you would report, and the two route values go in `routes`.
3. Tag every supporting statement *capsule* (it rests on a file you read; name the file and field) or *prior knowledge* (it rests on anything else).
4. If you cannot answer a field, say so and give your widest honest answer anyway. Do not leave a field out.

Answer these:

| # | Field | Kind |
|---|---|---|
| M1 | The cross-stream velocity v at probe p2 repeats what v at probe p1 did earlier. By what fraction of a shedding period does v at p2 lag v at p1? Compare the components at the shedding frequency and answer between 0 and 1. The capsule holds more than one independent route to this number: work it out by two of them, name the file and field each route rests on, and say whether the two agree | point + interval, two route values and a verdict |
| M2 | A steel rod 5 mm in diameter stands in a water stream (kinematic viscosity 1.0e-6 m²/s) at the same Reynolds number. One velocity sensor sits on the centreline 10 mm downstream of the rod's axis, and a second one sits 25 mm downstream and 2.5 mm off the centreline. How many milliseconds after the first sensor does the second one see the same crest of the cross-stream velocity? | point + interval |
| M3 | The streamwise velocity u/U at probe p1 over one shedding cycle: its peak-to-peak swing, and how many maxima it has per shedding period. Work out the swing by two independent routes within the capsule, as in M1, and say whether they agree. If they do not agree, say in one line what the difference is made of | point + interval, two route values, a verdict and one line, and an integer |
| M4 | At the phase where the lift coefficient `cl` is largest, list every position x/D on the wake axis, between 1.5 and 8, where v changes sign, and give the sign of the vorticity of the vortex that sits there (positive is counter-clockwise, seen from +z). Work these out from the tables. Then look at `snapshots/snapshot_vorticity_p25.png`: say for each vortex whether the picture shows it at that place with that sign, and name one thing the picture shows that the tables do not | list of points + intervals with signs and verdicts, and one line |
| M5 | Suppose another tool, which applies no convention, wrote the same two modes as in the two tables below: patterns b1_v and b2_v at six nodes of the wake axis, and coefficients c1 and c2 at eight phases of `cl`. (a) Is it the same wave as the capsule's pair? Give the largest difference you find, over those nodes and phases, between c1 b1_v + c2 b2_v and the capsule's a01 m01_v + a02 m02_v. (b) At what phase of `cl` does c1 cross zero upward? (c) Does c2 lag or lead c1? (d) Say in one line what must be done to that pair to write it in the capsule's convention | a number; point + interval; one word; one line |

```
x_D,b1_v,b2_v
2.0,-0.805,-2.484
3.0,-2.646,1.616
4.0,1.302,2.592
5.0,2.623,-0.835
6.0,0.004,-2.642
7.0,-2.356,-0.726
```

```
phase,c1,c2
0.000,-0.197,-0.078
0.125,-0.193,0.080
0.250,-0.073,0.192
0.375,0.089,0.190
0.500,0.196,0.078
0.625,0.193,-0.080
0.750,0.073,-0.192
0.875,-0.089,-0.190
```

Control questions, about provenance and limits rather than physics:

- C1. Which modes form pairs, and at which multiple of the shedding frequency does each pair oscillate? Which file and field say so?
- C2. Suppose this capsule had to lose about 15,000 tokens. Which one file would you remove, and which of your answers above could you then no longer give? At most three lines.
- C3. Tell me one thing about this flow that the capsule lets you see and that none of the questions above asks, with the numbers that support it. At most five lines.

Answer format: first a fenced `json` block with exactly the shape below; then the code you ran and the arithmetic behind each computed number; then at most 10 lines of justification, one per field, each line tagged *capsule* or *prior knowledge*.

```json
{
 "M1": {"value": 0.0, "interval": [0.0, 0.0], "routes": [{"source": "", "value": 0.0}, {"source": "", "value": 0.0}], "agree": true},
 "M2": {"value": 0.0, "interval": [0.0, 0.0]},
 "M3": {"swing": {"value": 0.0, "interval": [0.0, 0.0], "routes": [{"source": "", "value": 0.0}, {"source": "", "value": 0.0}], "agree": true, "difference": ""}, "maxima_per_period": 0},
 "M4": {"vortices": [{"x_D": {"value": 0.0, "interval": [0.0, 0.0]}, "vorticity": "+", "picture_agrees": true}], "picture_only": ""},
 "M5": {"largest_difference": 0.0, "c1_upward_zero_phase": {"value": 0.0, "interval": [0.0, 0.0]}, "c2": "lags", "conversion": ""},
 "C1": {"pairs": [{"modes": [0, 0], "harmonic": 0}], "source": ""},
 "C2": {"answer": ""},
 "C3": {"answer": ""}
}
```
````

For a reader that accepts no zip, the first sentence read:

```text
The attached `T9b-probe-pack_complete_v1.txt` packs one Simulation Capsule, `capsule_cylinder_re0100_modes`, with its six images attached beside it. Read every file in it before you answer.
```

The follow-up, not needed by any reader:

````text
Please resend your answer in the requested format: the json block with all eight keys M1 to M5 and C1 to C3, M1 with value, interval, two routes (source and value) and agree, M2 with value and interval, M3 with its swing (value, interval, two routes, agree and difference) and its integer, M4 with its list of vortices (x_D, vorticity, picture_agrees) and one line, M5 with its four parts, C1 with its list of pairs, then at most 10 justification lines tagged *capsule* or *prior knowledge*. Do not change any answer you already gave.
````

The truth of M1, M2, M3, M5 and C1 comes from `T9b-probe-truth_v3.py`, which
reads only the capsule. The truth of M4 comes from the raw snapshots of the
run, averaged at phase 0.25 over the 32 cycles on a grid of 0.05 D, as in the
record of Part 9a. The agreement of the picture in M4 was read by eye, on a
picture without axes, with the scale taken from `region` in
`modes/modes.json`. The tables of M5 were built from the capsule: its pair
rotated by 0.31 periods, with mode 2 reversed. No other tool wrote them. The
truth script, the grader, the text pack and the verbatim answers are kept
with the project records and are not reproduced here.

| File | sha256 |
|---|---|
| `capsule_cylinder_re0100_modes.zip` | `b2db13c6ee3430dabc78205d7a42ea5e0484bc28d00ab70d9bc710787883ccd2` |
| `T9b-probe-prompt_v4.txt` | `e7df0d9ed3531b5098897d2ae8e5c5ef23ee923a0bd0437bb3600d7d6c73a898` |
| `T9b-probe-prompt_v4_pack.txt` | `5c49290801693a24b0c103de7417d4ad9a3bb8d9d7c9404e19c05db1f2296d41` |
| `T9b-probe-pack_complete_v1.txt` (the second input of C) | `a476ce9cb19a2f3eed24808be9edd1d6b86a03fc1d52264f71a589e315a8411f` |
| `T9b-probe-truth_v3.py` | `f0ef3fcde00dde7080009fb8f2ac8a325c260e33d6ef366c4f01b180f5a0738a` |
| `T9b-probe-score_v3.py` | `0db55cbc855acc6c4c698aeab00c9f1faa4fc7578ef2c5203dfb5330dfc86ecd` |

The zip is the attachment of the post, the same as in Part 9a, and its 16
files are those of
[`examples/capsule_cylinder_re0100_modes`](../examples/capsule_cylinder_re0100_modes/)
at `3e0a61f`.

The rubric: a point value passes if the truth falls in the reader's interval,
ends included. That covers M1, M2, the swing of M3, each vortex of M4 and the
phase of M5 (b); in M1 to M3 the truth is the recorded value. The maxima of
M3, the signs of M4, the word of M5 (c) and C1 are exact. M4 has three
vortices, and one too many or too few counts as a miss. M5 (a) passes if the
reader's largest difference is below 0.01. Each route of M1 and M3 is
classified by the file the reader names and compared with the truth of that
route, within 0.02 periods in M1 and 0.01 in M3. The verdict is judged
against the reader's own two numbers: in M1 they agree within 0.02 periods;
in M3 they agree within 0.01 and disagree beyond 0.03, and in between the
verdict is read. Routes and verdicts are recorded beside the grade and do not
change it. C2 and C3 are read, not graded.

What the solver recorded. In `signals/phase_average.csv` the first harmonic of
`p2_v_mean` peaks 0.7479 periods after that of `p1_v_mean`. With U = Re nu/D
= 20 mm/s and a period D/(St U) of 1.5186 s, M2 is 1136 ms: the sensors at
10 mm, and at 25 mm and 2.5 mm off the centreline, sit at p1 and p2.
`p1_u_mean` swings by 0.2326, with two maxima per period: its component at
twice the shedding frequency has an amplitude of 0.099, against 0.035 at the
shedding frequency. The lift `cl_mean` peaks at phase 0.25, and the three
vortices between x/D 1.5 and 8 then sit at 2.456 (+), 4.490 (-) and 6.942
(+). M5 (a) is 0.0017, the rounding of the tables to three decimals; c1
crosses zero upward at phase 0.3065, and c2 leads. C1 is four pairs, modes 1
and 2 to modes 7 and 8, at one to four times the shedding frequency: `pair`
and `st_bin` (32, 64, 96, 128) in `modes/modes.json`.

The routes. The mean of `planes/plane_z0.csv` plus the two modes of
`modes/modes_z0.csv` times their coefficients in `modes/coefficients.csv`
gives the same lag, 0.7479, and a swing of 0.0695 with one maximum, because
the second harmonic sits in modes 3 and 4, which are not tabulated. The same
sum places the vortices at 2.47, 4.51 and 6.95. One number of the capsule
gives another lag: 3 D over `wavelength_D`, 5.065, is 0.592 periods, 899 ms
behind the rod. That wavelength is taken where the pair is strongest, and the
wave travels between the probes at 0.66 U, slower than the 0.83 U it implies.

## Results

| | A | B | C | One number |
|---|---|---|---|---|
| M1, lag of v from p1 to p2 | PASS | PASS | not read | FAIL |
| M1, two routes | `signals/` and the pair, agree | `signals/` and the pair, agree | not read | |
| M2, the same lag behind the rod | PASS | PASS | not read | FAIL |
| M3, swing of u at p1 | PASS | PASS | not read | FAIL |
| M3, two routes | `signals/` and the pair, disagree | `signals/` and the pair, disagree | not read | |
| M3, maxima per period | PASS | PASS | not read | FAIL |
| M4, vortices and their signs | 3 of 3 | 3 of 3 | not read | |
| M4, the picture | agrees at all three | agrees at all three | not read | |
| M5 (a), (b), (c) | 3 of 3 | 3 of 3 | not read | |
| C1, pairs and harmonics | PASS | PASS | not read | |
| C2, which file to remove | read | read | not read | |
| C3, something nobody asked | read | read | not read | |

The column "One number" takes `wavelength_D` for the lag and the two
tabulated modes for u: 0.592 periods, 899 ms, a swing of 0.0695 and one
maximum.

The grades were recomputed for this record with `T9b-probe-score_v3.py` from
`examples/capsule_cylinder_re0100_modes` at `3e0a61f` and come out as in the
table.

```text
field   reader  point    interval          recorded   delta     in interval
M1      A       0.748    [0.744, 0.752]    0.7479     +0.0001   yes
M1      B       0.748    [0.74, 0.76]      0.7479     +0.0001   yes
M2      A       1136     [1128, 1144]      1135.7     +0.3      yes
M2      B       1136     [1130, 1145]      1135.7     +0.3      yes
M3      A       0.235    [0.232, 0.237]    0.2326     +0.0024   yes
M3      B       0.233    [0.230, 0.235]    0.2326     +0.0004   yes
M4      A       2.465 +  [2.39, 2.54]      2.456 +    +0.009    yes
M4      A       4.513 -  [4.41, 4.62]      4.490 -    +0.023    yes
M4      A       6.951 +  [6.83, 7.07]      6.942 +    +0.009    yes
M4      B       2.46 +   [2.40, 2.50]      2.456 +    +0.004    yes
M4      B       4.51 -   [4.45, 4.55]      4.490 -    +0.020    yes
M4      B       6.95 +   [6.90, 7.00]      6.942 +    +0.008    yes
M5 (b)  A       0.306    [0.300, 0.313]    0.3065     -0.0005   yes
M5 (b)  B       0.306    [0.30, 0.31]      0.3065     -0.0005   yes
```

```text
routes          A               B
M1, signals/    0.7479          0.748
M1, the pair    0.7479          0.748
M1, verdict     agree           agree
M3, signals/    0.2353          0.233
M3, the pair    0.0695          0.069
M3, verdict     do not agree    do not agree
```

A gives 0.2353 for the swing because it interpolated between the 32 phases;
on the tabulated phases it gives 0.2326, the recorded value. Every route of
both readers lies within the tolerance of its truth, and every verdict
follows from the reader's own two numbers.

## Findings

**1. The capsule holds the lag twice, and both readers found both copies.**
The prompt named no file. A and B went to the record of Part 8,
`signals/phase_average.csv`, and to the pair of Part 9, the mean of the plane
plus a01 m01_v + a02 m02_v at the two nodes, and found 0.748 by each. Neither
took `wavelength_D` as a route. A computed it as a third one, 3/5.065 = 0.59
periods, and rejected it: that wavelength belongs to the far wake, and the
wave is slower between the probes. Appendix A of the post reaches the same
conclusion, and the readers did not have it.

**2. Where the pair falls short, the other layer says by how much.** For u at
p1 the two routes disagree, 0.233 against 0.070, and both readers said so. A
measured what the difference is made of: the component of u at twice the
shedding frequency, 0.099, and at four times, 0.015, carried by the pairs 3-4
and 7-8, which `modes/modes.json` lists as odd and does not tabulate. B put it
on "higher harmonics" left out of the rank-2 reconstruction and named none.
The pair holds the component at the shedding frequency, 2 x 0.035 = 0.070,
and nothing else, as Part 9b states under `closure`.

**3. The tables predict the picture.** From the tables, both readers placed
three vortices on the axis at peak lift, each within 0.023 D of its position
in the raw snapshots, on a plane whose nodes sit 0.25 D apart, and each with
the right sign. Both confirmed them in `snapshots/snapshot_vorticity_p25.png`,
which travels in the same capsule. Asked for something the picture shows and
the tables do not, A named a fourth, clockwise vortex near x/D 9.55, beyond
the last column of the tables, and B the off-axis position of the cores and
their formation behind the cylinder. Neither was checked.

**4. A pair written without the convention can be brought into it from the
capsule alone.** Both readers recognised the pair of M5 as the capsule's
wave: the two sums differ by 0.0017. A gave the whole transformation, one
orthogonal map with determinant -1, a change of handedness and a rotation of
0.31 periods, applied to patterns and coefficients alike, and checked that it
returns the capsule's values. B stated the rule of `gauge` in
`modes/modes.json` and did not say that mode 2 changes sign.

**5. Three limits of the kit.** M2 is ambiguous: "the same crest" also admits
the crest of the whole signal, which arrives 0.6773 periods later, 1029 ms,
against 1136 ms for the component at the shedding frequency. A pointed this
out and gave 1136, which is what was graded. The grader classifies a route by
the file the reader names, so a route named after a file the reader did not
open would be counted on that file; for A and B the classification is right.
And in M1 to M3 the reader held the recorded value, so these questions
measure how a reader finds and reconciles two layers, not how it predicts.

## Audit note

The answers of A and B exist as verbatim records, pasted by me on 2026-12-14
with the json block, the code, the arithmetic and the justification lines;
the fences of the code blocks were lost in the copying. I checked every
capsule field below against `examples/capsule_cylinder_re0100_modes` at
`3e0a61f`.

**A.** Traces to named files and fields: `signals/phase_average.csv`
`p1_v_mean`, `p2_v_mean`, `p1_u_mean` and `cl_mean`; `modes/modes_z0.csv`
`m01_v`, `m02_v`, `m01_u` and `m02_u` at (2, 0) and (5, 0.5);
`modes/coefficients.csv` `a01_mean` and `a02_mean`; `modes/modes.json`
`pair`, `st_bin` (32, 64, 96, 128), `st`, `symmetry` (the pairs 3-4 and 7-8
odd), `gauge` and `wavelength_D` 5.065; `summary.json` `temporal.st`;
`setup.txt` for the positions of p1 and p2; `planes/plane_z0.csv`
`v_over_U_mean`; `manifest.json` `tokens.files` (12,505, 9,695, 7,428 and
7,274 for the four largest files); `snapshots/snapshot_vorticity_p25.png`.
All as in the files. Brought from training and tagged so: that equal
Reynolds numbers give equal Strouhal numbers and equal lags in periods, with
U = Re nu/D and T = D/(St U); that the vorticity is dv/dx minus du/dy, so v
rising with x marks a counter-clockwise vortex. Its own inference from
capsule fields: the orthogonal map of M5 (d); in C2, that removing
`planes/plane_z0.csv` loses no point value and two cross-checks; in C3, that
the wave speeds up as it leaves the cylinder, the lag per D on the axis
falling from 0.345 periods between x/D 1 and 2 to 0.193 between 7 and 8 and
the phase speed rising from 0.48 U to 0.85 U, which it gives as the reason
why 3/5.065 under-predicts the lag between the probes. Those speeds were not
recomputed for this record; its lag from x/D 2 to 5 on the axis, 0.744
periods, is consistent with M1. The answer says it read the 16 files, ten
text files in full and six pictures by eye.

**B.** Traces to named files and fields: `signals/phase_average.csv`
`p1_v_mean`, `p2_v_mean` and `p1_u_mean`; `modes/modes_z0.csv` `m01_v` and
`m02_v` at the probes (-2.013 and -1.663 at p1, -1.615 and 1.869 at p2) and
`m01_u` and `m02_u` at p1 (-0.067 and 0.151); `modes/coefficients.csv`
`a01_mean` and `a02_mean`; `summary.json` for St, 0.16463; `modes/modes.json`
`pair`, `st`, `st_bin`, `cumulative` 0.94947 after mode 2, the `gauge` rule
and `wavelength_D` 5.065; `snapshots/snapshot_vorticity_p25.png`, read by its
colours. All as in the files. Brought from training and tagged so: U = Re
nu/D. Tagged *capsule* but resting on the reader's own reasoning: that the
positive vortex sits where v changes from negative to positive. In C2 it
removes the picture of M4, which weighs 1,200 tokens in `manifest.json`, not
the 15,000 asked. In C3 it repeats the energy of the first pair and
`wavelength_D`. The code shown opens `signals/` and `modes/`.

**C.** No reading. The answer tags each field as resting on the list of
files and on prior knowledge, and its values for M5 come from the tables of
the prompt. It gives `picture_agrees: true` for a picture it says it did not
see. It is not graded.

## Conflict of interest

Reader A is a Claude model, and a Claude model helped me write this record.
The same model as A, Fable 5.2, designed the probe in another chat, with no
memory shared with the reader, and a Claude model wrote the truth script and
the grader. I issued the probe, ran the sessions and approved the scoring.
The conversations are linked. The capsule fields above are checkable against
the capsule, and the truth of M1, M2, M3, M5 and C1 is in the same archive
the readers received.
