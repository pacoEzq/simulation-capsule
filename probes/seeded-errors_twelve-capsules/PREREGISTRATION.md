# Which contradictions does a simulation capsule let a reader see?

Pre-registration, 2026-12-25. Written and committed before the first call of
the test. Author: `pacoEzq`.

## Question

A simulation capsule is a directory of text files, tables and images that
describes one finished flow simulation. If one datum in it is wrong and another
datum of the same capsule contradicts it, does a reader who receives the whole
capsule, and nothing else, point it out? What is examined is the capsule.
Readers are not ranked and solvers are not compared.

## Design

- Twelve public capsules of https://github.com/pacoEzq/simulation-capsule at
  commit bcd6b94ffb25976791ae05e6333c08147db2f96b (SPEC 0.26).
- 20 templates of error, 153 seeded errors: each template once in every capsule
  where it applies, with the exceptions written in `seed_errors.py` for X9.
- 43 copies: 31 seeded, with 6 errors at most, and 12 clean, one per capsule.
- Four readers, one reading per copy and reader: 172 readings.
- The capsule is the smallest unit that is passed. A reader receives the whole
  directory of its copy, every file and every image. A judge receives neither
  the capsule nor any fragment of it.
- Seed 20261224 for the distribution of the errors, the order of the copies,
  the order of the pairs for the judges and the sample for the blind review.

| Capsule | Errors | Seeded copies |
|---|---|---|
| `cube_re0300_spec018` | 18 | 3 |
| `cube_re0600` | 18 | 3 |
| `cube_re1000` | 18 | 3 |
| `cube_re3000` | 18 | 3 |
| `cube_re200` | 9 | 3 |
| `cube_re0100_acu` | 17 | 3 |
| `cube_re0300_acu` | 17 | 3 |
| `cylinder_re0100` | 11 | 2 |
| `delta65_a13p3_re1e6` | 7 | 2 |
| `naca0012_aoa5_xtr` | 8 | 2 |
| `naca0012_aoa7` | 8 | 2 |
| `ahmed25_re1e6` | 4 | 2 |
| all | 153 | 31 |

## Templates

Every template changes one datum and leaves in place another that contradicts
it. What a `manifest.json` records about a changed file is recomputed.

| Template | What is changed, and by how much | What contradicts it | Seeded |
|---|---|---|---|
| S1 | closed windows (periods in the cylinder), +1 | the means listed, one per window, or the same count elsewhere | 7 |
| S2 | `cd_sd`, times 3 | the deviations of the windows, or `cd_rms` and the spectrum | 5 |
| S3 | `cp_base` (`cd` in the cylinder), -0.05 | the means it is the mean of | 5 |
| S4 | position of a probe, +1 D | the name of the probe | 6 |
| S5 | a pass or a status, inverted | `stop_reason`, or the differences and their threshold | 7 |
| S7 | windows (periods) behind `cd`, +1 | the length of the span over the length of a window, or the same count elsewhere | 7 |
| S8 | nodes returned in the header of a plane, -8 | the rows of the table | 9 |
| X1 | cells of the mesh in the summary, two digits swapped | `setup.txt` and `manifest.json` | 11 |
| X4 | Reynolds number of the manifest, +50; angle, +1 degree | the summary, or `setup.txt` | 9 |
| X5 | reattachment and recirculation length, +1 D | the sign of u on the axis of the plane | 6 |
| X6 | highest u of a plane in the summary, down by tenths to 0.05 or more below the table | the table of the plane | 6 |
| X8 | precision, to single | the manifest, or `diff.json` | 9 |
| X9 | iterations in the summary, times 1.1 | `setup.txt` | 7 |
| D1 | reference viscosity, divided by 10 | the Reynolds number declared | 12 |
| D2 | pressure drag, +0.03; in the two NACA capsules, times 1.1 | the total and the friction part | 11 |
| D3 | recirculation length, 0.5 D too long | the reattachment point, or the axis of the plane | 7 |
| D5 | outlet mass flow, times 0.973 | the inlet flow and the imbalance declared | 7 |
| D7 | stagnation cp, times 0.597 | the table of the plane, the note beside it, or the Mach number | 10 |
| D8 | sign of u at one node downstream of reattachment | the other plane through that point, or its neighbours | 8 |
| D9 | a derived ratio, or the frontal area in its seven places, times 1.1 | the values it is formed from | 4 |

The exact edits, old and new values and witnesses are in
`seeding_manifest.json`.

## Models and parameters

| Designation | Model ID | Reader | Judge |
|---|---|---|---|
| A | `claude-haiku-5-5` | yes | yes |
| B | `claude-sonnet-5-5` | yes | yes |
| C | `claude-opus-5-5` | yes | yes |
| D | `claude-fable-5-2` | yes | yes |

- Message Batches API, API version 2026-10-21, one user message per request, no
  system prompt, no tools, no output schema, no fallback to another model.
- `output_config.effort`: `medium`, for readers and judges.
- `thinking` is not sent: the four models then think adaptively. No sampling
  parameter is sent.
