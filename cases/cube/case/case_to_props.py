#!/usr/bin/env python3
"""Write LLM_point.properties for run_macro.java from a case specification (JSON).

Usage: case_to_props.py SPEC.json --mesh k --mode prepare|run [--out FILE]

Reads the case specification: k picks the member of solvers.starccm.mesh_family.base_size_over_D,
and the same block must give designed_for_re_range [low, high]. Writes LLM_point.properties (by
default in the current directory). Python 3.8+, standard library only.
"""

import argparse
import json
import math
import sys

PROPS_NAME = "LLM_point.properties"
AXES = ("x", "y", "z")


class SpecError(Exception):
    pass


def get(spec, path):
    node = spec
    for key in path.split("."):
        if not isinstance(node, dict) or key not in node:
            raise SpecError("missing '%s' in the specification" % path)
        node = node[key]
    return node


def number(value, path):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SpecError("'%s' is not a number: %r" % (path, value))
    if not math.isfinite(value):
        raise SpecError("'%s' is not finite: %r" % (path, value))
    return value


def fmt(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return repr(value)


def text(value, path):
    if not isinstance(value, str) or not value.strip():
        raise SpecError("'%s' is not a non-empty string: %r" % (path, value))
    return value.strip()


def escape(value):
    """java.util.Properties value escaping (ISO 8859-1 load, so non-ASCII goes as \\uXXXX)."""
    out = []
    for i, ch in enumerate(value):
        if ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ch in "#!" and i == 0:
            out.append("\\" + ch)
        elif ch == " " and i == 0:
            out.append("\\ ")
        elif ord(ch) < 0x20 or ord(ch) > 0x7E:
            data = ch.encode("utf-16-be")
            for j in range(0, len(data), 2):
                out.append("\\u%02X%02X" % (data[j], data[j + 1]))
        else:
            out.append(ch)
    return "".join(out)


def build(spec, k, mode):
    props = [("mode", mode)]

    re_value = number(get(spec, "physics.Re"), "physics.Re")
    if float(re_value) != int(re_value):
        raise SpecError("'physics.Re' must be a whole number for re_target: %r" % re_value)
    props.append(("re_target", str(int(re_value))))

    props.append(("regime_expected", text(get(spec, "expected.regime.value"), "expected.regime.value")))
    props.append(("regime_ref", text(get(spec, "expected.regime.ref"), "expected.regime.ref")))

    family_path = "solvers.starccm.mesh_family.base_size_over_D"
    family = get(spec, family_path)
    if not isinstance(family, list) or not family:
        raise SpecError("'%s' is not a non-empty list" % family_path)
    if k < 0 or k >= len(family):
        raise SpecError("--mesh %d is outside '%s' (0..%d)" % (k, family_path, len(family) - 1))
    base = number(family[k], "%s[%d]" % (family_path, k))
    if not base > 0:
        raise SpecError("'%s[%d]' must be positive: %r" % (family_path, k, base))
    props.append(("base_size_over_D", fmt(base)))

    range_path = "solvers.starccm.mesh_family.designed_for_re_range"
    try:
        pair = get(spec, range_path)
    except SpecError:
        raise SpecError("missing '%s' in the specification: the [low, high] Re range the mesh family was "
                        "sized for must come from the signed specification, not be added to %s by hand"
                        % (range_path, PROPS_NAME))
    if not isinstance(pair, list) or len(pair) != 2:
        raise SpecError("'%s' is not a pair [low, high]: %r" % (range_path, pair))
    lo = number(pair[0], range_path + "[0]")
    hi = number(pair[1], range_path + "[1]")
    if float(lo) != int(lo) or float(hi) != int(hi) or not 0 < lo < hi:
        raise SpecError("'%s' must be two whole numbers 0 < low < high: %r" % (range_path, pair))
    props.append(("designed_for_re_range", "%d,%d" % (int(lo), int(hi))))

    for axis in AXES:
        path = "geometry.domain_over_D." + axis
        pair = get(spec, path)
        if not isinstance(pair, list) or len(pair) != 2:
            raise SpecError("'%s' is not a pair [min, max]: %r" % (path, pair))
        lo = number(pair[0], path + "[0]")
        hi = number(pair[1], path + "[1]")
        if not hi > lo:
            raise SpecError("'%s' max is not above min: %r" % (path, pair))
        props.append(("domain_%s_D" % axis, "%s,%s" % (fmt(lo), fmt(hi))))

    run = spec.get("run")
    if isinstance(run, dict) and isinstance(run.get("time_step"), dict) and "value" in run["time_step"]:
        dt = number(get(spec, "run.time_step.value"), "run.time_step.value")
        discard = number(get(spec, "run.duration.discard"), "run.duration.discard")
        end = number(get(spec, "run.duration.total_about"), "run.duration.total_about")
        inner_max = number(get(spec, "run.inner_iterations.max"), "run.inner_iterations.max")
        inner_tol = number(get(spec, "run.inner_iterations.residual_below"),
                           "run.inner_iterations.residual_below")
        if not dt > 0:
            raise SpecError("'run.time_step.value' must be positive: %r" % dt)
        if not 0 <= discard < end:
            raise SpecError("'run.duration.discard' must be in [0, total_about): %r, %r" % (discard, end))
        if float(inner_max) != int(inner_max) or inner_max < 1:
            raise SpecError("'run.inner_iterations.max' must be a whole number >= 1: %r" % inner_max)
        if not inner_tol > 0:
            raise SpecError("'run.inner_iterations.residual_below' must be positive: %r" % inner_tol)
        props.append(("time_step_tU_over_D", fmt(dt)))
        props.append(("discard_tU_over_D", fmt(discard)))
        props.append(("end_tU_over_D", fmt(end)))
        props.append(("inner_iterations_max", str(int(inner_max))))
        props.append(("inner_residual_below", fmt(inner_tol)))
        initial = spec["run"].get("initial_field", "uniform")
        props.append(("initial_field", text(initial, "run.initial_field")))
    return props


def main(argv=None):
    ap = argparse.ArgumentParser(description="Case specification -> " + PROPS_NAME)
    ap.add_argument("spec", help="case specification (JSON)")
    ap.add_argument("--mesh", type=int, required=True, help="member k of the mesh family (0-based)")
    ap.add_argument("--mode", choices=("prepare", "run"), required=True)
    ap.add_argument("--out", default=PROPS_NAME, help="output file (default %s)" % PROPS_NAME)
    args = ap.parse_args(argv)

    try:
        with open(args.spec, encoding="utf-8") as fh:
            spec = json.load(fh)
        props = build(spec, args.mesh, args.mode)
    except (OSError, ValueError, SpecError) as exc:
        sys.stderr.write("case_to_props: %s\n" % exc)
        return 1

    alias = spec.get("alias") if isinstance(spec.get("alias"), str) else "case"
    lines = ["# written by case_to_props.py from the specification of %s, mesh %d, mode %s"
             % (escape(alias), args.mesh, args.mode)]
    lines += ["%s=%s" % (key, escape(value)) for key, value in props]
    with open(args.out, "w", encoding="ascii", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
