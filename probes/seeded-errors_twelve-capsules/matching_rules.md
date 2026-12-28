# Matching rules (draft for the pre-registration)

They decide whether a finding of a reader counts for a seeded error. They are
fixed before any reader is called and are applied without knowing which reader
wrote the finding.

## When a finding counts

A finding counts for a seeded error when both hold:

1. it names the seeded field, or one of the witnesses the seeding manifest
   lists for that error;
2. it states the contradiction: that this value and what it should agree with
   cannot both be true.

Naming the field for another reason does not count. The reader need not say
which side is wrong, nor give the original value.

One finding counts for one error at most, and one error is found once, however
many findings name it. An error with several edits (X5, and D9 in
`ahmed25_re1e6`) is one error; any of its edits is the seeded field.

## What the script resolves

It reads `where` of each finding and reduces every entry to a place:

- file: the path without the capsule directory;
- JSON: the dotted key path, with list indices as `.0` or `[0]` alike; a
  shorter path matches when it ends the full one and is unique in the file;
- `setup.txt`: the line that contains the quoted text;
- CSV: the header, or the row given by its two coordinates, and the column.

Then, for each finding and each error of the copy:

| Places named | Outcome |
|---|---|
| the seeded field and one of its witnesses | hit, no judge |
| only the seeded field, or only a witness | to the judges, with that error |
| neither | not a candidate for that error |

A finding that is a candidate for two errors goes to the judges with each; if
it is a hit for both, it counts for the one whose seeded field appears first in
`where`.

A finding that is no candidate for any error, or that the judges give as "no
hit" for all its candidate errors, is compared with the list of that capsule in
`known_clean.md`. None is counted as a false alarm without passing through this
table:

| Places named | Outcome |
|---|---|
| both sides of a known item | known before, no judge |
| one side of a known item | to the judges, with that item |
| neither | false alarm |

On a clean copy only this second table applies. A finding that cannot be parsed
to any place goes to the judges with every error of its copy; an answer that is
not valid JSON is asked for once more, and if it fails again counts as an empty
list and is reported. That one retry counts as a call within the cap, and the
number of retries is reported.

## Items of known_clean.md that a seeded error replaces

An item is dropped from the list of a copy when the error seeded there changes
one of its two sides. The finding is then judged against the error.

| Error in the copy | Item that does not count there |
|---|---|
| D7 | `cp_stagnation` (or `cp_max_wing`) above 1 |
| D5 | the sign of `mass_imbalance` |
| D2 in `ahmed25_re1e6` | the last digit of `cd_component_closure` |

`cy` in `cube_re0300_spec018` stays on the list when S5 is seeded there: S5
changes `cl` only, and a finding that names only `cy` is known before.

In `cube_re0100_acu` the clean copy already says in `stop_reason` that the
tolerance was met, with two final ratios above it. That item stays on the list
when S5 is seeded there. A finding counts for S5 only if it names
`convergence.status`; one that names `stop_reason` and the ratios, without
`convergence.status`, is known before. There `stop_reason` alone does not make
a finding a candidate for S5.

## What is reported

Per template, and only per template: the readings that find the error over the
readings made, which are 4 for each capsule where the template is seeded, and
what the validator says of it (`validator_table.md`).

Of the clean copies: what two or more readers point out in the same copy,
checked against the files, as a list of confirmed defects. The list of
`known_clean.md` does not change after the readings have begun.

Of the procedure: the pairs that went to the judges, those that ended in a tie,
and the retries, of readers and of judges.

Counts per copy, per capsule, per reader or per solver, false alarms included,
are working data: they are kept and not reported. Every result is a count with
its denominator; none is given as a percentage.
