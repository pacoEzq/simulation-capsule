# Simulation Capsule specification

**Version 0.30. Draft.**

This document defines what a Simulation Capsule contains and how its parts are
named, so that a capsule built from one solver and one case is legible to a model
that has never seen either.

Layers marked **settled** have shipped with their tutorial and should not change
without a version bump. Layers marked **provisional** are subject to change as
their part is written.

Each artifact is defined by what it carries and why, in terms no solver owns.
Where a definition needs a solver to become concrete, a recipe follows it under
**Recipe (Simcenter STAR-CCM+)**. A recipe is one way to meet the definition, not
the definition: a capsule built with another solver meets the same definition by
its own route.

The repository ships a validator, `tools/check_capsule.py`, whose checks cite the
section of this document they enforce. Where a check has no section to cite, the
check is wrong, not the document.

---

## 1. Scope

A capsule describes one simulation case. Comparisons between cases live in
`diff/`, which references two capsules rather than merging them.

The capsule is a directory, not an archive. It may be zipped for transport, in
which case the archive expands to `capsule_<alias>/` and subdirectories are
preserved. Flattening `views/*.png` into the archive root breaks the contract.

## 2. Naming

**Directory root.** `capsule_<alias>/`

The alias is neutral: never a project name, a customer, or a program. It follows
the case, not the geometry, so a case run at two Reynolds numbers gets two aliases.
The published examples use `capsule_ahmed25_re1e6`, not `capsule_ahmed25`.

**Files.** `snake_case`, lowercase, with the extension declaring the format. No
spaces, no dates in filenames, no `_final_v2`.

**Keys.** `snake_case` throughout JSON. Keys are stable across cases where the
quantity is the same; a capsule may omit a key it has no value for, but must not
rename it.

**Minimum.** `setup.txt`, `summary.json` and, in a capsule that declares 0.23
or later, `manifest.json` (4.8). Every other layer may be absent. A directory
without them is not a capsule, because nothing in it anchors the case,
nothing in it can be checked and nothing says what built it.

**Nothing else.** The capsule contains the artifacts defined in section 4 and no
others. No file may be present that this specification does not name, no file may
be empty, and nothing inside is addressed to the author: no placeholders, no
`TODO` markers, no residue of the draft that produced it. Documentation about a
capsule, notes to the reader, license files and anything else addressed to a human
belong outside the directory, because the capsule travels whole and everything
inside it is spent from the token budget. A `README.md` sitting next to
`summary.json` is a contract violation, not a courtesy.

### 2.1 Naming a capsule

An alias is an identifier, not a record. It names what distinguishes this
capsule from the others it will sit beside; everything else about how it was
made is inside, in `environment` (4.2.1) and `manifest.json` (4.8). Seven rules
cover every case so far.

**A capsule on its own** is `capsule_<case>`, the case with the parameter
that defines it: `capsule_naca0012_aoa5`, `capsule_cube_re0300`. Nothing
about the solver, the mesh or the build goes in the name. A capsule built with
another solver, alone in its repository, is still `capsule_cube_re0300`.

**A sweep** adds the swept variable to every alias, zero-padded to the width
of the largest value so the names sort in parameter order:
`capsule_cube_re0100` to `capsule_cube_re3000`. A decimal point is written
`p` (`a13p3`), a power of ten `e` (`re1e6`) and a minus sign `m`, before the
digits it negates (`am5` for an incidence of -5 degrees). A single case
carries its number unpadded, `capsule_cube_re200`.

**Two parameters in one alias** go from what is built to what flows:
geometry, attitude, flow parameter, as `capsule_delta65_a13p3_re1e6`
already does. In a sweep over two of them each is padded to its own width,
and `sweep.parameter` and `sweep.value` are lists in the order of the
alias.

**A pair or family that varies something other than the case** keeps the
alias on the reference and adds, on each variant, a suffix naming the
variable and its value: `_ofm` for a second solver, `_m2` for a second mesh,
`_single` for a second precision. The order is fixed: domain, solver, mesh,
precision, layer, replica (`_h40_ofm_m2`). A domain suffix names the extent that
differs and its value in reference lengths, `_h40` for a half-height of 40.
The suffix repeats what `summary.json` already states, on purpose: the
Reynolds number in `re0300` is also a key inside, and the alias is where a
reader sees the variable before opening anything.

**A capsule that adds layers to a published one** never takes its name. Two
capsules with different content do not share an alias, even when one holds
everything the other does: a reader who has the first and is handed the
second must see from the name alone that there is more inside. The base keeps
its alias; the new one adds a suffix naming the layer folder the base lacks,
`capsule_cylinder_re0100_modes` for the cylinder with `modes/` and
`snapshots/`. When several folders arrive together, the suffix names the one
the others derive from: snapshots are rendered from the modes, so `_modes`.
The layer goes after the precision and before the replica
(`_ofm_modes_rep02`).

The same holds for the audit of 4.10, which is one file and no folder. A
published capsule that is given `disclosure.json` takes `_audited` until
it is cleared and `_cleared` from then on. The suffix goes where a layer
goes, after any layer the alias already names. A capsule first published
with its audit needs no suffix: there is no other to tell it from.

A suffix never reuses the letter of a parameter of the same alias. Where
it would, the suffix is spelled out: `_mesh2` next to a Mach number `m2`,
as a replica is always `_rep<nn>`.

**A replica** is another realization of the same case, same parameters and
same build, that differs only in what seeds it: an initial perturbation, a
random inflow. It is not a swept variable, since no reader orders the cases
by it, and it has no reference to be a variant of. Every member of the set
carries `_rep<nn>`, padded to the width of the set, after every other suffix:
`capsule_<case>_th30_re0800_rep07`. The seed is a value, not a name: it goes
in `summary.json` as `realization { index, count, seed }`, where `index` is
the number the alias carries, counted from 1, and `count` the size of the
set.

**A solver code** is the short form of `environment.solver`, three
lowercase letters. The table lists the codes defined so far; the product name
is written as its vendor writes it, the same string `environment.solver`
carries. A solver not listed here takes a code of the same shape. Until the
table catches up, the capsule says what the code stands for:
`environment.solver` carries the product name.

| `environment.solver` | code |
|---|---|
| Simcenter STAR-CCM+ | `scm` |
| OpenFOAM | `ofm` |
| Ansys Fluent | `flu` |
| COMSOL Multiphysics | `cms` |

A suffix that does not name a variable is not an alias: `_b`, `_v2`,
`_final` and `_new` say that something differs without saying what, and the
validator may warn on them.

## 3. Global rules

### 3.1 Nondimensionalization

Every scalar, coordinate, time and frequency is a dimensionless group. In practice:
coefficients rather than forces, $x/c$ or $x/D$ rather than meters, $St$ rather than
hertz, $tU/L$ rather than seconds. Deltas are dimensionless too; a difference
between two coefficients is a coefficient.

The reference quantities used to nondimensionalize are themselves part of the
capsule, in the `reference` block of `summary.json`. A model that cannot recover
$U_\infty$, $L$ and $\rho$ cannot check anything.

A dimensional quantity is allowed only where no meaningful group exists, and it is
declared by where it lives and how it is named:

- It lives in `reference`. A key with a unit suffix anywhere else in the capsule
  is an error.
- The key carries the unit as a suffix: the SI symbol in lowercase, joined with
  underscores, and a trailing digit for a power. The value is a bare number.
- `_per_` for division is recommended, `velocity_m_per_s`, not required. Inside
  `reference` a suffix is accepted as written, `velocity_m_s` and `density_kg_m3`
  included: the block already declares its keys dimensional, and the root of the
  key names the quantity.

```json
"reference": {
  "length_scale_D_m": 0.05,
  "u_inf_m_per_s": 12.0,
  "rho_kg_per_m3": 1.184,
  "mu_pa_s": 1.855e-5,
  "re_D": 38300
}
```

Dimensionless groups such as `re_D` may sit in the same block and carry no suffix.
Angles are groups already: `alpha_deg` declares the convention, not a dimension,
and may appear anywhere in the capsule. Machine time, such as solver seconds,
is not a flow quantity and belongs in `manifest.json` (4.8), not here.
No other encoding is accepted: not a `{value, unit}` object, not a bare number with
the unit in prose, not a separate map of units. The suffix is the one form that
survives every place a key can end up, including a CSV header, a table in a report
or a model quoting the key back.

The capsules published with Parts 2 to 6 predate this rule: two use an object
form for their reference quantities, three carry bare numbers. They are kept as
published, byte for byte, under `examples/as-published/`, and the validator
reports their form as a warning. Their migrated copies, derived by script and
subject to `--strict`, are the ones under `examples/`. The pair is the record of
how the format got here, and the transformation between them is reproducible.

`examples/as-published/` holds every published capsule, not only those five.
A capsule enters it when the post that links it is published, as a copy, and
from then on no byte of that copy moves: `examples/frozen.sha256` lists every
file with its hash. The capsule under `examples/` is the current one. For
Parts 2 to 6b it was derived from the published one as the format moved on;
from Part 7 on it is the same capsule, byte for byte. A later capsule of the
same case that holds something else takes another name (2.1).

### 3.2 Character set

UTF-8. Plain hyphen only: en dashes, em dashes and the Unicode minus sign
(U+2212) break expression parsers in several solvers, including STAR-CCM+, and have
no place in a machine-read artifact.

JSON artifacts are strict JSON (RFC 8259). `NaN`, `Infinity` and `-Infinity` are
not numbers there, although some parsers accept them: a value that is not known is
written `null`, and the reason is said beside it.

### 3.3 Images

PNG, 1024 px on the long edge. PNG files carry no text chunks, no `eXIf` and no
`tIME`: software, author, path and date metadata leak provenance and cost
nothing to strip.

**Layout.** An image is three bands: the title on top, the field in the
middle, the colorbar below. Nothing is drawn over the field: no title, no
colorbar, no axis triad, no logo. Whatever covers the field hides values a
reader may need, and a reader cannot tell a label from data. The
orientation is written in the title (`seen from +z, x right, y up`), not
drawn.

The image keeps a margin of 20 px on its four edges. The field fills the
width less the two side margins, and the height of the image is the sum of
the three bands, 20 px between consecutive bands and the top and bottom
margins, and nothing else. The shape of the image follows the field, so
a wide wake is a wide image, and a reader is not handed empty bands to read.
A field taller than it is wide makes the height the long edge and puts the
colorbar on the right.

**Lettering.** One sans-serif family for the whole series, upright, dark
on the background. At 1024 px on the long edge, the title is set at 22 px,
the colorbar label and its tick values at 20 px, and no text at less than
18 px. A title that does not fit is broken into lines, at most four; it is
never set smaller to fit. The colorbar is labelled with the key of the field
as the CSV of the same layer names it, never with a name internal to the
chain. `manifest.json` writes that key as `field` beside the `colorbar`,
once for each image: where several entries describe the same image one of
them is enough, and two that carry it agree. Where a table stands beside the
image under the same name, as a plane and its CSV do, `field` is one of its
columns. An image with no table of its own, such as a view, still writes a
key, in letters, digits and underscores and not the name the solver gives
the field; where a table of the capsule holds that field, the key is the
name of its column. The label drawn
on the image is not declared a second time: it is in the image, and
`tools/read_colorbar_label.py` reads it there and compares it with `field`.

**Background.** The background is a neutral grey that no colour of the
colorbar can be taken for: its CIEDE2000 distance to every colour of the bar
is at least 20. The body, and any region without data, take the background.
For `viridis` and `cividis` the series uses `#f2f2f2`, at least 25.8 from
either bar. It sets the image apart from a white page, and it does not
compete with the ends of the bar. A field view is not drawn with a bar in
shades of grey: no grey background can be told from it. Where another kind
of image still uses such a bar, its background is `#aff6e7`, 20.0 from every
grey of the 8-bit sRGB ramp.
`manifest.json` declares the background, as `"background": "#f2f2f2"` next
to the colorbar.

Every image carries a burned-in title declaring the case, the plane or camera, the
field, the range, the orientation, the regime and the span. Regime is steady or
unsteady. Span is the iteration range a steady render represents, or the
nondimensional time window of an unsteady one. The title is part of the artifact:
a view whose scale is only in the surrounding prose stops being self-contained the
moment someone forwards the file.

The case is named as the folder of the capsule is, `capsule_<alias>`, in
every layer, so that a title found alone leads back to its capsule and two
capsules of the same flow are told apart. The title keeps one order, a line
for each group:

```
capsule_cylinder_re0100_modes, unsteady, plane z0 seen from +z, x right, y up
v_over_U, mode 1 (pair 1), signed, zero at mid-scale
fixed range -3.25 to +3.25, same for both drawn modes
pod over tU/D 105.5229 to 299.8992, 1943 snapshots
```

Case, regime, plane or camera and orientation; field; range; how the values
were formed (3.6). A layer that needs a word more adds it to its own line.
The fourth line states how the values of that image were formed, taken from
the image's own layer and never from a default of the capsule: an
instantaneous view says it is instantaneous, and when, even where the other
layers of the same capsule are time means.

Regime belongs in the title for the same reason. A filename travels without
`setup.txt`, and a name that mentions a limit cycle can be read as a transient run
when the case converged to a steady limit cycle of the iterative solver. One of
four readers in the Part 6 probe made that inference, and every later error in its
answers followed from it.

Colormaps are lightness-monotonic: along the bar, L* only rises or only falls.
Rainbow maps invent structure that is not in the data and mislead a model
reading pixel values as magnitudes. The property is what the capsule
promises; the map that delivers it is whatever the producing software has or
the adapter builds, and `manifest.json` names it as that software names it.
A name from another library proves nothing about the image: `viridis` in a
manifest means the solver shipped a map by that name or the chain built one
with those control points, not that the author meant something like it.
A map shipped by the solver under a name that promises uniform perception
can still break the rule: Simcenter STAR-CCM+'s `blue-red uniform
perception` rises from L* 37 to 83 and falls back to 56 along the bar. The
rule is checked on the bar, not on the name.

**Recipe (Simcenter STAR-CCM+).** Import `viridis` as a colormap file and
select it on the scalar bar; leave `blue-red uniform perception`.

A signed field, one whose values are as meaningful below zero as above (a
fluctuation, a mode, a vorticity), keeps a lightness-monotonic map. Its range
is symmetric, `-a` to `+a`, so zero sits at the middle of the bar, and the
title says so (`signed, zero at mid-scale`). A diverging map gives `+a` and
`-a` the same lightness, and a reader that takes lightness as magnitude loses
the sign. `manifest.json` marks its colorbar `"signed": true` next to the
range. A velocity component across the stream is a signed field, and so is
every component in a box with no stream. The component along the stream is
not, because it is read against the value of the stream and not against
zero, and neither is a magnitude.

A signed field drawn in discrete levels uses an odd number of them, so
that zero falls inside the middle level. With an even number zero is the
border between two levels, and the noise around it flips between two
colours. In an 8-bit PNG the count is 255: each level keeps a gray value of
its own, which 257 levels cannot. `manifest.json` declares the count in
the `levels` of the colorbar.

**Recipe (Simcenter STAR-CCM+).** Set the levels of the scalar bar to 255
and its range to `-a`, `+a`.

Colorbar ranges are fixed and declared, never autoscaled per image. Two images of
the same field with different autoscaled ranges cannot be compared, and a model has
no way to detect the mismatch.

### 3.4 Declared extensions

Some capsules carry an artifact that describes something other than their own case.
A capsule declares those with `extensions`, an array of names in `summary.json`:

```json
"extensions": ["diff"]
```

The declaration lives in `summary.json` and nowhere else. A validator reads that
file first, and discovery cannot depend on the file being discovered.

An extension is optional and additive. A capsule that declares none is a capsule of
section 4, unchanged, and every capsule valid under 0.2 is valid under 0.3. What an
extension adds is checked only when it is declared, with one exception stated in
4.7: an instrument directory is refused whether or not anything is declared.

Defined so far: `diff` (4.7).

### 3.5 Token budget

A capsule is token-budgeted: it is measured file by file, and the whole is held
to a declared target. The series works to 95,000 tokens for a complete capsule,
counted and not estimated: the tokens a Claude model reports for the files,
images included. That is a little under half of a 200,000-token window, and
the rest stays with the conversation that uses the capsule. Cost alone admits
nothing: each file earns its place by the question it answers.

Until 0.17 the target read 60,000 tokens and the weights were estimates, at
rates of characters per token chosen beforehand. Counted on every capsule of
this repository, the same files cost 1.58 times the estimate, and the target
moved with them: 60,000 times 1.58, in two figures. No capsule grew; the
count did. The factor is one number for a whole capsule and not the same for
every file: text costs about 1.7 times what was estimated and an image less
than was, so a capsule of many images moved less than one of long tables.

The target is a design budget, not a gate. A capsule may exceed it when no layer
can be cut without losing its question; the ledger reports the excess and the
validator does not refuse it. Weights are measured by `tools/capsule_ledger.py`
at the rates it declares, and recorded per file in `manifest.json` where the
capsule carries one (4.8). The rates are measured ones, characters per token
for each kind of file and tokens per image, and the ledger names the
tokenizer and the date they were measured with
([`examples/token-ledger.md`](examples/token-ledger.md)). Another tokenizer
is another column of the ledger, not another budget.

### 3.6 How each value was formed

Every value in the capsule says how it was formed, in the place a reader finds
it. A run that reached a fixed point publishes values. A run that did not
publishes statistics, and a statistic travels with its window (4.2.2). A file
that holds a field rather than a scalar, a plane, a sample or a view, declares
whether it is one instant or a statistic, and over which iterations or which
nondimensional time window: in the header comment of a CSV, in the burned-in
title of an image (3.3). The names are those of 4.2.2.
Written out, a span reads `over iterations <a>-<b>` for a steady run and
`over tU/L <a> to <b>` for an unsteady one, with the reference length named
as the case names it (`tU/D`, `tU/c`). A field held at one phase reads
`phase_mean at phase 0.25 of cl, 32 cycles over tU/D <a> to <b>`, and the
render of one instant `instantaneous at tU/D <t>, phase <p> of <reference>`.

**In space.** A value read at a point of the field says how it was taken
there: `cell`, the value of the cell that holds the point, or
`interpolated`, a value formed at the point from the cells around it. The
two differ wherever the field changes across a cell, and most where the
point lies on a face, an edge or a corner of the mesh. There no single cell
holds it, the solver picks one, and the value it returns belongs to the
centre of that cell, half a cell away. A sampling grid laid over a regular
mesh puts its nodes there whenever the spacings divide, as it put both
probes of the cylinder. A `cell` value read at such a point names the
centre of the cell it came from, where the chain can know it.

Values are taken in one of three ways, and the layer says which:
`values of the cell holding each node`, `values interpolated to the nodes`,
or `values at the solver's nodes`, for a solver that stores its solution at
the nodes of its own mesh and is read there without interpolation. In JSON,
`sampling` takes `"cell"`, `"interpolated"` or `"node"` (4.2). Two layers that match row by row, a mode and its
plane, or a probe and the node of a plane at the same place, take their
values the same way; where they cannot, both say how, and a reader who sets
one against the other knows they need not agree.

Two artifacts of one capsule may be formed differently, and often are: the
scalars of a run judged by window statistics are window means, while its planes
are a snapshot at the last iteration. That is not a defect. Leaving the reader
to guess which is which is.

**Said twice, the same.** Where the manifest says in words how the values
were formed, in `formation` under `body` (4.8), it says what `summary.json`
holds. A span of time given for the scalars is one of the spans
`summary.json` declares, to the decimals written, and a span of iterations
holds as many iterations as one of them (`_window_iterations`).
`at iteration <n>` names the last iteration of the run. A field called
instantaneous says at which iteration or time. A state of 4.2.3 named in
`regime` is the `status` of `convergence`. A field may be a statistic over
another span than the scalars, so the span of a field is not compared. From
0.27 on.

The digits of a value are the ones the chain computed, and they claim no
accuracy. What a value is worth is said next to it: its `_sd` and its window,
and the `discretization` block. A reader quotes a value to what those support.

---

## 4. Artifacts

### 4.1 `setup.txt` (settled)

