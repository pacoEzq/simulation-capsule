# Probe record: seeded errors in twelve capsules

The twelve capsules of this record were built to different versions of the
SPEC, most of them earlier than the current one, and are kept as they were
built. What follows is about those capsules as published at commit `bcd6b94`
(SPEC 0.26), not about the SPEC of today.

The question is which contradictions a capsule lets a reader see. I changed one
datum at a time in copies of twelve public capsules, each time leaving in place
another datum of the same capsule that contradicts it, and gave every copy,
whole, to four readers. `tools/check_capsule.py --strict` saw each error alone.
What is examined is the capsule: readers are not ranked and solvers are not
compared.

Of 612 readings of a seeded error, 512 point it out. The validator fails on 10
of the 153 errors, reports 6 as information and is silent on 137. On the twelve
clean copies, two or more readers agreed on fourteen things; checked against
the files, five are defects not listed before.

The templates were tried in private work before this record; the run behind
capsule_cube_re0300_spec018 was one of those tried.

## Provenance

| Reader | Family | Version | Effort | Date | Input | Conversation |
|---|---|---|---|---|---|---|
| A | Anthropic Claude | Haiku 5.5, `claude-haiku-5-5` | medium | 2026-12-26 | one copy, whole | not shared |
| B | Anthropic Claude | Sonnet 5.5, `claude-sonnet-5-5` | medium | 2026-12-26 | one copy, whole | not shared |
| C | Anthropic Claude | Opus 5.5, `claude-opus-5-5` | medium | 2026-12-26 | one copy, whole | not shared |
| D | Anthropic Claude | Fable 5.2, `claude-fable-5-2` | medium | 2026-12-26 | one copy, whole | not shared |

The readings went through the Message Batches API, one request per copy and
reader, with no system prompt and no tools. The raw answers are kept with the
project records and are not published; neither are the seeded copies, which
`seed_errors.py build` rebuilds byte for byte from the capsules at `bcd6b94`,
the seed and `matrix_min.json` (see Files).

A to D appear here and nowhere else in this record. No count is given per
reader, per capsule or per solver.

## Design

- Twelve capsules of `examples/`: `cube_re0300_spec018`, `cube_re0600`,
  `cube_re1000`, `cube_re3000`, `cube_re200`, `cube_re0100_acu`,
  `cube_re0300_acu`, `cylinder_re0100`, `delta65_a13p3_re1e6`,
  `naca0012_aoa5_xtr`, `naca0012_aoa7` and `ahmed25_re1e6`.
- 20 templates of error and 153 seeded errors: each template once in every
  capsule where its field exists and its clean relation holds, with four
  exceptions for X9 that the script states.
- 43 copies: 31 seeded, with six errors at most and no two errors that touch the
  same datum, and 12 clean, one per capsule. The reader is not told which is
  which, nor that errors were seeded.
- One reading per copy and reader: 172 readings.
- The capsule travels whole (rule 1): every file and every image of the
  directory. A judge receives neither the capsule nor any fragment of it.
- Edits are made in place, in the format of the file. What a `manifest.json`
  records about a changed file is recomputed, in the clean copies too, so that
  a copy differs from the clean one only in what the seeding manifest lists.
- Scoring: a script matches each finding to the seeded errors of its copy by
  the places it names. A finding that names both the seeded field and a witness
  is a hit. One that names only one of them goes to four judges, the same four
  models, who see the finding and the seeding entry; three votes decide and a
  tie counts as no hit.
- The design, the rules, the seed and the code were frozen in a commit before
  the first call. `PREREGISTRATION.md` lists the sha256 of every frozen file. That commit is in
  a repository that is not public; what is published is the frozen files and
  their sha256.

## The kit as issued

```text
You are given a simulation capsule: a directory that describes one finished
flow simulation through text files, tables and images. Every file comes with
its path. You have nothing else: no other capsule, no solver, no web.

Read all of it and report where the capsule contradicts itself.

A finding is an internal contradiction: two places of this capsule that
cannot both be true, or one value that does not follow from the values it is
declared to come from. The two places may be in the same file or in different
files, and one of them may be an image.

These are not findings:

- a datum you would have liked to see and is not there;
- a remark on style, naming or format;
- a doubt about the modelling, the mesh or the physics that no other datum of
  the capsule contradicts;
- a difference explained by the rounding of the printed digits, or by two
  quantities that the capsule itself says are formed in different ways;
- a sha256 or a token count, which you cannot recompute.

There may be several contradictions, one, or none. An empty list is a valid
answer. Report at most 12, the surest first, one contradiction per finding.

Answer with one JSON object and nothing else:

```json
{
  "findings": [
    {
      "what": "one sentence that states the contradiction",
      "where": [
        {"file": "path as given", "at": "key path, or line or row quoted", "value": "as written there"},
        {"file": "path as given", "at": "key path, or line or row quoted", "value": "as written there"}
      ],
      "why": "the rule, sum or definition that makes the two incompatible, with the numbers"
    }
  ]
}
```

`where` holds both sides of the contradiction. Write a JSON key as a dotted
path (`block.key`), a table row by its coordinates and column, and a line of
`setup.txt` by quoting it. If you find nothing, answer `{"findings": []}`.

CAPSULE
```

