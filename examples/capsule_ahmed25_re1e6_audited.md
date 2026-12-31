# capsule_ahmed25_re1e6_audited

Files: [`capsule_ahmed25_re1e6_audited/`](capsule_ahmed25_re1e6_audited/)

[`capsule_ahmed25_re1e6`](capsule_ahmed25_re1e6.md) exactly as Part 6 published
it, with one file more: `disclosure.json`, the record of an audit that nobody has
acted on yet.

Built for **Part 10a of the series**, which asks what a capsule exposes before it
leaves the place where it was made.

## Contents

```
capsule_ahmed25_re1e6_audited/
├── setup.txt         as published with Part 6
├── summary.json      as published with Part 6
├── views/            as published with Part 6
└── disclosure.json   the audit: 12 findings, all open
```

The eight files that came from Part 6 are the same bytes. The capsule is not
cleared: `disclosure.json` says `"cleared": false`.

## What the audit found

`tools/audit_capsule.py audit` lists what each file exposes and what nobody has
decided to send. A finding names the kind of thing found and where it is, never
its value.

| File | Finding |
|------|---------|
| `setup.txt` | a date, on line 7 |
| `setup.txt` | four session keys: `File size`, `Number of Partitions`, `Number of Restored Partitions`, `MPI Version` |
| `setup.txt` | 46 values with units |
| `setup.txt` | 28 object names given by the author |
| `summary.json` | line 80 names the computing environment |
| `summary.json` | the geometry block states 6 proportions of the body |
| `summary.json` | the reference block carries 4 dimensional values |
| `views/view_limit_cycle_diff.png` | a `tIME` chunk with a date |
| `views/` | 6 images show the body or its section |

Twelve findings, the four session keys counted one by one, and every one of them
open. The audit lists; a person decides.
[`capsule_ahmed25_re1e6_cleared`](capsule_ahmed25_re1e6_cleared.md) is this
capsule after those decisions.

## Checking it

`tools/test_audit_capsule.py` audits the capsule of Part 6 again and gets this
`disclosure.json` back byte for byte. `tools/check_capsule.py --strict` passes 18
of 18 checks, the `disclosure` check among them.

## Token cost

25,132 tokens at measured rates, 26% of the 95,000 token budget. The audit itself
costs 1,936 of them. See the [ledger](token-ledger.md).