The solver's own account of how the case was set up, trimmed to what a reviewer
audits: regions and boundaries with their conditions, physics models, material
properties, solver settings, stopping criteria and the reports that feed
`summary.json`. What styles the output rather than defines the run (scenes,
colours, layout) is removed.

It is the one artifact written in the solver's own vocabulary, on purpose. Every
other file translates the case into neutral terms; `setup.txt` is the original
those translations are checked against. A solver that keeps its setup in several
input files ships them as one text, each part under a line naming the file it
came from.

This is the highest-exposure artifact in the capsule. It names boundaries, models,
material properties and often the geometry. It is the first thing to audit before a
capsule leaves the building.

**Recipe (Simcenter STAR-CCM+).** The `TrimReportForAI` macro in `macros/` trims
the HTML summary report, 400 to 900 KB or roughly 100k to 200k tokens, by 90 to
95 percent. Measured over the five published capsules, the trimmed file weighs
5.7k to 11.9k tokens; per-case figures are in `examples/token-ledger.md`.

**Compact notation (optional).** `setup.txt` may be written in a compact
notation that says the same thing in fewer tokens. It is lossless: it decodes
to the plain form byte for byte, and the plain form stays valid. Five rules,
each undone exactly by the decoder:

1. A banner trio, a line of 60 `=`, the title and another line of 60 `=`,
   becomes `== TITLE ==`.
2. Two spaces of indentation per tree level become one.
3. A property line `  Key: value` is joined, after a TAB, to the node line
   it follows. The plain form lists a node's properties right after the
   node, before its children, at a flat two-space indent, so a property
   belongs to the node line it follows. A property is never joined to a
   section banner.
4. A subtree identical to an earlier subtree of the same name becomes
   `Name ^A > P`, where `A > P` is the shortest tail of the earlier
   subtree's ancestor path that names it unambiguously. It resolves to
   exactly one earlier subtree: a subtree whose full path and name occur
   more than once is never the target of a reference.
5. Three or more consecutive sibling lines that differ only in numbers in
   arithmetic progression become `@k=0..N template`. A number that changes
   is written as an `{a:b}` slot, which holds `a + k*b` on line `k`; a
   number that does not change is written as it is, the same on every line.

A compact `setup.txt` opens with this header, verbatim, so the reader learns
the notation from the file itself:

```
[Notation of this report]
== Title == : a section banner.
Indentation: one space per tree level.
A TAB after a line starts a property (Key: value) that belongs to that line.
Name ^A > P : this node repeats, unchanged, the earlier node Name found under the path A > P (the shortest path tail that names it unambiguously).
@k=0..N template : N+1 sibling lines; on line k, each {a:b} slot holds the number a + k*b, and every number written plainly is the same on all lines.
[/Notation]
```

`tools/setup_v2.py` encodes and decodes it, and refuses to encode unless the
result decodes to its input. Over the 12 `setup.txt` in `examples/`, the round
trip is exact with and without the header, and the compact form is 14.1
percent smaller in bytes without the header and 12.3 percent with it (the
header adds 483 bytes). On `capsule_cylinder_re0100` a reader model answered
24 questions about the setup, 12 on values, 9 on which section holds a setting
and 3 on a node's direct parent, three times over each form, with the header
inside `setup.txt`. The compact form, 9854 tokens against 12340 (20 percent
fewer), got 72 of 72 right; the plain form got 66 of 72, all six misses on
section questions (21 of 27). No answer the plain form got right was lost in
the compact one. That is one case, one reader model from the same family as
the model that designed the notation, and only 3 direct-parent questions; why
the plain form missed was not probed. It was measured with an earlier header
whose template line read `in each {a:b} slot, line k holds the number a + k*b`;
the body of the file is the same as `tools/setup_v2.py` writes now.
The record is [probes/setup-notation_cylinder_re0100.md](probes/setup-notation_cylinder_re0100.md).

### 4.2 `summary.json` (settled)

Global scalars: the case anchored in numbers a model can quote and check.

The schema is case-driven, not fixed: a case that measures a moment has a moment
key and a case that does not has none. A key names the quantity, never the
instrument that measured it. `cd`, `cp_base` and `x_reattach_D` mean the same
thing whichever solver, report or script produced them, which is what makes two
capsules comparable key by key (section 2). The instrument is recorded beside the
value where it matters, as `probes.<name>.report` does. A probe is named by the
quantity and the place, `u_over_U_axis_x2D`; a prefix that belongs to the
instrument's own object names stays in `report`. Free-text values, such as
`convergence.solver`, may use the solver's own terms.

What is fixed is that every key is nondimensional per section 3.1, and that the
`reference` block is present.

**Version.** From 0.23 on, `summary.json` carries `spec_version`, the version
of this document the capsule was built to, written as the head of this
document writes it (`"0.23"`). It is the contract of the capsule, not its
provenance: it says with which vocabulary every other file is read, and a
reader opens it first. `manifest.json` repeats it (4.8) and the two agree.

**Profile.** Next to `spec_version`, `summary.json` may carry `profile`, the
list of the vocabularies the capsule is written in. A vocabulary of one
physics is a profile: its named quantities, the members it asks of
`reference`, the closures the validator can recompute, and its features.
What is in no profile is the core, and it holds for any field solved on a
mesh. This document defines one profile, `fluids`, the vocabulary it has
used so far: forces and their split, pressure, the wake, mass, the Reynolds
and Strouhal numbers. A capsule that declares no profile is read as
`["fluids"]`, so no capsule written before changes its meaning. A profile
adds keys and checks and never relaxes a rule of the core, and a key belongs
to the core or to one profile, never to two.

**Force coefficients.** `cd` is the drag of the body over the dynamic pressure
and the reference area: the whole traction on the wall, pressure and viscous,
projected on the drag direction. Where it is split, `cd_pressure` integrates
the pressure over the wall, relative to the reference pressure, and
`cd_friction` integrates the wall shear stress, the tangential part of the
viscous traction, both projected on the drag direction. The normal part of the
viscous traction belongs to neither. In incompressible flow it vanishes on a
no-slip wall, so a nonzero value there is numerical, not physical, and it is
still part of `cd`. Where it exceeds 0.1% of `cd`, the capsule carries it as
`cd_viscous_normal`, and `cd = cd_pressure + cd_friction + cd_viscous_normal`.
A split without `cd_viscous_normal` states that `cd = cd_pressure + cd_friction`
to within 0.1%. The same split holds for every force coefficient a capsule
carries.

**A model with a symmetry.** A case may be computed on part of the body,
closed by a symmetry condition. The capsule describes the whole case and
says which part was computed:

```
symmetry { modeled, planes, not_applicable, note }
```

`modeled` is `half` or `quarter`. `planes` lists the planes of symmetry as
the header of a plane names its plane, `y_D = 0`. Every coefficient, and
the reference area behind it, is that of the whole body: the force on the
part computed over the area of that part is the same number. A quantity
the symmetry fixes in place of the flow, the force across the plane or the
frequency of a wake that cannot shed, is omitted, and `not_applicable`
lists the keys left out, so that their absence reads as a statement. `note`
says in one sentence what the symmetry rules out.

A table or a view covers the part computed. Nothing is mirrored into a
file; a reader mirrors by the planes named here.

A symmetry that suppresses the regime expected of the whole body does not
change `regime_expected` (4.2.3). The run ends `converged` on the symmetric
branch, `fixed_point_against_regime_expected` is `true`, and `note`
says that the fixed
point exists because the model cannot break the symmetry.

**The Reynolds number** is `re` in `reference`, with the length scale it uses
named in the key of that scale (`length_scale_D_m`, `chord_m`). A sweep that
varies it also carries `sweep.parameter` and `sweep.value`, which repeat it on
purpose. Capsules published before 0.8 carry it as `reynolds_number`,
`reynolds_L` or `re_cr`; they stay as published, and a reader meets the
variants in `examples/README.md`. A capsule of the `fluids` profile that
declares 0.28 or later and has no `re` in `reference` is reported. The other
members a reader needs to form it have one name each: `velocity_m_per_s`,
`density_kg_per_m3` and `dynamic_viscosity_pa_s`, with the length scale named
above. A reference area and a moment reference are written when a published
coefficient uses them.

**Frame.** `frame` says what the axes are: `x`, `y` and `z`, one phrase each,
`handedness`, `right` or `left`, and `origin`, the point of the body or of
the domain where the coordinates are zero.

**Domain.** `domain` gives the extent of the computational domain along
each axis, in reference lengths, as pairs: `x_L: [-20, 80]`,
`y_L: [-40, 40]`. A study of the domain (4.2.4) names this one by the value
it carries in `sizes`.

**Time step.** A transient run carries `time_step`:

```
time_step { tU_over_L, steps_per_period, courant_max, courant_mean,
            courant_statistic, courant_definition }
```

`tU_over_L` is the time step of the solver in reference times, taken from the
setting of the solver and the reference of the card, never from the interval
between samples of a signal: a monitor that does not write at every step
does not show the step. `steps_per_period`, in a periodic run only, is the
mean period over the step. `courant_max` and `courant_mean` are the
convective Courant number of the fluid, the largest over the cells or nodes
and the volume mean, the two together because the largest is set by one
cell, most often the smallest at a wall, and the mean says how the rest
stands. `courant_statistic` says over which step or window they were taken
(4.2.2). `courant_definition` names the field of the solver and its formula,
always, because solvers form the number in different ways. A text that
begins `UNRESOLVED`, the mark a chain leaves where it could not read the
definition, is not one, and the key is read as missing. A steady run
carries no `time_step`.

`steps` is the number of time steps the run took, and `end_tU_over_L` the
time of the last of them, in reference times. It is the instant of every
`instantaneous` value that names no other (4.2.2). A run that ends at a time
set before it starts ends by design: `end_tU_over_L` is what it has to say
of its stop, and it may leave `convergence` out (4.2.3).

**Numerics.** What a run was solved with is in `setup.txt`, in the words of
its solver. `summary.json` says it once more in words no solver owns, in
`numerics { space_order, time_order, limiter, subgrid_viscosity_max,
inner_iterations, inner_change_max, inner_change_key }`. `limiter` is `none`
or one line naming what limits the gradients or the fluxes, whether the
solver sets it by default or not. `subgrid_viscosity_max` is the largest
viscosity a model added to that of the fluid at any step, in units of the
fluid's, and is 0 in a run that resolves every scale. `inner_iterations` is
the number of iterations inside a time step, and `inner_change_max` the
largest change of the key named in `inner_change_key` over the last of
them, at any step, as a fraction of the change of that key over the step.
The name of a scheme shows none of these, and a reader who has only the
name takes the run for another.

**Sampling.** A derived quantity read off something coarser than the solver's
own cells declares it: `"cell"` for a cell or face value, or
`{"grid_spacing_D": 0.25}`, `{"line_points": 400}`, `{"wall_points": 180}`
for a value read off a sampled grid, line or set of wall points. In an
object such as `probes.<name>` the key is `sampling`; next to a scalar in a
flat block it is `<name>_sampling`. A derived quantity read off a grid cannot
show an order of convergence finer than that grid, and the reader needs to
know which it is before trusting a `p` in 4.2.4.
For a value read at one point, a probe, `sampling` is `"cell"`,
`"interpolated"` or `"node"` (3.6); a `"cell"` probe at a point on a face, an edge or a
corner of the mesh adds `cell_centre_D`, the centre of the cell read, where
the chain can read it. A value read off a grid, a line or a set of wall
points adds `values`, with the same words, to the object that names the
grid.

**Definition.** A quantity this specification defines is formed as it is
defined here. One formed otherwise, or one this specification does not
define, carries its definition beside it in one line, in terms of the keys
of the capsule or of the solver's field functions: `definition` in an
object such as `probes.<name>`, `<name>_definition` next to a scalar in a
flat block. A value that does not follow from the values beside it, and
does not say how it was formed, reads as an inconsistency even when it is
right.

`recirculation_length_D` is the distance, in reference lengths, from the
rear face of the body to the point of the wake centreline where the
streamwise velocity of the mean field turns from negative to positive for the
last time. The wake centreline is the line through the centroid of the body
along the free stream. A chain that forms it otherwise, as the largest
streamwise extent of the surface `u = 0` or the mean of the lengths of
instantaneous fields, says so in `recirculation_length_D_definition`.

**Expected values.** Where an accepted result exists for a scalar, the
capsule may carry it beside the scalar as `<name>_expected { value, ref,
difference }`, the form `regime_expected` has (4.2.3). `value` is the number
as its source gives it, in the nondimensional form of the key. Where the
source forms it with other reference quantities, `value` is converted to
those of the key, and `ref` gives the number as the source states it, the
equation or table it came from, and the conversion. `ref` names
the source so that a reader can find it, a DOI or the file it was read from
with its sha256, and says in a few words what kind of result it is.
`difference` is the scalar minus `value`. The chain that builds the capsule
reads the number from the source; it is never written from memory. One
number per key: a curve of reference is not carried, as the history it would
be compared with is not (4.9).

Where the accepted result is a history, the capsule carries no curve but
its distance to it: `<name>_history_expected { ref, rms_difference,
window_tU_over_L, samples }`. `rms_difference` is the root mean square of
the difference between the history of the run and that of the source over
the span, taken at `samples` instants. `ref` names the file that was read,
with its sha256, or the capsule the other history came from. A reader
cannot recompute this number: both histories stay outside.

A single scalar that aggregates a worst case is an antipattern. Where a distribution
matters, expose the distribution: a minimum cell quality alone says nothing useful
without threshold counts at several levels.

**Stations.** A scalar that belongs to one station of the capsule, a plane,
a section or a line, ends in the token that names the station:
`cp_min_x06` is read at the station of `planes/plane_x06.csv`. The token is
the stem of the station's file without its prefix, the one `plane_extremes`
uses (4.2.2), so the key leads to the rows it was read from. Nothing sits
between the quantity and the token: `tracer_max_x5`, not `tracer_max_at_x5`.

A new stem, and the token of a station with no file of its own, is the axis
held constant and its value in reference lengths, written by the number
rules of 2.1: `x0p6` for 0.6, `xm1` for -1. A probe keeps the reference
length in its place, `u_over_U_axis_x2D`, as above.

**Instants.** A run that neither repeats nor settles is read at instants
chosen before it runs, as a flow is read at stations chosen before it is
cut. An instant is a station in time. Its token is `t` and the time in
reference times, written by the number rules of 2.1: `t9` for tU/L = 9,
`t12p5` for 12.5. A scalar read at an instant ends in that token,
`enstrophy_t9`, with nothing between the quantity and the token. The token
says what it is, the value at that instant: it needs no `_statistic`, and
one that it carries is `instantaneous`. A table read at it carries the token
last in its stem, `planes/plane_z0_t9.csv`, and its header says
`instantaneous at tU/L 9` (3.6). `summary.json` lists them in `instants`,
each with its `token`, with `tU_over_L`, the time of the step that was
read, and with `reason`, one line saying why it was chosen. Instants are
few and each has a reason of its own. Instants spaced evenly to follow the
run are its history, and the history stays outside the capsule (4.9). A
value read where another has its extreme carries no token: it carries its
own `<name>_tU_over_L`, equal to that of the extreme.

**Candidates.** A capsule may carry `candidates`: the scalars its author
evaluated and did not publish, each with the reason. It answers a question
before a reader fills the silence. Asked for a boundary-layer thickness the
capsule does not hold, a reader that finds the entry and its cause says so
instead of estimating one.

```
candidates.<name> { status, value, note, published_as }
```

`<name>` is the key the scalar would have had, by the rules of this section.
`status` is `discarded` or `kept`. A `discarded` entry has `value: null` and
a `note` giving the cause in terms of the data: what was measured and which
criterion it failed. A `kept` entry records the check that sustained a
published scalar. The scalar is published once, under its own key, and the
entry names that key in `published_as`, its path from the root of
`summary.json` written with dots (`wake.cvp_circulation_x10`), instead of
repeating the value. An entry may hold the figures of its check under keys
of its own.

#### 4.2.1 `environment`

A root block declaring the software and hardware the numbers came from. Two runs of
the same case on two builds are two measurements, and the Part 6b pair showed how
far apart they can land: the same comparison measured in single precision moved
both changed pixel fractions by about 0.3 percentage points.

```
environment { solver, version, build, platform, precision,
              renders { scope, version, build, platform, precision } }
```

- `solver`: the product name as its vendor writes it.
- `version`, `build`: the release identifiers the solver prints for the session,
  copied as printed.
- `platform`: operating system and architecture of the run, as the solver
  reports them.
- `precision`: `single`, `double` or `mixed`, the floating-point precision of
  the build that ran.
- `renders`: present only when the images were produced in another environment
  than the run. `scope` lists the capsule directories whose files that environment
  produced, `["views/"]` for instance, and every directory it names exists in the
  capsule. The other keys repeat those of the render session; `solver` may be
  omitted when it is the same product.

**Precision is read, not remembered.** It comes from what the build or its
environment records, never from what the installation is believed to be.

**Recipe (Simcenter STAR-CCM+).** `version`, `build` and `platform` are copied
from the `Version:` line of `setup.txt`: `PresentationVersion`, `ReleaseNumber`
and `BuildArch`. The same line carries `BuildEnv`; a build whose `BuildEnv` ends
in `-r8` is double precision, and without the suffix it is the mixed-precision
default. `BuildEnv: clang20.1vc14.2-r8` is `double`, `BuildEnv: clang20.1` is
`mixed`.

Precision is a property of the build, not of the discretization, so it has one
place. The `numerics` block of before 0.4 held it, and is reported as a
leftover. The `numerics` of 4.2, from 0.28 on, is another block: it says what
a transient run was solved with, and holds no `precision`.

The manifest may repeat the precision, in its `session` or its `adapter`.
Where it does, it is the one `environment` declares.

#### 4.2.2 Window statistics

A run that does not settle to a fixed point publishes statistics, not values, and a
statistic without its window is a number nobody can check. Wherever
`convergence.status` (4.2.3) is not `converged`, every published scalar in `forces`,
`pressure`, `wake`, `probes` and `mass` carries its window with it, as a quintet:

| Key | Holds |
|-----|-------|
| `<name>` | the published value |
| `<name>_sd` | standard deviation of the sampled values over the span: the spread of the signal, not the uncertainty of the value |
| `<name>_window_iterations` | iterations the statistic spans, all pooled windows together |
| `<name>_n_windows` | number of windows pooled |
| `<name>_statistic` | how the value was formed |
| `<name>_sampling_interval` | optional: iterations or time steps between two samples, where they are not the `sampling_interval` of `convergence` |

An iteration mean of a run that never settles is not a time mean. A
component of a force that turns or changes sign can average to nearly zero
while the force does not, so a small mean of such a component is read next
to its `_sd` and to `time_mean_check` (4.2.3).

A statistic is formed over the samples `convergence` takes, one every
`sampling_interval`. A chain that forms it over others, every iteration
where the windows take one in ten, says so in `<name>_sampling_interval`.

`_statistic` takes one of eight values. Five describe a steady run judged over
iterations, three describe an unsteady run judged over physical time:

- `iteration_mean`: mean over the sampled iterations of the span.
- `window_min`, `window_max`: the lowest or highest value reached at any sampled
  iteration of the span.
- `window_min_max`: both, as a `[min, max]` pair.
- `instantaneous`: the value at the last iteration, or at the last time step;
  in a key that ends in the token of an instant, the value at that instant;
  in a key that carries its own `_tU_over_L`, the value at that time.
- `time_mean`: mean over the sampled time steps of the span.
- `time_rms`: root mean square of the fluctuation about `time_mean` over the
  same span; it is the spread of the signal, so a `time_rms` value carries no
  `_sd`.
- `phase_mean`: mean over the cycles of a window (4.9.1) at one phase of the
  reference signal, each cycle's value interpolated linearly in time as
  `phase_average.csv` does, node by node for a field. Written out, a span
  reads `phase_mean at phase <p> of <reference>, <n> cycles over tU/L <a> to <b>`.

Extremes carry no `_sd`: a minimum over a span has no spread of its own to report.
The quintet of `cp_min` is therefore four keys:

```json
"cp_min": -2.029315009840153,
"cp_min_window_iterations": 4000,
"cp_min_n_windows": 2,
"cp_min_statistic": "window_min"
```

