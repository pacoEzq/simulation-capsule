# Tools

Python that builds capsule artifacts, and the diagnostics that were needed when an
artifact came out wrong.

Standard library plus numpy. No packaging, no install: each script runs on its own
and prints what it did.

## Producers

These write files that go into a capsule.

| Script | Produces | From |
|--------|----------|------|
| `sample_capsule_volume.py` | `samples.csv` | [Part 4](../examples/capsule_jet_r2_re100.md) |
| `extract_features_delta.py` | `features.json` | [Part 5](../examples/capsule_delta65_a13p3_re1e6.md) |
| `check_mirror.py` | mirror figures for a capsule (JSON on stdout) | XYZ table of cell centroids and volumes, after meshing |
| `setup_v2.py` | `setup.txt` in the compact notation, and back | a plain `setup.txt` ([SPEC 4.1](../SPEC.md)) |
| `extract_capsule.py` | a whole capsule, checked and measured | a neutral package `pkg_<alias>/` ([SPEC 4.11](../SPEC.md)) |
| `propose_card.md` | an extraction card, for a person to sign | a prompt for a model, given `setup.txt` and, when there is one, a batch probe |

`sample_capsule_volume.py` draws an importance-weighted sample of a volume export,
without replacement, using the Efraimidis-Spirakis exponential-key method. The
`--alpha 0` case reproduces volume-uniform sampling, which is the naive baseline
worth running once to see what the weighting buys.

`extract_features_delta.py` turns a thresholded cell cloud into labeled vortex-core
polylines and per-station scalars. It carries the two-threshold rule the
specification requires: an export floor that bounds file size, and a per-station
relative threshold that defines the set actually integrated.

`setup_v2.py encode setup.txt out.txt` writes the optional compact form of SPEC
4.1, notation header first, and refuses to write it unless it decodes to the input
byte for byte; `decode` gives the plain form back.

`check_mirror.py` measures whether a volume mesh is a mirror image of itself across
a plane, before any flow exists. Each off-plane cell is reflected and its exact
nearest cell on the other side found; the cell is paired, a level mismatch or
unpaired, and the paired distances are reported against the cell's own size. It
measures and reports; it is not a gate. `diagnostics/check_mirror_mesh.py` stays
as a diagnostic: its pairing figure against a global median size is what
`check_mirror.py --legacy-median` reproduces, for comparison only.

## Validator

These read a capsule and write nothing into it.

| Script | Checks |
|--------|--------|
| `check_capsule.py` | a capsule against [SPEC.md](../SPEC.md), forty-nine checks, each citing its section |
| `test_check_capsule.py` | that every one of those forty-nine checks fails on at least one fixture |
| `check_frozen.py` | that `examples/as-published/` still matches `examples/frozen.sha256` byte for byte |

`check_capsule.py` 1.31 follows SPEC 0.30 and needs only the standard library. A
capsule runs the checks its layers call for: fifteen without plane sections or a
comparison, seventeen with plane sections, eighteen with the `diff` extension and
twenty with both, one more in each case when it carries `views/` and one more
when its `setup.txt` is written in the compact notation, one more with
`signals/` or `modes/`, and one more when `manifest.json` marks a colorbar signed. Since
0.15 there is one more for a capsule with a plane table or `samples.csv`, one
more when a statistic declares a span and one more with a `candidates` block,
and since 0.16 one more with `lines/`. Since 0.17 there is one more for a
capsule with `modes/` or `snapshots/`. Since 0.30 there is one more for a capsule
whose `manifest.json` records a colorbar.
A rule an older capsule could not have met, such as the `environment` block of
0.4, warns, and fails under `--strict`. What 0.15 or a later version adds is
counted only where `manifest.json` declares that `spec_version` or a later
one; below that the report says so in one line and `--verbose` lists the
findings.

```
python check_capsule.py ../examples/capsule_*/ --strict
python test_check_capsule.py
```

## Pack and read receipt

`capsule_pack.py` writes the pack of [SPEC 4.12](../SPEC.md), a reading form of
a capsule in one text file, and checks a read receipt against the capsule.

```
python capsule_pack.py --pack CAPSULE_DIR [-o OUT]
python capsule_pack.py --receipt PACK [--verify]
python capsule_pack.py --compare RECEIPT CAPSULE_DIR
```

