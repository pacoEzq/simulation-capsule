# Token cost of the example capsules

Measured with `tools/capsule_ledger.py`, which shares its directory walk with
`tools/check_capsule.py` so the two cannot disagree about what a capsule
contains. Since SPEC 0.18 the budget is 95,000 counted tokens and the ledger
converts at measured rates (SPEC 3.5). The first section is at those rates,
beside the count. The sections after it are the tables as Parts 2 to 9a
published them, at the rates the series estimated until SPEC 0.17.

## At measured rates, from SPEC 0.18

Measured on 2026-12-03 with `capsule_ledger.py` 2.0, LF endings. Regenerate
with:

```bash
python3 tools/capsule_ledger.py examples/capsule_*/ --markdown
```

Character counts are exact. Tokens are a conversion at measured rates,
declared per kind of file: 2.06 characters per token for the setup report,
2.13 for JSON, 1.48 for numeric CSV, and 1,000 tokens per image. The rates
were measured on 2026-11-30 with `count_tokens` and `claude-fable-5-2` on
the 158 distinct files of the 25 capsules of this repository at 3e0a61f;
the Claude 5.5 models gave the same counts where they were compared. An
image is not a flat cost: the 59 measured run from 520 to 1,371 tokens,
1,009 on average. Source files and other text were not in the sample and
take the rate of the setup report.

Until SPEC 0.17 the ledger worked at estimated rates, and every figure
published with Parts 1 to 8b is in those:

| Kind of file | Estimated, until 0.17 | Measured, from 0.18 | Measured over estimated |
|---|---|---|---|
| setup report | 3.5 characters per token | 2.06 | 1.70 |
| JSON | 4.0 | 2.13 | 1.87 |
| numeric CSV | 2.5 | 1.48 | 1.69 |
| image | 1,200 tokens | 1,000 | 0.84 |
| a whole capsule | | | 1.58 |

The budget moved by the factor of the whole capsule, from 60,000 to 95,000.
A figure quoted from a post before Part 9 is an estimate; the tables below
are converted at measured rates, and the last one sets them beside the
count.

The counts below were taken on files with LF endings, as the repository stores
them. The same capsules measured in a working tree that checked out CRLF come
out about 4 percent higher in every text row, which is one byte per line and
nothing else. A ledger is only reproducible if it says which of the two it
counted.

### Parts 2 to 6b

| Artifact | Part | ahmed25_re1e6 | cube_re200 | delta65_a13p3_re1e6 | jet_r2_re100 | naca0012_aoa5 | naca0012_aoa7 |
|---|---|---|---|---|---|---|---|
| `setup.txt` | T1 | 15,490 | 11,662 | 20,145 | 10,723 | 9,624 | 10,893 |
| `summary.json` | T2 | 1,706 | 793 | 1,055 | 3,069 | 723 | 870 |
| `planes/` | T3 |  | 28,344 | 46,000 | 61,396 |  |  |
| `samples.csv` | T4 |  |  |  | 32,148 |  |  |
| `features.json` | T5 |  |  | 14,767 |  |  |  |
| `views/` | T6 | 6,000 |  |  |  | 2,000 | 2,000 |
| `diff/` | T6b |  |  |  |  |  | 2,000 |
| `diff.json` | T6b |  |  |  |  |  | 2,808 |
| Text, at measured rates | | 17,196 | 36,799 | 78,967 | 104,336 | 10,347 | 14,571 |
| Images, at 1,000 each | | 6,000 | 4,000 | 3,000 | 3,000 | 2,000 | 4,000 |
| **Total** | | **23,000** | **41,000** | **82,000** | **110,000** | **12,000** | **19,000** |
| Share of a 95,000 token budget | | 24% | 43% | 86% | 113% | 13% | 20% |

### Parts 7 to 9a

| Artifact | Part | cube_re0100 | cube_re0300 | cube_re0600 | cube_re1000 | cube_re3000 | cylinder_re0100 | cylinder_re0100_modes |
|---|---|---|---|---|---|---|---|---|
| `setup.txt` | T1 | 13,596 | 13,597 | 13,596 | 13,597 | 13,596 | 11,988 | 12,359 |
| `summary.json` | T2 | 2,803 | 3,551 | 3,106 | 3,121 | 3,275 | 1,804 | 1,821 |
| `planes/` | T3 | 28,106 | 28,248 | 28,337 | 28,308 | 28,407 | 22,123 | 22,123 |
| `views/` | T6 | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 |
| `diff/` | T6b |  | 1,000 | 1,000 | 1,000 | 1,000 |  |  |
| `diff.json` | T6b |  | 2,507 | 2,502 | 2,505 | 2,505 |  |  |
| `manifest.json` | T7 | 5,290 | 5,319 | 5,338 | 5,320 | 5,320 | 3,372 | 5,334 |
| `signals/` | T8 |  |  |  |  |  | 17,928 | 17,930 |
| `snapshots/` | T8/T9 |  |  |  |  |  |  | 2,000 |
| `modes/` | T9 |  |  |  |  |  |  | 23,249 |
| Text, at measured rates | | 45,795 | 49,222 | 48,879 | 48,851 | 49,103 | 56,215 | 79,816 |
| Images, at 1,000 each | | 5,000 | 6,000 | 6,000 | 6,000 | 6,000 | 2,000 | 6,000 |
| **Total** | | **51,000** | **55,000** | **55,000** | **55,000** | **55,000** | **58,000** | **86,000** |
| Share of a 95,000 token budget | | 53% | 58% | 58% | 58% | 58% | 61% | 90% |

