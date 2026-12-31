# capsule_ahmed25_re1e6_cleared

Files: [`capsule_ahmed25_re1e6_cleared/`](capsule_ahmed25_re1e6_cleared/)

[`capsule_ahmed25_re1e6_audited`](capsule_ahmed25_re1e6_audited.md) after a
person decided on each of its 12 findings: 7 removed, 5 accepted with a reason,
and the clearance signed.

Built for **Part 10b of the series**, which takes the audit of Part 10a to a
capsule that can leave.

## Contents

```
capsule_ahmed25_re1e6_cleared/
├── setup.txt         five values replaced by <removed>
├── summary.json      one sentence rewritten by hand
├── views/            one image without its tIME chunk, five untouched
└── disclosure.json   12 findings, none open, the clearance signed
```

`disclosure.json` says `"cleared": true`, `"cleared_for": "public"`,
`"cleared_by": "pacoEzq"` and `"cleared_on": "2026-12-27"`.

## What was removed

| File | Removed | How |
|------|---------|-----|
| `setup.txt` | the date of line 7 and the four session keys `File size`, `Number of Partitions`, `Number of Restored Partitions` and `MPI Version` | `sanitize` writes `<removed>` in place of each value and keeps the line |
| `summary.json` | the computing environment named in `run_provenance` | the sentence was rewritten by hand; no tool rewrites prose |
| `views/view_limit_cycle_diff.png` | the `tIME` chunk | `sanitize` drops the chunks that describe the making of the file; the pixels are the same |

Nothing else changed. Five of the six images, and every number in `summary.json`,
are the bytes of the audited capsule.

## What was accepted, and why

| Finding | Reason recorded |
|---------|-----------------|
| `setup.txt`: 46 values with units | values follow from unit references and state no physical operating point |
| `setup.txt`: 28 object names given by the author | names describe a public reference case; none is internal |
| `summary.json`: the geometry block states 6 proportions of the body | public reference geometry: the Ahmed body |
| `summary.json`: the reference block carries 4 dimensional values | unit reference values; the case was run nondimensional |
| `views/`: 6 images show the body or its section | public reference geometry: the Ahmed body |

An accepted finding stays in the capsule and in the record, with the reason next
to it. A reader of `disclosure.json` sees what the capsule still shows and who
decided that it may.

## Checking it

`tools/test_audit_capsule.py` runs the chain of Part 10b on the audited capsule,
`sanitize`, the sentence, `audit --previous`, five `resolve` and `clear`, and
gets this capsule back byte for byte. `tools/audit_capsule.py check` passes, and
`tools/check_capsule.py --strict` passes 18 of 18 checks.

## Token cost

25,310 tokens at measured rates, 27% of the 95,000 token budget. `disclosure.json`
costs 2,137 of them, 201 more than in the audited capsule: each finding now
carries its resolution, and the five accepted ones their reason.
See the [ledger](token-ledger.md).
