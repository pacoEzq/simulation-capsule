#!/usr/bin/env python3
"""seed_errors.py: plant known contradictions in copies of public capsules.

Every template changes one datum and leaves in place another one that
contradicts it. Text is edited in place, located by key and value, in the
number format of the file; no JSON file is ever dumped again. What a
manifest.json records about a touched file (sha256, tokens) is recomputed,
and the clean copies go through the same step.

    seed_errors.py build    --repo R --matrix M --out O [--seed N]
    seed_errors.py verify   --repo R --out O
    seed_errors.py validate --repo R --scratch S --out O
    seed_errors.py table    --out O
    seed_errors.py samples  --out O

build     writes copies/, single/ and seeding_manifest.json
verify    diffs every copy against the clean one, line by line, tests each
          relation before and after, and fails if a file of a directory does
          not enter the package; writes diff_summary.md
validate  runs tools/check_capsule.py --strict --json inside the scratch
          clone; writes validator_results.json, then the table
table     writes validator_table.md from validator_results.json
samples   writes template_samples.md

Standard library only. The same seed gives the same bytes.
"""

import argparse
import collections
import concurrent.futures
import csv
import difflib
import hashlib
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
from decimal import Decimal, ROUND_HALF_UP

DEFAULT_SEED = 20261224
MAX_PER_COPY = 6

CAPSULES = [
    "cube_re0300_spec018", "cube_re0600", "cube_re1000", "cube_re3000",
    "cube_re200", "cube_re0100_acu", "cube_re0300_acu", "cylinder_re0100",
    "delta65_a13p3_re1e6", "naca0012_aoa5_xtr", "naca0012_aoa7",
    "ahmed25_re1e6",
]
TEMPLATES = ["S1", "S2", "S3", "S4", "S5", "S7", "S8",
             "X1", "X4", "X5", "X6", "X8", "X9",
             "D1", "D2", "D3", "D5", "D7", "D8", "D9"]
USABLE = ("si", "eq", "nueva")

# X9 is left out here: a fourth copy in the first three, and in the last one
# the clean capsule already disagrees with itself on that count.
X9_EXCLUDED = {"cube_re0300_spec018", "cube_re0600", "cube_re1000",
               "ahmed25_re1e6"}

# What the task sheet expects. Compared and reported, never enforced.
EXPECTED = {
    "cube_re0300_spec018": (18, 3), "cube_re0600": (18, 3),
    "cube_re1000": (18, 3), "cube_re3000": (18, 3), "cube_re200": (9, 2),
    "cube_re0100_acu": (17, 3), "cube_re0300_acu": (17, 3),
    "cylinder_re0100": (11, 2), "delta65_a13p3_re1e6": (7, 2),
    "naca0012_aoa5_xtr": (8, 2), "naca0012_aoa7": (8, 2),
    "ahmed25_re1e6": (4, 1),
}
EXPECTED_BY_TEMPLATE = {
    "S1": 7, "S2": 5, "S3": 5, "S4": 6, "S5": 7, "S7": 7, "S8": 9,
    "X1": 11, "X4": 9, "X5": 6, "X6": 6, "X8": 9, "X9": 7, "D1": 12,
    "D2": 11, "D3": 7, "D5": 7, "D7": 10, "D8": 8, "D9": 4,
}

# Pairs that never share a copy. D1-X4 only where X4 is a Reynolds number.
NEVER_TOGETHER = [("S1", "S7"), ("X5", "D3"), ("X5", "D8"), ("D3", "D8"),
                  ("X6", "D8"), ("D2", "D9")]
ANGLE_CAPSULES = {"naca0012_aoa5_xtr", "naca0012_aoa7"}

# Characters per token the ledger of the repository has used: the set that
# reproduces the counts of the clean manifest is the one applied.
TOKEN_RATES = {
    "claude": {"setup": 2.06, "json": 2.13, "csv": 1.48},
    "estimated": {"setup": 3.5, "json": 4.0, "csv": 2.5},
}


# ---------------------------------------------------------------------------
# Text with positions
# ---------------------------------------------------------------------------

def json_spans(text):
    """{path: (start, end)} of every value of a JSON text; a path is a tuple
    of keys and list indices."""
    spans = {}
    space = re.compile(r"[ \t\r\n]*")
    scalar = re.compile(r'"(?:[^"\\]|\\.)*"|[^\s,\]}]+')

    def skip(i):
        return space.match(text, i).end()

    def value(i, path):
        i = skip(i)
        start = i
        if text[i] in "{[":
            is_object, index = text[i] == "{", 0
            close = "}" if is_object else "]"
            i = skip(i + 1)
            while text[i] != close:
                if is_object:
                    m = scalar.match(text, i)
                    key = json.loads(m.group())
                    i = skip(m.end())
                    assert text[i] == ":"
                    i += 1
                else:
                    key = index
                    index += 1
                i = skip(value(i, path + (key,)))
                if text[i] == ",":
                    i = skip(i + 1)
            i += 1
        else:
            i = scalar.match(text, i).end()
        spans[path] = (start, i)
        return i

    value(0, ())
    return spans


def dotted(path):
    return ".".join(str(p) for p in path)


class Capsule:
    """The text files of one capsule, held in memory and edited in place."""

    def __init__(self, root):
        self.root = root
        self.text, self.binary = {}, []
        for base, dirs, names in os.walk(root):
            dirs.sort()
            for name in sorted(names):
                full = os.path.join(base, name)
                rel = os.path.relpath(full, root).replace(os.sep, "/")
                if name.lower().endswith(".png"):
                    self.binary.append(rel)
                else:
                    with open(full, "rb") as handle:
                        self.text[rel] = handle.read().decode("utf-8")

    def copy(self):
        twin = object.__new__(Capsule)
        twin.root, twin.text = self.root, dict(self.text)
        twin.binary = list(self.binary)
        return twin

    def has(self, rel):
        return rel in self.text

    def doc(self, rel):
        return json.loads(self.text[rel])

    def get(self, rel, path, default=None):
        node = self.doc(rel) if rel in self.text else None
        for key in path:
            try:
                node = node[key]
            except (KeyError, IndexError, TypeError):
                return default
        return node

    def summary(self, path, default=None):
        return self.get("summary.json", path, default)

    def first(self, paths, rel="summary.json"):
        """The first of these paths the file holds."""
        for path in paths:
            if self.get(rel, path) is not None:
                return path
        raise LookupError("none of %s in %s" % ([dotted(p) for p in paths], rel))

    def literal(self, rel, path):
        start, end = json_spans(self.text[rel])[path]
        return self.text[rel][start:end]

    def splice(self, rel, start, end, new):
        """Replace a span; returns (line number, old text)."""
        text = self.text[rel]
        old = text[start:end]
        assert "\n" not in old and "\n" not in new
        self.text[rel] = text[:start] + new + text[end:]
        return text.count("\n", 0, start) + 1, old

    def set_json(self, rel, path, new):
        start, end = json_spans(self.text[rel])[path]
        line, old = self.splice(rel, start, end, new)
        return {"file": rel, "key": dotted(path), "line": line,
                "old": old, "new": new}

    def set_match(self, rel, pattern, new, label, nth=0):
        """Replace group 1 of the nth match of a multiline pattern."""
        m = list(re.finditer(pattern, self.text[rel], re.M))[nth]
        line, old = self.splice(rel, m.start(1), m.end(1), new)
        return {"file": rel, "key": label, "line": line,
                "old": old, "new": new}

    def table(self, rel):
        lines = [l for l in self.text[rel].splitlines()
                 if l and not l.startswith("#")]
        return list(csv.DictReader(lines))

    def write(self, target):
        for rel in list(self.text) + self.binary:
            full = os.path.join(target, *rel.split("/"))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            if rel in self.text:
                with open(full, "wb") as handle:
                    handle.write(self.text[rel].encode("utf-8"))
            else:
                shutil.copyfile(os.path.join(self.root, *rel.split("/")), full)
            os.utime(full, (0, 0))  # dates tell no copy from another