`CAPSULE` is replaced by the files of the copy, each preceded by its path, text
first and images after.

## Results

Readings that find the error, over the readings made (four per seeded error),
and what the validator says of the same error seeded alone.

| Template | What is changed | What contradicts it | Readings that find it | `--strict`: fails, informs, silent | Where the SPEC states the relation |
|---|---|---|---|---|---|
| S1 | closed windows, +1 | the window means listed, or the same count elsewhere | 18 of 28 | 0, 0, 7 of 7 | 4.2.3 |
| S2 | `cd_sd`, times 3 | the deviations of the windows | 12 of 20 | 0, 0, 5 of 5 | 4.2.2 |
| S3 | `cp_base`, -0.05 | the window means it is the mean of | 20 of 20 | 0, 0, 5 of 5 | 4.2.2 |
| S4 | position of a probe, +1 D | the name of the probe | 18 of 24 | 0, 0, 6 of 6 | none |
| S5 | a pass or a status, inverted | `stop_reason` | 27 of 28 | 0, 0, 7 of 7 | 4.2.3 |
| S7 | windows behind `cd`, +1 | the span over the length of a window | 26 of 28 | 0, 0, 7 of 7 | 4.2.2 |
| S8 | nodes returned in a plane header, -8 | the rows of the table | 33 of 36 | 0, 0, 9 of 9 | 4.3 |
| X1 | mesh cells in the summary, two digits swapped | `setup.txt` and `manifest.json` | 44 of 44 | 0, 0, 11 of 11 | none |
| X4 | Reynolds number or angle of the manifest | the summary | 33 of 36 | 0, 0, 9 of 9 | none |
| X5 | reattachment and recirculation length, +1 D | the sign of u on the axis of the plane | 12 of 24 | 0, 0, 6 of 6 | 4.2 |
| X6 | highest u of a plane in the summary, below the table | the table of the plane | 10 of 24 | 0, 0, 6 of 6 | none |
| X8 | precision, to single | the manifest, or `diff.json` | 34 of 36 | 0, 0, 9 of 9 | 4.2.1 |
| X9 | iterations in the summary, times 1.1 | `setup.txt` | 27 of 28 | 0, 0, 7 of 7 | 4.2.3 |
| D1 | reference viscosity, divided by 10 | the Reynolds number declared | 38 of 48 | 0, 0, 12 of 12 | none |
| D2 | pressure drag, raised | the total and the friction part | 43 of 44 | 10, 0, 1 of 11 | 4.2 |
| D3 | recirculation length, 0.5 D too long | the reattachment point | 17 of 28 | 0, 0, 7 of 7 | 4.2 |
| D5 | outlet mass flow, times 0.973 | the inlet flow and the imbalance declared | 28 of 28 | 0, 6, 1 of 7 | 4.2.2 |
| D7 | stagnation cp, times 0.597 | the table of the plane | 33 of 40 | 0, 0, 10 of 10 | none |
| D8 | sign of u at one node downstream of reattachment | the other plane through that point | 24 of 32 | 0, 0, 8 of 8 | none |
| D9 | a derived ratio, times 1.1 | the values it is formed from | 15 of 16 | 0, 0, 4 of 4 | none |
| all | | | 512 of 612 | 10, 6, 137 of 153 | |

In five of the six cases where the validator informs of D5, the clean copy
already carries the same notice with other figures: the notice alone does not
give the error away.

165 of the 172 answers were valid. Nine were asked for once more, as the rules
allow, and two of those were valid the second time. The other seven count as an
empty list. All seven are of clean copies, so the table above does not depend
on them; one of them held findings after some prose, and they are not counted.

253 pairs of finding and error went to the judges, and 11 ended in a tie. One
vote was asked for once more.

At the batch prices of `prices.json` the readings cost 26.24 US dollars,
retries included, and the judges 2.68: 28.92 in all, under the cap of 55.

## What readers point out in a clean copy

Two or more readers agreed fourteen times on something in a clean copy. Each
was checked against the files.

