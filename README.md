[![validate](https://github.com/pacoEzq/simulation-capsule/actions/workflows/validate.yml/badge.svg)](https://github.com/pacoEzq/simulation-capsule/actions/workflows/validate.yml)

# Simulation Capsule

**A Simulation Capsule is a self-contained, token-budgeted distillation of a
simulation case, designed to be consumed by a language model.**

A Simulation Capsule is to a CFD case what `llms.txt` is to a website.

One half of AI-assisted CFD is writing the simulation. A capsule is the other
half: what a model reads from a solved case, so that it can read the flow, audit
the run and answer questions about both.

[Why a Simulation Capsule, in Five Steps](docs/why-a-capsule/README.md) is the long form of
that sentence: the argument, the figures and what language models did with a
capsule. The short form is a post on the Simcenter blog,
[Five ways CFD output breaks a language model](https://blogs.sw.siemens.com/simcenter/cfd-data-breaks-language-model/).

The format is defined by a tutorial series published on the Siemens Simcenter
community forum. The forum renders client side and is hard to index; this README
is the indexable table of contents, and the series table sits below.

---

## What a model did with a capsule

Each part of the series was reviewed by handing its capsule whole to language
models in a fresh conversation, then grading every answer against the files or
against the solver. Three results from [`probes/`](probes/README.md):

**It predicted a run that had not started.** Two readers from two model
families were given the four cube capsules of a Reynolds sweep and asked what a
fifth, at Re 600, would contain. Each scored 12 of 13. Both read the
convergence gate in `summary.json` and answered 5,000 iterations, the value
later published; interpolating in log Re gives 9,243, a count the chain cannot
produce. On drag and side forces, plain interpolation came closer than either
reader. [Part 7a](probes/part-7a_cube_re0600.md)

**It rebuilt a history it was not given.** The cylinder capsule holds no time
history: `signals/` folds 15,000 time steps into 32 phases and a spectrum, in
about 18,000 tokens. From it, one reader rebuilt 36 of 36 recorded values at twelve
random instants within 1% of each signal's swing, the other 34 of 36.
[Part 8b](probes/part-8b_cylinder_re0100.md)

**It said what the files do not hold.** Before the Re 600 run, both readers
stated that the side of the wake deficit could not be read from the planes. It
was the one field both missed.

These are review records, not benchmarks. One trial put one set of questions to
two inputs: in [the cube trial](cases/cube/README.md), readers given the raw
output and code scored as well as readers given the capsule, 16.25 against 16.00
of 17 on average, at 1.7 times the cost and nearly twice the time. [Why a Simulation Capsule, in Five Steps](docs/why-a-capsule/README.md)
goes through the other records, with figures and with what the record does not
show.

## Try it in two minutes

Take the cylinder capsule, keep its folders, and attach it to a chat model that
can open a zip:

```bash
git clone --depth 1 https://github.com/pacoEzq/simulation-capsule
cd simulation-capsule/examples
zip -r capsule_cylinder_re0100.zip capsule_cylinder_re0100
```

Start a fresh conversation, attach the zip, and ask the model to read every file
before it answers. Then ask these three questions from the
[Part 8b probe](probes/part-8b_cylinder_re0100.md) and check each answer against
the file named below.

| Question | Expected | Where to check |
|---|---|---|
| On which bin of the spectrum does the line of `cd` fall, and which file and field say so? | bin 64, St 0.329278 | header of `signals/spectrum.csv` and its row St 0.329278 |
| What is the lag of the crest of `p1_v` behind the crest of `cl` within one cycle, as a fraction of the cycle? | about 0.59 | `signals/phase_average.csv`, columns `cl_mean` and `p1_v_mean` |
| A steel rod 5 mm in diameter stands in a water stream (kinematic viscosity 1.0e-6 m²/s) at the same Reynolds number. At what frequency in Hz does the drag force on it fluctuate? | about 1.317 Hz | `signals/spectrum.csv`, row St 0.329278; `summary.json`, `reference.re` |

A model that answers the third with about 0.66 Hz has used the shedding
frequency of the lift, `temporal.st` in `summary.json`, instead of the drag line.

## The problem

A finished CFD case is gigabytes. Cells, fields, reports, scenes, a solver history,
a mesh nobody wants to look at again. A language model reads a context window.

The two obvious moves both fall short. Exporting raw data hands the model the
whole case to parse: pasted into a chat it does not fit, and read with code the
model gets there, at 1.7 times the cost of reading the capsule in the one trial
that measured it.
Pasting a screenshot throws away every number that could have anchored an answer,
and leaves the model guessing at magnitudes from pixel colours.

The capsule is the artifact in between. A fixed directory of small files, each one
an answer to a question somebody would actually ask about the case, sized so the
whole thing fits in a context window with room left over for the conversation.

## Design rules

**One artifact, one question.** Nothing goes in the capsule because it was easy to
export. A plane is in there because someone wants to know what the wake looks like
at that station. A view is in there because it answers something a scalar cannot.

**Nondimensional by default.** Every scalar, coordinate, time and frequency is
expressed as a dimensionless group: $C_p$, $C_d$, $x/c$, $St$, $tU/D$. Anything
dimensional carries an explicit flag. A model comparing two cases should not have to
guess whether the numbers share units.

**The budget is stated, not hoped for.** Each artifact declares what it costs in
tokens and what it bought. The series works to 95,000 counted tokens for a complete
capsule, and [`examples/token-ledger.md`](examples/token-ledger.md) records what the
published capsules actually cost.

**Exposure is a designed property.** Artifacts differ in how much they leak about
the underlying geometry and setup. A features file leaks least, a rendered view
leaks most. The capsule makes that gradient explicit rather than leaving it to
whoever packs the zip.

**A capsule can be built again.** `manifest.json` names every step of the chain
that built it, each by its sha256, and the commit that holds that code. The code
stays outside the capsule. A capsule is published only when it passes `--strict`
and its manifest names a commit, so anyone holding the solved case and that
commit can build it again and compare.

## Structure

```
capsule_<alias>/
├── setup.txt           trimmed solver setup report
├── summary.json        global scalars
├── planes/             plane sections, CSV and image in pairs
│   ├── plane_*.csv
│   └── plane_*.png
├── lines/              stations along a line, CSV only
│   └── line_*.csv
├── samples.csv         importance-weighted volume sample
├── features.json       named flow features with their properties
├── views/              renders, each answering a declared question
│   └── *.png
├── diff.json           what was compared, and against what
├── diff/               image differences between capsules
│   └── *.png
├── manifest.json       build record: chain, commit, fingerprints, tokens
├── signals/            time series and spectra
├── modes/              POD and DMD decomposition
├── snapshots/          phase-locked renders (optional)
└── disclosure.json     what is safe to send outside
```

Not every case needs every layer. A steady RANS case has no `signals/`. The layers
that are present must follow [SPEC.md](SPEC.md).

`diff.json` and `diff/` are an extension rather than a layer: they describe a
relation to another capsule, not the case itself. A capsule that carries them
declares `"extensions": ["diff"]` in its `summary.json`.

## The extraction card

A capsule answers the questions someone chose to ask of the case. The extraction
card is where that choice is written down: a small JSON file, `card.json`, that
names the body of interest, its reference length, velocity and governing group,
the plane stations and the views, each view with the question it answers. The card
is not part of the capsule and not a solver script. It holds no geometry, mesh or
solver settings: only what to pull from a case that is already solved, in the names
the case already uses.

The analyst writes it, because only the analyst knows what the case is for. When
there is none, `tools/extract_capsule.py --propose-card` prints the instructions and
`setup.txt` for a language model to propose a plausible one, every entry marked
`read` or `inferred`. Either way `manifest.json` records who wrote the card
(`card_source`) and its sha256.

## The tutorial series

The capsule is developed one layer at a time in **Preparing CFD Output for Large
Language Models**, a ten-part series on the Simcenter community forum. Each part
introduces one idea, produces one artifact, and uses a reference case chosen so the
technique reveals something the case would not otherwise show.

Recipes are written for Simcenter STAR-CCM+. The principles are solver-agnostic and
model-agnostic; nothing here depends on a particular frontier model.

| # | Part | Capsule layer |
|---|------|---------------|
| 1 | [What Does an LLM Consume Well?](https://community.sw.siemens.com/s/question/0D5Vb00001OziUAKAZ/preparing-cfd-output-for-large-language-models-110-what-does-an-llm-consume-well) | `setup.txt` |
| 2 | [Global Anchoring, the Case Summary in 50 Scalars](https://community.sw.siemens.com/s/question/0D5Vb00001Q4J4rKAF/preparing-cfd-output-for-large-language-models-210-global-anchoring-the-case-summary-in-50-scalars) | `summary.json` |
| 3 | [Sections and Planes, the CSV plus Image Pair](https://community.sw.siemens.com/s/question/0D5Vb00001QuRzDKAV/preparing-cfd-output-for-large-language-models-310-sections-and-planes-the-csv-plus-image-pair) | `planes/` |
| 4 | [Volumetric Importance-Based Sampling](https://community.sw.siemens.com/s/question/0D5Vb00001RmgOaKAJ/preparing-cfd-output-for-large-language-models-410-volumetric-importancebased-sampling) | `samples.csv` |
| 5 | [Semantic Feature Extraction](https://community.sw.siemens.com/s/question/0D5Vb00001SkKCtKAN/preparing-cfd-output-for-large-language-models-510-semantic-feature-extraction) | `features.json` |
| 6 | [Visualizations Designed for LLMs](https://community.sw.siemens.com/s/question/0D5Vb00001WjpY0KAJ/preparing-cfd-output-for-large-language-models-610-visualizations-designed-for-llms) | `views/` |
| 6b | [Case Comparison via Image Differencing](https://community.sw.siemens.com/s/question/0D5Vb00001YuokeKAB/preparing-cfd-output-for-large-language-models-6b10-case-comparison-via-image-differencing) | `diff.json`, `diff/` |
| 7a | [Automation, the Macro That Builds the Capsule](https://community.sw.siemens.com/s/question/0D5Vb00001dUIzpKAG/preparing-cfd-output-for-large-language-models-7a10-automation-the-macro-that-builds-the-capsule) | `manifest.json` |
| 7b | [Four Reynolds Numbers, the Cube That Would Not Sit Still](https://community.sw.siemens.com/s/question/0D5Vb00001dtHuCKAU/preparing-cfd-output-for-large-language-models-7b10-four-reynolds-numbers-the-cube-that-would-not-sit-still) | no new file: every averaged number<br>in `summary.json` carries the run's<br>convergence state and its statistic |
| 7c | [Integrity, a Capsule Sealed to a Commit](https://community.sw.siemens.com/s/question/0D5Vb00001fgMSYKA2/preparing-cfd-output-for-large-language-models-7c10-integrity-a-capsule-sealed-to-a-commit) | no new file: a capsule is publishable<br>only when it passes --strict and<br>its manifest names a commit |
| 8a | [Transient Fields I, Time as Statistics: One Window of Whole Periods](https://community.sw.siemens.com/s/question/0D5Vb00001imOEMKA2/preparing-cfd-output-for-large-language-models-8a10-transient-fields-i-time-as-statistics-one-window-of-whole-periods) | no new file: every time statistic<br>in `summary.json` names its window<br>of whole periods and a halves test |
| 8b | [Transient Fields I, Time as Statistics: the Cycle Through Its Phase and Its Spectrum](https://community.sw.siemens.com/s/question/0D5Vb00001l7xXkKAI/preparing-cfd-output-for-large-language-models-8b10-transient-fields-i-time-as-statistics-the-cycle-through-its-phase-and-its-spectrum) | `signals/` |
| 9a | [Transient Fields II, Modes: a Field as Patterns and Coefficients](https://community.sw.siemens.com/s/question/0D5Vb00001obWbeKAE/preparing-cfd-output-for-large-language-models-9a10-transient-fields-ii-modes-a-field-as-patterns-and-coefficients) | `modes/` |
| 9b | [Transient Fields II, Modes: Two Standing Patterns, One Travelling Wave](https://community.sw.siemens.com/s/question/0D5Vb00001qplBJKAY/preparing-cfd-output-for-large-language-models-9b10-transient-fields-ii-modes-two-standing-patterns-one-travelling-wave) | the pictures of `modes/`, `snapshots/` |
| 10 | Confidentiality: what leaves the building (not yet) | `disclosure.json` |

Part 6b runs alongside Part 6 rather than after it, and introduces the `diff`
extension.

**Side Runs.** Articles outside the series.
[`docs/side-runs/`](docs/side-runs/README.md) lists them next to the capsule
each one starts from.

- [Steady vs Transient CFD of Vortex Shedding: a Cube at Re = 300](docs/side-runs/cube-re300/README.md) measures what the `no_steady_state` flag of `capsule_cube_re0300` warns about.
- [Pressure Singularity at a Sharp Corner: Mesh Refinement of a Cube at Re = 100](docs/side-runs/cube-re100/README.md) tests the two stagnation values that `capsule_cube_re0100` reports.
- [Cube Drag Coefficient from Re = 100 to 3000: Six Simulation Capsules Against the Literature](docs/side-runs/cube-literature-anchors/README.md) anchors the cube capsules to Meng et al. 2021 and Khan et al. 2020, with every definition converted to the side of the cube.
- [Wake Symmetry Breaking in Transient CFD: How the Initial Condition Selects the Side-Force Plane of a Cube at Re = 300](docs/side-runs/cube-re300-symmetry-plane/README.md) shows that the initial condition selects the plane in which the cube wake breaks symmetry, while drag and Strouhal numbers do not change.
- [Symmetry-Plane Selection in the Cube Wake at Re = 300: Rotated, Tilted and Wide-Domain Runs](docs/side-runs/cube-re300-turned/README.md) turns and tilts the cube inside a fixed mesh and finds that the wake always oscillates in a plane through a face, while the mesh only decides which face.
- [Strouhal and Drag of a 2D Cylinder from Re = 50 to 180: the Two Per Cent That Was the Domain](docs/side-runs/cylinder-re-sweep/README.md) sweeps the cylinder from Re 50 to 180 and traces a steady 2 per cent excess in Strouhal number to the side boundaries at 15 diameters, not to mesh or time step.
- [Gradient Limiter and Recirculation Length of a Steady 2D Cylinder at Re = 700: One Switch, a Fifth of the Bubble](docs/side-runs/cylinder-limiter-bubble-length/README.md) takes the TVB factor of the gradient limiter from 1 to 0 on one steady mesh and finds the recirculation bubble a fifth shorter while the drag moves by 1.1 per cent.

## Repository contents

| Path | What it holds |
|------|---------------|
| `SPEC.md` | The capsule contract: directory layout, per-artifact rules, naming |
| `CHANGELOG.md` | What each version added, newest first |
| `examples/` | Complete capsules from the series reference cases, and two from a second solver |
| `diffsrc/` | Grayscale frames the published image diffs were measured from |
| `probes/` | Probe test records: what models could and could not read from each capsule |
| `tools/` | Python for building and checking capsule artifacts |
| `macros/` | Java macros for Simcenter STAR-CCM+ export |
| [`adapters/acusolve/`](adapters/acusolve/README.md) | An adapter for Altair AcuSolve that writes the package the extractor reads |
| `assets/` | Figures used by the series |
| [`docs/why-a-capsule/`](docs/why-a-capsule/README.md) | Why a Simulation Capsule, in five steps: the argument, what models did with one, and how to try it |
| [`docs/side-runs/`](docs/side-runs/README.md) | Side Runs, one article per folder with its text, figures, data and scripts, and an index that ties each to its capsule |

## Validation

A capsule gets checked twice, by a program and by a reader.

The program is [`tools/check_capsule.py`](tools/check_capsule.py), which turns the
mechanical parts of the SPEC into forty-eight checks: standard library only,
nothing to install. A capsule runs the checks its layers call for, and
[`tools/README.md`](tools/README.md) says which. Every capsule in `examples/`
runs through it on every push.

```bash
python3 tools/check_capsule.py examples/capsule_*/          # errors fail, warnings show
python3 tools/check_capsule.py examples/capsule_*/ --strict # warnings fail too
python3 tools/capsule_ledger.py examples/capsule_*/ --markdown
```

The validator carries its own regression test.
[`tools/test_check_capsule.py`](tools/test_check_capsule.py) asserts that the jet
capsule, as it was first published, fails in exactly two places, and that every
check fires on at least one fixture. A check that has never failed has not been
verified, it has only been quiet.

The reader is a language model. Before a capsule is published it is handed whole to
one, in a fresh conversation, and asked narrow questions whose answers can be
checked against the files. [`probes/`](probes/README.md) holds those sessions and
the capsule defects they caught, including the one that this validator now
catches automatically.

The current capsules, `examples/capsule_*/`, pass clean, `--strict` included. They did not always: the
schema divergence between capsules written before the schema was closed is recorded
in [`examples/README.md`](examples/README.md), and it was settled before the first
comparable pair went out. The capsules as the posts shipped them are kept byte for byte
under `examples/as-published/`, and there the validator still warns about the old
form. That is the record, not a regression, and it is why the commands above name
`capsule_*/` and not `*/`.

## Status

The specification tracks the series and is incomplete by design: layers are
specified as their tutorial publishes. Parts 1 to 9 are out (7a, 7b, 7c, 8a,
8b, 9a, 9b), and Part 6b with them. Everything from `setup.txt` through `views/` is
settled, and so is the `diff` extension of 4.7. Section 4.8, the manifest, is
still marked provisional. The transient layers, `signals/` and `modes/`
included, and the disclosure audit are still moving.

Breaking changes to settled layers get a version bump and a note in `SPEC.md`.

## Related

[starccm-javadoc-mcp](https://github.com/pacoEzq/starccm-javadoc-mcp) (same author) is the other half of the idea: that repository teaches a model to write a simulation, this one teaches it to read the results.

## Contributing

Issues are welcome, particularly ports to other solvers and cases where the format
breaks down. If you build a capsule for a case of your own and something in the spec
did not fit, that is worth an issue even without a fix attached.

## License

Two licenses, because this repository holds two kinds of thing.

| What | License |
|---|---|
| `tools/`, `macros/`, the code in `adapters/`, `cases/` and `probes/`, the `.py` scripts and `.java` macros in `docs/` | [MIT](LICENSE) |
| `SPEC.md`, `README.md`, `examples/`, `assets/`, `docs/` (articles and Side Runs: text, figures, data), and what is not code in `adapters/`, `cases/` and `probes/` (text, specifications, data) | [CC BY 4.0](LICENSE-DOCS) |

The code is MIT so you can run it, fork it and ship it inside your own
workflow without asking anyone. The specification, the example capsules and
the documentation are CC BY 4.0, which asks only that you credit the source
when you reproduce or adapt them. `CITATION.cff` says how.

Both licenses cover what is in this repository. Neither reaches the capsules
you build by following the specification. Those are your data, and nothing
here claims a share of them.

---

Personal project by [Francisco Ezquerra Larrodé](https://github.com/pacoEzq). The
tutorial series it accompanies is published on the Simcenter community forum. Views
are my own.