An extreme says where it was read. `<name>_at` is its position in reference
lengths (`{"x_D": ..., "y_D": ..., "z_D": ...}`), `<name>_sampling` how it was
read (4.2, **Sampling**), and `<name>_singular` is `true` when that place is
on a sharp edge or a corner, or in the first cell or node beside one. A
singular extreme depends on the cell size there and is not compared between
meshes. `cp_stagnation` is the pressure coefficient at the stagnation point,
not the largest on the body; the largest, where it is published, is
`cp_max`. In a capsule that declares a version before 0.28, `cp_stagnation`
may be the largest on the body.

`_window_iterations` counts the whole span, two windows of 2000 iterations give
4000; `convergence.window_iterations` is the length of one window.

**Angles.** The mean of an angle is circular. A key that declares an angle
by its suffix, `_deg` or `_rad` (3.1), and carries `iteration_mean` or
`time_mean`, holds the direction of the mean unit vector, `atan2` of the
mean sine and the mean cosine. Its `_sd` is the circular standard
deviation, `sqrt(-2 ln R)` with `R` the length of that mean vector, in the
unit of the key. The arithmetic mean of a direction that wraps is an angle
the flow may never have taken. Written out (3.6), the statistic reads
`circular time_mean`.

**Time windows.** A statistic over physical time declares its span as
`<name>_window_tU_over_L: [a, b]`, the nondimensional start and end of the span
with the reference length of 3.1, and `<name>_n_windows` as before.
`_window_iterations` is for spans measured in iterations; a key carries one or
the other, never both, and which one is a property of the run (4.2.3
`time_basis`), not of the key. Probes and plane extremes carry the same
keys unprefixed.

A quantity that is itself a duration, an instant or a count of steps
carries its basis in the key, as a span does: `_iterations` or
`_tU_over_L` (`period_iterations`, `period_tU_over_L`). A bare `period` is
not a key. This is the single form of 3.1 applied to time: no separate
field next to the value states the basis.

**Periodic content.** A time-accurate run whose flow sheds or oscillates
may write two blocks of the `fluids` profile. `window` is the window of
whole periods of the reference signal, cut as 4.9.1 cuts it and written
with the keys of `signals.json`: `reference`, `search_tU_over_L`,
`window_tU_over_L` and `n_periods`, and `method`, the rule that placed the
ends. `temporal` holds the scalars formed over that window, the Strouhal
number `st` and the amplitudes of the reference signal. Each carries three
companions: `<name>_window_tU_over_L`, its span as any statistic over
physical time declares it; `<name>_n_periods`, the whole periods in that
span, in the place of `_n_windows`; and `<name>_statistic`, a form over whole
periods (`whole_periods_per_time`, `mean_peak_to_peak`,
`mean_half_peak_to_peak`), outside the eight values above, which are formed
sample by sample. The ends of a span are not written a second time as
`_t_start` and `_t_end`, nor its periods as `_n_cycles`. `signals/` uses the
same window (4.9.1).

**One span, or a note.** The statistics of `summary.json` share one span
unless the capsule says otherwise. Where two published statistics span
different iterations or times, `summary.json` carries `windows_note`, one
sentence naming which quantities use which span and why. A quantity is
published over one span only: a value of the same quantity over another
span is not a sibling key. Where it is worth keeping it is a candidate
(4.2), `discarded`, with its span in the note. A field is apart: a plane, a
sample or a mode declares its own span in its header (3.6, 4.9.1) and needs
no note.

**Probes.** `probes.<name>` is an object and carries the same keys unprefixed:
`value`, `sd`, `window_iterations`, `n_windows`, `statistic`, next to `position_D`
and the `report` it was read from.

**Plane extremes.** `plane_extremes.<plane>.<field>` is a `[min, max]` pair, and the
block carries `statistic`, `window_iterations` and `n_windows` once, for all of them.
The plane keys follow the stems in `planes/`: `y0` for `plane_y0`. In a
`converged` run each pair is read at the last iteration, and the block
carries `statistic: "instantaneous"` and no window.

**Forces.** `forces` may carry `cd_pressure`, `cd_friction` and
`cd_viscous_normal` next to `cd`, each with its own quintet.

**Mass.** `mass` holds `mdot_in_over_rhoUD2` and `mdot_out_over_rhoUD2`, the mass
flow through inlet and outlet over $\rho U D^2$, signed with the outward normal so
that inflow is negative, and `mass_imbalance`, the net over the inflow,
`(mdot_in_over_rhoUD2 + mdot_out_over_rhoUD2) / |mdot_in_over_rhoUD2|`,
formed from the two values beside it so that a reader can rebuild it. A
chain that forms it otherwise, as the mean over the samples of the ratio,
says so in `mass_imbalance_definition`. No dimensional mass flow key appears
anywhere in `mass`.

**A box with no body.** The profile `fluids` names, in a block `energy`,
the quantities such a run is read by, each a mean over the whole volume:
`kinetic_energy`, half the square of the velocity, over U²; `enstrophy`,
half the square of the vorticity, over (U/L)²; `dissipation_dkdt`, minus the
rate of change of `kinetic_energy`, over U³/L, with the difference it was
taken by in its `_definition`; `dissipation_resolved`, twice `enstrophy`
over `re`, which is what the viscosity dissipates on the fields the mesh
holds. `dissipation_numerical_fraction` is the share of `dissipation_dkdt`
that `dissipation_resolved` does not account for, at one instant.
`cell_over_kolmogorov` is the size of a cell over the Kolmogorov length,
`mesh.cell_over_L` times `re` to the power 3/4 times the dissipation to the
power 1/4, and says which dissipation it took. In `mass`, a box with no
inlet carries `divergence_max` and `divergence_rms`, over U/L, and
`velocity_mean`, the size of the mean velocity over U. That divergence is
the one of the velocity held at the cell centres, not the balance of mass
over the faces of a cell, and its `_definition` says so. A quantity that
takes a derivative of a field says in its `_definition` how the derivative
was formed: the same field gives another `enstrophy` with another gradient.

`mesh.cell_over_L` is the size of a cell in reference lengths, in a mesh
whose cells are all of one size.

**Mesh.** `mesh.cells` is an integer. `mesh.designed_for_Re_range` is the pair of
integers `[low, high]` the mesh was sized for, and replaces `designed_for_Re`.

`mesh.wall`, optional, says what a reader needs to judge a wall quantity:
`layers`, the number of cell layers grown on the wall; `layer_coverage`, the
share of the wall area whose cells carry all of them; `first_layer_L`, the
height of the first cell over the reference length (`first_layer_D` for a
body measured by `D`), as the mesh has it: the mean over the wall, weighted
by face area. The height the mesher was asked for is a setting, and the two
differ wherever the mesh does not deliver it. Comparable key by key means
the same quantity, not the same answer: two capsules that differ in mesh
compare `cd_friction` or `cf` next to their `mesh.wall`. A key that names
the mesher's own setting stays in `setup.txt`.

`edge_layers`, optional in `mesh.wall`, says what the layers do at the sharp
edges of the body, as the mesh has it: `wrapped` when the stack goes round
the edge, `cut` when it ends before the edge, `mixed` when the body has both.
It is left out where there are no layers or no sharp edge. Two meshes with
the same `layers` and `layer_coverage` can differ in it, and the pressure and
the friction next to an edge are read with it in mind.

#### 4.2.3 `convergence`

How the run was stopped, and on what evidence. A run judged by window statistics
writes the block with the keys below and no others. Capsules published before 0.4
carry a shorter block of iterations and
residuals. It stays valid in the capsules that carry it, and a block
without `status` is read as predating this section. A capsule that
declares 0.22 or later does not write it: its `convergence` has a
`status` and a `criterion` named in this section.
A run solved by iterations writes the block, whether or not it reached a
fixed point: without it a reader cannot tell a value at a fixed point from
the last iterate of a run that never reached one, and 4.2.2 cannot say
which scalars owe their window. A time-accurate run, whose spans are in
`tU/L` (4.2.2, **Time windows**), may leave it out.

| Key | Holds |
|-----|-------|
| `solver` | solver mode as run, in the solver's own terms (`steady segregated` in STAR-CCM+) |
| `criterion` | name of the stopping criterion: `window_stationarity`, or one of the two under **Other stopping rules** |
| `criterion_version` | integer version of that criterion |
| `time_basis` | one sentence stating what an iteration mean is and is not |
| `regime_expected` | `{ value, source, ref }`: the regime expected at this Reynolds number, `source` `declared` or `measured`, and the reference it comes from |
| `status` | `converged`, `stationary`, `not_stationary` or `no_steady_state` |
| `stop_reason` | one sentence, template below |
| `fixed_point_against_regime_expected` | `true` when the run converged to a fixed point and the expected regime is not steady; `null` when no regime is declared. `solver_regime_mismatch` before 0.29 |
| `iterations` | iterations run |
| `discard_iterations` | initial iterations discarded before the first window |
| `window_iterations` | length of one window |
| `windows_closed` | windows completed |
| `sampling_interval` | iterations between two samples |
| `max_iterations` | iteration cap |
| `k_gate` | gate on `drift_over_se` |
| `k_sd` | factor of the tolerance on `sd_log_ratio_over_tol` |
| `period_drift_tolerance` | a periodic run only: gate on `drift_over_mean` of the period |
| `min_cycles` | fewest signal cycles a window must hold |
| `uncertainty` | optional, `{ cd_relative, basis, source, note }`, below |
| `time_mean_check` | optional, in a run solved by iterations whose `status` is not `converged`: `{ result, against, agrees, differs, basis }`. `result` is `not_tested` or `compared`; with `compared`, `against` names the time-accurate run, `agrees` and `differs` list the published means that do and do not reproduce its time means, and `basis` says in one sentence what counted as agreement |
| `residuals` | one entry per residual the solver reports, keys below; required under `residual_tolerance`, optional otherwise |
| `residual_basis` | with `residuals`: one sentence stating what the residuals are and how they are scaled |
| `quantities` | one entry per gated quantity, keys below |

Each entry of `quantities`, named after the scalar it gates (`cd`, `cp_base`):

| Key | Holds |
|-----|-------|
| `window_means`, `window_sds` | mean and standard deviation of each closed window, in order |
| `n_cycles_last` | signal cycles counted in the last window |
| `n_cycles_gate` | the smaller of the cycle counts of the last two windows, the one the gate uses; absent where only one window closed |
| `period_iterations_last` | `window_iterations` over `n_cycles_last` |
| `drift_last` | last window mean minus the one before it |
| `drift_over_se` | the absolute value of `drift_last` over the standard error of that difference, formed with `n_cycles_gate`, below |
| `drift_over_mean` | the entry of the period only: `drift_last` over the mean period of the window |
| `sd_log_ratio_over_tol` | absolute log ratio of the last two window standard deviations, over its tolerance, formed with `n_cycles_gate`, below |
| `pass` | boolean, the entry met every gate |
| `n_e` | optional: iterations per e-fold of the slowest decaying mode of the quantity |
| `n_e_source` | with `n_e`: `residual`, `quantity` or `eigenvalue`, what the fit was made on; a residual fit need not be asymptotic and a quantity fit need not see the slowest mode, so the source travels with the number |
| `n_e_window` | with `n_e`: the iteration range of the fit; when the slow mode oscillates, the window spans several of its periods or `n_e` is not declared |
| `residual_error_est` | with `n_e`: the extrapolated remaining change, `drift_last` times `n_e` over `window_iterations` |

Each entry of `residuals`, named after the residual in the solver's own terms
(`continuity` in STAR-CCM+, `Ux` in OpenFOAM):

| Key | Holds |
|-----|-------|
| `value` | the residual at the last iteration |
| `tolerance` | the bound the solver compared it against, after any factor the solver applies to the tolerance it was given; absent when the residual was reported and not gated |

A program that drives the solver to its fixed point adds its own,
`fixed_point_residual`: the change of the state over one application of the
map, with the map, the norm and the scale in `residual_basis`.

`status` is `converged` when the run reached a fixed point and its values are
single values; `stationary` when every entry of `quantities` passes and the
published values are window statistics (4.2.2); `not_stationary` when some entry
of `quantities` fails the test of settled means and amplitudes, and `iterations`
is below `max_iterations`. Reaching `max_iterations` with a signal that is not flat
is `no_steady_state`. That status names the flow, not the gate. A periodic limit
cycle under a steady solver has no fixed point to reach, so the run is not on its
way to steady: it is not steady, and its published values are window statistics
all the same.

**The two ratios can be formed again.** The standard error of `drift_last` is
the square root of the sum of the squares of the last two `window_sds` over
`n_cycles_gate`, and `drift_over_se` is the absolute value of `drift_last`
over it: `drift_last` keeps its sign, and the ratio has none. The tolerance
of `sd_log_ratio_over_tol` is `k_sd` over the square root of
`n_cycles_gate`. The count is not `n_cycles_last`: where the last window
holds one cycle more than the one before it, a reader who takes that count
does not arrive at the number written. The standard error takes the cycles
as independent. Where the signal carries a mode slower than the window, the
window means move together, and the ratio can be wrong by several times in
either direction.

`fixed_point_against_regime_expected` judges what the solver
reached, not which solver was chosen. It is `true` when `status` is `converged` and `regime_expected`
is not steady: a fixed point where the flow is expected to have none. It is
not a comparison of `solver` and `regime_expected`. The reference sample
pairs a steady solver with an expected periodic regime, ends
`no_steady_state` and writes `false`, because the state it found agrees
with the regime expected. Before 0.29 the key was `solver_regime_mismatch`,
a name that a reader of that same sample takes for the comparison it is
not. The meaning has not changed.

`converged` says the gate closed; `n_e` says how far from the fixed point it
closed, and a run whose `n_e` is of the order of the whole run has not
necessarily reached the limit.

`stop_reason` for `stationary`, with the gated names in the order of `quantities`,
the two windows compared as iteration ranges, and the largest `drift_over_se`
written in full:

```
Window statistics of <q1>, <q2>, ... stationary between iterations <a>-<b> and <c>-<d> (max drift/SE = <x>).
```

`Window statistics of cd, cl, cy, cp_base stationary between iterations 1000-3000
and 3000-5000 (max drift/SE = 0.8749704041357005).`

The entry of the period is named with the others, `period_tU_over_L`; the
largest `drift_over_se` is taken over the entries that carry one.

`stop_reason` for `no_steady_state` names every quantity that failed the gate
in the last two windows, in the order of `quantities`, separated by `; `,
each with the one clause, of the four in brackets, that failed. The part from
`<q>` to the closing bracket is written once for each:

```
Reached <max_iterations> iterations; <q> failed the stationarity gate in windows <a>-<b> and <c>-<d> (n = <n> cycles < <min_cycles> | drift/SE = <x> > <k_gate> | sd log ratio = <x> over tolerance | drift/mean = <x> > <period_drift_tolerance>).
```

`n` is the smaller cycle count of the two windows. In the sd clause `x` is the raw
absolute log ratio of the two standard deviations and `over tolerance` means above
`k_sd` divided by the square root of `n`; it is not `sd_log_ratio_over_tol`.
`n` is `n_cycles_gate`.
In the drift/mean clause `x` is the absolute value of `drift_over_mean`;
only the entry of the period fails on it.

A run can reach `max_iterations` with every gated quantity passing the gate
and a signal that is still not flat. Its `stop_reason` names the quantity
whose standard deviation over the last window is largest:

```
Reached <max_iterations> iterations; <q> passed the stationarity gate in windows <a>-<b> and <c>-<d> but its signal is not flat (sd = <x>, n = <n> cycles).
```

`x` is that standard deviation and `n` the cycle count, as above.

**One window, two halves.** A periodic run has the one window of 4.9.1 and
no second window to compare it with. Its gate reads the two halves of that
window, the first `n_periods // 2` periods against the last
`n_periods // 2`, and the halves take the place of the last two windows in
every key above: `window_means` and `window_sds` hold the first half and
then the second, `drift_last` is the second mean minus the first, and the
ratio of standard deviations is the second over the first. No key is left
null for want of a second window. With an odd `n_periods` the middle period
belongs to neither half.

The cycles are those of the reference signal (4.9.1), one count for the
capsule: `n_cycles_last` is the same number in every entry of `quantities`.
A quantity that oscillates at another frequency, `cd` at twice that of `cl`
behind a body shedding vortices, does not cut a window of its own. Its
statistics are formed over the same window and inherit that count.
`n_cycles_gate` is the count of one half, `n_periods // 2`.

The period is gated with them. A periodic run has settled when its means,
its amplitudes and its period have. The halves hold the same number of
periods, not the same time, and no key above notices when they differ in
length: the mean and the standard deviation of a signal over whole periods
stay where they were while the cycle only shortens. So `quantities` carries
one entry more, `period_tU_over_L`, named as `signals.json` names it
(4.9.1). Its `window_means` are the mean period of each half, the length of
the half over `n_periods // 2`; its `window_sds` the sample standard
deviation over the cycles of each half; `drift_last` is the second mean
minus the first, and `drift_over_mean` that difference over the mean period
of the window, the `mean` of 4.9.1. The entry passes when the absolute
value of `drift_over_mean` is below `period_drift_tolerance`, a fraction
the capsule declares next to `k_gate`.

The entry carries no `drift_over_se` and no `sd_log_ratio_over_tol`, absent,
never null. The spread of the period from one cycle to the next is not a
swing: in a clean limit cycle it is what the drift itself leaves, and a
period drifting steadily gives the same `drift_over_se` whether it changes
by one part in a thousand or in a hundred thousand, while noise from cycle
to cycle hides either. That ratio says whether a drift can be seen, not how
large it is, so the period is gated on its size.

**Other stopping rules.** `window_stationarity` is the criterion this
section defines key by key. A run that reaches a fixed point is often
stopped another way, and names it in the same key: `residual_tolerance`
when the residuals fell below the tolerances set for them,
`fixed_point_drift` when the extrapolated remaining change of the gated
quantities, `residual_error_est`, fell below a tolerance. Such a block has
`status: converged` and carries the keys that apply: `solver`, `criterion`,
`status`, `stop_reason`, `iterations`, `max_iterations` and, under
`quantities`, each gated quantity with `drift_last`, `n_e` and its
companions where they were fitted. The window keys are absent, never null,
and `stop_reason` says in one sentence which rule closed and at what value.

A run stopped on `residual_tolerance` shows what it was stopped on: every
residual the rule read is an entry of `residuals` with its `tolerance`.
A residual the solver checks against a scaled bound carries that scaled
bound, not the tolerance set in the input, and `residual_basis` names
the factor. A residual the solver checks at all is gated, whichever of
the residuals settled last.
Under any other criterion `residuals` is optional, and reports how far the
equations were from balance when another rule closed the run. Residuals
are the solver's own numbers: two solvers scale them differently, and one
solver does so from run to run when the scale is taken from the run
itself. `residual_basis` says what they are, and a residual is not
compared across capsules.

Gate the quantity that settles last. Behind a body the length and the
width of the recirculation bubble keep moving after `cd` has settled, so a
steady wake is `converged` on their drift as well as on that of `cd`.

**Uncertainty.** Optional. `convergence.uncertainty` declares the uncertainty of
the published values:

```
uncertainty { cd_relative, basis, source, note }
```

`cd_relative` is a fraction, `basis` says in one sentence how it was obtained, and
`source` is `measured` when it comes from runs of this case, `declared` when it is
taken from elsewhere. `note` is optional. The block appears only where the
uncertainty was measured or taken from a stated source; elsewhere the key is
absent, never null or estimated. It is not the gate statistic: the standard error
between windows decides when to stop and says nothing about how far the published
value sits from a second run of the same case.

#### 4.2.4 `discretization`

How far the published values sit from the continuum, as far as the author
measured it. A capsule that measured nothing writes the block with
`study: "none"` and nothing else; the key is never absent, because absence
would read as an oversight rather than a statement. The validator holds a
capsule to it from 0.23 on.

```
discretization { study, space, time, domain }
space  { family, cells, ratios, method, iteration_error, quantities }
time   { levels, deltas_tU_over_L, method, max_delta }
domain { parameter, sizes, method, quantities }
```