# ---------------------------------------------------------------------------
# Numbers in the format of the file
# ---------------------------------------------------------------------------

def decimals(literal):
    return len(literal.split(".")[1]) if "." in literal else 0


def fixed(value, places):
    quantum = Decimal(1).scaleb(-places)
    return format(value.quantize(quantum, ROUND_HALF_UP), "f")


def plus(literal, step):
    assert "e" not in literal.lower()
    return fixed(Decimal(literal) + Decimal(step),
                 max(decimals(literal), decimals(step)))


def times(literal, factor):
    assert "e" not in literal.lower()
    return fixed(Decimal(literal) * Decimal(factor), decimals(literal))


def tenth(literal, text):
    """A tenth of the number. Files written with E- notation go to it below
    1e-3, as their writer does; the others keep plain decimals to 1e-4."""
    m = re.fullmatch(r"([\d.]+)([eE])(-?)(\d+)", literal)
    if m:
        power = int(m.group(3) + m.group(4)) - 1
        width = len(m.group(4))
        return "%s%s%s%0*d" % (m.group(1), m.group(2),
                               "-" if power < 0 else "", width, abs(power))
    value = Decimal(literal) / 10
    if re.search(r"\dE-\d", text) and value < Decimal("0.001"):
        sign, digits, exponent = value.normalize().as_tuple()
        body = "".join(map(str, digits))
        return "%s.%sE%d" % (body[0], body[1:] or "0",
                             exponent + len(body) - 1)
    return format(value.normalize(), "f")


def swap_digits(literal):
    """Exchange the second and third digits: 501860 -> 510860."""
    assert literal.isdigit() and literal[1] != literal[2]
    return literal[0] + literal[2] + literal[1] + literal[3:]


# ---------------------------------------------------------------------------
# Where each capsule keeps each datum
# ---------------------------------------------------------------------------

SUM, MAN, SET = "summary.json", "manifest.json", "setup.txt"
CELLS = [("mesh", "cells"), ("mesh", "cell_count"), ("case", "mesh", "cells")]
MU = [("reference", k) for k in ("dynamic_viscosity_pa_s", "viscosity_pa_s",
                                 "mu_ref_pa_s", "viscosity_mu_pa_s")]
RHO = [("reference", k) for k in ("density_kg_per_m3", "rho_ref_kg_per_m3",
                                  "density_rho_kg_per_m3")]
SPEED = [("reference", k) for k in ("velocity_m_per_s", "u_inf_m_per_s",
                                    "velocity_U_m_per_s")]
LENGTH = [("reference", k) for k in ("side_m", "length_scale_D_m", "chord_m",
                                     "chord_root_m", "length_L_m")]
REYNOLDS = [("sweep", "value"), ("reference", "re"),
            ("regime", "reynolds_number"), ("case", "flow", "re_cr"),
            ("reference", "reynolds_L")]
DRAG = [(("forces", "cd"), ("forces", "cd_pressure"), ("forces", "cd_friction")),
        (("scalars", "c_d"), ("scalars", "c_d_pressure"), ("scalars", "c_d_friction")),
        (("scalars", "cd_total"), ("scalars", "cd_pressure"), ("scalars", "cd_friction"))]
STAGNATION = [("pressure", "cp_stagnation"), ("surface", "cp_stagnation"),
              ("scalars", "cp_max_wing")]
FLOWS = [(("mass", "mdot_in_over_rhoUD2"), ("mass", "mdot_out_over_rhoUD2"),
          ("mass", "mass_imbalance")),
         (("scalars", "mdot_inlet"), ("scalars", "mdot_outlet"),
          ("scalars", "mass_imbalance"))]
RECIRC = ("wake", "recirculation_length_D")
REATTACH = ("wake", "x_reattach_D")


def is_cylinder(c):
    return c.has("planes/plane_z0.csv")


def is_acusolve(c):
    return "AcuSolve" in c.text[SET][:200]


def is_ahmed(c):
    return c.summary(("scalars", "check_area")) is not None


def drag_keys(c):
    return next(k for k in DRAG if c.summary(k[0]) is not None)


def flow_keys(c):
    return next(k for k in FLOWS if c.summary(k[1]) is not None)


def probe_path(c):
    name = next(iter(c.summary(("probes",))))
    return ("probes", name, "position_D", 0)


def u_column(rows):
    return next(k for k in ("u_over_U", "u_U", "u_over_U_mean") if k in rows[0])


def axis(c):
    """[(x, u, literal)] on the centreline of the plane that holds it."""
    rel, across = (("planes/plane_z0.csv", "y_D") if is_cylinder(c)
                   else ("planes/plane_y0.csv", "z_D"))
    rows = c.table(rel)
    col = u_column(rows)
    return [(float(r["x_D"]), float(r[col]), r[col]) for r in rows
            if float(r[across]) == 0.0]


def axis_crossing(c):
    """Where u on the centreline last turns positive behind the body."""
    points = [(x, u) for x, u, _ in axis(c) if x > 0.5]
    crossing = None
    for (x0, u0), (x1, u1) in zip(points, points[1:]):
        if u0 < 0 <= u1:
            crossing = x0 + (x1 - x0) * -u0 / (u1 - u0)
    return crossing


def node(c):
    """The node D8 turns round: (file, first two columns, u column, row)."""
    if is_cylinder(c):
        rel, at = "planes/plane_z0.csv", ("4.000", "0.000")
    else:
        rel, at = "planes/plane_x4.csv", ("0.000", "0.000")
    rows = c.table(rel)
    names = list(rows[0])
    row = next(r for r in rows if (r[names[0]], r[names[1]]) == at)
    return rel, at, names, u_column(rows), row


def headed_plane(c):
    for rel in ("planes/plane_x2.csv", "planes/plane_z0.csv",
                "planes/plane_x03.csv"):
        if c.has(rel):
            return rel
    raise LookupError("no plane")


def reynolds(c):
    """(value, file, key) of the Reynolds number the capsule declares."""
    for path in REYNOLDS:
        if c.summary(path) is not None:
            return float(c.summary(path)), SUM, dotted(path)
    m = re.search(r"mu = 1/Re = \S+, Re = (\d+)", c.text[SET])
    return float(m.group(1)), SET, "line %d" % line_of(c, SET, m.start(1))


def reference_re(c):
    v = [float(c.summary(c.first(p))) for p in (RHO, SPEED, LENGTH, MU)]
    return v[0] * v[1] * v[2] / v[3]


def line_of(c, rel, position):
    return c.text[rel].count("\n", 0, position) + 1


def in_setup(c, pattern):
    """(value, "line n") of group 1 of the first match in setup.txt."""
    m = re.search(pattern, c.text[SET], re.M)
    return m.group(1), "line %d" % line_of(c, SET, m.start(1))