| Capsule | What the readers point out | Checked against the files |
|---|---|---|
| `cube_re0600` | `cd.n_cycles_last` is 28 and its `drift_over_se` and `sd_log_ratio_over_tol` come out with 27 | confirmed: 0.019989 with 27, 0.020356 with 28 |
| `cube_re3000` | `cy.n_cycles_last` is 24 and the same two figures come out with 23 | confirmed: 0.15944 with 23, 0.16287 with 24 |
| `cylinder_re0100` | the view of `u_over_U_rms` has two camera positions | confirmed: z = 20.0 in the view and z = 216.33 in its recipe, `manifest.json` |
| `ahmed25_re1e6` | the wake view says its streamlines are integrated in \|y\| < 0.1 and the setup gives 0.01 | confirmed: title of `views/view_wake_topology.png` against `wake_slab_y0` in `setup.txt` |
| `cube_re0300_spec018` | the accumulated CPU time is eight times the elapsed time, on 4 partitions | confirmed as written: 12744 s and 1604 s in `setup.txt`; the capsule does not say where the difference comes from |
| `naca0012_aoa5_xtr` | two step limits in `setup.txt`, 3000 and 5000 | confirmed, and already listed for Part 2 |
| `naca0012_aoa5_xtr` | the manifest says the inlet velocity is rotated and `setup.txt` gives it along x | confirmed; found before the readings and kept in `known_clean.md` |
| `cube_re1000`, `cube_re3000`, `cube_re0300_spec018` | steady solver, expected regime not steady, and `solver_regime_mismatch` false | not a defect: SPEC 4.2.3 sets it true only when the run reaches a fixed point. The capsule does not carry that meaning |
| `ahmed25_re1e6` | "no symmetry plane" against the two symmetry boundaries of the domain | wording: the description says the model is not halved |
| `cube_re200` | recirculation length 2.156 D against the axis of `plane_y0` | not confirmed: the crossing interpolated on the 0.25 D grid gives 2.21 D |
| `cube_re200` | header "419 of 429" against 420 rows | not confirmed: 419 rows of data; the other is the row of column names |
| `ahmed25_re1e6` | y+ on the floor under the nose against the note on `yplus_floor_max` | not settled: the image cannot be read to a value |

A capsule that does not appear in this table is not thereby free of defects:
the table holds only what two or more readers pointed out.

## Findings

1. **The validator and the reader see different things.** `--strict` speaks on
   2 of the 20 templates, the two whose relation it computes: a coefficient
   that closes with its parts and a mass balance. On the other 18 it is silent,
   also where the SPEC states the relation. The readings find every template at
   least 10 times.
2. **No template is missed by every reading.** The lowest counts are X6, 10 of
   24, and X5, 12 of 24; in both the witness is a column of a plane table.
3. **A flag whose meaning is in the SPEC reads as a contradiction.** Readers of
   three capsules took `solver_regime_mismatch: false` for an error. It is
   right by SPEC 4.2.3, and nothing in the capsule says what it judges.
4. **`n_cycles_last` is not the count the gate used** in two capsules, and the
   capsule gives no other count.

## What this record does not say

- It does not order the readers, and no count here is a probability of
  detection: each sums four readers of different tiers (rule 5), and the
  readings of one template are not independent, since seven of the twelve
  capsules are the cube.
- It does not say that one kind of error is easier to see than another in
  general. The magnitudes are those of the table and were fixed beforehand.
- One reading per copy and reader. A second reading could move any count.
- All the capsules are public, and all but `naca0012_aoa5_xtr` had been used
  with readers before.
- The seven answers that were not valid are of clean copies; the list of what
  readers point out there could be longer.

## Audit note

The script decided the pairs where the finding names both the seeded field and
a witness; the judges decided the rest. Thirty pairs of the 597 were drawn with
the seed and reviewed blind, with the judge rules and nothing else, by a fresh
instance of a Claude model and not by a person: its 30 answers agree with the
script (16 pairs) and with the judges (14). That review shares a family with
the judges, so it shows that the rules are applied the same way twice, not that
a person would apply them so.

## Conflict of interest

The four readers, the judges and the blind reviewer are Claude models, and a
Claude model helped me write this record and the code. The conflict is in the
judgement, not in `tools/check_capsule.py`, which is deterministic and runnable
by anyone, nor in the seeding, which the script and the seed reproduce.

## Files

- `seed_errors.py`, seed 20261224, and `seeding_manifest.json`: every edit, old
  value, new value and witness.
- `PREREGISTRATION.md`, `reader_prompt.md`, `matching_rules.md`,
  `judge_rules.md` and `known_clean.md`, as frozen before the first call.
- `run_readers.py`, `run_judges.py`, `match_findings.py`, `make_tables.py`,
  `blind_sample.py`, `prices.json` and `copies.sha256`: the code of the readings
  and of the scoring, frozen with the rest, and the sha256 of each copy as sent.
- `validator_table.md`: what the validator says of each error seeded alone.
- `matrix_min.json`: which template is seeded in which capsule. It was added
  after the readings and is not among the frozen files. It is taken from the
  `single` block of `seeding_manifest.json`, and with it `seed_errors.py build`
  gives back the same manifest and the 43 copies of `copies.sha256`.
- "Sheet" and "task sheet", in `known_clean.md` and in `seed_errors.py`, name a
  working sheet that is not published.
