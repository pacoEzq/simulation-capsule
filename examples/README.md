# Example capsules

Complete capsules from the reference cases of the tutorial series, published as
they were built, and two of the same cube from a second solver.

## Which SPEC each capsule follows

These capsules are meant to show the current SPEC, but most of them were built
to an earlier version and are kept as they were built. Each declares its version
in `spec_version` of `manifest.json`; where it declares none, because it has no
manifest or none with that key, the validator reads it as built before 0.15.

| Capsule | Declares |
|---------|----------|
| [`capsule_ahmed25_re1e6`](capsule_ahmed25_re1e6.md) | none |
| [`capsule_ahmed25_re1e6_audited`](capsule_ahmed25_re1e6_audited.md) | none |
| [`capsule_ahmed25_re1e6_cleared`](capsule_ahmed25_re1e6_cleared.md) | none |
| [`capsule_cube_re0100`](capsule_cube_re0100.md) | 0.4 |
| [`capsule_cube_re0100_acu`](capsule_cube_re0100_acu.md) | 0.18 |
| [`capsule_cube_re0300`](capsule_cube_re0300.md) | 0.4 |
| [`capsule_cube_re0300_acu`](capsule_cube_re0300_acu.md) | 0.18 |
| [`capsule_cube_re0300_spec018`](capsule_cube_re0300_spec018.md) | 0.18 |
| [`capsule_cube_re0600`](capsule_cube_re0600.md) | 0.4 |
| [`capsule_cube_re1000`](capsule_cube_re1000.md) | 0.4 |
| [`capsule_cube_re200`](capsule_cube_re200.md) | none |
| [`capsule_cube_re3000`](capsule_cube_re3000.md) | 0.4 |
| [`capsule_cylinder_re0100`](capsule_cylinder_re0100.md) | 0.7 |
| [`capsule_cylinder_re0100_modes`](capsule_cylinder_re0100_modes.md) | 0.16 |
| [`capsule_delta65_a13p3_re1e6`](capsule_delta65_a13p3_re1e6.md) | none |
| [`capsule_jet_r2_re100`](capsule_jet_r2_re100.md) | none |
| [`capsule_naca0012_aoa5`](capsule_naca0012_aoa5.md) | none |
| [`capsule_naca0012_aoa5_xtr`](capsule_naca0012_aoa5_xtr.md) | 0.20 |
| [`capsule_naca0012_aoa7`](capsule_naca0012_aoa7.md) | none |

The validator holds each capsule to the rules of the version it declares. What
later versions ask is reported as information and not counted (SPEC 4.8). The
workflow lists it on every push, capsule by capsule, in the summary of the run:
the number of findings of later versions is how far each capsule stands from the
current SPEC.

## Why these are not all the same shape

A capsule grows one layer at a time, and each of these was assembled for the
tutorial that introduced a layer. What you get is the capsule as its own part left
it: the layers that existed by then, plus the one it was built to demonstrate. The
Ahmed body capsule has six curated views and no plane sections, because the part it
belongs to is about views. The jet capsule has a point cloud and no views, for the
same reason in reverse.

This is worth saying plainly rather than apologising for, because it reflects how
the format is meant to work. Layers are optional. A steady case has no `signals/`. A
case nobody needs to compare has no `diff/`. A capsule is not incomplete when it
lacks a layer, it is incomplete when a layer it does carry breaks the contract in
[SPEC.md](../SPEC.md).

Reading them in series order also shows the format arriving: what the early capsules
could not yet answer is exactly what the later layers were built for.

## The capsules

Each name opens the capsule's page, which links to its files.