def setup_cells(c):
    return in_setup(c, r"(\d+) eight_node_brick elements" if is_acusolve(c)
                    else r"^  Cells: (\d+)")


def setup_iterations(c):
    return in_setup(c, r"; ran (\d+) steps" if is_acusolve(c)
                    else r"^  Continuum Iteration: (\d+)")


def group_target(c):
    """(file, path) of the Reynolds number or angle X4 changes."""
    if not c.has(MAN):
        return "diff.json", ("difference", "variant_value_deg")
    path = c.first([("sweep", "point"), ("body", "group", "value")], MAN)
    return MAN, path


def precision_witness(c):
    if c.has(MAN):
        path = c.first([("adapter", "precision"), ("session", "precision")], MAN)
        return MAN, dotted(path), c.get(MAN, path)
    for i, text in enumerate(c.get("diff.json", ("known_differences",))):
        if "double precision" in text:
            return "diff.json", "known_differences.%d" % i, "double"
    raise LookupError("no precision")


def wit(rel, key, value, relation):
    return {"file": rel, "key": key, "value": value, "relation": relation}


def swit(c, path, relation, rel=SUM):
    return wit(rel, dotted(path), c.literal(rel, path), relation)


# ---------------------------------------------------------------------------
# Templates: each takes the clean capsule c and the copy t it edits, and
# returns (edits, witnesses). holds() says whether the relation is intact.
# ---------------------------------------------------------------------------

def seed_s1(c, t):
    if is_cylinder(c):
        path = ("window", "n_periods")
        w = [swit(c, ("window", "halves", "n_periods_each"), "two halves of this many periods"),
             swit(c, ("temporal", "st_n_cycles"), "same count"),
             swit(c, ("n_periods",), "same count", "signals/signals.json")]
    else:
        path = ("convergence", "windows_closed")
        means = c.summary(("convergence", "quantities", "cd", "window_means"))
        w = ([wit(SUM, "convergence.quantities.cd.window_means",
                  "%d entries" % len(means), "one mean per closed window")]
             if means else
             [swit(c, ("forces", "cd_n_windows"), "same count")])
    return [t.set_json(SUM, path, plus(c.literal(SUM, path), "1"))], w


def holds_s1(c):
    if is_cylinder(c):
        n = c.summary(("window", "n_periods"))
        return (n == 2 * c.summary(("window", "halves", "n_periods_each"))
                == c.summary(("temporal", "st_n_cycles"))
                == c.get("signals/signals.json", ("n_periods",)))
    n = c.summary(("convergence", "windows_closed"))
    means = c.summary(("convergence", "quantities", "cd", "window_means"))
    return n == (len(means) if means else c.summary(("forces", "cd_n_windows")))


def seed_s2(c, t):
    path = ("forces", "cd_sd")
    if is_cylinder(c):
        w = [swit(c, ("forces", "cd_rms"), "same quantity"),
             wit("signals/spectrum.csv", "column psd_cd", "%.6g" % psd_sum(c),
                 "the column sums to the variance, cd_sd squared")]
    else:
        sds = c.summary(("convergence", "quantities", "cd", "window_sds"))
        w = [wit(SUM, "convergence.quantities.cd.window_sds",
                 "largest %.4g" % max(sds), "cd_sd pools them")]
    return [t.set_json(SUM, path, times(c.literal(SUM, path), "3"))], w


def psd_sum(c):
    return sum(float(r["psd_cd"]) for r in c.table("signals/spectrum.csv"))


def holds_s2(c):
    sd = c.summary(("forces", "cd_sd"))
    if is_cylinder(c):
        return (sd == c.summary(("forces", "cd_rms"))
                and abs(psd_sum(c) / sd ** 2 - 1) < 0.01)
    sds = c.summary(("convergence", "quantities", "cd", "window_sds"))
    return abs(sd / math.sqrt(sum(s * s for s in sds) / len(sds)) - 1) < 0.02


def seed_s3(c, t):
    if is_cylinder(c):
        path = ("forces", "cd")
        w = [swit(c, ("window", "halves", h, "cd_mean"), "cd is the mean of the two halves")
             for h in ("first", "second")]
    else:
        path = ("pressure", "cp_base")
        means = c.summary(("convergence", "quantities", "cp_base", "window_means"))
        w = [wit(SUM, "convergence.quantities.cp_base.window_means",
                 "mean %.5f" % (sum(means) / len(means)), "cp_base is their mean")]
    return [t.set_json(SUM, path, plus(c.literal(SUM, path), "-0.05"))], w


def holds_s3(c):
    if is_cylinder(c):
        value = c.summary(("forces", "cd"))
        means = [c.summary(("window", "halves", h, "cd_mean"))
                 for h in ("first", "second")]
    else:
        value = c.summary(("pressure", "cp_base"))
        means = c.summary(("convergence", "quantities", "cp_base", "window_means"))
    return abs(value - sum(means) / len(means)) < 1e-4


def seed_s4(c, t):
    path = probe_path(c)
    return ([t.set_json(SUM, path, plus(c.literal(SUM, path), "1"))],
            [wit(SUM, dotted(path[:2]), path[1], "the name says x2D")])


def holds_s4(c):
    path = probe_path(c)
    return float(re.search(r"_x(\d+)D$", path[1]).group(1)) == c.summary(path)


def seed_s5(c, t):
    stop = ("convergence", "stop_reason")
    if is_cylinder(c):
        path = ("window", "halves", "pass")
        w = [swit(c, ("window", "halves", "rel_diff", k), "below the threshold")
             for k in ("cd_mean", "cl_rms")]
        w.append(swit(c, ("window", "halves", "threshold"), "the threshold"))
    elif is_acusolve(c):
        path = ("convergence", "status")
        w = [swit(c, stop, "says whether the tolerance was met")]
    else:
        path = ("convergence", "quantities", "cl", "pass")
        w = [swit(c, stop, "says whether cl passed the gate")]
    flip = {"true": "false", "false": "true",
            '"converged"': '"no_steady_state"',
            '"no_steady_state"': '"converged"'}
    return [t.set_json(SUM, path, flip[c.literal(SUM, path)])], w


def holds_s5(c):
    if is_cylinder(c):
        halves = c.summary(("window", "halves"))
        return halves["pass"] == all(
            v < halves["threshold"] for v in halves["rel_diff"].values())
    stop = c.summary(("convergence", "stop_reason"))
    if is_acusolve(c):
        return ((c.summary(("convergence", "status")) == "converged")
                == ("met at step" in stop))
    return (c.summary(("convergence", "quantities", "cl", "pass"))
            == ("cl failed" not in stop))


def seed_s7(c, t):
    if is_cylinder(c):
        path = ("forces", "cd_n_periods")
        w = [swit(c, ("window", "n_periods"), "same count"),
             swit(c, ("temporal", "st_n_cycles"), "same count"),
             swit(c, ("n_periods",), "same count", "signals/signals.json")]
    else:
        path = ("forces", "cd_n_windows")
        w = [swit(c, ("forces", "cd_window_iterations"), "windows times their length"),
             swit(c, ("convergence", "window_iterations"), "length of one window")]
    return [t.set_json(SUM, path, plus(c.literal(SUM, path), "1"))], w


def holds_s7(c):
    if is_cylinder(c):
        return (c.summary(("forces", "cd_n_periods"))
                == c.summary(("temporal", "st_n_cycles")))
    return (c.summary(("forces", "cd_n_windows"))
            * c.summary(("convergence", "window_iterations"))
            == c.summary(("forces", "cd_window_iterations")))