- `study`: `none`, or what was studied, in the order space, time, domain,
  joined by underscores: `space`, `time`, `space_time`, `domain`,
  `space_domain`, `time_domain`, `space_time_domain`.
- `space.family`: the mesh labels, coarse to fine; `cells` their counts;
  `ratios` the refinement ratios between neighbours, as the method defines
  them; `method` the procedure and its reference, `Celik 2008, Fs 1.25`.
- `space.order_band`: the half-width of the band around the expected order,
  `0.5` for a second-order scheme read as 1.5 to 2.5. The band is the
  author's, declared once for the study; it applies around the scheme's
  order, or around a quantity's `expected_order` where one is given.
- `space.iteration_error`: optional, one entry per mesh in `family` order,
  the remaining iteration error of that run on the quantity the study leans
  on most (`residual_error_est` of 4.2.3, or the last drift where `n_e` was
  not fitted), with the key named. The finest mesh is usually the least
  converged, and a reader of the GCI needs to see that the iteration error
  sits well below the differences between meshes.
  A mesh whose iteration error was not measured keeps its place with
  `"value": null`; a reader takes null as unknown, never as zero.
- `space.quantities`: one entry per published key the study covered, named
  by that key (`cd`, not `drag`):

| Key | Holds |
|-----|-------|
| `values` | the quantity on each mesh, in `family` order |
| `behaviour` | `monotone` or `oscillatory`, from the sign of successive differences |
| `p` | observed order |
| `expected_order` | optional: the order this quantity should show, where it differs from the scheme's (a wall derivative is first order by construction); `order_band` applies around it |
| `extrapolated` | Richardson extrapolate, where `status` allows one |
| `gci_fine` | GCI on the finest mesh, as a fraction of the value; half the range of the values when `behaviour` is `oscillatory` |
| `gci_order` | with `above_order`: the order the GCI was computed with, the expected one |
| `gci_fs` | with `above_order`: the safety factor used, where it differs from the one in `method` |
| `status` | `converged`, `reduced_order`, `above_order`, `nominal` or `not_asymptotic` |
| `assumed` | `true` when `status` is `reduced_order`: three meshes cannot prove the order stable |
| `note` | one sentence when `status` is not `converged` |

`status` is `converged` when `p` sits in the expected band and the extrapolate
is meaningful; `reduced_order` when `p` sits below the band but successive
differences fall in a constant ratio, so the extrapolate is published with
`assumed: true`; `above_order` when `p` sits above the band: the observed order
overstates how fast the error falls, so no extrapolate is published and
`gci_fine` is computed with the expected order, named in `gci_order`, and the
safety factor for an unverified order, named in `gci_fs` (Roache uses 3);
`nominal` when `p` was computed but the differences between meshes sit below
the resolution of the instrument that measured the quantity, so `p` is reported
and not trusted; `not_asymptotic` when the differences follow no order, in
which case `extrapolated` and `gci_fine` are absent and the published value
says so in its own `note`.
`behaviour` reads the sign of successive differences and `status` reads how
they shrink; the two are separate statements. An `oscillatory` quantity
carries no extrapolate, and its `p`, if computed, is reported and not used.
Its `status` is `converged` when the oscillation shrinks with refinement,
the last difference smaller than the one before, and then `gci_fine` is half
the range of the values; `nominal` as for a monotone quantity; and
`not_asymptotic` when the oscillation does not shrink, with no `gci_fine`.

- `time.levels` and `time.deltas_tU_over_L`: the time steps compared;
  `time.method` how, `two-level difference` when there are two;
  `time.max_delta`: the largest change in any published key between the two
  levels, with the key named.
- `domain.parameter`: the extent that was enlarged, with its axis, `x_D
  downstream of the body`; `sizes` its value in each domain compared, in
  reference lengths, smallest first; `method` how the limit was estimated,
  `two-level difference` or the law fitted and its reference.
- `domain.quantities`: one entry per published key, named by that key, with
  `values` in `sizes` order, `delta` the relative change between the two
  largest, and `extrapolated` where `method` fits a law.

The block measures the capsule's own discretization. Which mesh the
published values come from is `mesh.cells`; the study says how far that
mesh is from the limit. `mesh.note` free text about independence is retired
by this block.

The value a capsule publishes is the one computed on that mesh, never the
extrapolate. `extrapolated` travels here, beside it, and a table that
quotes extrapolates quotes this key, so two figures for one case are told
apart by where they sit. The same holds for the domain: the published value
is the one computed in the capsule's own domain (4.2 `domain`), never the
corrected one, and the correction travels here.

### 4.3 `planes/` (settled)

Plane sections, exported as a CSV and PNG pair sharing a stem:
`plane_y0.csv` and `plane_y0.png`.

The pair is the unit. The CSV carries the numbers a model can compute with; the
image carries the topology it would take thousands of rows to convey. Neither alone
is the artifact.

Wide CSVs are reformatted rather than shipped raw: column order and precision are
chosen for reading, not for whatever the solver emitted. The header comment
declares the plane, the grid and its spacing, the nodes returned of the nodes
requested, how the values were taken at the nodes (3.6), how they were
formed in time (3.6) and the field precision, so the table can be read
without the image beside it:

```
# plane y_D = 0 | grid 33 x 13, spacing 0.25 D | 404 of 429 nodes, 25 in the body | values interpolated to the nodes | instantaneous at iteration 15000 | fields %.3f | nondimensional
```

How the values were formed is written `instantaneous at iteration <n>` or
`iteration_mean over iterations <a>-<b>`, or, for an unsteady run,
`instantaneous at tU/D <t>` or `time_mean over tU/D <a> to <b>`.
How they were taken is written `values of the cell holding each node`,
`values interpolated to the nodes` or `values at the solver's nodes`.

The nodes a header says it returned are the rows of its table, one for each.

**Nodes in the body.** A grid node inside the solid, or on its surface within
1e-6 of the reference length, is absent: its row is omitted, not filled, and the
header counts it. The rule is geometric, so every solver drops the same nodes.
Wall values belong to the views of the body, not to a plane: a plane node on a
sharp edge would carry the edge singularity into the table.

#### 4.3.1 `lines/`

A line is a station of one dimension less: the fields along a straight
line, as a CSV with no image, `lines/line_x2.csv`. A hundred rows read
without a picture, which is what the pair of a plane is for. The stem names
every coordinate held constant, in the order x, y, z, by the token rule of
4.2: `line_x2` in a two-dimensional case, `line_x2_y0` in three dimensions.
The first column is the coordinate that runs, then the fields. The header
is that of a plane, with points for nodes:

```
# line x_D = 2 | 201 points, spacing 0.05 D | 199 of 201 points, 2 in the body | time_mean over tU/D 150 to 300 | fields %.4f | nondimensional
```

Points in the body are absent by the rule of 4.3. A scalar read off a line
ends in its token, `u_over_U_min_x2`, and declares `{"line_points": n}` as
its sampling (4.2).

In a two-dimensional case the stations across the flow are lines. Where a
three-dimensional case carries `planes/plane_x2.csv`, the two-dimensional
one carries `lines/line_x2.csv`, and its one plane is the plane of the
flow, `plane_z0`. A line along a wall is not defined in this version.

### 4.4 `samples.csv` (settled)

An importance-weighted sample of the volume. Points are dense where the flow bends
and sparse where nothing happens, which is the only way a few hundred points can
describe a domain of millions of cells.

The weight travels with the data, one column per point, so the bias is documented
rather than hidden. A model reading the cloud can recover what the sampling
emphasized and discount accordingly.

What the cloud estimates is an inventory: which structures the flow holds and
where they are. It is not a quadrature. A weighted sum over it gives a coarse
volume mean, coarser the fewer points carry the weight, and the integrals a
reader should rely on are in `summary.json`, formed by the chain over the
whole field.

The header comment gives, next to the point count, the effective size of the
sample: `(sum w)^2 / sum(w^2)` over the weight column, the number of equally
weighted points that would give a mean the same spread. In the jet in
crossflow it is 43 of 800.

The header comment says how the values were formed (3.6), in the words a
plane uses (4.3): one instant, or a statistic and its span.

There is no universal point count. Eight hundred points kept every structure of the
jet-in-crossflow case nameable at 19k tokens by the repository ledger. Part 4 quoted
14k for the same file: same 47,579 characters, converted at 3.5 characters per token
for everything, where the ledger uses 2.5 for numeric CSV, which is what the
tokenizer does to columns of digits. The check is whether banded statistics
computed from the cloud still match the solver's own reports.

### 4.5 `features.json` (settled)

Named flow features with their properties: what is in the flow, where, and how
strong, rather than the field it was extracted from.

This is the lowest-exposure artifact in the capsule. A vortex core position and
circulation say a great deal about the flow and almost nothing about the geometry
that produced it.

Extraction thresholds are part of the artifact. A feature set is only reproducible
if the threshold that produced it travels with it.

**Caveat.** Geometric singularities dominate criterion-based thresholds. On a sharp
leading edge, Q reaches values some two orders of magnitude above the vortex core,
so a per-station relative threshold anchors itself to the edge rather than the
feature. Fix it with a geometric cut before taking the per-station maximum, and
declare the cut.

#### 4.5.1 `wall_topology` (optional, provisional)

An optional block of `features.json`: the points where the friction on a
closed body vanishes, each with its kind and place. They say where the flow
meets the body and spreads, where two streams meet and turn aside, and where
it gathers and leaves; a picture of the friction lines shows the same, but
cannot be counted.

```json
"wall_topology": {
  "surface": ["cube_xminus", "cube_xplus", "cube_yminus", "cube_yplus", "cube_zminus", "cube_zplus"],
  "field": "wall_shear_stress",
  "statistic": "instantaneous",
  "sampling": "node",
  "euler_characteristic": 2,
  "basis": "closed body, one piece, no holes",
  "points": [
    {"kind": "node", "role": "attachment", "x_D": -0.5, "y_D": 0.0, "z_D": 0.0, "index": 1, "on_edge": false, "tau_over_max": 0.010651},
    {"kind": "node", "role": "attachment", "x_D": 0.5, "y_D": 0.0, "z_D": 0.0, "index": 1, "on_edge": false, "tau_over_max": 0.003427},
    {"kind": "node", "role": "separation", "x_D": 0.5, "y_D": -0.479591, "z_D": -0.479591, "index": 1, "on_edge": false, "tau_over_max": 0.041545},
    {"kind": "node", "role": "separation", "x_D": 0.5, "y_D": -0.479591, "z_D": 0.479591, "index": 1, "on_edge": false, "tau_over_max": 0.041545},
    {"kind": "node", "role": "separation", "x_D": 0.5, "y_D": 0.479591, "z_D": -0.479591, "index": 1, "on_edge": false, "tau_over_max": 0.041545},
    {"kind": "node", "role": "separation", "x_D": 0.5, "y_D": 0.479591, "z_D": 0.479591, "index": 1, "on_edge": false, "tau_over_max": 0.041545},
    {"kind": "saddle", "x_D": 0.5, "y_D": -0.5, "z_D": 0.0, "index": -1, "on_edge": true, "tau_over_max": 0.027919},
    {"kind": "saddle", "x_D": 0.5, "y_D": 0.0, "z_D": -0.5, "index": -1, "on_edge": true, "tau_over_max": 0.027919},
    {"kind": "saddle", "x_D": 0.5, "y_D": 0.0, "z_D": 0.5, "index": -1, "on_edge": true, "tau_over_max": 0.027919},
    {"kind": "saddle", "x_D": 0.5, "y_D": 0.5, "z_D": 0.0, "index": -1, "on_edge": true, "tau_over_max": 0.027919}
  ],
  "counts": {"nodes": 6, "foci": 0, "saddles": 4, "on_edge": 4},
  "index_sum": 2,
  "cancelled_pairs": 0,
  "tau_max_at": {"x_D": -0.5, "y_D": -0.489796, "z_D": -0.489796},
  "tau_max_singular": true,
  "thresholds": {"merge_distance_D": 0.148155, "sharp_edge_deg": 30.0, "focus_swirl_min": 0.25},
  "edge_convention": "index by winding over the unfolded cone of faces at each vertex; on a sharp edge only nodes and saddles"
}
```

- **Kinds.** `kind` is `node`, `focus` or `saddle`. A node or a focus has
  `index` 1 and a `role`: `attachment` where the friction lines leave it,
  `separation` where they arrive. A saddle has `index` -1 and no role. The
  index decides between a saddle and the other two; the role, and whether a
  point is a node or a focus, come from a linear fit of the friction around
  it, and a point whose fit contradicts its index says so with
  `fit_disagrees: true`. A vertex left with an index beyond 1 or -1 is
  `degenerate`: it carries that index and no role, `counts.degenerate` counts
  it, and the mesh cannot tell apart there the points it stands for.
  Positions are nondimensional with the reference length of the case (3.1),
  `x_D` or `x_c`, and sit on mesh vertices, so their resolution is the local
  cell size. `tau_over_max` is the friction at the point, the mean of its
  magnitude over the mesh faces that meet there, over the largest on the
  surface. On a body with sharp edges the largest sits at an edge and depends
  on the cell size there, so the ratio is not compared between meshes. A point
  on the first vertex in from a corner is read as at the corner: its distance
  to it is the size of a cell, not a length of the flow. `tau_max_at` is the
  centre of the mesh face that holds the largest friction, the first of them
  where several hold it, and `tau_max_singular` is `true` when that face
  touches a sharp edge (4.2.2).
- **What the block covers.** `surface` lists the wall boundaries by their
  names in `setup.txt`. `euler_characteristic` travels with `basis`, one line
  that says why it is that number: 2 for a closed body in one piece with no
  holes.
- **What the count proves.** On a closed mesh the indices add up to the Euler
  characteristic of the surface whatever the field is, so `index_sum` equal to
  `euler_characteristic` checks that the mesh is the body that `basis`
  describes, not that a point was found. What the block promises is that every
  critical point of the friction as read on that mesh is listed, except pairs
  of opposite index, a saddle with a node or a focus, closer than
  `merge_distance_D`, which cancel and are counted in `cancelled_pairs`. It
  promises nothing about the physical field: the mesh and the noise of a time
  average both create points and remove them.
- **How the friction was formed** (3.6). `statistic` takes a name of 4.2.2:
  `instantaneous` for a run that reached a fixed point, a statistic such as
  `time_mean` for a limit cycle or an unsteady case, with its span next to it
  as a probe carries it (`window_iterations`, or `window_tU_over_L` as the
  pair `[a, b]` of 4.2.2, and `n_windows`). `sampling` is `cell` for a value per face and `node` for the
  solver's value at its nodes; `interpolated` is not taken. With `node` the
  value may be the whole traction, pressure included: each face projects the
  values at its own corners on its plane, which drops the pressure, and
  averages them, since a node on a sharp edge has no single normal. Where the
  solver writes, at a node shared by several surfaces, one value per surface,
  each face reads the value of its own surface, and surfaces are not averaged:
  the pressure is normal to its own surface, and averaged across a sharp edge
  it would fall in the plane of the next face and count as friction.
- **Sharp edges.** The index is counted over the faces at a vertex laid flat
  on their cone, the same on an edge, a corner or a smooth patch. On a sharp
  edge, where the friction jumps from face to face, a point is a node or a
  saddle, never a focus; `on_edge` marks it, `counts.on_edge` counts them and
  `edge_convention` says the rule in one line.
- **Thresholds travel with the block**, as for any feature: the cancelling
  distance, in the reference length of the case; the angle between the normals
  of two neighbouring faces above which their edge is sharp; and the ratio of
  the imaginary to the real part of the local eigenvalues above which a node
  is a focus. The cancelling distance stays below half the spacing of the
  points it must keep apart. A default taken from the cell size does not
  ensure that on a coarse mesh: where `cancelled_pairs` is not zero, the count
  is read again with a smaller distance before it is trusted.
- **Closed bodies only.** A half model on a plane of symmetry, with indices of
  one half, is not covered.

### 4.6 `views/` (settled)

Renders, each answering a declared question.

`views/` is an interrogation plan under a token budget, not a gallery. A view earns
its place by answering something no scalar in `summary.json` and no plane in
`planes/` can answer. Six views at 1024 px was enough for a full automotive case.

The view contract, in full:

- Each view has a **named question** it answers, recorded with the view.
- The **camera is declared**: position, target, bounds in nondimensional
  coordinates.
- The **title is burned into the image**, per section 3.3.
- The **regime and span are in the title**: steady or unsteady, and the statistic
  and its span as 3.6 writes them: `iteration_mean over iterations 1000-15000`,
  `time_mean over tU/D 50 to 150`, or `instantaneous at tU/D 150`. A filename
  hints; a title declares.
- **Colorbars are fixed** at the view-contract level, not per render, and are
  lightness-monotonic.
- **Filenames are snake_case** and describe the question, not the software state:
  `view_cp_nearfield.png`, not `Scene_1.png`.
- **A field is drawn.** A render that came out blank still carries its title
  and its colorbar, and nothing else in the contract catches it. Take every
  stretch of a row with no background pixel and at least a tenth of the image
  wide. Across a drawn field such a stretch shows many colors; across a frame or
  a black colorbar it shows one or two. A view fails when none of its stretches
  holds 8 colors, or as many as the colorbar levels `manifest.json` declares
  for it, if fewer. A view with no stretch that long fails too: a render
  saturated in one color reads as all background. The exception is a
  difference, named `*_diff`, which may be almost empty.

When a view exists to be compared against another capsule, its colorbar range is the
union of both cases, fixed before either is rendered.

### 4.7 `diff/` and `diff.json` (settled, extension `diff`)

A variant capsule answers what a single case cannot: what a parameter does. It is a
capsule of section 4 (`setup.txt` and `summary.json` at minimum, plus `views/`)
that also carries `diff/` and `diff.json`, and declares `extensions: ["diff"]` per
section 3.4.

`diff.json` describes a relation, not a case. `summary.json` still describes the
variant's own case, and nothing moves out of it.

The base is declared by alias, repository, commit and path, and is never edited. If
the base needs a retrofit (`views/`, in this part), `base.commit` names the
revision that carries it, and `frozen_copy_path` points at the as-published copy.

**The commit locates, `source_sha256` proves.** `base.commit` says where to find the
base; the view hashes say that what was found is what was measured. `base.commit` is
the full 40-character SHA, never an abbreviation: a short form that is unique today
stops being unique as the history grows. It is provisional while the history that
carries it is only local, because a rebase or an amend rewrites the SHA and leaves
the hashes intact. So it is written, or re-verified against the pushed history, as
the last step before the push.

**Shared view contract.** Both capsules render the same camera, the same fixed
colorbar ranges, the same width, the same title band, and use the same filenames in
their `views/`. Without this the difference measures the renderer.

**Resize, then diff.** Diffing at full resolution and downsampling the result
reports a number that describes an image nobody receives. The published figure has
to describe the published image.

**Crop before measuring.** Elements that change between the two renders for reasons
other than the flow inflate the raw pixel count. The title band is one of them: it
carries the span, and the span differs between two instants of the same run.

**Measure on grayscale.** The comparison runs on a render of the field with a
`grayscale` colormap quantized to the 256 levels of the PNG, so that a pixel
distance is a field distance. A signed field (3.3) is measured on 255 levels,
so that zero keeps a level of its own: `view_contract` then carries
`"signed": true` and `colorbar_levels: 255`, and `level_size` is the range
over 255. `diff.json` names both the published colormap and the
measured one.

**Subtract before rounding.** Where the solver can export the field behind a view
as a table, the measured difference comes from the table, not from the image. A
PNG holds 256 levels, so a difference taken between two quantized frames carries
up to one level of error on every pixel, and a threshold in levels inherits it.
The grayscale diff stays as the figure of the pair; the published fraction is the
table's. Five rules make the table measurement reproducible:

1. **Source.** The raw export of the section or surface the view draws: one row
   per cell or face, with its centre, its area and the field. An area that was
   estimated rather than exported is declared as estimated.
2. **Pairing.** The difference is evaluated on the cells of the base. Each base
   cell takes the value of the variant cell whose centre is nearest, and weighs
   by its own area.
3. **Window.** The changed fraction is a fraction of the area inside the window,
   and the window is the framing of the view: the extent its camera shows,
   declared in coordinates.