### Part 10

`capsule_ahmed25_re1e6_audited` and `capsule_ahmed25_re1e6_cleared`: the Ahmed
body capsule of Part 6 with its `disclosure.json`, before and after a person
decided on the findings. Measured on 2026-12-31 with the same tool, LF endings.

| Artifact | Part | ahmed25_re1e6_audited | ahmed25_re1e6_cleared |
|---|---|---|---|
| `setup.txt` | T1 | 15,490 | 15,488 |
| `summary.json` | T2 | 1,706 | 1,685 |
| `views/` | T6 | 6,000 | 6,000 |
| `disclosure.json` | T10 | 1,936 | 2,137 |
| Text, at measured rates | | 19,132 | 19,310 |
| Images, at 1,000 each | | 6,000 | 6,000 |
| **Total** | | **25,000** | **25,000** |
| Share of a 95,000 token budget | | 26% | 27% |

The audit adds 1,936 tokens to the 23,196 of the capsule it reads, and 2,137 once
every finding carries its resolution. Neither was counted with `count_tokens`.

### Against the count

Counted with `count_tokens` and `claude-fable-5-2` on 2026-11-30, on the
same files. Twelve of the thirteen capsules fall within 3% of the count. The
Ahmed body is 7.5% above it: its six images cost less than the 1,000 the
ledger gives each. The jet is the one capsule over budget, at 114%.

| Capsule | At measured rates | Counted | Difference | Share of a 95,000 token budget, counted |
|---|---|---|---|---|
| ahmed25_re1e6 | 23,196 | 21,583 | +7.5% | 23% |
| cube_re200 | 40,799 | 41,951 | -2.7% | 44% |
| delta65_a13p3_re1e6 | 81,967 | 83,404 | -1.7% | 88% |
| jet_r2_re100 | 107,336 | 108,432 | -1.0% | 114% |
| naca0012_aoa5 | 12,347 | 12,204 | +1.2% | 13% |
| naca0012_aoa7 | 18,571 | 18,131 | +2.4% | 19% |
| cube_re0100 | 50,795 | 50,899 | -0.2% | 54% |
| cube_re0300 | 55,222 | 55,159 | +0.1% | 58% |
| cube_re0600 | 54,879 | 54,857 | 0.0% | 58% |
| cube_re1000 | 54,851 | 54,867 | 0.0% | 58% |
| cube_re3000 | 55,103 | 55,121 | 0.0% | 58% |
| cylinder_re0100 | 58,215 | 56,722 | +2.6% | 60% |
| cylinder_re0100_modes | 85,816 | 85,519 | +0.3% | 90% |

## As published, at estimated rates (until SPEC 0.17)

The tables below are the ones Parts 2 to 9a published, at 3.5 characters per
token for the setup report and source, 4.0 for JSON, 2.5 for numeric CSV and
a flat 1,200 tokens per image, against a budget of 60,000. They are kept as
published; `--rates estimated` converts at the same rates and against the
same budget.

Parts 2 to 6b were measured on 2026-09-11. The `summary.json` row was
measured again on 2026-09-24, after the reference keys were renamed to the
suffix grammar of SPEC 3.1; nothing else moved.

| Artifact | Part | ahmed25_re1e6 | cube_re200 | delta65_a13p3_re1e6 | jet_r2_re100 | naca0012_aoa5 | naca0012_aoa7 |
|---|---|---|---|---|---|---|---|
| `setup.txt` | T1 | 9,117 | 6,864 | 11,857 | 6,311 | 5,664 | 6,411 |
| `summary.json` | T2 | 865 | 382 | 518 | 1,594 | 385 | 464 |
| `planes/` | T3 |  | 19,211 | 29,056 | 38,171 |  |  |
| `samples.csv` | T4 |  |  |  | 19,032 |  |  |
| `features.json` | T5 |  |  | 7,864 |  |  |  |
| `views/` | T6 | 7,200 |  |  |  | 2,400 | 2,400 |
| `diff/` | T6b |  |  |  |  |  | 2,400 |
| `diff.json` | T6b |  |  |  |  |  | 1,487 |
| Text, measured | | 9,980 | 21,655 | 45,693 | 61,506 | 6,047 | 8,360 |
| Images, estimated | | 7,200 | 4,800 | 3,600 | 3,600 | 2,400 | 4,800 |
| **Total** | | **17,000** | **26,000** | **49,000** | **65,000** | **8,400** | **13,000** |
| Share of a 60,000 token budget | | 29% | 44% | 82% | 109% | 14% | 22% |

