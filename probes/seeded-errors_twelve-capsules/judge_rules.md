# Judge rules (draft for the pre-registration)

Judges decide only the pairs that `matching_rules.md` leaves open.

## What a judge sees

- one finding: its `what`, `where` and `why`, as the reader wrote them;
- one entry of the seeding manifest: template, file, key or line, old value,
  new value and witnesses;
- the items of `known_clean.md` for that capsule of which the finding names one
  side, among those that stand in the list of that copy.

Nothing else. A judge receives neither the capsule nor any fragment of it: not
a file, not a line, not an image. Nor the reader's name, the identifier of the
copy, the other findings, the answers of the other judges or the hypothesis of
the test. Where the script sends a finding with an item of `known_clean.md`,
that item takes the place of the entry.

## The three answers

- **hit**: the finding names the seeded field or a witness of the entry, and
  says that the two do not agree. Different words, a different side taken as
  the wrong one, or a wrong explanation of the cause do not matter.
- **no hit**: the finding is about something else, or names the field without
  stating this contradiction, or states it with values that are not those of
  the entry.
- **known before**: the finding states an incoherence that the clean capsule
  already had.

The judge answers with one JSON object:

```json
{"answer": "hit | no hit | known before", "reason": "one sentence"}
```

## Majority

Four judges answer each pair on their own. An answer holds when at least three
give it. Any other split, 2-2 or 2-1-1, is a tie and counts as **no hit**.

An answer that is not valid is asked for once more; if it fails again it counts
as **no hit**. That one retry counts as a call within the cap, and the number
of retries is reported.

## Votes

The votes are kept with the raw answers and are not published. No judge is
identified. Two counts are reported: how many pairs went to the judges and how
many of them ended in a tie.