4. **Different meshes.** When the two meshes differ, `mesh_identical` is `false`
   and the pair publishes the floor of the remap: the changed fraction the pairing
   alone produces, measured between the base and the base carried through the
   variant's cell centres. A difference smaller than the floor is not read.
5. **Unmatched cells.** A base cell is unmatched when the centre of its nearest
   variant cell lies farther than 0.75 times the side of the larger of the two
   cells. It is left out, and the area left out is published.

A pair says where its number comes from in `source`, `table` or `image`; a
pair without the key was measured on the image. With `table` the pair carries
a `table` block: `changed_area_fraction` inside it is the number of the pair,
and `changed_pixel_fraction` stays as a fact about the figure.
`area_evaluated` is the area inside the window that found a pair and
`area_unmatched` the area rule 5 left out, both in the units of the table;
`remap_floor` is there whenever `mesh_identical` is `false`.

**Threshold in physical units.** The threshold is declared in the units of the field
together with its comparison sign, `>=`, and the equivalent in levels is derived
from it. A threshold expressed as a percentage of RGB describes the instrument, not
the flow. And the sign is not cosmetic: the same pair measured with `>` cuts at the
next level up and roughly halves the reported fraction.

**Declared masks.** The solid body, filled with a colour outside the colormap and
dilated by a declared number of pixels, and the colorbar box, declared in pixels.
Publish `pixels_evaluated`.

**Scalar deltas.** Absolute always; relative only where the base value is not
practically zero.

`known_differences[]` lists everything that differs between the two capsules and is
not the parameter under study.

**The instrument does not travel.** The grayscale renders live in `diffsrc/` while
the measurement runs and stay outside the capsule; `diff.json` declares the recipe
to regenerate them. A `diffsrc/` directory inside a capsule is an error whether or
not `diff` is declared. The tables of a pair measured on tables are instrument
as well: they stay outside the capsule, and `diff.json` names them and their
hashes.

`diffsrc/` lives at the repository root, one subdirectory per capsule, and each
frame keeps the filename of the view it was rendered from:
`diffsrc/capsule_naca0012_aoa5/view_cp_nearfield.png`. `pipeline.instrument_root`
names it.

**Every link of the chain is hashed.** The chain runs view, grayscale frame, diff.
For every pair, `diff.json` declares the sha256 of both measured views in
`source_sha256 { base_view, variant_view }` and of both grayscale frames in
`instrument_sha256 { base_frame, variant_frame }`. The tool hashes all four before
measuring and stops if any one does not match. A view re-exported without
regenerating its frame leaves the frame hash intact, and a run that checked only the
frames would return the previous number in silence. A pair measured on tables adds
their link: `table.sha256 { base_table, variant_table }`, hashed before measuring
like the rest.

Schema of `diff.json`:

```
schema_version
base      { capsule, case, repo, commit, path, frozen_copy_path }
variant   { capsule, case }
difference { parameter, base_value_deg, variant_value_deg, delta_deg,
             implementation, mesh_identical }
view_contract { camera, width_px, export_height_px, artifact_height_px,
                crop_rows_top, colorbar_levels, signed, contour_style, body_fill,
                colormap_published, colormap_measured, colorbar { cp, u_over_u } }
pipeline  { order: "crop_then_mask_then_diff", body_dilation_px,
            colorbar_box_excluded_px, pixels_evaluated, tool, tool_version,
            instrument_root: "diffsrc" }
pairs[]   { name, question, base_view, variant_view,
            source_sha256 { base_view, variant_view },
            instrument_sha256 { base_frame, variant_frame }, output,
            threshold_physical, threshold_comparison: ">=", threshold_levels,
            level_size, changed_pixel_fraction, max_delta_levels,
            max_delta_physical, source: "table" | "image",
            table { base_table, variant_table,
                    sha256 { base_table, variant_table },
                    area_source: "exported" | "estimated",
                    window { x, y, z },
                    area_evaluated, area_unmatched, remap_floor,
                    changed_area_fraction } }
scalar_deltas { delta_cl, delta_cd, delta_cd_pressure, delta_cd_friction,
                delta_cp_min, delta_cm_quarter_chord }
known_differences[]
```

A worked baseline: for a converged case with a limit cycle, 0.135 percent of pixels
changed between two instants of the same run. That is the noise floor a real
difference has to stand out against.

### 4.8 `manifest.json` (provisional)

The build record: what produced the capsule and with what. It carries the chain,
each script or macro by path and sha256, the seeds, the colorbar ranges and
colormaps, the solver and tool versions, and the measured token weight of each
artifact (3.5). The scripts themselves stay outside the capsule.

The manifest follows the preamble. Its keys describe the build in terms no
solver owns; whatever names an object, a call or a setting of the producing
software, a scene, a table, a font, an export call, a compiler version, goes in
a `recipe` object inside the block it belongs to. A reader comparing two
capsules reads the manifest and skips every `recipe`.

`spec_version` is the version of this document the capsule was built to,
written as the head of this document writes it (`"0.15"`). A rule
that arrived later is not held against the capsule: what a version from
0.15 on adds, the validator counts only where the declared version is at
least that one, and otherwise reports as information. The version a
capsule declares is the one in `summary.json` (4.2); failing that, the one in
the manifest; a capsule that declares neither is read as built before 0.15,
the first version to define the key. Where both declare one, they agree. A
capsule that declares 0.23 or later carries a manifest.

`body` repeats the `body` block of the extraction card (`card.json`, 4.11): the
reference length, the velocity and the group of the case, and, in `regime`
and `formation`, what the run was and how its values were formed. What
`regime` and `formation` say is checked against `summary.json` (3.6). From
0.27 on.

`cost { core_seconds, cores, core_seconds_per_cell_iteration }` says what
the run took, so that a reader can tell what repeating it takes. The last is
`core_seconds` over the cells, the time steps and the inner iterations of
the run.

`case`, optional, says what the case was built from, for a reader who wants
to build it again: `build_card`, the card a simulation is built from, which
says what was meant to be simulated before any solver was told anything,
and `builder`, the macro or the script that builds the case from it, each
with the `url` of its repository, the `commit`, the `path` in it and the
`sha256` of the file. Where the builder starts from something a reader
cannot fetch, `builder.needs` says in one line what. Neither file is in the
capsule: they are inputs (4.11), and the capsule repeats nothing of them.
The build card is not the extraction card, which says what the capsule
shows. The block says what was used. It does not say that the case has been
built again from them.

Macros are idempotent, fail loudly on missing preconditions, and never invent object
names. Each script or macro in the chain declares the solver build it was verified
against.

A capsule with `modes/` or `snapshots/` records them in two more blocks
of the manifest, one per folder, keyed by the folder name. Each block holds
`card`, the block of the extraction card that asked for the layer, copied as it
was, and `files`, one entry per file with its path inside the capsule,
`file`, and its `sha256`. Every image entry also carries its `colorbar` as
3.3 asks for it: the range and the colormap, and `signed` and `levels`
where they apply. Since 0.30 every image with a `colorbar` has its `field`
too, the key of the field drawn, in one of the entries that describe it
(3.3). A third block, `postprocess`, holds the `chain` of
the tools that produced those folders outside the solver adapter, each by
`path` and `sha256` like the main chain. The layers are post-processing of
the solution, not part of the export, and a reader must be able to tell the
two chains apart.

Specified in Part 7.

**What the manifest says about the capsule is checked.** Every file the manifest
names inside the capsule, under `file`, has the `sha256` recorded beside it, or that
of the same text with LF line ends; a table with `rows_written` holds that many rows
after its comment header and its column line; `tokens/files` counts every file of the
capsule and nothing else, and `tokens/total` is their sum. A path under one of the
capsule's folders that the capsule does not hold is a finding. A `sha256` anywhere
in the manifest is 64 lowercase hex digits, and a `commit` is a git commit. The chain
itself lives outside the capsule and is checked against the repository, not here.
From 0.23 on.

The manifest repeats `card_source` from `card.json`, so that a reader sees
who wrote the card without opening it, and records the sha256 of
`adapter.json` and of every input the package declares (4.11). A card a
model proposed, `llm_proposed`, is repeated under `card` with what makes it
checkable: `proposed_by`, the model and its id; `inputs`, each file with its
sha256; and `corrections`, what a person changed, with `reviewed_by` and
`reviewed`, who signed the list and when, even when it is empty.

### 4.9 `signals/`, `modes/`, `snapshots/` (provisional)

Transient layers. `signals/` holds time series and their spectra; `modes/` holds a
modal decomposition with its own summary; `snapshots/` holds optional phase-locked
renders under a fixed colorbar. `spectra/` holds the spectrum in space of a
run in a periodic box (4.9.4).

The shared principle is to factor time rather than sample it. A transient case
becomes a small set of stationary derived fields plus the frequency content that
explains the rest.

All three are specified below; `modes/` and `snapshots/` are written up in
Part 9.

**The package hands the layers over.** The adapter that writes `modes/`
or `snapshots/` puts next to them a `postprocess.json` with two keys:
`chain`, the tools that computed and drew the layers, by path and sha256,
and `images`, the colorbar of every PNG, keyed by its path inside the
capsule (`modes/mode_01_u.png`). The extractor copies both folders as
they are, hashes every file and moves both keys into the manifest (4.8).
It refuses a package with one of the folders and no `chain`, or with an
image whose colorbar is not declared: a picture whose scale is not written
down cannot be compared with anything (3.3). `postprocess.json` itself
stays out of the capsule: what it says lives in the manifest.

#### 4.9.1 `signals/`

A periodic run publishes its time history as two stationary products of one
window, not as the history itself: the cycle seen through its phase, and the
frequencies it carries. The raw history stays outside the capsule, like the
scripts that read it.

```
signals/
├── phase_average.csv
├── spectrum.csv
└── signals.json
```

**Window.** Both files are formed over one window of whole periods of a
reference signal, named in `signals.json` (`cl` for a body shedding vortices).
The window is cut from a search range declared beforehand: it opens at the
first upward crossing, inside that range, of the reference signal's fluctuation
about its mean over the range, and closes at the last such crossing,
`n_periods` cycles on. Whole periods make the two files agree: the phase
average sees every phase as often as every other, and the line of the reference
signal falls exactly on bin `n_periods` of the spectrum, with no leakage into
its neighbours. The crossings fall between samples: each is placed by
linear interpolation in time between the two samples where the fluctuation
changes sign, so the ends of the window are real numbers and nothing is
rounded to a sample or to an iteration. Where `summary.json` declares a
window for the same run, `signals/` uses that window: the signals of a
capsule and the scalars formed from them have one window. A field
statistic is set up before the run and need not share it: a plane, a
sample or a mode averaged by the solver declares its own span in its
header (3.6), which may contain the window of the signals or differ from
it. The window is written as
3.6 writes a span, `over tU/D <a> to <b>`, and in `signals.json` as
`window_tU_over_L: [a, b]`, next to the search range,
`search_tU_over_L: [a, b]`.

**`phase_average.csv`.** One row per phase, `phase = j / P` for `j = 0` to
`P - 1`, with `P` phases per period; phase 0 is the opening crossing of every
cycle. The value of a signal at phase `j` in one cycle is interpolated linearly
in time between the samples around `t = c_k + (j / P)(c_k+1 - c_k)`, with `c_k`
and `c_k+1` the crossings that bound the cycle. For each signal, `<name>_mean`
is the mean over the cycles of those values, and `<name>_sd` the sample
standard deviation over the cycles: the spread from one cycle to the next, not
the swing within one. Each cycle is anchored again at its own crossing, so
a drift of the period does not enter that spread: `signals.json` states it,
under `period_tU_over_L`. A signal that is not periodic shows it here, as an `_sd`
of the order of the swing of its `_mean`. A signal is named by its key in
`summary.json` (`cd`, `cl`) or by the probe it comes from (`p1_v`, the v
component at probe `p1`).
The line of a probe's column says where the probe is and how its value was
taken there (3.6):

```
# column p1_u_mean: mean over the 32 cycles of p1_u at that phase; p1 at x_D 2, y_D 0, value of the cell centred at x_D 1.975, y_D 0.025
```

**`spectrum.csv`.** One row per frequency bin, `St = f L / U = k / T` for
`k = 0, 1, ...` while `St` is at most `st_max`, with `T` the length of the
window in units of `L / U`. For each signal, `psd_<name>` is the one-sided
power spectrum of the signal over exactly that window, mean removed and without
a taper, normalised so that the sum over all bins up to the Nyquist frequency
equals the variance of the signal over the window; the rows kept below `st_max`
sum to the part of the variance below `st_max`. With that normalisation the
height of a line is the variance it carries, comparable across signals, meshes
and cases without knowing how the spectrum was computed. A signal sampled at
uneven steps is first resampled to even ones, and its column says how.

**Header.** Each CSV opens with comment lines before the row of names: the
first declares the window in the written form of 3.6 and that the values are
nondimensional, then one line per column says how that column was formed.

```
# signals over tU/D 100 to 300 | 32 periods, St 0.16 | 32 phases | nondimensional
# column phase: j / 32, j = 0 to 31; phase 0 at each upward crossing of cl
# column cl_mean: mean over the 32 cycles of cl at that phase, interpolated linearly in time within each cycle
# column cl_sd: sample standard deviation over the 32 cycles of cl at that phase; a drift of the period does not enter, see period_tU_over_L in signals.json
phase,cl_mean,cl_sd
```

**`signals.json`.** The same facts for a program to read:

```
signals.json { reference, search_tU_over_L, window_tU_over_L, n_periods, st, phases, st_max, period_tU_over_L, probes, signals, files }
period_tU_over_L { mean, sd, first, last, slope_per_period, rel_change }
probes { <name>: { x_D, y_D, sampling, cell_centre_D } }
files.<name> { rows, columns }
```

`reference` names the signal the window was cut on, `search_tU_over_L` the
range it was cut from; `st` is `n_periods / T`, the frequency of the reference
signal over the window; `phases` is `P`; `signals` lists the signals both files
carry; `files.<name>.columns` repeats, column by column, what the header of
that file says.

`period_tU_over_L` gives the length of the cycles between consecutive upward
crossings: `mean` is `T / n_periods`, `sd` the sample standard deviation over
the cycles, `first` and `last` the first and the last cycle.
`slope_per_period` is the least-squares slope of that length against the
index of the cycle, in units of `L / U` per cycle, and `rel_change` that
slope carried from the first cycle to the last over the mean,
`slope_per_period (n_periods - 1) / mean`: the fraction by which the period
changed along the window, negative when the cycle shortens. `first` and
`last` are two cycles and carry the error of placing their crossings; the
slope reads them all.

This block is where a capsule states a drift of the period, and the only
place. `phase_average.csv` cannot show one, because it stretches every cycle
to the same phases, and the scalars of `summary.json` formed over whole
periods hardly move while the cycle only changes length. Whether the drift
is small enough is not said here: `convergence` gates it (4.2.3), on the
difference between the two halves. For a period drifting steadily
`rel_change` is close to twice that difference over the mean, because it
runs from the first cycle to the last and not from the middle of one half
to the middle of the other.

The block is new in 0.14 and the two keys of the drift in 0.19; a
`signals.json` written before carries what its version asked for.

`probes` names each probe a signal comes from, with its position (`x_D`,
`y_D`, and `z_D` in three dimensions, in the reference length of the case)
and `sampling` (3.6). A `"cell"` probe at a point on a face, an edge or a
corner of the mesh adds `cell_centre_D`, the centre of the cell read, as a
list of coordinates. Without the block a reader finds a probe's place only
in `setup.txt`, in the solver's words.

#### 4.9.2 `modes/`

A modal decomposition publishes a fluctuating field as `r` spatial patterns
that do not change in time and `r` coefficients that do. The patterns are
stationary fields; the coefficients are signals, and follow 4.9.1. A reader
rebuilds the field at a phase, row by row, from three files of the capsule:

```
u_over_U(x, phase) ≈ u_over_U_mean(x) + Σ_k a_k(phase) · m_k_u(x)
```

with the mean from `planes/`, `a_k` from `coefficients.csv` and `m_k_u` from
`modes_<station>.csv`.

```
modes/
├── modes.json
├── coefficients.csv
├── modes_<station>.csv
└── mode_<kk>_<component>.png
```

**What is decomposed.** The fluctuation of the velocity components about their
time mean over the capsule's window (4.9.1), sampled at equal steps in time.
Whole periods keep the mean clean and put each pair on an exact bin of the
spectrum.

**Inner product and normalisation.** The inner product is the mean over the
nodes used of `u'u' + v'v'`, on a uniform grid of a declared region; nodes in
the body are left out by the rule of 4.3. Each mode has unit mean square over
those nodes. The coefficient carries the amplitude, in units of `U`, and its
variance over the window is the mode's energy. The energies sum to
`total_energy`, the mean over the nodes of `(u_rms² + v_rms²) / U²`. Energies
and fractions depend on the region: two capsules compare their modes only over
the same region, and `modes.json` declares it.

**Gauge.** A mode is defined up to its sign, and a pair of near-equal energies
up to a rotation within the pair. Without a convention two builds of one run
publish different tables. A pair, two consecutive modes at the same frequency
whose energies differ by less than 20 percent, is rotated so that its first
member crosses zero upward at phase 0 of the reference signal and its second
lags a quarter of its period. A single mode takes the sign that makes its
largest tabulated value positive. The energy is published per pair, which the
rotation leaves unchanged, and per member as measured. Within a pair the order
is the gauge's, not the energy's: the first member is the one that crosses
zero upward at phase 0. Its measured energy can be the smaller of the two, so
`energy_fraction` need not decrease within a pair, and `cumulative` follows
the published order. Outside pairs, modes go in decreasing energy.

**`modes.json`.**

```
modes.json { method, fields, reference, window_tU_over_L, n_periods, samples, region, inner_product, normalisation, gauge, total_energy, modes, wavelength, tabulated, drawn, closure, files }
samples { count, every_tU_over_L, per_period }
region { x_L, y_L, grid, spacing, nodes_used, nodes_in_body }
modes[] { mode, energy_fraction, cumulative, st, st_bin, pair, pair_energy_fraction, symmetry, symmetry_residual, wavelength_L }
wavelength { component, nodes, amplitude_fraction }
closure { rank, rms_max_abs_diff, probe_reconstruction }
```

`method` is `pod`; another method is a later version. `samples` are the
instants the decomposition reads; the word snapshot is kept for 4.9.3.
`modes[]` runs until `cumulative` reaches 0.999, in whole pairs, and
`cumulative` is the running sum of `energy_fraction`. `st` and `st_bin` are
the peak of the spectrum of `a_k` over the window; `st_bin` is the bin of
4.9.1, and the fundamental pair falls on `n_periods`, the bin of
`signals.json`. `symmetry` is `even` or `odd` about the body's own symmetry
axis, with its residual, and is absent when the body has none.
`wavelength_L` is the streamwise distance over which the phase of a pair,
`atan2(m_k+1, m_k)` of one component, turns once. It is taken on the nodes
of the decomposition, those of `region`, and not on the tabulated ones. At
each node with a neighbour on either side along the stream, the phase
difference between the two neighbours gives a local wavelength;
`wavelength_L` is the median over the nodes where the pair's amplitude,
`hypot(m_k, m_k+1)` of that component, exceeds a fraction of its maximum
over the region. `wavelength` declares the component, by its column suffix
in `modes_<station>.csv` (`v` for `m<kk>_v`), the nodes and the fraction. A
station holds only part of those nodes, so the same median over
`modes_<station>.csv` is another number, and a reader cannot check
`wavelength_L` from the capsule alone.
`closure.rms_max_abs_diff` is the largest difference, over the station's
nodes, between `sqrt(Σ energy_k m_k²)` over the tabulated modes and the rms
of `planes/`; `closure.probe_reconstruction` gives, per probe, the share of
the variance of its phase-averaged signal that the identity above rebuilds.
The identity is applied about a mean the reader has: the probe's own mean,
its `_mean` columns in `phase_average.csv` averaged over the phases. A
reconstruction about a mean that only the chain saw, the mean of its
snapshots, cannot be checked from the capsule.
Lengths follow the reference length of the case: `x_D`, `y_D` and
`wavelength_D` for a body measured by `D`.

