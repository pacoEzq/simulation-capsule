#!/usr/bin/env python3
"""star_card.py: card.json (SPEC 0.20, 3.3 and 4.11) for star_package.py, from a signed case specification.

    python star_card.py --check CARD.json        validate a card and exit (0 valid, 1 not)

card_source is "user": the card is built mechanically from a specification a person signed. What the
specification does not give is taken from a named file and declared, field by field, under "origin"
(and listed in "not_from_specification"); nothing is filled in silently:

- the stations' geometry (axis, value, origin, grid, spacing, fields) is read from the run's raw planes;
- the formation of scalars and fields and the observed status come from the run's summary.json;
- fluid_region and body_boundaries come from the run's run_log.txt;
- the camera of each station and body.half_width come from an earlier card (--camera-card), matched
  by stem, axis and value. A station without a camera there stops the build.

validate_card() repeats the checks of extract_capsule.py at spec-0.20 and adds two that this chain
requires: every station has a camera, and body has half_width. Python 3.8+, standard library only.
"""
import csv
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path

VERSION = "star_card.py v1"
COORDS = ("x_D", "y_D", "z_D")
TOL = 1e-6


class CardError(Exception):
    pass


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validate_card(card):
    def need(obj, key, where):
        if not isinstance(obj, dict) or key not in obj:
            raise CardError("card.json: %s has no %s" % (where, key))
        return obj[key]

    def sourced(entry, where):
        if not isinstance(entry, dict):
            raise CardError("card.json: %s is not an object" % where)
        src = entry.get("source")
        if src not in ("read", "inferred"):
            raise CardError("card.json: %s.source must be read or inferred" % where)
        if src == "inferred" and not entry.get("why"):
            raise CardError("card.json: %s is inferred and gives no why" % where)

    def vec3(v, where):
        if not isinstance(v, list) or len(v) != 3 or not all(_num(x) for x in v):
            raise CardError("card.json: %s must be three numbers" % where)

    if card.get("card_source") not in ("user", "llm_proposed"):
        raise CardError("card.json: card_source must be user or llm_proposed")
    body = need(card, "body", "card")
    alias = need(body, "alias", "body")
    if not isinstance(alias, str) or alias != alias.lower() or not alias.replace("_", "").isalnum():
        raise CardError("card.json: body.alias %r is not lowercase snake_case" % alias)
    for key in ("length", "velocity", "group", "regime", "formation", "fluid_region", "body_boundaries"):
        sourced(need(body, key, "body"), "body." + key)
    for key in ("scalars", "fields"):
        if not isinstance(body["formation"].get(key), str) or not body["formation"][key]:
            raise CardError("card.json: body.formation.%s is empty" % key)
    if not isinstance(body.get("colormap", "viridis"), str):
        raise CardError("card.json: body.colormap is not a name")
    if body.get("colormap") == "grayscale":
        raise CardError("card.json: body.colormap grayscale: no grey bar in field images (SPEC 3.3 v2)")
    hw = need(body, "half_width", "body")
    sourced(hw, "body.half_width")
    if not _num(hw.get("value")) or not hw["value"] > 0:
        raise CardError("card.json: body.half_width.value must be a positive number")
    stations = card.get("stations", [])
    if not isinstance(stations, list):
        raise CardError("card.json: stations is not a list")
    for i, st in enumerate(stations):
        where = "stations[%d]" % i
        sourced(st, where)
        for key in ("stem", "axis", "value", "grid", "spacing", "fields"):
            need(st, key, where)
        if st["axis"] not in ("x", "y", "z") or not isinstance(st["grid"], list) or len(st["grid"]) != 2:
            raise CardError("card.json: %s axis or grid" % where)
        cam = need(st, "camera", where)
        for key in ("focal_point", "position", "view_up"):
            vec3(need(cam, key, where + ".camera"), "%s.camera.%s" % (where, key))
        if not _num(cam.get("parallel_scale")) or not cam["parallel_scale"] > 0:
            raise CardError("card.json: %s.camera.parallel_scale must be a positive number" % where)
    for i, vw in enumerate(card.get("views", [])):
        sourced(vw, "views[%d]" % i)
        for key in ("file", "question", "field", "range"):
            need(vw, key, "views[%d]" % i)
        if not isinstance(vw["range"], list) or len(vw["range"]) != 2:
            raise CardError("card.json: views[%d].range must be two numbers" % i)
        if not vw["question"].strip():
            raise CardError("card.json: views[%d] has an empty question" % i)
        f = vw.get("formation")
        if f is not None and (not isinstance(f, str) or not f.strip() or "\n" in f):
            raise CardError("card.json: views[%d].formation must be one line (SPEC 3.3 v2, form of 4.2.2)" % i)
    return alias