| Capsule | Case | Layers present | From | Probe record |
|---------|------|----------------|------|--------------|
| [`capsule_naca0012_aoa5`](capsule_naca0012_aoa5.md) | NACA 0012, 5 degrees, Re 1e6 | `setup.txt`, `summary.json`, `views/` | Part 2 | [read](../probes/part-2_naca0012_aoa5.md) |
| [`capsule_cube_re200`](capsule_cube_re200.md) | Cube, Re 200, laminar | `+ planes/` | Part 3 | [read](../probes/part-3_cube_re200.md) |
| [`capsule_jet_r2_re100`](capsule_jet_r2_re100.md) | Jet in crossflow, r = 2, Re 100 | `+ samples.csv` | Part 4 | [read](../probes/part-4_jet_r2_re100.md) |
| [`capsule_delta65_a13p3_re1e6`](capsule_delta65_a13p3_re1e6.md) | Delta wing, 65 degrees, alpha 13.3 | `+ features.json` | Part 5 | [read](../probes/part-5_delta65_a13p3_re1e6.md) |
| [`capsule_ahmed25_re1e6`](capsule_ahmed25_re1e6.md) | Ahmed body, 25 degree slant, Re 1e6 | `setup.txt`, `summary.json`, `views/` | Part 6 | [read](../probes/part-6_ahmed25_re1e6.md) |
| [`capsule_naca0012_aoa7`](capsule_naca0012_aoa7.md) | NACA 0012, 7 degrees, Re 1e6 | `+ diff.json`, `diff/` | Part 6b | [read](../probes/part-6b_naca0012_aoa5_aoa7.md) |
| [`capsule_cube_re0100`](capsule_cube_re0100.md) | Cube, Re 100, laminar, base of the sweep | `+ manifest.json` | Part 7 | [7b](../probes/part-7b_cube_re0100_re3000.md), [7c](../probes/part-7c_cube_re0100_re3000.md) |
| [`capsule_cube_re0300`](capsule_cube_re0300.md) | Cube, Re 300, laminar | `+ diff.json`, `diff/` | Part 7 | [7b](../probes/part-7b_cube_re0100_re3000.md), [7c](../probes/part-7c_cube_re0100_re3000.md) |
| [`capsule_cube_re0600`](capsule_cube_re0600.md) | Cube, Re 600, laminar | `+ diff.json`, `diff/` | Part 7a | [read](../probes/part-7a_cube_re0600.md) |
| [`capsule_cube_re1000`](capsule_cube_re1000.md) | Cube, Re 1000, laminar | `+ diff.json`, `diff/` | Part 7 | [7b](../probes/part-7b_cube_re0100_re3000.md), [7c](../probes/part-7c_cube_re0100_re3000.md) |
| [`capsule_cube_re3000`](capsule_cube_re3000.md) | Cube, Re 3000, laminar | `+ diff.json`, `diff/` | Part 7 | [7b](../probes/part-7b_cube_re0100_re3000.md), [7c](../probes/part-7c_cube_re0100_re3000.md) |
| [`capsule_cylinder_re0100`](capsule_cylinder_re0100.md) | Cylinder, Re 100, laminar, 2D, unsteady | `+ signals/` | Part 8 | [8a](../probes/part-8a_cylinder_re0100.md), [8b](../probes/part-8b_cylinder_re0100.md) |
| [`capsule_cylinder_re0100_modes`](capsule_cylinder_re0100_modes.md) | The same cylinder and the same run | `+ modes/`, `snapshots/` | Part 9a | [9a](../probes/part-9a_cylinder_re0100_modes.md) |
| [`capsule_ahmed25_re1e6_audited`](capsule_ahmed25_re1e6_audited.md) | The Ahmed body of Part 6, audited | `+ disclosure.json` | Part 10a | none |
| [`capsule_ahmed25_re1e6_cleared`](capsule_ahmed25_re1e6_cleared.md) | The same capsule, sanitized and cleared | `+ disclosure.json` | Part 10b | none |

Read down the table and the format assembles itself: scalars, then sections, then a
volume sample, then named features, then curated views, then a comparison
between two of them, then a sweep that one chain built point by point, then a
run whose time is folded into one cycle and a spectrum, then the same run split
into modes, then a capsule audited for what it exposes and the same capsule
cleared to leave.

Each directory here is the current copy of its capsule. The capsule exactly as
its post shipped it is kept, frozen, under
[`as-published/`](as-published/README.md), one for every part from Part 2 on.
From Part 7 on the two are the same bytes.

Every capsule from Part 2 to Part 6 was handed whole to a language model and
questioned about its own case before it was published: one reader each from
Part 2 to Part 5, four for Part 6. From Part 6b on each capsule had two
readers, from two model families. The probe records hold the questions, the answers
and what the readers got wrong, and [`probes/README.md`](../probes/README.md) lists
the capsule defects those sessions caught.

## What they agreed on in the end

For most of the series these capsules declared their reference quantities three
different ways, and their plane CSV headers disagreed too. That is closed. They now
declare those quantities the same way, and `tools/check_capsule.py` run over the thirteen
of them in `--strict` reports no error and no warning.

The divergence was invisible until several capsules sat side by side, which is a
decent argument for publishing them together. What made it urgent was the comparable
pair: two capsules that answer a question about each other cannot disagree about
what their numbers are scaled by.

