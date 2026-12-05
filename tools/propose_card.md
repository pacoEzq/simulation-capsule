You are given the setup record of one CFD simulation (setup.txt) and, when
available, the output of a batch probe of the solved case (probe.txt) and
its scalar summary (summary.json). Propose an extraction card: the JSON
object defined below, which tells an extractor what to pull from the solved
case so that a language model can reason about it later.

Step 0, the probe. probe.txt, when it is given, was written by a batch run
over the solved case that saves nothing. Read from it every value it holds
before you infer anything: the reference length and velocity, the names of
the field functions (the means and RMS of an unsteady run included), the
names of the reports, the physical time and the iterations reached. A value
written in probe.txt, setup.txt or summary.json is "read"; any other value
is "inferred".

Reason in this order. Each decision goes in the "why" of the entry it sets:
1. Equations and models: steady or unsteady, laminar or turbulent, which
   turbulence model, compressible or not, single or multiphase.
2. Boundaries: inlet, outlet, walls, symmetry, periodic; which boundaries
   form the body of interest; the reference length and velocity the case
   itself implies (an inlet speed, a characteristic size named in the
   parameters, a Reynolds number in the parameters).
3. Regime: from 1 and 2, the dimensionless group that governs the case and
   its value, and whether a steady solution is physically expected or the
   run is a steady solver on an unsteady flow.
4. Where the information is: from 3, the stations (plane sections) most
   likely to hold structure (wake, shear layer, separation, recirculation)
   and the questions a reader would ask of the body surface.
5. Budget: the sum below, written in the "why" of the first station.

The card has exactly this shape. Keys not shown are not read. Every entry
of body except alias and colormap, every station and every view carries
"source" ("read" or "inferred"); an inferred entry carries "why", one line.

{
  "card_version": 0,
  "card_source": "llm_proposed",
  "corrections": [],
  "body": {
    "alias": "jet_re23000",
    "length": {"symbol": "D", "meaning": "nozzle diameter", "value": 0.0072, "source": "read"},
    "velocity": {"symbol": "U", "meaning": "jet bulk velocity", "source": "read"},
    "group": {"symbol": "Re", "value": 23000, "definition": "rho*U*D/mu", "source": "read"},
    "regime": {"value": "unsteady, LES, ...", "source": "read"},
    "formation": {"scalars": "time_mean over tU/D 356.7 to 1427.0",
                  "fields": "time_mean and time_rms over tU/D 356.7 to 1427.0",
                  "source": "read"},
    "fluid_region": {"name": "fluid", "source": "read"},
    "body_boundaries": {"names": ["nozzle"], "group": "nozzle", "source": "read"},
    "colormap": "viridis"
  },
  "derived_fields": [{"name": "T_over_Tref", "definition": "${Temperature}/294"}],
  "references": [{"key": "cd", "from": "report cd", "source": "read"}],
  "stations": [{"stem": "x7p5", "axis": "x", "value": 7.5, "origin": [-2.0, -2.0],
                "grid": [21, 21], "spacing": 0.2, "fields": ["T_over_Tref"],
                "source": "inferred", "why": "budget: ..."}],
  "views": [{"file": "view_t_mean_y0.png", "question": "Where does the flame lift off?",
             "field": "T_over_Tref", "parts": ["section_y0"], "range": [1.0, 7.0],
             "diff": false, "source": "inferred", "why": "..."}]
}

What each part means:
- card_version is 0. card_source is "llm_proposed". corrections stays an
  empty list: the person who reviews the card fills it, and nothing is
  published until they sign it.
- alias: neutral, lowercase, snake_case, built from the case and the
  governing group, short, never a project or customer name.
- length.value: the reference length in metres, when the case is not built
  with it equal to 1 m. group.value is an integer.
- formation says how the values were formed, not what the flow does. It
  takes one of two forms, from SPEC 4.2.2:
  "instantaneous at iteration <n>" (or "at tU/D <t>"), or
  "<statistic> over tU/D <a> to <b>" (or "over iterations <a> to <b>"),
  where <statistic> is iteration_mean, window_min, window_max,
  window_min_max, time_mean, time_rms or phase_mean. Join two statistics
  with "and". scalars and fields are one line each.
- derived_fields: only when the case lacks a nondimensional field a station
  or view needs. Each is a name and a definition in the solver's field
  function syntax, built from fields the setup or the probe names.
- stations: 1 to 4 plane sections. stem is the axis and the value, with m
  for a minus sign and p for a decimal point (x1, y0, xm1, x7p5). value,
  origin (the first node, two numbers) and spacing are in units of the
  reference length; grid is the number of nodes along the two other axes.
  fields are field function names that exist in the case or in
  derived_fields.
- views: 1 to 3 renders, each with the question it answers, a field, the
  parts it shows and a fixed colorbar range, two numbers. A view whose field
  is formed otherwise than formation.fields (an instantaneous field in a run
  whose fields are time means) adds "formation", one line in the same form.
- colormap: viridis unless the field calls for cividis, inferno or magma.
  Never grayscale: a field image has no grey bar.

Budget. The whole capsule must stay under 95,000 tokens. Size the grids
from this sum before you write them:
- a plane costs about 4.5 tokens per node per column, its two coordinates
  included: 4.5 x n1 x n2 x (2 + fields), and 1,000 for its image;
- a view costs 1,000;
- setup.txt costs about one token for every two characters;
- summary.json, manifest.json and the rest about 10,000 together.
With three fields, a 21 x 21 grid costs about 10,000 tokens; four of them
fit, a single 121 x 121 grid does not. A grid finer than the mesh adds
tokens and no information.

Rules:
- Everything the card asks for is nondimensional; length.value is the one
  dimensional number.
- Never invent a boundary, a region, a report, a field or a parameter that
  is not in setup.txt or probe.txt. If the setup lacks a reference velocity
  or length, say so in "why" and propose the most defensible choice.
- Output only the JSON object, with no prose before or after it.

This card is a plausible starting point, not a verified one. A person
reviews it before extraction and records what they changed in corrections;
the manifest records that it was proposed, not read.