SAMPLINGS = ("cell", "interpolated", "node")
ENVIRONMENT_KEYS = ("solver", "version", "build", "platform", "precision")
PRECISIONS = ("single", "double", "mixed")
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def validate_render(render, card):
    if not isinstance(render, dict) or not isinstance(render.get("planes"), dict) \
            or not isinstance(render.get("views"), list):
        raise CardError("render.json: not an object with planes {} and views []")
    problems = []
    if render.get("test_fixture"):
        problems.append("render.json is a test fixture (%s), not written by output_exporter" % render["test_fixture"])
    for i, st in enumerate((card or {}).get("stations", [])):
        rec = render["planes"].get(st.get("stem"))
        where = "render.json planes/%s" % st.get("stem")
        if not isinstance(rec, dict):
            problems.append("%s: no entry for stations[%d]" % (where, i))
            continue
        if rec.get("values") not in SAMPLINGS:
            problems.append("%s: values %r, not one of %s" % (where, rec.get("values"), ", ".join(SAMPLINGS)))
        smp = rec.get("sampling")
        if not isinstance(smp, dict):
            problems.append("%s: no sampling block (mode, grid, spacing_D, resolution)" % where)
        else:
            if smp.get("mode") != rec.get("values"):
                problems.append("%s: sampling.mode %r differs from values %r" % (where, smp.get("mode"), rec.get("values")))
            if smp.get("grid") != st.get("grid"):
                problems.append("%s: sampling.grid %r differs from the card's %r" % (where, smp.get("grid"), st.get("grid")))
            if not (_num(smp.get("spacing_D")) and _num(st.get("spacing"))
                    and abs(smp["spacing_D"] - st["spacing"]) <= 1e-9 * max(1.0, abs(st["spacing"]))):
                problems.append("%s: sampling.spacing_D %r differs from the card's %r"
                                % (where, smp.get("spacing_D"), st.get("spacing")))
            res = smp.get("resolution")
            if not (isinstance(res, list) and len(res) == 2 and all(isinstance(v, int) and v > 0 for v in res)):
                problems.append("%s: sampling.resolution %r is not two positive integers" % (where, res))
        if not HEX.match(str(rec.get("background", ""))):
            problems.append("%s: background %r is not #rrggbb" % (where, rec.get("background")))
    files = {v.get("file", "").rsplit("/", 1)[-1] for v in render["views"] if isinstance(v, dict)}
    for i, vw in enumerate((card or {}).get("views", [])):
        if vw.get("file") not in files:
            problems.append("render.json views: no entry for views[%d] (%s)" % (i, vw.get("file")))
    for v in render["views"]:
        if isinstance(v, dict) and "background" in v and not HEX.match(str(v["background"])):
            problems.append("render.json views/%s: background %r is not #rrggbb" % (v.get("file"), v["background"]))
    probes = render.get("probes", {})
    if not isinstance(probes, dict):
        problems.append("render.json probes is not an object")
        probes = {}
    for name, pr in sorted(probes.items()):
        if not isinstance(pr, dict) or not any(k.startswith("x_") and _num(v) for k, v in pr.items()):
            problems.append("render.json probes/%s: no position" % name)
        elif pr.get("sampling") not in SAMPLINGS:
            problems.append("render.json probes/%s: sampling %r unresolved (only a run in STAR settles it)"
                            % (name, pr.get("sampling")))
    return problems