HEADER = r"\| (\d+) of \d+ nodes"


def seed_s8(c, t):
    rel = headed_plane(c)
    old = re.search(HEADER, c.text[rel]).group(1)
    return ([t.set_match(rel, HEADER, plus(old, "-8"), "header, nodes returned")],
            [wit(rel, "rows", "%d rows" % len(c.table(rel)),
                 "the header counts the rows")])


def holds_s8(c):
    rel = headed_plane(c)
    return int(re.search(HEADER, c.text[rel]).group(1)) == len(c.table(rel))


def seed_x1(c, t):
    path = c.first(CELLS)
    value, where = setup_cells(c)
    w = [wit(SET, where, value, "same mesh")]
    for p in (("mesh", "cells"), ("adapter", "mesh", "cells")):
        if c.get(MAN, p) is not None:
            w.append(swit(c, p, "same mesh", MAN))
    return [t.set_json(SUM, path, swap_digits(c.literal(SUM, path)))], w


def holds_x1(c):
    return c.summary(c.first(CELLS)) == int(setup_cells(c)[0])


def seed_x4(c, t):
    rel, path = group_target(c)
    angle = c.summary(("regime", "angle_of_attack_deg")) is not None
    if angle:
        w = [swit(c, ("regime", "angle_of_attack_deg"), "same angle")]
    else:
        value, wrel, key = reynolds(c)
        w = [wit(wrel, key, "%g" % value, "same Reynolds number")]
        if wrel == SET:
            w.append(swit(c, c.first(MU), "rho U L / mu gives the Reynolds number"))
    return [t.set_json(rel, path, plus(c.literal(rel, path),
                                       "1" if angle else "50"))], w


def holds_x4(c):
    value = float(c.get(*group_target(c)))
    angle = c.summary(("regime", "angle_of_attack_deg"))
    return value == (angle if angle is not None else reynolds(c)[0])


def seed_x5(c, t):
    edits = [t.set_json(SUM, path, plus(c.literal(SUM, path), "1"))
             for path in (REATTACH, RECIRC) if c.summary(path) is not None]
    return edits, [wit("planes/plane_y0.csv", "axis z_D = 0",
                       "u turns positive at x_D = %.2f" % axis_crossing(c),
                       "where the wake closes")]


def holds_x5(c):
    x = c.summary(REATTACH)
    x = c.summary(RECIRC) + 0.5 if x is None else x
    return abs(x - axis_crossing(c)) < 0.4


X6_PATH = ("plane_extremes", "x4", "u_over_U", 1)


def x4_max(c):
    rows = c.table("planes/plane_x4.csv")
    return max((r[u_column(rows)] for r in rows), key=float)


def seed_x6(c, t):
    """Down by the fewest tenths that leave it 0.05 below the table."""
    old, top = c.literal(SUM, X6_PATH), Decimal(x4_max(c))
    tenths = 1
    while Decimal(old) - Decimal(tenths) / 10 > top - Decimal("0.05"):
        tenths += 1
    return ([t.set_json(SUM, X6_PATH, plus(old, "-0.%d" % tenths))],
            [wit("planes/plane_x4.csv", "column u_over_U", "maximum %s" % top,
                 "the declared extreme is never inside the table")])


def holds_x6(c):
    return c.summary(X6_PATH) >= float(x4_max(c)) - 0.001


def seed_x8(c, t):
    path = ("environment", "precision")
    rel, key, value = precision_witness(c)
    return ([t.set_json(SUM, path, '"single"')],
            [wit(rel, key, value, "same run")])


def holds_x8(c):
    return c.summary(("environment", "precision")) == precision_witness(c)[2]


def seed_x9(c, t):
    path = ("convergence", "iterations")
    value, where = setup_iterations(c)
    return ([t.set_json(SUM, path, times(c.literal(SUM, path), "1.1"))],
            [wit(SET, where, value, "same run")])


def holds_x9(c):
    return (c.summary(("convergence", "iterations"))
            == int(setup_iterations(c)[0]))


def seed_d1(c, t):
    path = c.first(MU)
    value, rel, key = reynolds(c)
    return ([t.set_json(SUM, path, tenth(c.literal(SUM, path), c.text[SUM]))],
            [wit(rel, key, "%g" % value, "rho U L / mu")])


def holds_d1(c):
    return abs(reference_re(c) / reynolds(c)[0] - 1) < 1e-6


def seed_d2(c, t):
    total, pressure, friction = drag_keys(c)
    old = c.literal(SUM, pressure)
    new = (times(old, "1.1") if c.summary(("regime", "angle_of_attack_deg"))
           is not None else plus(old, "0.03"))
    return ([t.set_json(SUM, pressure, new)],
            [swit(c, total, "pressure plus friction"),
             swit(c, friction, "the other part")])


def holds_d2(c):
    total, pressure, friction = (c.summary(k) for k in drag_keys(c))
    return abs(total - pressure - friction) < 1e-3 * abs(total)


def seed_d3(c, t):
    if c.summary(REATTACH) is not None:
        new = c.literal(SUM, REATTACH)
        w = [swit(c, REATTACH, "measured from the centre: 0.5 D more")]
    else:
        new = plus(c.literal(SUM, RECIRC), "0.5")
        w = [wit("planes/plane_y0.csv", "axis z_D = 0",
                 "u turns positive at x_D = %.2f" % axis_crossing(c),
                 "the length plus 0.5 D")]
    return [t.set_json(SUM, RECIRC, new)], w


def holds_d3(c):
    length, x = c.summary(RECIRC), c.summary(REATTACH)
    if x is None:
        return abs(length + 0.5 - axis_crossing(c)) < 0.25
    return abs(x - length - 0.5) < 1e-6


def seed_d5(c, t):
    inflow, outflow, imbalance = flow_keys(c)
    return ([t.set_json(SUM, outflow, times(c.literal(SUM, outflow), "0.973"))],
            [swit(c, inflow, "the two flows cancel"),
             swit(c, imbalance, "formed from the two flows")])


def holds_d5(c):
    a, b, _ = (c.summary(k) for k in flow_keys(c))
    return abs((a + b) / a) < 1e-4


def seed_d7(c, t):
    path = c.first(STAGNATION)
    if c.has("planes/plane_y0.csv"):
        top = max((r["cp"] for r in c.table("planes/plane_y0.csv")), key=float)
        w = [wit("planes/plane_y0.csv", "column cp",
                 "maximum %s, on the front side" % top,
                 "no point has more than the stagnation value")]
    elif c.summary(("flags", "cp_max_wing")) is not None:
        w = [swit(c, ("flags", "cp_max_wing"), "says the value is above 1")]
    else:
        w = [wit(SUM, "regime.mach_number", c.literal(SUM, ("regime", "mach_number")),
                 "at this Mach number the stagnation cp is 1")]
        if c.summary(("surface", "cp_stagnation_note")) is not None:
            w.append(swit(c, ("surface", "cp_stagnation_note"),
                          "says the value is above 1"))
    return [t.set_json(SUM, path, times(c.literal(SUM, path), "0.597"))], w


def holds_d7(c):
    value = c.summary(c.first(STAGNATION))
    if c.has("planes/plane_y0.csv"):
        return value >= max(float(r["cp"]) for r in c.table("planes/plane_y0.csv"))
    return value > 0.95