**`coefficients.csv`.** The phases of `phase_average.csv`, with columns
`phase`, `a<kk>_mean`, `a<kk>_sd` for the modes tabulated, formed as 4.9.1
forms a signal. Header as 4.9.1, plus a line naming the decomposition.

**`modes_<station>.csv`.** The patterns at the nodes of the station of
`planes/` that shares its name, with the same rows left out, so that a row of
a mode matches a row of the plane: at the same node,
and with its values taken the same way (3.6). Where the chain cannot take
them the same way, the headers of both say how each was, and
`closure.rms_max_abs_diff` carries that difference with it. Columns `x_L, y_L, m<kk>_u, m<kk>_v`.

**`mode_<kk>_<component>.png`.** One per pair, of its first member; signed
field under 3.3, one range for all the modes drawn.

#### 4.9.3 `snapshots/`

Optional renders of a field at chosen phases of the reference signal, under a
fixed colorbar: `snapshot_<field>_p<ff>.png`, with `ff` the phase in
hundredths. They are images only; the numbers at a phase come from the
identity of 4.9.2. A render is a `phase_mean` (4.2.2) over the window's
cycles, and its title says so. A chain that cannot render a tabulated field
may render one instant, and its title says `instantaneous at tU/L <t>,
phase <p> of <reference>`. Two phases half a period apart are, for a body
with a symmetry axis, mirror images, and one of them suffices.

#### 4.9.4 `spectra/`

**A spectrum in space.** A run in a box periodic in its three directions may
carry the energy spectrum at its instants (4.2), one table per instant,
`spectra/energy_<token>.csv`: one row per shell of wavenumber, `wavenumber`
in units of 1/L and `energy` in units of U²L. The header says, as 3.6 asks,
the instant, the field and the grid the transform was taken on, the width of
a shell, what the rows add up to and the share of the energy that lies
outside them. A reader checks that sum against the kinetic energy at the
same instant in `summary.json`. This is not `signals/spectrum.csv`, which is
the spectrum in frequency of a periodic run (4.9.1).

The header says them between bars, as the tables of 3.6 do, and in these
words: `instantaneous at tU/L 9`, `shells of width 1`, `rows add up to
kinetic_energy_t9`, with the key as `summary.json` has it, and `0.002 of
the energy outside`. The validator adds the rows, times the width, and
holds the sum to that key times one less the share outside, to one part in
a hundred.

### 4.10 `disclosure.json` (provisional)

The audit: what each file of the capsule exposes, and whether the capsule is
cleared to leave, and for whom. Optional. A capsule is small enough for a
person to read whole before sending it, and this file is the record of that
reading.

A capsule exposes five kinds of thing, each `stated`, read or seen directly,
or `inferable`, reached by a calculation or with a datum from outside that
the auditor knows how to use:

| Kind | What it is |
|------|------------|
| `geometry` | the shape: dimensions, ratios, silhouette, section |
| `operating_point` | the conditions with a dimension: velocity, properties, flow rates |
| `method` | how it was computed: models, mesh, settings, stopping rule |
| `performance` | what the case delivers: coefficients, loads, the topology of the flow |
| `provenance` | who, where, when and with what: dates, machines, paths, internal names, a commit |

```json
{
  "capsule": "capsule_ahmed25_re1e6_audited",
  "cleared_for": "public",
  "cleared": false,
  "artifacts": [
    { "file": "summary.json", "sha256": "<64 hex>",
      "exposes": { "geometry": "stated", "performance": "stated" } },
    { "file": "manifest.json", "exposes": { "provenance": "stated" } }
  ],
  "findings": [
    { "file": "views/view_limit_cycle_diff.png", "kind": "provenance",
      "what": "tIME chunk with a date", "resolution": "open" }
  ]
}
```

- `capsule`: the name of the capsule, whole.
- `cleared_for`: whom it is sent to, `internal`, `under_agreement` or
  `public`. A capsule may be cleared for one and not for another, and the
  file declares one.
- `artifacts`: every file of the capsule but `disclosure.json` itself, each
  with its `sha256` and what it `exposes`. The clearance holds for those
  bytes and for no others.
- `findings`: what the auditor points at, one entry each, an empty list
  where there is nothing. `file` is a file of the capsule, or a layer,
  written as its folder with the slash (`views/`), where the finding holds
  for every file in it. `kind` is one of the five. `resolution` is `open`;
  `removed`; `accepted`, with a `reason`; or `withheld`, when the file or
  the layer does not travel.
- `cleared`: `true` only with no finding `open`, and then with `cleared_by`,
  an alias or a role and never a person's name, and `cleared_on`, a date.

`what` names the kind of thing found and where, never its value: "a tIME
chunk with a date", not the date. The audit travels with the capsule, and a
finding that repeats what was removed puts it back.

A key that is absent from `exposes` means that this audit found nothing of
that kind in the file, not that there is nothing. `disclosure.json` records
an audit. It is not a proof.

**The order of writing.** The layers first, then `disclosure.json`, then
`manifest.json`, which records the audit as it records any file. The audit
lists the manifest without a `sha256`, the one entry that has none, because
the manifest does not exist yet. So the clearance does not bind the bytes of
the manifest: who changes it later leaves the clearance standing.

A capsule built to any version may carry the file, and it is checked
wherever it is there. The check reads form. Whether an exposure is
acceptable is decided by the person who clears it.

### 4.11 The package (provisional)

An adapter turns a run of one solver into a package, a folder named
`pkg_<alias>`. From the package on, every step is common to all solvers:
the extractor reads the package and nothing else. What is normative is the
package. An adapter may take any steps to make it; a new solver complies by
leaving the same package, not by repeating the steps of another.

The package holds:

- `adapter.json`: `solver` and `version`; `command`, the command that
  started the adapter, as it was given, with its paths written from the run
  folder; `inputs`, what it read, each with `path` and `sha256`; `files`,
  what it left, each with `path` and `sha256`; and `code_sha256`, with
  `chain`, the code files that ran, each with its own hash. A step whose
  command was not kept says so and gives none. A list of `steps`, each with
  its order, input, output and command, is recommended, not required.
- `card.json`: the extraction card, with `card_source` (below).
- `probe.txt`: the output of the batch probe, when the card was proposed
  from it. It is an input, like `setup.txt`, and does not enter the capsule.
- `setup.txt`: as 4.1 asks for it. An input table the solver reads (a
  flamelet or FGM table, a property table, a long inlet profile) is not
  carried whole: `setup.txt` keeps its structure (independent variables
  with range and resolution, tabulated variables), its origin (mechanism,
  generator, version) and the sha256 of the whole table, and declares the
  omission as any trimmed section does. A cut of the table goes in only
  where a question needs it, declared as a cut, and counts in the budget
  (3.5).
- `summary.json`: the values the solver computed, as 4.2 asks for them.
- `staleness.json`: for each value that ties the parts of the package to one
  run (the iteration, the time), whether `setup.txt`, `summary.json` and
  the solver's report agree on it, as `<key>_equal`, and which of those the
  extractor enforces, under `enforced`. The extractor refuses a package
  whose enforced values disagree: its parts come from different runs.
- `planes/<stem>_raw.csv`: one table per plane, with the header 4.3 asks
  for. The header says how the values were taken (3.6).
- The views only the solver can draw (a surface render, a scene with
  geometry), and `render.json`, which gives for each image the adapter
  left its `file`, its `colorbar` and its `background` (3.3).
- `modes/`, `snapshots/` and `postprocess.json`, where the case has them
  (4.9).
- The time history the extractor needs to form the window statistics (4.2.2)
  and, in a periodic case, the period and its drift (4.9.1): the monitor and
  report values at every iteration or time step that was sampled.
- `run_log.txt`, recommended: what each step of the adapter did, in order.
  The extractor does not read it.

**One drawer for planes.** The adapter leaves no picture of a plane. The
extractor draws every image of `planes/` from its `_raw.csv` with one
template (3.3), the same for every solver, so a plane of one solver and the
same plane of another differ only in their values. A body that a plane does
not cut is not drawn on it; where its position matters, the title says it.
Until the extractor draws them, a package may still carry `planes/*.png`
drawn with the template of 3.3; they are read as they are.

**Who wrote the card.** `card_source` is `user` or `llm_proposed`. A card a
model proposed also carries `proposed_by` (the model and its id), `inputs`
(`setup.txt` and `probe.txt`, each with its sha256), `read` or `inferred`
for every field, and `corrections`: what a person changed, who and when,
empty if nothing changed. A value that was inferred does not become read
when a person confirms it; it goes to `corrections` with its origin. A
capsule may be built from a proposed card that nobody has reviewed, to
measure or to test. A capsule that is published carries `corrections`
signed by a person, even when the list is empty (4.8).

The package is an input: it stays outside the capsule, and the manifest
(4.8) records what the capsule needs to know of it.

### 4.12 The pack (provisional)

A reader that loses part of a capsule on the way cannot always tell: an
output cut short looks like a capsule without the answer. The pack is a
reading form that lets it tell. It is one text file, derived from the
capsule by `tools/capsule_pack.py --pack` and kept outside the capsule
folder; the capsule's files keep their bytes and their hashes.

The pack opens with a header that names the capsule and the version it
declares, lists its text files and its images, and says how the files are
ordered. Each text file follows between a begin line and an end line; the
end line carries a mark, the first six hexadecimal digits of the sha256 of
the file's bytes. A last line closes the pack. Images do not enter the
pack; they travel next to it. The same capsule gives the same pack, byte
for byte.

The pack gives its reader no instruction. Whoever asks can ask the reader
for a read receipt before it answers: for each text file whole, cut or not
read, with the mark of each whole file, and how many images it saw. A file
is whole when the reader saw its begin line and its end line and no notice
of a cut between them. Of a file it does not have whole, a reader says that
it has not read it, not that the capsule lacks it.

    read receipt: capsule_cube_re0300_spec018, SPEC 0.18
    whole: 7 of 7 (setup.txt b5b4ce, summary.json 6750b6, ...)
    cut: none
    not read: none
    images: 5 of 5 seen

The receipt says what reached the reader, not what the reader understood.
A cut inside a file that keeps both of its lines and leaves no notice goes
unseen by the reader; a script that recomputes the marks from the pack
sees it. `tools/capsule_pack.py --compare` checks a receipt against the
capsule: a file called whole whose mark matches reached the reader whole.
The receipt guards against not knowing what was read, not against a reader
that copies marks it did not see. A reader that opens the capsule's files
one by one instead of the pack can still say which it read, but gives no
marks to check.

---

## 5. Validation

A capsule is not finished when it is exported. It is finished when a model that has
never seen the case can answer questions about it correctly from the capsule alone.

Hand the whole capsule to a frontier model in a fresh conversation, ask a fixed set
of questions, and grade every answer against the files. This catches defects human
review misses. The records in `probes/` cover Parts 1 to 6b and list fourteen
defects found this way and not by the author, five of them in the Part 6b pair
alone. The records there came before the list below, and each carries the
questions it asked.

**The questions.** The set is this one. The first eleven are asked of any field
solved on a mesh; a profile adds its own.

1. By which version of this specification, and which profile, is it read?
   (`spec_version`, `profile`)
2. What was the solver told? (`setup.txt`)
3. Which program, version and precision solved it? (`environment`)
4. Which reference quantities make its numbers nondimensional? (`reference`)
5. Did the run end, and by which criterion? (`convergence`, or
   `time_step.end_tU_over_L` in a run that ends by design)
6. Is each number a value or a statistic, over which span, and how was it
   taken? (4.2.2, 3.6)
7. How much does the result change with the mesh, the time step and the
   domain? (`discretization`)
8. Where is each thing: the axes, the origin and the positions? (`frame`,
   the headers of the tables)
9. What does each image show, and on what scale? (`views/`)
10. What built the capsule, and are its files as they left it?
    (`manifest.json`)
11. What does the capsule expose, and was it cleared to leave, for whom?
    (`disclosure.json`)

The profile `fluids` adds six:

12. At which Reynolds number, and which regime was expected? (`reference.re`,
    `regime_expected`)
13. Which force does the body take, and how is it split between pressure and
    friction? (`forces`)
14. Is mass conserved? (`mass`)
15. How is the pressure on the body? (`pressure`)
16. How is the wake? (`wake`, `planes/`)
17. Where the flow changes in time: with which frequency, amplitude and time
    step? (`temporal`, `signals/`, `time_step`)

A rule of this specification serves one of these questions, and a rule that
serves none does not belong in it. A capsule need not answer them all: one
built to an earlier version answers those its version asked, and the
validator holds no later rule against it.

The capsule travels whole. Attaching part of it and describing the rest tests
nothing.

`tools/check_capsule.py` runs the mechanical half of this: naming, encoding,
pairing, image geometry, whether a view shows a field (4.6), whether a compact
`setup.txt` decodes (4.1), whether the transient layers add up (4.9), whether
a table says how its values were formed (3.6), whether a line is named by
the coordinates it holds (4.3.1), whether the statistics share a span or
say why not (4.2.2), whether the manifest records the layers a capsule
carries (4.8), whether the drift of a period is gated on its size
(4.2.3), whether a value read at a point says how it was taken (3.6), whether an image declares its background (3.3), whether a card a model
proposed says so and is signed (4.8), whether a transient run declares its
time step (4.2), whether the modes say how the wavelength of a pair was
taken (4.9.2), whether a run names its stopping criterion and shows the
residuals it stopped on (4.2.3), whether what the manifest says about how
the values were formed is what `summary.json` holds (3.6), whether
`reference` carries the Reynolds number (4.2), whether the
instants a capsule is read at are declared and its expected values are the
differences they say (4.2), whether a spectrum in space adds up to the
kinetic energy of its instant (4.9.4), whether the `energy` block agrees
with itself, whether a transient run says when it ended, what it was solved
with and what it cost (4.2, 4.8), whether the gate of a run judged by its
windows says what its numbers give (4.2.3), whether a plane holds the nodes
its header says it returned (4.3), whether an audit lists every file as it
is and clears nothing that is open (4.10) and the rules of
section 3. It does not read
archives, so run it on the expanded directory.

It checks form, not plausibility. `pressure.cp_stagnation` in
`capsule_cube_re0100` is 2.39, the maximum over the cube faces read in a
corner cell, and it passes `--strict`. No bound on a pressure coefficient
holds for every case: the stagnation value itself exceeds 1 at low Reynolds
number. What finds a number like that is the other half, a read of the
clean copy by a model, and each remark is checked against the files of the
case before anything is corrected.

---

## 6. Version history

| Version | Change |
|---------|--------|
| 0.1 | First public draft. Layers through `views/` settled; transient and disclosure layers provisional. Capsule contents closed to the artifacts named in section 4. |
| 0.2 | Published capsules frozen under `examples/as-published/`, migrated copies under `examples/` (3.1). Dimensional quantities take a single form: unit suffix on the key, inside `reference` (3.1). Burned-in titles declare regime and span (3.3, 4.6). Minimum capsule, empty files and draft residue stated (2). PNG text chunks prohibited (3.3). Token figures for `setup.txt` and `samples.csv` replaced by ledger measurements (4.1, 4.4). Section 5 links `probes/` and the validator. |
| 0.3 | Declared extensions (3.4): optional, additive, named in `summary.json`. First extension `diff`, with `diff/` and `diff.json` settled (4.7): shared view contract, measurement on grayscale at 256 levels, threshold in physical units with its comparison sign, base declared by alias, repo, commit and path, `diffsrc/` refused inside a capsule. Additive over 0.2; every capsule valid under 0.2 is valid under 0.3. |
| 0.4 | Unit suffixes inside `reference` accepted as written, `_per_` recommended (3.1). Root block `environment` (4.2.1), window statistics (4.2.2), `convergence` with its `uncertainty` (4.2.3), view and frame hashes in `diff.json`, full-SHA `base.commit` (4.7). Not purely additive: see below. |
| 0.5 | Definition separated from recipe (preamble): each artifact is defined in terms no solver owns, with the STAR-CCM+ steps under **Recipe**; `setup.txt` (4.1) and `environment` (4.2.1) restated that way. A key names the quantity, never the instrument (4.2). Token budget as a design target, not a gate (3.5). Numbers and production suffixes in an alias (2). Additive over 0.4; every capsule valid under 0.4 is valid under 0.5. |
| 0.6 | How each value was formed (3.6): a file holding a field declares whether it is one instant or a statistic, and over which window. Plane header and nodes in the body (4.3). Force coefficients and the pressure and friction split (4.2). No check changes; capsules published before 0.6 stay valid as published: see below. |
| 0.7 | Naming a capsule (2.1): the alias names what varies in the collection, with solver codes for the variant suffix; the 0.5 paragraphs on numbers and suffixes are absorbed. `manifest.json` is the build record, with whatever names the producing software under `recipe` (4.8); the scripts stay outside the capsule. No new check: see below. |
| 0.8 | Time statistics: `time_mean`, `time_rms` and `_window_tU_over_L` (4.2.2), and the written form of a span (3.6, 4.3, 4.6). A colormap is a measurable property, named in `manifest.json` as the producing software names it (3.3). The Reynolds number is `re` in `reference` (4.2). No new check: see below. |
| 0.9 | Discretization declared (4.2.4): a study in space, time or both, four states per quantity and the iteration error of each mesh, or `study: "none"` when nothing was measured. Decay of the slowest mode, `n_e` with its source and window (4.2.3). Sampling of a derived quantity (4.2). One new check: see below. |
| 0.10 | 4.2.4: the band is declared (`order_band`); a fifth status, `above_order`, with `gci_order` and `gci_fs`; `behaviour` and `status` are separate statements and an oscillation that shrinks is `converged`; an unmeasured iteration error is null. 4.2: `cd` is the whole traction, and the normal viscous part, when it exceeds 0.1% of `cd`, is carried as `cd_viscous_normal` so the split closes. No new check: see below. |
| 0.11 | `signals/` specified (4.9.1): `phase_average.csv` and `spectrum.csv` over one window of whole periods of a reference signal, each column declaring how it was formed, and `signals.json` with the same facts. The file names allowed in `signals/` change; no new check: see below. |
| 0.12 | 4.6: a view shows a field, measured on the pixels. One new check: see below. |
| 0.13 | 4.1: an optional compact notation for `setup.txt`, lossless, opened by a fixed notation header. The plain form stays valid. One new check: see below. |
| 0.14 | `modes/` and `snapshots/` specified (4.9.2, 4.9.3); the period cycle by cycle in `signals.json` (4.9.1); `phase_mean`, the eighth `_statistic` (4.2.2, 3.6); a signed field on a symmetric range (3.3); optional `mesh.wall` (4.2.2). The file names allowed in `modes/` and `snapshots/` change. Two new checks: see below. |
| 0.15 | What a reader would otherwise supply: `candidates` and the token of a station (4.2); the basis of a duration in its key, one span or `windows_note`, the circular mean of an angle (4.2.2); the gate of a single window on its two halves, other stopping rules and the meaning of `solver_regime_mismatch` (4.2.3). Two parameters and a replica in an alias (2.1); a signed field in an odd number of levels, 255 (3.3, 4.7); `spec_version` in `manifest.json` (4.8). Three new checks, counted from the version a capsule declares: see below. |
| 0.16 | A case computed on part of a symmetric body: `symmetry` (4.2). `lines/`, the station of one dimension less, a CSV with no image (4.3.1). The extent of the domain, `domain` (4.2), and a study of it, `discretization.domain` (4.2.4). The domain as the first suffix of an alias, and a suffix that never reuses the letter of a parameter (2.1). One new check, counted from the version a capsule declares: see below. |
| 0.17 | The number of a diff taken from the tables behind its views, with the image kept as the figure (4.7). A capsule that adds layers to a published one takes a suffix naming the layer (2.1); `modes/`, `snapshots/` and the chain that produced them are recorded in `manifest.json` (4.8, 4.9). `examples/as-published/` holds every published capsule (3.1). A `stop_reason` for a run that passes its gate and is not flat (4.2.3); the order within a pair of modes (4.9.2). One new check, counted from the version a capsule declares: see below. |
| 0.18 | The budget in counted tokens, 95,000, and the ledger at measured rates (3.5). No new check: see below. |
| 0.19 | The drift of the period: stated in `signals.json` (4.9.1) and gated between the two halves of a periodic run (4.2.3). How each value was taken in space, and the definition and sampling of derived quantities (3.6, 4.2). The layout of an image, its lettering and its background (3.3). Three new checks: see below. |
| 0.20 | The package an adapter leaves, `pkg_<alias>`, is the one interface between a solver and the extractor (4.11). The time step and the Courant number of a transient run (4.2). `recirculation_length_D` defined, and a third way of taking a value, at the solver's nodes (3.6, 4.2). Three new checks: see below. |
| 0.21 | The wavelength of a pair of modes is taken on the nodes of the decomposition, and `modes.json` declares how in `wavelength` (4.9.2). One new check: see below. |
| 0.22 | The convergence block gives the residuals a key, `residuals` with `residual_basis`, required when the run stopped on them, and a capsule that declares 0.22 no longer writes the block of before 0.4 (4.2.3). One new check: see below. |
| 0.23 | Where the friction on a closed body vanishes, in `wall_topology` (4.5.1). `summary.json` declares the version and the manifest is checked against the files (4.2, 4.8). Strict JSON (3.2), digits that claim no accuracy (3.6), the effective size of the volume sample (4.4), and `profile`, the vocabularies a capsule is written in (4.2). Two new checks: see below. |
| 0.24 | A run solved by iterations writes `convergence`, converged or not (4.2.3); the `window` and `temporal` blocks of a periodic time-accurate run are named (4.2.2); the pack and the read receipt (4.12, provisional). |
| 0.25 | The `tolerance` of a residual is the bound the solver compared it against, with the factor the solver applies (4.2.3). |
| 0.26 | In `wall_topology`, `tau_over_max` is the mean over the mesh faces that meet at the point, and a count with cancelled pairs is read again (4.5.1). The `window` and `temporal` blocks of a periodic run state their span once (4.2.2). |
| 0.27 | What the manifest says about how the values were formed is checked against `summary.json` (3.6, 4.8). A `courant_definition` that begins `UNRESOLVED` is read as missing (4.2). The minimum of section 2 names the manifest. |
| 0.28 | A run is read at instants declared before it runs, a scalar may carry the value of a source beside it, and a box periodic in three directions may carry its spectrum in space (4.2, 4.9.4). The profile `fluids` names the quantities of a box with no body; a transient run says what it was solved with and what it cost (4.2, 4.8). A transient run without `signals/` is asked for `time_step`, and `time_step` says how many steps a run took and when it ended (4.2). The Reynolds number is `reference.re`; an extreme says where it was read; `mesh.wall.edge_layers` and `time_mean_check` (4.2). A `stop_reason` names every quantity that failed (4.2.3), and section 5 lists the questions a capsule answers. |
| 0.29 | `disclosure.json`, the audit of what a capsule exposes, is specified (4.10), and an audited capsule has a suffix (2.1). The gate of a run judged by its windows can be formed again: `n_cycles_gate` and the two formulas; `fixed_point_against_regime_expected` takes the place of `solver_regime_mismatch` (4.2.3). `case` cites the build card and the builder of a case (4.8). No `tIME` in a PNG (3.3). The `numerics` that 0.28 asks for is no longer reported as a leftover (4.2.1). |
| 0.30 | Every image with a colorbar names its `field` in `manifest.json`, a column of the table beside it where there is one, and a tool reads the label drawn on the image (3.3, 4.8). Which velocity components are signed fields is said (3.3). An expected value whose source forms it otherwise is converted, and `ref` says how (4.2). The standard error of the gate is said to take the cycles as independent, and a program that drives the solver to a fixed point writes `fixed_point_residual` (4.2.3). |