def validate_summary_blocks(summary, unsteady):
    problems = []
    if "environment_placeholder" in summary:
        problems.append("summary.json: environment_placeholder left by an older run_macro")
    env = summary.get("environment")
    if not isinstance(env, dict):
        problems.append("summary.json: no environment block")
    else:
        for key in ENVIRONMENT_KEYS:
            if not isinstance(env.get(key), str) or not env[key]:
                problems.append("summary.json: environment.%s is %r" % (key, env.get(key)))
        if env.get("precision") not in PRECISIONS:
            problems.append("summary.json: environment.precision %r not one of %s"
                            % (env.get("precision"), ", ".join(PRECISIONS)))
    if unsteady:
        ts = summary.get("time_step")
        if not isinstance(ts, dict):
            problems.append("summary.json: unsteady run without a time_step block")
        else:
            if not (_num(ts.get("tU_over_L")) and ts["tU_over_L"] > 0):
                problems.append("summary.json: time_step.tU_over_L is %r" % ts.get("tU_over_L"))
            if not isinstance(ts.get("courant_definition"), str) or not ts["courant_definition"].strip() \
                    or ts["courant_definition"].startswith("UNRESOLVED"):
                problems.append("summary.json: time_step.courant_definition is %r" % ts.get("courant_definition"))
            if _num(ts.get("courant_max")) and _num(ts.get("courant_mean")) and ts["courant_mean"] > ts["courant_max"]:
                problems.append("summary.json: time_step.courant_mean > courant_max")
    return problems


def declared_path(p, repo):
    p = Path(p).resolve()
    for root, label in ((repo, None), (Path.home().resolve(), "%USERPROFILE%" if os.name == "nt" else "~")):
        try:
            rel = p.relative_to(root).as_posix()
        except ValueError:
            continue
        return rel if label is None else "%s/%s" % (label, rel)
    return p.name


def spec_get(spec, path):
    node = spec
    for key in path.split("."):
        if not isinstance(node, dict) or key not in node:
            raise CardError("the specification has no '%s'" % path)
        node = node[key]
    return node


def fnum(v):
    return ("%.6g" % v) if isinstance(v, float) else str(v)


def plane_geometry(raw):
    with open(raw, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.reader(f) if any(c.strip() for c in r)]
    header = [h.strip() for h in rows[0]]
    if any(c not in header for c in COORDS) or len(rows) < 2:
        raise CardError("%s: header %s or no rows" % (raw.name, ",".join(header)))
    data = [dict(zip(header, (float(c) for c in r))) for r in rows[1:]]
    lat = {}
    for c in COORDS:
        vals = sorted({round(d[c] / TOL) * TOL for d in data})
        lat[c] = vals
    const = [c for c in COORDS if len(lat[c]) == 1]
    if len(const) != 1:
        raise CardError("%s: not a plane normal to one axis" % raw.name)
    const = const[0]
    others = [c for c in COORDS if c != const]
    steps = []
    for c in others:
        v = lat[c]
        h = [b - a for a, b in zip(v, v[1:])]
        if not h or max(h) - min(h) > 1e-6 * max(1.0, abs(h[0])):
            raise CardError("%s: %s is not uniformly spaced" % (raw.name, c))
        steps.append(h[0])
    if abs(steps[0] - steps[1]) > 1e-6:
        raise CardError("%s: spacing %s x %s; the card carries one spacing" % (raw.name, steps[0], steps[1]))
    return {"axis": const[0], "value": lat[const][0], "origin": [lat[c][0] for c in others],
            "grid": [len(lat[c]) for c in others], "spacing": round(steps[0], 9),
            "fields": [h for h in header if h not in COORDS], "rows": len(data)}