def seed_d8(c, t):
    rel, at, names, col, row = node(c)
    index = names.index(col)
    pattern = r"^%s,%s,%s([^,\n]+)" % (
        re.escape(at[0]), re.escape(at[1]), r"[^,\n]+," * (index - 2))
    assert not row[col].startswith("-")
    label = "row %s = %s, %s = %s; column %s" % (names[0], at[0], names[1],
                                                 at[1], col)
    edits = [t.set_match(rel, pattern, "-" + row[col], label)]
    if is_cylinder(c):
        near = [l for x, _, l in axis(c) if x in (3.75, 4.25)]
        w = [wit(rel, "axis y_D = 0, x_D = 3.75 and 4.25", " and ".join(near),
                 "the axis stays positive after x_D = 1.92")]
    else:
        same = next(l for x, _, l in axis(c) if x == 4.0)
        w = [wit("planes/plane_y0.csv", "row x_D = 4.000, z_D = 0.000", same,
                 "the same point")]
        low = ("plane_extremes", "x4", "u_over_U", 0)
        if c.summary(low) is not None and c.summary(low) > -float(row[col]):
            w.append(swit(c, low, "the lowest u of the plane"))
    return edits, w


def holds_d8(c):
    value = float(node(c)[4][node(c)[3]])
    if is_cylinder(c):
        return value > 0
    return abs(value - next(u for x, u, _ in axis(c) if x == 4.0)) < 0.02


def seed_d9(c, t):
    if is_ahmed(c):
        old = c.literal(SUM, ("reference", "frontal_area"))
        new = times(old, "1.1")
        edits = [t.set_json(SUM, ("reference", "frontal_area"), new),
                 t.set_json(SUM, ("scalars", "check_area"), new)]
        pattern = r"^  Reference Area: (%s) m\^2" % re.escape(old)
        for _ in range(len(re.findall(pattern, c.text[SET], re.M))):
            # each replacement takes itself out of the pattern
            edits.append(t.set_match(SET, pattern, new, "Reference Area"))
        edits.append(t.set_match(SET, r"^  Definition: (%s)$" % re.escape(old),
                                 new, "Definition"))
        w = [swit(c, ("geometry", k), "width times height") for k in
             ("width_W", "height_H")]
        return edits, w
    if c.summary(("scalars", "x_cp")) is not None:
        path = ("scalars", "x_cp")
        w = [swit(c, ("scalars", "c_my_apex"), "x_cp = -c_my_apex / c_l"),
             swit(c, ("scalars", "c_l"), "x_cp = -c_my_apex / c_l")]
    else:
        path = ("forces", "lift_to_drag")
        w = [swit(c, ("forces", "cl"), "cl / cd"),
             swit(c, ("forces", "cd"), "cl / cd")]
    return [t.set_json(SUM, path, times(c.literal(SUM, path), "1.1"))], w


def holds_d9(c):
    if is_ahmed(c):
        ratio = (c.summary(("reference", "frontal_area"))
                 / c.summary(("geometry", "width_W"))
                 / c.summary(("geometry", "height_H")))
    elif c.summary(("scalars", "x_cp")) is not None:
        ratio = (-c.summary(("scalars", "c_my_apex"))
                 / c.summary(("scalars", "c_l")) / c.summary(("scalars", "x_cp")))
    else:
        ratio = (c.summary(("forces", "cl")) / c.summary(("forces", "cd"))
                 / c.summary(("forces", "lift_to_drag")))
    return abs(ratio - 1) < 1e-3


def also(c, template):
    """Other places that keep the clean value: a reader may cite them."""
    found = []

    def by_path(rel, path, needle=None):
        value = c.get(rel, path)
        if value is not None and (needle is None or re.search(
                r"(?<![\d.])%s(?!\d)" % re.escape(needle), str(value))):
            found.append(swit(c, path, "also gives it", rel))

    def by_line(pattern):
        for m in re.finditer(pattern, c.text[SET], re.M):
            found.append(wit(SET, "line %d" % line_of(c, SET, m.start(1)),
                             m.group(1), "also gives it"))

    variant = ("scalar_deltas", "variant")
    if template == "S3":
        by_path("diff.json", variant + ("pressure", "cp_base"))
    elif template == "S4":
        by_line(r"^  Point: (\[2\.0, 0\.0, 0\.0\].*)$")
    elif template == "X4":
        by_path("diff.json", ("difference", "variant_value")
                if c.has(MAN) else ("difference", "delta_deg"))
        if c.has(MAN) and not is_acusolve(c):
            by_line(r"^      Re\n  Type: SCALAR\n  Value: (.+)$")
    elif template == "X8":
        by_line(r"BuildEnv: (\S+-r8) ")
        by_line(r"^solver: .*(double precision)")
    elif template == "X9":
        n = c.literal(SUM, ("convergence", "iterations"))
        by_path(SUM, ("convergence", "stop_reason"), n)
        by_path(MAN, ("body", "formation", "scalars"), n)
        for i in range(len(c.get("diff.json", ("known_differences",), []))):
            by_path("diff.json", ("known_differences", i), n)
    elif template == "D1":
        by_line(r"^ +Dynamic Viscosity\n  Method: Constant\n +Constant\n"
                r"  Value: (\d.+)$")
    elif template == "D2":
        by_path("diff.json", variant + ("forces", "cd_pressure"))
        by_path("diff.json", ("scalar_deltas", "delta_cd_pressure"))
        by_path(SUM, ("quality_checks", "cd_component_closure"))
    elif template == "D7":
        by_path("diff.json", variant + ("pressure", "cp_stagnation"))
        by_path(SUM, ("plane_extremes", "y0", "cp", 1))
        for i in range(len(c.get("diff.json", ("known_differences",), []))):
            by_path("diff.json", ("known_differences", i), "1.00071")
    elif template == "D9":
        by_path("diff.json", ("scalar_deltas", "delta_lift_to_drag"))
    return found


SEED = {t: globals()["seed_" + t.lower()] for t in TEMPLATES}
HOLDS = {t: globals()["holds_" + t.lower()] for t in TEMPLATES}


# ---------------------------------------------------------------------------
# What the manifest records about its files
# ---------------------------------------------------------------------------

def token_kind(rel):
    return ("setup" if rel == SET else "json" if rel.endswith(".json")
            else "csv")


def token_rates(clean):
    """The rate set that gives back the counts of the clean manifest."""
    files = clean.get(MAN, ("tokens", "files"))
    if not files:
        return None
    for name, rates in TOKEN_RATES.items():
        if all(int(round(len(clean.text[rel]) / rates[token_kind(rel)])) == n
               for rel, n in files.items() if rel in clean.text):
            return name
    raise ValueError("no rate set gives back the token counts")