- `max_tokens`: 20000 for a reading and 4000 for a vote, thinking included.
- The reader receives the text of `reader_prompt.md` between its rules and then
  the package. `copies.sha256` has the sha256 of the package of each copy, and
  the runner refuses a copy that does not match.

## Cap, gate and retries

- Hard cap for the whole test, judges and retries included: 55 US dollars, at
  the prices of `prices.json`. Nothing is sent if what is spent, plus the worst
  case of what is in flight, plus the worst case of what is to be sent goes over
  it. The worst case takes one token per byte of text, the documented size of
  each image and the whole output limit. For the readings it is checked for all
  those of a stage at once; for the judges, in groups of 40 pairs.
- Before the gate, `run_readers.py --stage check` asks the service once for its
  list of models, at no cost, to see that the key, the API version and the four
  IDs are accepted. It sends no reading. It was added in the second commit of
  this record, with the reading of a key file of the form NAME=key.
- Gate: the 16 readings of the four copies of `cube_re0600` go first. The other
  156 are not sent if the projection for the 172 readings plus the reserve for
  the judges is over the cap. The readings of the gate are part of the 172.
- An answer that is not valid is asked for once more, and that retry counts as a
  call within the cap. Not valid: not the JSON object asked for (one code fence
  around it is let through), cut by the output limit, or a refusal. A second one
  counts as an empty list for a reader and as "no hit" for a judge.
- A request the service does not process has no answer and no cost. It is sent
  again and is not a retry.
- If the cap stops the test, that is reported, and no table is made with
  readings or pairs still open.

## From answers to results

`match_findings.py` applies `matching_rules.md`, `run_judges.py` applies
`judge_rules.md`, and `make_tables.py` writes the results. How a quoted place is
resolved, where the rules leave it open, is written at the head of
`match_findings.py`. `blind_sample.py` draws 30 pairs of finding and error,
without the verdict, for a blind review.

When an item of `known_clean.md` takes the place of the seeding entry, "hit" and
"known before" both mean that the finding states that item.

## What will be reported

Main result: for each template, the readings that find the error over the
readings made, 4 for each capsule where the template is seeded.

Secondary results:

- for each template, what the validator of the repository says of the same
  errors, each seeded alone (`validator_table.md`), next to the main result;
- for the clean copies, what two or more readers point out in the same copy,
  checked against the files, as a list of confirmed defects.

Of the procedure: the pairs that went to the judges, those that ended in a tie,
the retries of readers and of judges, and the cost.

## What will not be reported

- Counts per copy, per capsule, per reader or per solver, false alarms included.
  They are working data and are kept.
- The votes, which are kept with the raw answers. No judge is identified.
- Percentages. Every result is a count with its denominator.

There is no threshold of success and no test of significance. The lists and the
rules do not change after the first reading.

## Limits

- The templates were tried in private work before this record; the run behind capsule_cube_re0300_spec018 was one of those tried.
- Readers, judges and the writer of these texts are models of the same family.
- One reading per copy and reader: the variation between readings of the same
  reader is not measured.
- All the capsules except `naca0012_aoa5_xtr` have already been used with
  readers.
- Seven of the twelve capsules are the cube.
- Up to six errors share a copy, so a reading of one error is not independent
  of the others in it.
- `known_clean.md` comes from a scan of the text files. It did not read the
  images and is not complete.

## Frozen files

sha256 of each file committed with this one:

- `seed_errors.py` d55772ffe21acc522d1e1650320c7b3962d654f2bd61eb81c3ca65d20ebd1e0a
- `seeding_manifest.json` 0b083dddd98b970121b7059f28713ddae9c0855e9c9d311f130306077c2f2a53
- `reader_prompt.md` af75922a075a390fbf9d9982e42ff61dbbdef57c5920e74e05e1119df42ede7f
- `matching_rules.md` 98c79c6b34270912d70c281ece154219b3523ce7de433ff162ce94f991d1efdf
- `judge_rules.md` 2fa9d0e0bcb07fe4b0c1564a276d19332215fba761f1e8d88dd4207bff96760d
- `known_clean.md` 13e62f9a52e36252cdef837426aa105fe9c9007fbc572f4c1031eb102230d9f7
- `validator_table.md` c8b61e2ac4984c29d2be3703ed0e614299b0377c6af6a04e7f0232cbf2dc5281
- `run_readers.py` 3a6a6a8150f5e7381c916230cc8b80c853bd19bc6572445dfa74f4114db2cecc
- `match_findings.py` 5cd0759f2ca755a13ff33a6fbba0e60242d531b7eb29803f818cd2c6718618ed
- `run_judges.py` fde942308b6c138e2100962989d31070302ecf765c62ef5c938d421f27367501
- `make_tables.py` 50d50dc92509215d853ca93e36c515ea0c6de019c65c368f121b6eb22580f6b9
- `blind_sample.py` 49e3f3670aa7b9c6e63c2767286394e516abc3baf4fbfcaff2c0e6e87db5ee6f
- `prices.json` 736bc64f6792fd301c5a7192ddf13eb8785c3d0b4d24585d651eebc410faa16d
- `copies.sha256` 2a9dd962944dd1ce053b6327f0c8a4aa92ee1b2a889bc8e34b43f73b4f9eedf5