Exit codes follow grep: 0 confirmed, 1 incomplete, 2 error, 3 false
(`--compare` only). `test_capsule_pack.py` is its self test. The sentence that
asks a reader for the receipt:

```text
Before you answer, give a read receipt for this pack in the form of SPEC
4.12: for each text file whole, cut or not read, with the end mark of each
whole file, and how many images you saw. Of a file you do not have whole,
say that you have not read it, not that the capsule lacks it.
```

## Colorbar label

| Script | Does |
|--------|------|
| `read_colorbar_label.py` | finds the colorbar of each image in its pixels, reads the label drawn beside it and compares it with the `field` that `manifest.json` declares ([SPEC 3.3](../SPEC.md)) |
| `test_read_colorbar_label.py` | proves that the bar is found in three images drawn by three renderers and that a reading gets the verdict stated; with Tesseract installed, that the labels of three capsules read as they do |

`check_capsule.py` checks the key that the manifest declares (`colorbar_field`).
The label that was drawn is in the image, and reading it takes a program the
validator does not ask for, so it is read here, by whoever exports the capsule:
the tool needs `tesseract`, version 4 or later, on the path. It answers `match`,
`differs` or `unread` for each image, and `unread` is not a finding. Over the 26
images of `examples/` that declare a field, 16 match, 2 are unread and 8 differ:
the plane images of the two AcuSolve cube capsules, built to 0.18, which draw
`u/U` where the manifest says `u_over_U`.

```bash
python read_colorbar_label.py ../examples/capsule_cube_re0300_acu
```

## Disclosure audit

| Script | Does |
|--------|------|
| `audit_capsule.py` | lists what each file of a capsule exposes, records a person's decision on every finding in `disclosure.json`, writes a sanitized copy and checks the record against the files it clears ([SPEC 4.10](../SPEC.md)) |
| `test_audit_capsule.py` | proves that the audit and the chain of Part 10b give back the two Ahmed body capsules of `examples/` byte for byte, and that every failure and every refusal fires once |

`audit_capsule.py` needs only the standard library and no solver. It has five
commands: `audit` lists the findings, and with `--write` leaves `disclosure.json`
in the capsule; `resolve` records a decision; `sanitize` writes a copy without the
accidental exposure and never edits its source; `clear` signs the clearance and
refuses while a finding is open; `check` holds `disclosure.json` against the files
it clears. A finding names the kind of thing found and where, never its value.

```bash
python audit_capsule.py audit ../examples/capsule_ahmed25_re1e6
python audit_capsule.py check ../examples/capsule_ahmed25_re1e6_cleared
python test_audit_capsule.py --fixtures ../examples
```

## Diagnostics

These write nothing. They answer a question about a case or a method when the
producers disagree with expectation.

| Script | Answers |
|--------|---------|
| `diagnostics/check_mirror_mesh.py` | Is this mesh actually a mirror, or only symmetric in bulk? |
| `diagnostics/diag_station_clusters.py` | Did the extractor split a vortex, or did the tracking pair a station wrong? |

Both exist because of a specific failure. `check_mirror_mesh.py` was written after a
chamfer applied to two leading edges at once came out asymmetric, and it separates
three things a single symmetry number confuses: bulk weight per side, where along
the span the difference lives, and whether the two halves pair point to point.

`diag_station_clusters.py` reuses the extractor's own functions, so the clusters it
reports are exactly the ones the extractor saw. That matters: a diagnostic that
re-derives the data can disagree with the tool it is meant to debug.

## Running them

Every script prints its own version and the parameters it ran with. When a capsule
artifact is reproduced later, that banner is what identifies which build made it.

```
python sample_capsule_volume.py volume_raw.csv samples.csv --n 800 --alpha 1.0 --seed 42
python extract_features_delta.py features_cloud.csv --beta 0.10 --z-cut 0.005
python check_mirror.py cells_volume.csv --axis y --json
python diagnostics/check_mirror_mesh.py wing_faces.csv
python diagnostics/diag_station_clusters.py features_cloud.csv --x 0.30 --neighbours
```

The seed is not optional. A capsule that cannot say which draw produced its sample
is not reproducible, whatever else it carries.