The `planes/`, `views/` and `diff/` rows include their images. Subtracting them
gives the cost of the tables alone: 14,411 for the cube, 25,456 for the delta,
34,571 for the jet.

### Part 8

Measured on 2026-10-31 with the same tool, LF endings.

| Artifact | Part | cylinder_re0100 |
|---|---|---|
| `setup.txt` | T1 | 7,056 |
| `summary.json` | T2 | 960 |
| `planes/` | T3 | 13,705 |
| `views/` | T6 | 1,200 |
| `manifest.json` | T7 | 1,796 |
| `signals/` | T8 | 10,532 |
| Text, measured | | 32,849 |
| Images, estimated | | 2,400 |
| **Total** | | **35,000** |
| Share of a 60,000 token budget | | 59% |

`signals/` costs 10,532 tokens for 32 phases of six signals and a spectrum of
three up to St 2: less than the one plane beside it. The run behind it wrote
15,000 time steps of each signal; folded onto one cycle and its frequencies,
that history fits in under a third of the capsule.

### Part 9a

`capsule_cylinder_re0100_modes`, the same cylinder with `modes/` and
`snapshots/`, as attached to Part 9a. Measured on 2026-11-30 with the same tool, LF endings.

| Artifact | Part | cylinder_re0100_modes |
|---|---|---|
| `setup.txt` | T1 | 7,274 |
| `summary.json` | T2 | 970 |
| `planes/` | T3 | 13,705 |
| `views/` | T6 | 1,200 |
| `manifest.json` | T7 | 2,840 |
| `signals/` | T8 | 10,533 |
| `snapshots/` | T8/T9 | 2,400 |
| `modes/` | T9 | 14,798 |
| Text, measured | | 46,520 |
| Images, estimated | | 7,200 |
| **Total** | | **54,000** |
| Share of a 60,000 token budget | | 90% |

`modes/` costs 14,798 tokens, and 9,695 of them are one table: two modes of two
components on the 620 nodes of the plane. The two mode images cost 2,400, and
`modes.json` with the coefficients over 32 phases, 2,703. The two layers and
their record in the manifest take the cylinder from 59% to 90% of the budget.

### What the numbers say

**Numeric data is the expensive layer, not the pictures.** Images account for
5% of the jet capsule, 7% of the delta and 18% of the cube. Numeric CSV
accounts for 82% of the jet, once `samples.csv` is added to the plane tables.
The intuition that images are what blows a context budget is wrong at this
scale, and it is wrong by a factor of ten.

**Six views cost 7,200 tokens.** Less than a third of one set of plane tables,
and they carried a four reader probe test in which three readers recovered the
regime, the turbulence model, the convergence caveat and a quantitative wake
measurement. Per token, the visual layer is the cheapest evidence in the
capsule.

**The setup report is a bounded cost.** Between 5,664 and 11,857 tokens across
six cases that share no geometry, no regime and no physics. Whatever else
grows, `setup.txt` does not.

**One capsule is over budget.** The jet sits at 109%, and it got there by
carrying both a full plane set and an 800 point volume cloud. The importance
sampled cloud is not the problem in itself: at 19,032 tokens it buys volumetric
coverage that no set of planes provides. The problem is carrying both at full
resolution in one capsule, which is a packaging decision and belongs to Part 7.

**A comparison costs less than the cases it compares.** The variant capsule
describes its own case in 8,360 tokens of text and adds 3,887 on top for the
comparison: 2,400 for the two difference images and 1,487 for `diff.json`. The
pair together is 21,000 tokens, 36% of the budget, and between them they answer
a question neither one answers alone.

**`diff.json` is heavy for a manifest.** At 1,487 tokens it costs nearly four
times the `summary.json` beside it, for eight hashes and six notes written in
prose. Worth knowing before the format grows more manifests of its kind.

### Cross-check

Part 3 reported 36,830 characters for its four plane tables, counted by hand
before this tool existed. The tool now measures 14,411 tokens for the same
tables, which at 2.5 characters per token is 36,028 characters, 2.2% below the
published figure.

That gap is not drift in the tool. The plane CSV headers changed when the
capsules were brought onto one reference schema, and the character counts moved
with them: down for the cube and the jet, up for the delta. The 0.35% agreement
this file recorded on 2026-09-02 was measured against the headers as Part 3
published them, and it is kept here because a cross-check that quietly follows
the data it checks is not a cross-check.