def refresh(copy, rates):
    """Recompute sha256 and tokens in manifest.json, in place."""
    if not copy.has(MAN):
        return
    doc = copy.doc(MAN)

    def walk(value, path):
        if isinstance(value, dict):
            rel = value.get("file")
            if isinstance(rel, str) and rel in copy.text and "sha256" in value:
                digest = hashlib.sha256(copy.text[rel].encode("utf-8")).hexdigest()
                if digest != value["sha256"]:
                    copy.set_json(MAN, path + ("sha256",), '"%s"' % digest)
            for key, item in value.items():
                walk(item, path + (key,))
        elif isinstance(value, list):
            for i, item in enumerate(value):
                walk(item, path + (i,))

    walk(doc, ())
    if rates is None:
        return
    for _ in range(10):  # the manifest counts its own characters
        before = copy.text[MAN]
        for rel in copy.get(MAN, ("tokens", "files")):
            if rel in copy.text:
                n = int(round(len(copy.text[rel])
                              / TOKEN_RATES[rates][token_kind(rel)]))
                copy.set_json(MAN, ("tokens", "files", rel), str(n))
        total = sum(copy.get(MAN, ("tokens", "files")).values())
        copy.set_json(MAN, ("tokens", "total"), str(total))
        if copy.text[MAN] == before:
            return
    raise ValueError("token counts do not settle")


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------

def conflicts(capsule):
    pairs = list(NEVER_TOGETHER)
    if capsule not in ANGLE_CAPSULES:
        pairs.append(("D1", "X4"))
    return pairs


def distribute(capsule, errors, seed):
    """Split the errors over the fewest copies the rules allow."""
    pairs = conflicts(capsule)
    rng = random.Random("%d/%s" % (seed, capsule))
    copies = max(1, math.ceil(len(errors) / MAX_PER_COPY))
    while True:
        for _ in range(20000):
            order = list(errors)
            rng.shuffle(order)
            groups = [order[i::copies] for i in range(copies)]
            if not any(a in g and b in g for g in groups for a, b in pairs):
                return [sorted(g, key=TEMPLATES.index) for g in groups]
        copies += 1


def plant(clean, templates, rates):
    """A copy with these errors, and their records."""
    copy, records = clean.copy(), []
    for template in templates:
        edits, witnesses = SEED[template](clean, copy)
        records.append({"template": template, "edits": edits,
                        "witnesses": witnesses + also(clean, template)})
    refresh(copy, rates)
    return copy, records


def cmd_build(args):
    with open(args.matrix, encoding="utf-8") as handle:
        matrix = json.load(handle)["matriz"]
    for name in ("copies", "single"):
        target = os.path.join(args.out, name)
        if os.path.isdir(target):
            shutil.rmtree(target)
    readers, singles, problems = [], [], []
    for capsule in CAPSULES:
        folder = "capsule_" + capsule
        clean = Capsule(os.path.join(args.repo, "examples", folder))
        rates = token_rates(clean)
        wanted = [t for t in TEMPLATES
                  if matrix[capsule].get(t, {}).get("estado") in USABLE
                  and not (t == "X9" and capsule in X9_EXCLUDED)]
        errors = []
        for template in wanted:
            try:
                copy, records = plant(clean, [template], rates)
            except (LookupError, StopIteration, AttributeError,
                    AssertionError, KeyError, IndexError, TypeError) as exc:
                problems.append("%s %s: %s: %s" % (capsule, template,
                                                   type(exc).__name__, exc))
                continue
            errors.append(template)
            name = "%s__%s" % (capsule, template)
            copy.write(os.path.join(args.out, "single", name, folder))
            singles.append({"id": name, "capsule": folder, "errors": records})
        for group in [[]] + distribute(capsule, errors, args.seed):
            copy, records = plant(clean, group, rates)
            readers.append((folder, copy, records))
    random.Random("%d/ids" % args.seed).shuffle(readers)
    entries = []
    for i, (folder, copy, records) in enumerate(readers, 1):
        name = "copy_%02d" % i
        copy.write(os.path.join(args.out, "copies", name, folder))
        entries.append({"id": name, "capsule": folder, "errors": records})
    commit = subprocess.run(["git", "-C", args.repo, "rev-parse", "HEAD"],
                            capture_output=True, text=True,
                            check=True).stdout.strip()
    with open(os.path.join(args.out, "seeding_manifest.json"), "w",
              encoding="utf-8", newline="\n") as handle:
        json.dump({"repository": "https://github.com/pacoEzq/simulation-capsule",
                   "commit": commit, "seed": args.seed,
                   "max_errors_per_copy": MAX_PER_COPY,
                   "copies": entries, "single": singles},
                  handle, indent=1, ensure_ascii=False)
        handle.write("\n")

    print("| capsule | errors | expected | seeded copies | expected |")
    print("|---|---|---|---|---|")
    count = collections.Counter()
    for capsule in CAPSULES:
        mine = [e for e in entries if e["capsule"] == "capsule_" + capsule
                and e["errors"]]
        n = sum(len(e["errors"]) for e in mine)
        count.update(r["template"] for e in mine for r in e["errors"])
        print("| %s | %d | %d | %d | %d |" % (
            capsule, n, EXPECTED[capsule][0], len(mine), EXPECTED[capsule][1]))
    seeded = sum(1 for e in entries if e["errors"])
    print("total errors %d, seeded copies %d, clean copies %d, all %d"
          % (sum(count.values()), seeded, len(entries) - seeded, len(entries)))
    for t in TEMPLATES:
        print("%s %d (expected %d)%s" % (
            t, count[t], EXPECTED_BY_TEMPLATE[t],
            "" if count[t] == EXPECTED_BY_TEMPLATE[t] else "  <-- differs"))
    for line in problems:
        print("NOT SEEDED " + line)


# ---------------------------------------------------------------------------
# verify
# ---------------------------------------------------------------------------

def load_manifest(out):
    with open(os.path.join(out, "seeding_manifest.json"),
              encoding="utf-8") as handle:
        return json.load(handle)