def build_card(spec_path, camera_card_path, case, repo, git_blob, spec_sha_prefix=None):
    spec_sha = sha(spec_path)
    if spec_sha_prefix and not spec_sha.startswith(spec_sha_prefix.lower()):
        raise CardError("specification sha256 %s does not start with %s: not the signed file"
                        % (spec_sha[:16], spec_sha_prefix))
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    cam_card = json.loads(Path(camera_card_path).read_text(encoding="utf-8"))
    summary = json.loads((case / "summary.json").read_text(encoding="utf-8"))
    run_log = (case / "run_log.txt").read_text(encoding="utf-8") if (case / "run_log.txt").is_file() else ""

    spec_ref = declared_path(spec_path, repo)
    cam_ref = declared_path(camera_card_path, repo)
    cam_blob = git_blob(camera_card_path)
    cam_at = "%s@%s" % (cam_ref, cam_blob[:7])
    origins = {}

    def from_other(field, where):
        origins[field] = where
        return where

    alias = spec_get(spec, "alias")
    if alias != case.name:
        raise CardError("specification alias %r is not the case folder %r" % (alias, case.name))
    re_spec = spec_get(spec, "physics.Re")
    re_run = summary.get("sweep", {}).get("value")
    if re_run is not None and float(re_run) != float(re_spec):
        raise CardError("specification Re %s, summary.json sweep.value %s: not this run" % (re_spec, re_run))
    inherits = spec_get(spec, "inherits.note")
    if "D = U" not in inherits:
        raise CardError("specification inherits.note does not name D and U; the card cannot read them")

    run = summary.get("run", {})
    conv = summary.get("convergence", {})
    window = conv.get("window_tU_over_L")
    status = conv.get("status")
    discard, end = run.get("discard_tU_over_D"), run.get("end_tU_over_D")
    if not (isinstance(window, list) and len(window) == 2 and status and discard is not None and end is not None):
        raise CardError("summary.json lacks convergence.window_tU_over_L, convergence.status or run.discard/end")
    mismatch = []
    for key, got in (("run.duration.discard", discard), ("run.duration.total_about", end)):
        want = spec_get(spec, key)
        if _num(want) and float(want) != float(got):
            mismatch.append("%s %s in the specification, %s in this run" % (key, fnum(want), fnum(got)))
    formation = {
        "scalars": "time_mean over tU/D %s-%s (%s window(s), whole periods of cz; status %s)"
                   % (fnum(window[0]), fnum(window[1]), conv.get("windows_closed"), status),
        "fields": "time_mean of the solver field means over tU/D %s-%s" % (fnum(discard), fnum(end)),
        "source": "read",
        "origin": from_other("body.formation", "summary.json of the run: convergence.window_tU_over_L, "
                             "convergence.status, run.discard_tU_over_D, run.end_tU_over_D"),
    }
    if mismatch:
        formation["specification_mismatch"] = "; ".join(mismatch)

    regions = re.findall(r"^\s*- region (\S+)\s*$", run_log, re.M)
    walls = re.findall(r"^\s*- wall boundary (\S+)\s*$", run_log, re.M)
    if len(regions) != 1 or not walls:
        raise CardError("run_log.txt: expected one '- region' line and '- wall boundary' lines, found %d and %d"
                        % (len(regions), len(walls)))

    hw = cam_card.get("body", {}).get("half_width")
    if not isinstance(hw, dict) or not _num(hw.get("value")):
        raise CardError("%s has no body.half_width.value; the specification does not give it either" % cam_ref)
    half_width = {"value": hw["value"], "source": hw.get("source", "read"),
                  "origin": from_other("body.half_width", "%s body.half_width" % cam_at)}
    if hw.get("why"):
        half_width["why"] = hw["why"]

    cam_stations = cam_card.get("stations", [])
    stations = []
    raws = sorted((case / "planes").glob("plane_*_mean_raw.csv"))
    if not raws:
        raise CardError("no planes/plane_*_mean_raw.csv in the run")
    for raw in raws:
        base = raw.name[len("plane_"):-len("_mean_raw.csv")]
        g = plane_geometry(raw)
        match = [(i, s) for i, s in enumerate(cam_stations)
                 if s.get("stem") == base and s.get("axis") == g["axis"]
                 and _num(s.get("value")) and abs(float(s["value"]) - g["value"]) <= TOL]
        if len(match) != 1 or "camera" not in match[0][1]:
            raise CardError("station %s (%s = %s): no camera in %s; the specification does not give one"
                            % (base, g["axis"], fnum(g["value"]), cam_ref))
        i, cs = match[0]
        st = {"stem": base + "_mean", "axis": g["axis"], "value": g["value"], "origin": g["origin"],
              "grid": g["grid"], "spacing": g["spacing"], "fields": g["fields"]}
        if cs.get("image_field") in g["fields"]:
            st["image_field"] = cs["image_field"]
        st["camera"] = cs["camera"]
        st["source"] = "read"
        st["origin_of"] = {
            "geometry": "planes/%s of the run" % raw.name,
            "camera": from_other("stations[%s].camera" % (base + "_mean"), "%s stations[%d].camera" % (cam_at, i)),
        }
        if "image_field" in st:
            st["origin_of"]["image_field"] = from_other("stations[%s].image_field" % (base + "_mean"),
                                                        "%s stations[%d].image_field" % (cam_at, i))
        from_other("stations[%s] geometry" % (base + "_mean"), "planes/%s of the run" % raw.name)
        stations.append(st)

    spec_regime = spec_get(spec, "expected.regime.value")
    card = {
        "card_version": 0,
        "card_source": "user",
        "card_source_basis": "built by %s from the signed specification in inputs; every field the "
                             "specification does not give carries its origin and is listed in "
                             "not_from_specification" % VERSION,
        "written_by": VERSION,
        "inputs": [
            {"role": "specification (signed)", "path": spec_ref, "sha256": spec_sha},
            {"role": "camera per station and body.half_width", "path": cam_ref, "git_blob": cam_blob,
             "sha256": sha(camera_card_path)},
            {"role": "formation, status", "path": "summary.json", "sha256": sha(case / "summary.json")},
            {"role": "fluid_region, body_boundaries", "path": "run_log.txt", "sha256": sha(case / "run_log.txt")},
        ],
        "body": {
            "alias": alias,
            "length": {"symbol": "D", "meaning": "cube edge", "source": "inferred",
                       "why": "inherits.note gives D = 1 for a cube and does not say which length D is; "
                              "summary.json reference.side_m names it the side",
                       "origin": from_other("body.length.meaning", "summary.json reference.side_m")},
            "velocity": {"symbol": "U", "meaning": "inlet speed", "source": "inferred",
                         "why": "inherits.note gives U = 1 and a velocity inlet; that U is the inlet speed is "
                                "summary.json reference.velocity_m_per_s",
                         "origin": from_other("body.velocity.meaning", "summary.json reference.velocity_m_per_s")},
            "group": {"symbol": "Re", "value": re_spec, "definition": "rho*U*D/mu", "source": "read",
                      "origin": "specification physics.Re and inherits.note (D = U = rho = 1, mu = 1/Re)"},
            "regime": {"value": "%s expected (specification); this run: %s" % (spec_regime, status),
                       "source": "read",
                       "origin": "specification expected.regime.value; summary.json convergence.status"},
            "formation": formation,
            "fluid_region": {"name": regions[0], "source": "read",
                             "origin": from_other("body.fluid_region", "run_log.txt '- region' line")},
            "body_boundaries": {"names": walls, "source": "read",
                                "origin": from_other("body.body_boundaries", "run_log.txt '- wall boundary' lines")},
            "half_width": half_width,
        },
        "stations": stations,
        "views": [],
        "views_note": "none: the run left no views/ and only the solver draws them",
    }
    origins["body.colormap"] = "absent: neither the specification nor the run names one; SPEC 3.3 default applies"
    card["not_from_specification"] = origins
    validate_card(card)
    return card


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2 or argv[0] != "--check":
        sys.stderr.write(__doc__.splitlines()[2].strip() + "\n")
        return 2
    try:
        validate_card(json.loads(Path(argv[1]).read_text(encoding="utf-8")))
    except (OSError, ValueError, CardError) as e:
        sys.stderr.write("%s\n" % e)
        return 1
    print("card valid: %s" % argv[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