### 0.3 → 0.4

- 4.2.1: root block `environment` (`solver`, `version`, `build`, `platform`,
  `precision`, `renders.scope`) absorbs `numerics`; precision is read from the
  `BuildEnv` field of `setup.txt`.
- 4.7: `diffsrc/` lives at the repository root; `diff.json` declares the sha256 of
  every measured view and every grayscale frame, and the tool stops on a mismatch.
- 4.7: `base.commit` is the full 40-character SHA, provisional while its history is
  only local, written or re-verified as the last step before the push.
- 4.2.2: window statistics. Every published scalar of a run not `converged` carries
  `_sd`, `_window_iterations`, `_n_windows` and `_statistic`; extremes carry no
  `_sd`; probes and plane extremes carry the same keys.
  `mass` is nondimensional, `mesh.cells` an integer, `designed_for_Re_range`
  replaces `designed_for_Re`.
- 4.2.3: block `convergence` for runs judged by window statistics: its keys,
  `status` in `converged`, `stationary`, `not_stationary`, `no_steady_state`,
  the `stop_reason` templates, and `convergence.uncertainty`.
- 3.1: inside `reference`, unit suffixes are accepted as written (`_m_s`,
  `_kg_m3`); `_per_` for division is a recommendation, not a rule.
- Compatibility: a 0.3 capsule without `environment` now warns, and fails under
  `--strict`. Everything else a 0.3 capsule carries stays valid.

### 0.4 → 0.5

- Preamble: a definition says what an artifact carries and why; a recipe under
  **Recipe (Simcenter STAR-CCM+)** is one way to meet it.
- 4.1, 4.2.1: `setup.txt` and `environment` defined without naming a solver; the
  trimming macro and the `BuildEnv` reading of precision move under Recipe.
- 4.2: a key names the quantity, never the instrument; a probe is named by the
  quantity and the place, and the instrument goes beside the value, as
  `probes.<name>.report` does.
- 4.2.3, 4.8: the solver mode is written in the solver's own terms, and every
  script or macro of the chain declares the build it was verified against.
- 3.5: 60,000 tokens is the series' design budget; the ledger reports an excess and
  the validator does not refuse it.
- 2: decimal point `p`, power of ten `e`, sweeps zero-padded; two capsules of one
  case that differ in how they were produced share the alias plus a suffix naming
  the difference.
- Compatibility: no check changes. A probe key published before 0.5 that carries
  the instrument's prefix, `LLM_u_over_U_axis_x2D` in the five Part 7 cube
  capsules, stays valid as published.

### 0.5 → 0.6

- 3.6: every value says how it was formed, a CSV in its header comment and an
  image in its burned-in title, with the names of 4.2.2.
- 4.3: the plane header also declares how the values were formed and how many
  nodes fall in the body; a grid node inside the solid, or on its surface within
  1e-6 of the reference length, is omitted and counted.
- 4.2: `cd = cd_pressure + cd_friction`; friction is the tangential part of the
  viscous traction, and the normal part belongs to neither.
- Compatibility: no check changes. The five Part 7 cube capsules, published
  before 0.6, stay valid as published: their plane headers do not say how the
  values were formed, and `plane_y0.csv` keeps 11 nodes on the cube surface,
  415 of 429.

### 0.6 → 0.7

- 2.1: one principle for aliases, four rules (a capsule on its own, a sweep, a
  variant that differs in how it was produced, a solver code) and the table of
  solver codes. It restates the 0.5 paragraphs on numbers and suffixes, which
  it replaces; every published alias already follows it.
- 4.8: `manifest.json` names the chain by path and sha256 and keeps
  solver-specific names in `recipe` objects. `run_macro.java` is no longer a
  capsule artifact.
- Compatibility: no new check. The validator and the ledger no longer accept
  `run_macro.java` at the capsule root; no published capsule carries one. The
  five Part 7 manifests, published before 0.7, keep their form and carry no
  `recipe` object.

### 0.7 → 0.8

- 4.2.2: `_statistic` gains `time_mean` and `time_rms`; a `time_rms` value
  carries no `_sd`. A span over physical time is `_window_tU_over_L: [a, b]`,
  in place of `_window_iterations`, never next to it.
- 3.6, 4.3, 4.6: a span is written `over iterations <a>-<b>` or
  `over tU/L <a> to <b>`, with the reference length named as the case
  names it.
- 3.3: lightness-monotonic means L* only rises or only falls along the bar; the
  manifest names the map as the producing software names it.
- 4.2: the Reynolds number is `re` in `reference`; a sweep repeats it in
  `sweep.value`.
- Compatibility: no new check. The validator accepts the two time statistics
  and the time window. Capsules published before 0.8 keep their Reynolds keys,
  `reynolds_number`, `reynolds_L` or `re_cr`, as published; `examples/README.md`
  lists them.

### 0.8 → 0.9

- 4.2.4: `discretization` says how far the published values sit from the
  continuum. `study` is `none`, `space`, `time` or `space_time`; each quantity
  of a space study carries `values`, `behaviour`, `p`, `extrapolated`,
  `gci_fine` and a `status` of `converged`, `reduced_order`, `nominal` or
  `not_asymptotic`, and `iteration_error` may give each mesh its remaining
  iteration error. The block retires `mesh.note` as free text about
  independence.
- 4.2.3: an entry of `convergence.quantities` may carry `n_e`, with
  `n_e_source`, `n_e_window` and `residual_error_est`.
- 4.2: a derived quantity read off a sampled grid, line or set of wall points
  declares `sampling`, or `<name>_sampling` next to a scalar in a flat block.
- 0.7 → 0.8 above: the written span reads `over tU/L`, as 3.6 has it.
- Compatibility: one new check, inside `summary_blocks` and only where
  `discretization` exists: `status` takes one of the four values,
  `not_asymptotic` carries no `extrapolated` or `gci_fine`, an `oscillatory`
  quantity no `extrapolated`, `reduced_order` carries `assumed: true`, and
  `iteration_error` has as many entries as `family`. Capsules published
  before 0.9 carry no `discretization` block and keep `mesh.note`; they stay
  valid as published.

### 0.9 → 0.10

- 4.2.4: `space.order_band` declares the band around the expected order.
  `status` takes a fifth value, `above_order`, which publishes no
  extrapolate and computes `gci_fine` with `gci_order` and `gci_fs`.
  `behaviour` and `status` are read separately, so an `oscillatory`
  quantity may be `converged`, `nominal` or `not_asymptotic`. An entry of
  `iteration_error` may hold `"value": null`.
- 4.2: `cd` is the whole traction on the wall, and `cd_viscous_normal`
  joins the split where the normal viscous part exceeds 0.1% of `cd`.
- Compatibility: the check of 0.9 takes the five states, asks `above_order`
  for `gci_order` and no `extrapolated`, an `oscillatory` quantity for one
  of its three states, `order_band` where a `monotone` quantity is
  `converged`, `reduced_order` or `above_order`, and a number or null in
  each entry of `iteration_error`. The same check also warns: in `summary.json`, a
  coefficient split into `_pressure` and `_friction` closes to within 0.1%
  with `_viscous_normal` taken as zero where absent. Every capsule in
  `examples/` that splits a coefficient closes well inside that bound, so
  the 0.6 and 0.10 readings of `cd` agree there; none carries a
  `discretization` block, and all stay valid as published.

### 0.10 → 0.11

- 4.9.1: `signals/` holds `phase_average.csv`, `spectrum.csv` and
  `signals.json`, all formed over one window of whole periods of a
  reference signal. The phase average carries a mean and a cycle to cycle
  standard deviation per signal and phase, interpolated linearly in time
  within each cycle; the spectrum is one-sided, normalised so that its
  bins up to Nyquist sum to the variance over the window. A capsule has
  one window: `signals/` uses the one `summary.json` declares, if any.
- Compatibility: the `declared_files` check accepts those three names in
  `signals/` and no longer the `signal_*.csv` and `spectra_*.csv` it
  accepted before. No capsule in `examples/` carries `signals/`, so all stay
  valid as published.

### 0.11 → 0.12

- 4.6: a view shows a field. On a stretch of a row without background, at
  least a tenth of the width, a drawn field carries 8 colors or more, or as
  many as its declared colorbar levels if fewer; the views in `examples/`
  carry 57 or more, and a blank render carries one. A view without such
  stretches fails unless it is a difference named `*_diff`.
- New check `view_field` in `tools/check_capsule.py`. It decodes the PNG
  with the standard library and warns, so a capsule published before 0.12
  stays legal as published and fails only under `--strict`. Every capsule
  in `examples/` passes it.

### 0.12 → 0.13

- 4.1: `setup.txt` may be written in a compact notation of five rules that
  decodes to the plain form byte for byte, and then opens with the notation
  header verbatim. The plain form stays valid and `setup.txt` stays settled.
  `tools/setup_v2.py` encodes and decodes.
- New check `setup_notation` in `tools/check_capsule.py`. It skips a plain
  `setup.txt`. A compact one fails when its header differs from the one 4.1
  quotes, when a back reference resolves to no earlier subtree or to more
  than one, or when a template does not expand. A TAB, a template line or a
  ` ^` reference without the header warns, so a plain `setup.txt` that
  carries one stays legal and fails only under `--strict`. Every capsule in
  `examples/` and `examples/as-published/` keeps the plain form, and the
  check skips all 17.

### 0.13 → 0.14

- 3.3: a signed field keeps a lightness-monotonic map on a range from `-a`
  to `+a`, and `manifest.json` marks its colorbar `"signed": true`. New
  check `signed_range`: a colorbar marked signed whose range is not
  symmetric about zero warns.
- 4.2.2: `phase_mean` joins `_statistic`, and 3.6 gives its written form.
  `summary_blocks` accepts it.
- 4.2.2: `mesh.wall`, optional, with `layers`, `layer_coverage` and
  `first_layer_L`. `summary_blocks` warns when the block lacks one of them
  or holds a value out of range. Capsules that carry a mesher's key of their
  own, such as `prism_layers_nonwall` in `capsule_cube_re0300`, stay as
  published.
- 4.9.1: `period_tU_over_L` in `signals.json`. 4.9.2: `modes/`, with
  `modes.json`, `coefficients.csv`, `modes_<station>.csv` and
  `mode_<kk>_<component>.png`. 4.9.3: `snapshots/`, with
  `snapshot_<field>_p<ff>.png`. The provisional names `mode_*.csv` and
  `modal_summary.json` no longer pass `declared_files`; no capsule in
  `examples/` carried them.
- New check `transient_layers`. Where `signals/` or `modes/` is present: the
  period's `mean` is `T / n_periods`; `cumulative` runs with the energy
  fractions, stays within `total_energy` and reaches 0.999; the first pair
  has `st_bin` equal to `n_periods`; a `modes_<station>.csv` has as many
  rows as the plane of that station, and `coefficients.csv` as many as
  `phase_average.csv`. Tolerance 0.1 percent, for rounded numbers.
- Both new checks warn, so a capsule published before 0.14 stays legal as
  published and fails only under `--strict`. Every capsule in `examples/`
  passes them; the cylinder runs `transient_layers` and has no period, the
  rest skip both.

### 0.14 → 0.15

- 4.8: `manifest.json` declares `spec_version`, the version the capsule was
  built to. The key is in every manifest published since Part 7, as `"0.4"`
  or `"0.7"`; this version defines it. What 0.15 adds is counted where the
  declared version is 0.15 or later, and reported as information otherwise.
- 3.6, 4.3, 4.4: new check `plane_formation`. The header of every
  `planes/*.csv` and of `samples.csv` names a statistic of 4.2.2 and its
  instant or span. The rule is that of 0.6; the check is new because a
  reader given no statement supplied one, `instantaneous at iteration
  15000`, three times out of three.
- 4.2.2: the statistics of `summary.json` share one span or the capsule
  carries `windows_note`; a quantity is published over one span. New check
  `window_consistency` compares the spans of `summary.json`, outside
  `convergence`, and the window of `signals.json`. A duration, an instant
  or a count of steps carries its basis in the key. The mean of an angle is
  circular. `plane_extremes` of a `converged` run is `instantaneous`.
  `mesh.wall.first_layer_L` is the mean over the wall, weighted by area.
- 4.2: `candidates`, with `status`, a `note` on a `discarded` entry and
  `published_as` on a `kept` one, and new check `candidates`. A scalar read
  at a station ends in the token of that station.
- 2.1: a minus sign is `m`; two parameters in one alias go from what is
  built to what flows; a replica carries `_rep<nn>` and `summary.json` its
  `realization { index, count, seed }`, which `summary_blocks` checks
  against the alias.
- 3.3, 4.7: a signed field is drawn in an odd number of levels, 255 in an
  8-bit PNG. `signed_range` warns on an even `levels`; `diff.json` may
  declare `colorbar_levels: 255` when `view_contract` is marked signed.
- 4.2.3: the gate of a run with one window reads its two halves, and the
  cycle count is that of the reference signal; `criterion` may be
  `residual_tolerance` or `fixed_point_drift`; `solver_regime_mismatch` is
  `true` only for a fixed point under an expected regime that is not
  steady. 4.9.1: the crossings are interpolated between samples, and a
  field statistic declares its own span. 4.2.4: the published value is the
  one on the mesh, and the extrapolate travels beside it.
- 5: the validator checks form, not plausibility.
- Compatibility: no capsule in `examples/` or `examples/as-published/`
  changes its result, with or without `--strict`. None declares 0.15, so
  the findings below are information, listed under `--verbose` and
  announced in one line of the report. Eight capsules in `examples/` carry
  plane tables whose header does not say how the values were formed, the
  five Part 7 cubes, `capsule_cube_re200`, the delta wing and the jet, the
  jet in `samples.csv` too; `capsule_cylinder_re0100` says it. The jet
  keeps its keys written with `_at_`, such as `tracer_max_at_x5`, and a
  `kept` candidate that holds its value and no `published_as`. They stay
  as published.

### 0.15 → 0.16

- 4.2: `symmetry { modeled, planes, not_applicable, note }` for a case
  computed on half or a quarter of the body. Coefficients and reference
  area are those of the whole body; a quantity the symmetry fixes is
  omitted and listed in `not_applicable`; a suppressed regime leaves
  `regime_expected` as it is and `solver_regime_mismatch` `true`.
- 4.3.1: `lines/`, with `line_<coordinates>.csv`, the header of a plane
  with points for nodes, and no image. In a two-dimensional case the
  stations across the flow are lines. New check `line_tables`: the stem
  names the coordinates held constant in the order x, y, z, and the header
  gives the spacing, the points returned of those requested and the
  precision. `plane_formation` reads the headers of `lines/` too, and
  `declared_files` accepts the directory.
- 4.2, 4.2.4: `domain` gives the extent of the domain along each axis as a
  pair, and `discretization.domain` a study of it, with `study` taking
  `domain`, `space_domain`, `time_domain` and `space_time_domain`. The
  published value is the one computed in the capsule's own domain.
  `summary_blocks` checks the pairs, the eight names of `study`, that
  `sizes` runs smallest first and that every studied quantity is a
  published key with one value per size and a `delta`.
- 2.1: the order of suffixes is domain, solver, mesh, precision, replica;
  a suffix that would reuse the letter of a parameter of the same alias is
  spelled out.
- Compatibility: no capsule in `examples/` or `examples/as-published/`
  changes its result, with or without `--strict`. None carries `symmetry`,
  `lines/` or `discretization`, and what 0.16 adds is counted only where
  `manifest.json` declares 0.16 or later (4.8). The Ahmed body keeps its
  `domain` block with `x`, `y` and `z`, and the jet its
  `geometry.domain_x_D`; `_m2` stays as published.

### 0.16 → 0.17

- 4.7: the number of a pair comes from the tables behind its views where
  the solver can export them. Five rules fix the source, the pairing by
  nearest centre on the cells of the base, the window, the floor of the
  remap between two meshes and the cells left without a pair.
  `pairs[]` gains `source` and, for `table`, a `table` block with the
  hashes of both tables, the window, the areas, `remap_floor` and
  `changed_area_fraction`. The grayscale diff stays as the figure. The
  tables are instrument and stay outside the capsule. `diff_manifest`
  checks the block where a pair declares `table`; a pair without `source`
  was measured on the image, as every published pair was.
- 2.1: a capsule that adds layers to a published one takes a suffix naming
  the layer folder, `_modes`; the order of suffixes is domain, solver,
  mesh, precision, layer, replica.