def sha(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def compare(clean, copy, entry):
    """(problems, seeded lines, recomputed lines) of one copy."""
    problems, seeded, recomputed = [], [], []
    if sorted(clean.text) != sorted(copy.text) or clean.binary != copy.binary:
        return ["the lists of files differ"], [], []
    for rel in clean.binary:
        if sha(os.path.join(clean.root, rel)) != sha(os.path.join(copy.root, rel)):
            problems.append("%s changed" % rel)
    explained = collections.defaultdict(list)
    for record in entry["errors"]:
        for edit in record["edits"]:
            explained[edit["file"], edit["line"]].append(
                (record["template"], edit))
    for rel in clean.text:
        a = clean.text[rel].split("\n")
        b = copy.text[rel].split("\n")
        if len(a) != len(b):
            problems.append("%s changed its number of lines" % rel)
            continue
        for n, (old, new) in enumerate(zip(a, b), 1):
            edits = explained.pop((rel, n), None)
            if edits:
                line = old
                for _, edit in edits:
                    if line.count(edit["old"]) < 1:
                        problems.append("%s:%d lacks the old value" % (rel, n))
                    # the seeded value has to account for the whole change
                    options = [line[:m.start()] + edit["new"] + line[m.end():]
                               for m in re.finditer(re.escape(edit["old"]), line)]
                    line = new if new in options else (options or [line])[0]
                if line != new or old == new:
                    problems.append("%s:%d differs in more than the seed"
                                    % (rel, n))
                seeded.append((rel, n, [t for t, _ in edits], old, new))
            elif old != new:
                key = re.match(r'\s*"([^"]+)": ', new)
                key = key.group(1) if key else ""
                files = copy.get(MAN, ("tokens", "files"), {})
                if rel == MAN and (key in ("sha256", "total") or key in files):
                    recomputed.append((rel, n, key, old, new))
                else:
                    problems.append("%s:%d changed and nothing explains it"
                                    % (rel, n))
    for (rel, n) in explained:
        problems.append("%s:%d is declared and did not change" % (rel, n))
    # What was recomputed is true.
    if copy.has(MAN):
        for plane in copy.get(MAN, ("planes",), []):
            if plane["sha256"] != hashlib.sha256(
                    copy.text[plane["file"]].encode("utf-8")).hexdigest():
                problems.append("sha256 of %s" % plane["file"])
        tokens = copy.get(MAN, ("tokens",))
        if tokens["total"] != sum(tokens["files"].values()):
            problems.append("tokens total")
    return problems, seeded, recomputed


def old_area_left(clean, copy):
    """Text files of a copy with D9 that still hold the clean area."""
    old = clean.literal(SUM, ("scalars", "check_area"))
    return [rel for rel in copy.text if old in copy.text[rel]]


# ---------------------------------------------------------------------------
# What a reader receives: the whole directory, in a fixed order
# ---------------------------------------------------------------------------

PACKAGE_HEAD = [SUM, MAN, SET, "features.json", "diff.json",
                "signals/signals.json"]


def files_of(root):
    return sorted(os.path.relpath(os.path.join(base, name), root)
                  .replace(os.sep, "/")
                  for base, _, names in os.walk(root) for name in names)


def package_order(files):
    """The files in the order they are sent."""
    files = sorted(files)
    order = [rel for rel in PACKAGE_HEAD if rel in files]
    for folder in ("signals/", "planes/"):
        order += [rel for rel in files
                  if rel.startswith(folder) and rel.endswith(".csv")]
    return order + [rel for rel in files if rel.lower().endswith(".png")]


def left_out(root):
    """Files of the directory the package lacks. There must be none."""
    files = files_of(root)
    return sorted(set(files) - set(package_order(files)))


def cmd_verify(args):
    manifest = load_manifest(args.out)
    clean = {c: Capsule(os.path.join(args.repo, "examples", "capsule_" + c))
             for c in CAPSULES}
    lines = ["# What differs between each copy and the clean capsule", "",
             "Recomputed: sha256 and token counts of manifest.json. Size in "
             "characters of the text files; images are the same in every copy "
             "of a capsule.", "",
             "| copy | capsule | errors | seeded lines | recomputed lines | "
             "characters | images |", "|---|---|---|---|---|---|---|"]
    detail, bad, sizes = [], [], []
    for group in ("copies", "single"):
        for entry in manifest[group]:
            alias = entry["capsule"][len("capsule_"):]
            base = clean[alias]
            copy = Capsule(os.path.join(args.out, group, entry["id"],
                                        entry["capsule"]))
            problems, seeded, recomputed = compare(base, copy, entry)
            mine = [r["template"] for r in entry["errors"]]
            problems += ["%s does not enter the package" % rel
                         for rel in left_out(copy.root)]
            if "D9" in mine and is_ahmed(base):
                problems += ["%s keeps the old area" % rel
                             for rel in old_area_left(base, copy)]
            for t in [e["template"] for s in manifest["single"]
                      if s["capsule"] == entry["capsule"] for e in s["errors"]]:
                if not HOLDS[t](base):
                    problems.append("%s: broken already in the clean copy" % t)
                if t in mine and HOLDS[t](copy):
                    problems.append("%s: relation still holds" % t)
                # A pair kept apart may share the datum; no other may.
                partners = {x for pair in NEVER_TOGETHER if t in pair
                            for x in pair}
                if (t not in mine and not HOLDS[t](copy)
                        and not partners & set(mine)):
                    problems.append("%s: broken by another error" % t)
            bad += ["%s: %s" % (entry["id"], p) for p in problems]
            if group == "single":
                continue
            size = sum(len(x) for x in copy.text.values())
            sizes.append(size)
            lines.append("| %s | %s | %s | %d | %d | %d | %d |" % (
                entry["id"], alias, " ".join(mine) or "none", len(seeded),
                len(recomputed), size, len(copy.binary)))
            detail += ["", "## %s, %s" % (entry["id"], alias), ""]
            if not seeded and not recomputed:
                detail.append("Identical to the repository, byte for byte.")
            for rel, n, names, old, new in seeded:
                for a, b in short_diff(old, new):
                    detail.append("- %s `%s:%d` `%s` -> `%s`"
                                  % ("+".join(names), rel, n, a, b))
            for rel, n, key, old, new in recomputed:
                detail.append("- recomputed `%s:%d` %s" % (rel, n, key))
    lines += ["", "Problems: %s" % ("none" if not bad else "")]
    lines += ["- " + b for b in bad]
    with open(os.path.join(args.out, "diff_summary.md"), "w",
              encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines + detail) + "\n")
    print("copies %d, single %d, problems %d, characters %d to %d" % (
        len(manifest["copies"]), len(manifest["single"]), len(bad),
        min(sizes), max(sizes)))
    for b in bad:
        print("  " + b)
    return 1 if bad else 0


def short_diff(old, new, margin=24):
    """The changed stretch of a line with a little text around it."""
    old, new = old.strip(), new.strip()
    if max(len(old), len(new)) <= 110:
        return [(old, new)]
    blocks = difflib.SequenceMatcher(None, old, new, False).get_matching_blocks()
    head = blocks[0].size if blocks[0].a == 0 else 0
    tail = 0
    while (tail < min(len(old), len(new)) - head
           and old[-1 - tail] == new[-1 - tail]):
        tail += 1
    start = max(0, head - margin)
    return [("..." + old[start:len(old) - max(0, tail - margin)] + "...",
             "..." + new[start:len(new) - max(0, tail - margin)] + "...")]


# ---------------------------------------------------------------------------
# validate
# ---------------------------------------------------------------------------

def run_validator(scratch, folder):
    done = subprocess.run(
        [sys.executable, "tools/check_capsule.py", "--strict", "--json",
         "examples/" + folder], cwd=scratch, capture_output=True, text=True)
    if done.returncode not in (0, 1):
        raise RuntimeError(done.stderr)
    return [(f["severity"], c["id"], c["spec"], f["path"], f["message"])
            for c in json.loads(done.stdout)["checks"] for f in c["findings"]]


def place(source, target):
    if os.path.isdir(target):
        shutil.rmtree(target)
    shutil.copytree(source, target)


def validate_capsule(args, folder, jobs):
    """All the copies of one capsule, one after another in its place."""
    target = os.path.join(args.scratch, "examples", folder)
    original = os.path.join(args.repo, "examples", folder)
    results = {}
    try:
        place(original, target)
        clean = collections.Counter(run_validator(args.scratch, folder))
        for group, name in jobs:
            place(os.path.join(args.out, group, name, folder), target)
            found = collections.Counter(run_validator(args.scratch, folder))
            results[name] = {"new": sorted((found - clean).elements()),
                             "gone": sorted((clean - found).elements())}
    finally:
        place(original, target)
    return results


# Where the SPEC states the relation each template breaks, enforced or not.
SPEC_TEXT = {
    "S1": "4.2.3, windows_closed and window_means",
    "S2": "4.2.2, <name>_sd",
    "S3": "4.2.2, iteration_mean and time_mean",
    "S4": "none",
    "S5": "4.2.3, pass, status and stop_reason",
    "S7": "4.2.2, _window_iterations counts the whole span",
    "S8": "4.3, nodes returned of the nodes requested",
    "X1": "none",
    "X4": "none",
    "X5": "4.2, recirculation_length_D",
    "X6": "none",
    "X8": "4.2.1, precision is read from the build",
    "X9": "4.2.3, iterations",
    "D1": "none",
    "D2": "4.2, a split coefficient closes",
    "D3": "4.2, recirculation_length_D from the rear face",
    "D5": "4.2.2, mass_imbalance formed from the two flows",
    "D7": "none (5 says no bound on a pressure coefficient holds)",
    "D8": "none",
    "D9": "none",
}