One name still differs, and stays as published. SPEC 0.8 writes the Reynolds
number as `re` inside `reference`; these capsules predate it and carry
`reynolds_number` (`capsule_naca0012_aoa5`, `capsule_naca0012_aoa7`,
`capsule_cube_re200`, `capsule_jet_r2_re100`), `reynolds_L`
(`capsule_ahmed25_re1e6`) or `re_cr` (`capsule_delta65_a13p3_re1e6`). The five
Part 7 cube capsules carry it only in `sweep.value`.

The claim is measured, not eyeballed. Run the validator yourself, from the
repository root:

```bash
python3 tools/check_capsule.py examples/capsule_*/ --strict
```

Thirteen capsules, thirteen passes, exit code 0. Point it at `examples/*/` instead and it also
reads `as-published/` as if it were one capsule, and fails: that directory holds the
capsules exactly as the posts shipped them, frozen, old forms included.

Each capsule has a page beside it, `<capsule_name>.md`, describing the run and
what the capsule is honest about. The page sits outside the capsule directory on
purpose: a capsule contains what SPEC.md defines and nothing else, so an example
that carried its own documentation inside would no longer be an example of the
format.

## From a second solver

Two capsules of the Part 7 cube were made with Altair AcuSolve instead of
STAR-CCM+, through the adapter in
[`adapters/acusolve/`](../adapters/acusolve/README.md): the same extractor and
the same validator, another solver and another mesh. They belong to no part of
the series and have no probe record.

| Capsule | Case | Layers present | Same case in STAR-CCM+ |
|---------|------|----------------|------------------------|
| [`capsule_cube_re0100_acu`](capsule_cube_re0100_acu.md) | Cube, Re 100, laminar, AcuSolve | `setup.txt`, `summary.json`, `manifest.json`, `planes/`, `views/` | [`capsule_cube_re0100`](capsule_cube_re0100.md) |
| [`capsule_cube_re0300_acu`](capsule_cube_re0300_acu.md) | Cube, Re 300, laminar, AcuSolve | `setup.txt`, `summary.json`, `manifest.json`, `planes/`, `views/` | [`capsule_cube_re0300`](capsule_cube_re0300.md) |

## Built with the extractor chain

Two capsules made by the public chain, the adapter in
[`adapters/starccm/`](../adapters/starccm/README.md) and
`tools/extract_capsule.py`, for cases that already have a capsule here. They
keep their own names because they hold different things: the earlier ones stay
as they were published.

| Capsule | Case | Layers present | Built for |
|---------|------|----------------|-----------|
| [`capsule_cube_re0300_spec018`](capsule_cube_re0300_spec018.md) | Cube, Re 300, laminar | `setup.txt`, `summary.json`, `manifest.json`, `planes/`, `views/` | [the cube trial](../cases/cube/README.md), arm A |
| [`capsule_naca0012_aoa5_xtr`](capsule_naca0012_aoa5_xtr.md) | NACA 0012, 5 degrees, Re 1e6 | `setup.txt`, `summary.json`, `manifest.json`, `views/` | the chain from a card |

## What they cost

Between 12,000 and 110,000 counted tokens for the capsules of Parts 2 to 6b,
between 51,000 and 55,000 for the five cubes of Parts 7 and 7a, and 57,000 for the Part 8
cylinder, 86,000 with the `modes/` and `snapshots/` of Part 9a, against a budget
of 95,000. [token-ledger.md](token-ledger.md) gives them artifact by artifact,
with the figures published before Part 9 at the rates then estimated.

The headline is not the one most people expect. Images are cheap: they account for
3% of the jet capsule and 4% of the delta. Numeric tables are what fills a context
window, at 84% of the jet once the point cloud is added to the plane sections. Six
curated views cost less than a third of one set of plane tables.

## What is not here

The solver files. No `.sim`, no mesh, no field data.

That is the point of the exercise rather than an omission. If understanding a case
required shipping the case, the capsule would have failed at its one job. The
tutorials attach the simulation files where a reader wants to reproduce the run;
this directory holds what a language model needs, which is a different and much
smaller thing.

## Using one

Hand the whole directory to a model in a fresh conversation and ask it about the
case. That is the test each capsule was built to pass, and the way to find out
quickly whether the format earns its keep.

The capsule travels whole. Attaching `summary.json` and describing the rest tests
nothing.