- 4.8, 4.9: a capsule with `modes/` or `snapshots/` records each folder in
  a block of `manifest.json`, with the card block that asked for it and
  every file by path and sha256, the colorbar of every image, and the
  chain of the tools that produced them in `postprocess`. The package
  hands them over in `postprocess.json`, which stays out of the capsule.
  New check `layers_recorded`: every file of both folders has its entry,
  the hash is the file's, every image has a colorbar with its range and
  colormap, and `postprocess.chain` names each tool by path and sha256.
- 3.1: `examples/as-published/` holds every published capsule, copied when
  its post is published and frozen from then on.
- 4.2.3: a `stop_reason` template for a run that reaches `max_iterations`
  with every gated quantity passing and a signal that is not flat.
- 4.9.2: within a pair the order is the gauge's, so `energy_fraction` need
  not decrease inside it; outside pairs, modes go in decreasing energy.
- Compatibility: no capsule in `examples/` or `examples/as-published/`
  changes its result, with or without `--strict`. None carries `modes/`,
  `snapshots/` or a pair measured on tables, and what 0.17 adds is counted
  only where `manifest.json` declares 0.17 or later (4.8).

### 0.17 → 0.18

- 3.5: the target is 95,000 counted tokens, the 60,000 of before times the
  1.58 measured between the estimate and the count on every capsule of the
  repository. The ledger declares measured rates by kind of file and names
  the tokenizer and the date. No published capsule changes: the weights in
  its `manifest.json` stay as they were built.
- Compatibility: no capsule in `examples/` or `examples/as-published/`
  changes its result, with or without `--strict`. No check is new.
  `check_capsule.py` 1.19 declares 0.18, and the extractor writes that
  version into `manifest.json`, so the `spec_version` of a capsule also
  says which rates its `tokens` were measured at: estimated up to 0.17,
  measured from 0.18.

### 0.18 → 0.19

- 3.3: an image is three bands, title, field and colorbar, with nothing
  drawn over the field and a margin of 20 px on its four edges; its height
  follows the field; the lettering has fixed sizes and a minimum; the
  background is a neutral grey at least 20 CIEDE2000 from every colour of
  the bar, declared in `manifest.json`; field views take no bar in shades of
  grey; the title names the case as `capsule_<alias>`, in one order, and
  states how the values of that image were formed. New check
  `image_layout`: every image of the manifest declares its background and
  its four corner pixels are of that colour.
- 3.6: a value read at a point says whether it is the value of the cell
  that holds the point or a value interpolated to it; two layers that match
  row by row take their values the same way, or both say how.
- 4.2: `sampling` of a probe takes `"cell"` or `"interpolated"`, a grid
  adds `values`. A quantity formed otherwise than defined here, or not
  defined here, carries its definition. `mass_imbalance` is defined from
  the two flows beside it. A statistic sampled otherwise than
  `convergence` declares `<name>_sampling_interval`.
- 4.2.3: the gate of a periodic run reads the period too. `quantities`
  gains the entry `period_tU_over_L`, with `drift_over_mean` in place of
  `drift_over_se` and `sd_log_ratio_over_tol`, against
  `period_drift_tolerance`. A fourth clause in the `stop_reason` of a gate
  that failed. New check `period_drift`: the trend of the period adds up,
  and the entry of the period is formed and judged as stated.
- 4.3, 4.9.1, 4.9.2: the header of `planes/` and `modes/` and the columns
  of a probe say how the values were taken; `signals.json` gains `probes`,
  and `period_tU_over_L` gains `slope_per_period` and `rel_change`, the
  trend of the period along the window; `phase_average.csv` says that its
  `_sd` columns do not see it; `closure` reconstructs about a mean the
  capsule holds. New check `point_values`: the headers say how the values
  were taken, a probe has its place and its sampling, and `mass_imbalance`
  follows from the flows beside it or carries its definition.
- Compatibility: no capsule in `examples/` or `examples/as-published/`
  changes its result, with or without `--strict`. None declares 0.19, and
  what 0.19 adds is counted only where `manifest.json` declares 0.19 or
  later (4.8); below it the three new checks report as information.
  `check_capsule.py` 1.20 declares 0.19.

### 0.19 → 0.20

- 4.11: what the package holds, `adapter.json`, `card.json`, `probe.txt`,
  `setup.txt`, `summary.json`, `staleness.json`, the raw tables of the
  planes, the views the solver alone can draw with `render.json`, the time
  history and, recommended, `run_log.txt`; one drawer for planes; who wrote
  the card; input tables as structure, origin and sha256.
- 4.8: the manifest repeats `card_source`, hashes `adapter.json` and the
  inputs, and repeats with a card a model proposed its model, its inputs
  and its signed corrections. New checks `card_source`: the manifest says
  who wrote the card, and a proposed one names its model and its inputs;
  and `published_card`: a proposed card carries corrections signed by a
  person, which `--strict` requires.
- 4.2: `time_step` for transient runs, with the Courant number and its
  definition. New check `time_step`: a run with `signals/` carries it, with
  the step in reference times and the definition of the Courant number.
  `recirculation_length_D` is defined; a chain that forms it otherwise
  declares its definition.
- 3.6, 4.2, 4.3: `sampling` takes `"node"`, written `values at the solver's
  nodes`, for values read at the solver's own nodes.
- Compatibility: no capsule in `examples/` or `examples/as-published/`
  changes its result, with or without `--strict`. None declares 0.20, and
  what 0.20 adds is counted only where `manifest.json` declares 0.20 or
  later (4.8); below it the three new checks report as information.
  `check_capsule.py` 1.21 declares 0.20.

### 0.20 → 0.21

- 4.9.2: `wavelength_L` is taken on the nodes of the decomposition, those
  of `region`, and not on the tabulated ones, which the text named and the
  chain never used. `modes.json` gains `wavelength`: the component whose
  phase is followed, by its column suffix, the nodes and the amplitude
  fraction. A reader cannot rebuild `wavelength_L` from a station. New
  check `mode_wavelength`: a capsule with `modes/` declares `wavelength`,
  with a component the columns of its stations carry, on the nodes of
  `region`, with a fraction between 0 and 1.
- Compatibility: no capsule in `examples/` or `examples/as-published/`
  changes its result, with or without `--strict`. None declares 0.21, and
  what 0.21 adds is counted only where `manifest.json` declares 0.21 or
  later (4.8); below it the new check reports as information.
  `examples/capsule_cylinder_re0100_modes` declares 0.16 and keeps its
  `wavelength_D` as published. `check_capsule.py` 1.22 declares 0.21.

### 0.21 → 0.22

- 4.2.3: the residuals get a key. `residuals` holds one entry per residual
  the solver reports, named in the solver's own terms, with its `value`
  and, when the run was stopped on it, its `tolerance`; `residual_basis`
  says what the residuals are and how they are scaled. A run stopped on
  `residual_tolerance` shows every residual the rule read; under any other
  criterion the key is optional. A residual is not compared across
  capsules.
- 4.2.3: a capsule that declares 0.22 or later no longer writes the block
  of before 0.4. Its `convergence` has a `status` and a `criterion` named
  in this section. The block stays valid in the capsules that carry it.
- New check `convergence_residuals`: from 0.22, a `convergence` block with
  `status` and one of the three criteria; under `residual_tolerance`,
  `residuals` with `residual_basis` and a `tolerance` in at least one
  entry; wherever `residuals` appears in a block with `status`, a numeric
  `value` in every entry.
- Compatibility: no capsule in `examples/` or `examples/as-published/`
  changes its result, with or without `--strict`. None declares 0.22, and
  below it the new check reports as information: the capsules that carry
  the block of before 0.4, and the two AcuSolve capsules, whose
  `criterion` is free text. `check_capsule.py` 1.23 declares 0.22.

### 0.22 → 0.23

- 4.5.1: `wall_topology`, an optional block of `features.json`: the points
  where the friction on a closed body vanishes, each with its kind, role,
  index and place, how the friction was formed, and the sum of indices the
  surface fixes. `tools/wall_topology.py` writes it. New check
  `wall_topology`.
- 3.2: JSON artifacts are strict JSON. `NaN`, `Infinity` and `-Infinity`
  are not numbers; a value that is not known is `null`, with the reason
  beside it.
- 4.8: what the manifest says about the capsule is checked: the `sha256` of
  each file it names, the rows of each table, the token count of every file
  and their total. New check `manifest_integrity`, from 0.23.
- 4.2.4: the validator holds a capsule to the `discretization` key from
  0.23 on; before, it says nothing.
- 4.2 and 4.8: `summary.json` carries `spec_version`, and the manifest
  repeats it. The version a capsule declares is the one in `summary.json`,
  failing that the one in the manifest. Two that differ are an error, and a
  capsule that declares 0.23 or later carries a manifest.
- 4.2: `summary.json` may carry `profile`, the list of the vocabularies the
  capsule is written in. The one defined is `fluids`; a capsule without the
  key is read as `["fluids"]`. A profile the validator does not know is
  reported, from 0.23, and its keys are not checked.
- 3.6: the digits of a value claim no accuracy; what it is worth is said
  beside it.
- 4.4: the cloud is an inventory, not a quadrature, and its header gives
  `n_eff`, the effective size of the sample over its weight column, checked
  from 0.23 in `plane_formation`.
- Compatibility: no capsule in `examples/` or `examples/as-published/`
  changes its result, with or without `--strict`. None declares 0.23.
  `check_capsule.py` 1.24 declares 0.23 and runs thirty-nine checks.

### 0.23 → 0.24

- 4.2.3: a run solved by iterations writes `convergence`, whether or not it
  reached a fixed point; a time-accurate run, with its spans in tU/L, may
  leave it out. Reported from 0.24 in `convergence_residuals`.
- 4.2.2: **Periodic content**, the `window` and `temporal` blocks that the
  time-accurate cylinders already carry, now named in this document.
- 4.12 (provisional): the pack, a reading form of the capsule in one text
  file with a mark at the end of each file, and the read receipt that lets
  whoever asks tell what reached the reader. `tools/capsule_pack.py` writes
  the pack and checks a receipt with `--compare`.
- Compatibility: no capsule in `examples/` or `examples/as-published/`
  changes its result, with or without `--strict`. `check_capsule.py` 1.25
  declares 0.24 and runs thirty-nine checks.

### 0.24 → 0.25

- 4.2.3: the `tolerance` of an entry of `residuals` is the bound the solver
  compared the residual against, after any factor it applies to the
  tolerance it was given, and `residual_basis` names the factor. A residual
  the solver checks at all is gated.
- Compatibility: the text only; no check changes. No capsule in `examples/`
  or `examples/as-published/` changes its result, with or without
  `--strict`. `check_capsule.py` 1.26 declares 0.25 and runs thirty-nine
  checks.

### 0.25 → 0.26

- 4.5.1: `tau_over_max` is the mean over the mesh faces that meet at the
  point, over the largest, and on a body with sharp edges it is not compared
  between meshes. `tools/wall_topology.py` averaged the triangles it cuts the faces
  into, and gave equal corners unequal values; the example is corrected. A
  count with `cancelled_pairs` above zero is read again with a smaller
  distance, and the tool warns when that distance is not below half the
  spacing of the points left.
- 4.2.2, **Periodic content**: `window` takes the keys of `signals.json`, and
  every scalar of `temporal` its span as `_window_tU_over_L` with
  `_n_periods`. `_t_start`, `_t_end` and `_n_cycles`, which stated the same
  span and count a second time, are no longer written. The two cylinders were
  built to an earlier version and stay as they are.
- Compatibility: no check changes, and no capsule in `examples/` or
  `examples/as-published/` carries `wall_topology`. `check_capsule.py` 1.27
  declares 0.26 and runs thirty-nine checks.

### 0.26 → 0.27

- 3.6, 4.8: new check `formation_agrees`. Where the manifest carries
  `formation` in `body`, the span of time or of iterations it gives for the
  scalars, the iteration it gives for an instant and the state its `regime`
  names are those of `summary.json`, and a field called instantaneous says
  when. `plane_formation` reads that a table says how its values were
  formed; nothing read whether what the manifest said was so, and a capsule
  built with the card of another run passed.
- 4.2: a `courant_definition` that begins `UNRESOLVED` is read as missing.
  `time_step` took any text that was not empty. It counts from 0.20, the
  version of the rule.
- 2: the minimum is `setup.txt`, `summary.json` and, in a capsule that
  declares 0.23 or later, `manifest.json`. The text still gave the first
  two, and the title of `required_files` with it; the check that reports a
  missing manifest is still `manifest_integrity`.
- Compatibility: `formation_agrees` counts where the declared version is
  0.27 or later (4.8); below it the check reports as information.
  `capsule_cylinder_re0100`, built to 0.7, is told that its manifest gives
  the scalars over tU/D 100 to 300 and `summary.json` over 105.521 to
  299.886, in `examples/` and in `examples/as-published/`; both stay as they
  are. No capsule in either folder changes its result, with or without
  `--strict`. `check_capsule.py` 1.28 declares 0.27 and runs forty checks.

### 0.27 → 0.28

- 4.2: instants. A run that neither repeats nor settles is read at the
  instants it lists in `instants`, and `instantaneous` in a key that ends
  in the token of one is the value there. New check `instants`: every token
  of a key, and of a table in `planes/`, `lines/` or `spectra/`, is listed;
  the token is the `tU_over_L` it declares, to the decimals written; each
  instant has its reason; a table says its instant in its header; and more
  than four instants are reported.
- 4.2: `<name>_expected` and `<name>_history_expected`. New check
  `expected_values`: the block names its source, and `difference` is the
  scalar minus `value`.
- 4.9.4: `spectra/`, the energy spectrum at an instant of a run in a
  periodic box. New check `spectra`: the rows, times the width of a shell,
  add up to the key the header names, times one less the share it says lies
  outside, to one part in a hundred. A column `wavenumber` in `signals/spectrum.csv`
  is reported: that file is the spectrum in frequency.
- 4.2: the block `energy` of the profile `fluids`, and the keys of `mass`
  for a box with no inlet. New check `energy_block`: `dissipation_resolved`,
  `dissipation_numerical_fraction` and `cell_over_kolmogorov` are formed
  again from their terms, bare or at each instant, the first and the last
  to five parts in a thousand and the share to five thousandths.
- 4.2: `numerics`. 4.8: `cost`. New check `numerics_cost`: a transient run
  carries `numerics`, with a `limiter` that is not empty, and
  `core_seconds_per_cell_iteration` is `core_seconds` over `mesh.cells`,
  `time_step.steps` and `numerics.inner_iterations`, to one part in a
  hundred.
- 4.2: `time_step` is asked of a transient run without `signals/`. The
  check passed over it, though the rule asks it of every transient run. It
  counts from 0.20, the version of the rule.
- 4.2: `time_step.steps` and `time_step.end_tU_over_L`. No span of
  `summary.json` ends after the run does, and a run that says when it ended
  may leave `convergence` out. The rule 0.27 kept out of `formation_agrees`
  comes back: an instant the manifest gives as a time is the end of the run
  or one of its instants.
- 4.2: a capsule of the `fluids` profile that declares 0.28 or later and
  has no `reference.re`, or has one that is not a positive number, is
  reported. `mesh.wall.edge_layers`, `time_mean_check` and the place of an
  extreme are optional. `cp_stagnation` is the value at the stagnation
  point from 0.28 on.
- 4.2.3: `stop_reason` for `no_steady_state` names every quantity that
  failed the gate, from 0.28 on. No check reads it, and the capsules
  published before stay as they are.
- 5: the sixteen questions a finished capsule answers. They ask for nothing
  the specification did not ask already.
- 4.11: the keys of `adapter.json`. No capsule changes: the package is
  outside it.
- Compatibility: what 0.28 adds counts where the declared version is 0.28
  or later (4.8); below it the checks report as information. The cylinders
  of `examples/` and `examples/as-published/` are told that they carry no
  `numerics`, and the capsules without `reference.re` that it is missing.
  No capsule in either folder changes its result, with or without
  `--strict`. `check_capsule.py` 1.29 declares 0.28 and runs forty-five
  checks.

### 0.28 → 0.29

- 4.10: `disclosure.json`. New check `disclosure`: the audit lists every
  file but itself, once, with the sha256 it has, and `manifest.json` with
  none; the words of `cleared_for`, `exposes`, `kind` and `resolution` are
  the ones defined; `accepted` has its `reason`; a finding names a file of
  the capsule or a layer, its folder with the slash, that holds one; a file
  or a layer `withheld` is not there; and `cleared` is true only with
  nothing open, with `cleared_by` and `cleared_on`. The file is optional
  and its form is an error at any declared version, because a clearance
  that is wrong must not pass.
- 4.2.3: `n_cycles_gate`, and the formula of the two ratios. Two published
  cubes, at Re 600 and 3000, give a `drift_over_se` that `n_cycles_last`
  does not reproduce: the window before the last held one cycle less. New
  check `window_gate`: `drift_over_se` and `sd_log_ratio_over_tol` are formed
  again from the entry, to half of what one cycle would move them, and a
  negative `drift_over_se` is reported, because it is an absolute value;
  `windows_closed` is the number of windows listed; `status` and
  `stop_reason` agree with every `pass`.
- 4.2.3: `solver_regime_mismatch` is
  `fixed_point_against_regime_expected`. The old name says that a solver
  does not suit a regime, and the key says something else; the new one
  names the key it is compared with. The value is checked against `status`
  and `regime_expected`.
- 4.2.1: 0.28 defined `numerics` for a transient run and left standing the
  rule of 0.4 that reports a block of that name. The validator asked for the
  block in one check and warned of it in another, and no transient capsule
  that declares 0.28 could pass `--strict`. None had been published. The
  leftover is now the block that carries `precision`, or any `numerics` in a
  capsule that declares a version before 0.28 or none.
- 4.2.1: `precision` in the `session` or the `adapter` of the manifest is the
  one of `environment`.
- 4.3: new check `plane_rows`: the nodes a header says it returned are the
  rows of the table.
- 4.8: `case`, optional. An entry carries its four fields. What 0.28 called
  the case card is the extraction card; `card.json` keeps its name in the
  package. The page beside an example, `<capsule_name>.md`, is not a card,
  and a solver code not yet in the table of 2.1 is told by
  `environment.solver`.
- 3.3: a `tIME` chunk is reported.
- 5: a question more, the eleventh. The six of the profile `fluids` move one
  place.
- Compatibility: but for `disclosure`, what 0.29 adds counts where the
  declared version is 0.29 or later (4.8); below it the checks report as
  information. `views/view_limit_cycle_diff.png` of the Ahmed capsule carries
  a `tIME`, and the capsules judged by windows have no `n_cycles_gate`. No
  capsule in `examples/` or `examples/as-published/` changes its result, with
  or without `--strict`. `check_capsule.py` 1.30 declares 0.29 and runs
  forty-eight checks.

### 0.29 → 0.30

- 3.3 and 4.8: every image with a `colorbar` has its `field` in
  `manifest.json`, in one of the entries that describe it. New check
  `colorbar_field`: an image with a colorbar and no `field` warns, and so
  do two entries of one image that disagree. Where a table stands beside
  the image under the same name, a `field` that is not one of its columns
  warns. Where none does, a `field` that is not written as a key warns, and
  so does one that a table of the capsule writes with other capitals or
  underscores. The label drawn on the image is read by
  `tools/read_colorbar_label.py`, outside the validator.
- 3.3: a velocity component across the stream is a signed field, and every
  component in a box with no stream; the component along the stream and a
  magnitude are not. No check is added.
- 4.2: an expected value whose source forms it with other reference
  quantities is converted to those of the key, and `ref` gives the number
  of the source, where it came from and the conversion.
- 4.2.3: the standard error of the gate takes the cycles as independent,
  and the text says what follows where they are not. A program that drives
  the solver to its fixed point writes `fixed_point_residual`. No formula
  and no threshold changes.
- Compatibility: `colorbar_field` counts where the declared version is 0.30
  or later (4.8); below it, it reports as information. The 64 colorbars
  recorded in `examples/` are of 50 images; 26 of them have a `field` and
  24 have none. Of the 26, one is not a key: `Pressure Coefficient`, in
  `capsule_naca0012_aoa5_xtr`. No capsule in `examples/` or
  `examples/as-published/` changes its result, with or without `--strict`.
  `check_capsule.py` 1.31 declares 0.30 and runs forty-nine checks.