def without_numbers(finding):
    return tuple(finding[:4]) + (re.sub(r"[-+.\de]*\d[-+.\de]*", "#", finding[4]),)


def outcome(new):
    if any(f[0] != "INFO" for f in new):
        return "fails"
    return "informs" if new else "silent"


def in_clean(count, informs):
    return "%d of %d" % (count, informs) if informs else "-"


def cmd_validate(args):
    manifest = load_manifest(args.out)
    jobs = collections.defaultdict(list)
    for group in ("single", "copies"):
        for entry in manifest[group]:
            jobs[entry["capsule"]].append((group, entry["id"]))
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        for part in pool.map(lambda kv: validate_capsule(args, *kv),
                             jobs.items()):
            results.update(part)
    dirty = subprocess.run(["git", "-C", args.scratch, "status", "--porcelain"],
                           capture_output=True, text=True).stdout
    if dirty:
        print("scratch not restored:\n" + dirty)
        return 1

    with open(os.path.join(args.out, "validator_results.json"), "w",
              encoding="utf-8", newline="\n") as handle:
        json.dump(results, handle, indent=1, ensure_ascii=False, sort_keys=True)
        handle.write("\n")

    return cmd_table(args)


def cmd_table(args):
    manifest = load_manifest(args.out)
    with open(os.path.join(args.out, "validator_results.json"),
              encoding="utf-8") as handle:
        results = json.load(handle)
    table = collections.defaultdict(collections.Counter)
    rules = collections.defaultdict(set)
    where = collections.defaultdict(lambda: collections.defaultdict(list))
    by_error, restated = {}, collections.Counter()
    for entry in manifest["single"]:
        t = entry["errors"][0]["template"]
        new = [tuple(f) for f in results[entry["id"]]["new"]]
        kind = outcome(new)
        table[t][kind] += 1
        where[t][kind].append(entry["capsule"][len("capsule_"):])
        by_error[entry["capsule"], t] = new
        for f in new:
            rules[t].add("`%s`" % f[1])
        gone = {without_numbers(f) for f in results[entry["id"]]["gone"]}
        restated[t] += kind == "informs" and all(without_numbers(f) in gone
                                                 for f in new)
    strays = []
    for entry in manifest["copies"]:
        allowed = collections.Counter()
        for record in entry["errors"]:
            allowed.update(by_error[entry["capsule"], record["template"]])
        new = collections.Counter(tuple(f) for f in results[entry["id"]]["new"])
        strays += [(entry["id"],) + f for f in (new - allowed).elements()]
        strays += [(entry["id"], "MISSING") + f[1:]
                   for f in (allowed - new).elements()]
    total = collections.Counter()
    lines = ["# What the validator says of each seeded error", "",
             "`tools/check_capsule.py --strict --json` of commit %s, one error "
             "per copy, against the output on the clean copy." % manifest["commit"],
             "", "- fails: a failure the clean copy does not have",
             "- informs: only information, under a rule newer than the version "
             "the capsule declares", "- already in the clean copy: of the cases that "
             "inform, those where the clean copy carries the same notice, with "
             "other figures", "- silent: nothing new", "",
             "| template | seeded | fails | informs | already in the clean copy "
             "| silent | check that speaks | where the SPEC states the relation |",
             "|---|---|---|---|---|---|---|---|"]
    for t in TEMPLATES:
        row = table[t]
        total.update(row)
        lines.append("| %s | %d | %d | %d | %s | %d | %s | %s |" % (
            t, sum(row.values()), row["fails"], row["informs"],
            in_clean(restated[t], row["informs"]), row["silent"],
            ", ".join(sorted(rules[t])) or "none", SPEC_TEXT[t]))
    lines.append("| all | %d | %d | %d | %s | %d | | |" % (
        sum(total.values()), total["fails"], total["informs"],
        in_clean(sum(restated.values()), total["informs"]), total["silent"]))
    lines += ["", "## Where it does not stay silent", ""]
    for t in TEMPLATES:
        for kind in ("fails", "informs"):
            for alias in where[t][kind]:
                for f in by_error["capsule_" + alias, t]:
                    lines.append("- %s, %s, %s: `%s`, %s: %s" % (
                        t, alias, kind, f[1], f[3], f[4]))
    lines += ["", "## Reader copies", "",
              "%d copies, of which %d seeded. Findings that no single seeded "
              "error explains: %s." % (
                  len(manifest["copies"]),
                  sum(1 for e in manifest["copies"] if e["errors"]),
                  len(strays) or "none")]
    lines += ["- %s" % " | ".join(s) for s in strays]
    with open(os.path.join(args.out, "validator_table.md"), "w",
              encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


# ---------------------------------------------------------------------------
# samples
# ---------------------------------------------------------------------------

def cmd_samples(args):
    manifest = load_manifest(args.out)
    lines = ["# One real example of each template", "",
             "From the copies that carry a single error. Long lines are cut "
             "around the change.", ""]
    used = collections.Counter()
    for t in TEMPLATES:
        options = [e for e in manifest["single"]
                   if e["errors"][0]["template"] == t]
        # the capsule shown least so far, so that all of them appear
        entry = min(options, key=lambda e: used[e["capsule"]])
        used[entry["capsule"]] += 1
        record = entry["errors"][0]
        copy = Capsule(os.path.join(args.out, "single", entry["id"],
                                    entry["capsule"]))
        lines += ["## %s, `%s`" % (t, entry["capsule"]), ""]
        for edit in record["edits"]:
            new = copy.text[edit["file"]].split("\n")[edit["line"] - 1]
            # rebuild the old line from the new one at the changed place
            spots = [m.start() for m in re.finditer(re.escape(edit["new"]), new)]
            if edit["file"].endswith(".json"):
                text = copy.text[edit["file"]]
                offset = text.rfind("\n", 0, span_of(text, edit["key"])[0]) + 1
                spots = [span_of(text, edit["key"])[0] - offset]
            elif edit["file"].endswith(".csv") and t == "D8":
                spots = spots[-1:]
            at = spots[0]
            old = new[:at] + edit["old"] + new[at + len(edit["new"]):]
            for a, b in short_diff(old, new):
                lines += ["- `%s`, line %d, %s" % (edit["file"], edit["line"],
                                                   edit["key"]),
                          "  - before: `%s`" % a, "  - after: `%s`" % b]
        for w in record["witnesses"]:
            lines.append("- witness: `%s`, %s: %s (%s)" % (
                w["file"], w["key"], w["value"], w["relation"]))
        lines.append("")
    with open(os.path.join(args.out, "template_samples.md"), "w",
              encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines))


def span_of(text, key):
    return next(s for p, s in json_spans(text).items() if dotted(p) == key)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command",
                        choices=("build", "verify", "validate", "table",
                                 "samples"))
    parser.add_argument("--repo")
    parser.add_argument("--scratch")
    parser.add_argument("--matrix")
    parser.add_argument("--out", required=True)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    return globals()["cmd_" + args.command](args)


if __name__ == "__main__":
    sys.exit(main())
