#!/usr/bin/env python3
"""Self test for check_capsule.py.

Three things are proved here.

1. The jet regression. The jet capsule as published on 2026-09-01, before
   correction, has to fail in exactly two places: json_parses and
   plane_pairs. The same capsule after correction has to pass.

2. Coverage. Every check has to fail on at least one fixture. A check that
   never fires on any input has not been verified, it has only been quiet,
   and quiet is what let the two jet defects reach a published post.

3. The dimensional rule of SPEC 3.1. A unit suffix outside the reference
   block, the object form and the bare number are all legacy: a warning in
   normal mode, a failure under --strict. A dimensionless group inside
   reference, an angle in degrees anywhere, and a key named after a symbol
   such as width_W fire nothing.

4. The diff extension of SPEC 3.4 and 4.7. A capsule that declares 'diff'
   and carries both artifacts passes; either one without the other fails,
   in whichever direction the mismatch runs. An instrument directory fails
   whether or not anything is declared. Inside diff.json, a comparison sign
   the SPEC does not allow is an error and a measured colormap that is not
   grayscale is a warning.

5. The environment block of SPEC 4.2.1. A capsule without it warns, a
   precision outside single, double and mixed or a render scope that names
   a directory the capsule does not carry fails under --strict.

6. The hash chain of SPEC 4.7. A pair whose recorded sha256 matches the
   views of both capsules passes; a mismatch is an error; a base that
   cannot be reached from the variant is a warning.

7. The base commit. An abbreviated SHA warns. A commit missing from a
   shallow clone warns with its reason, where the same absence from a full
   clone is an error.

8. Window statistics, SPEC 4.2.2 and 4.2.3. A stationary run whose scalars
   carry their quintets passes, extremes without sd included; a quintet
   missing, a statistic outside the enum, sd on an extreme, a dimensional
   mass flow, a mesh count that is not an integer, a Reynolds range that
   is not two integers, an uncertainty at the root and one inside
   convergence without its keys warn, and fail under --strict. A block without
   status predates 0.4 and asks for no quintet.

9. Views, SPEC 4.6. A blank view, one black bar on a white page, and a
   render saturated in one color warn and fail under --strict, and so does a
   view with no long stretch unless it is named *_diff. A band of many colors
   passes, and so do 5 flat bands when the manifest declares 5 levels.

10. The compact notation of setup.txt, SPEC 4.1. A plain setup encoded to
    the compact form, with its back references and templates, passes; so
    does the plain form, which the check skips. An altered header and a back
    reference that resolves to two earlier subtrees fail, whether the two
    sit under different paths or under the same full path. Compact marks
    without the header warn, and fail only under --strict. A property that
    follows a child subtree is joined to the node line it follows, and one
    that follows a banner is not joined. Two subtrees under the same full
    path are never the target of a reference. Every setup.txt in examples/
    survives the round trip byte for byte, with and without the header.

11. The transient layers and signed fields, SPEC 3.3, 4.2 and 4.9 since
    0.14. A capsule with signals/, modes/ and snapshots/ whose numbers add
    up passes, with a phase_mean statistic, a mesh.wall block and a signed
    colorbar on a symmetric range; the same capsule written with CRLF line
    ends passes too. A period that is not T / n_periods, a cumulative that
    does not run with its fractions, a table that stops short of 0.999, a
    fundamental pair off the bin of signals.json, pattern rows that do not
    match their plane, coefficient rows that do not match the phases, a
    signed range that is not -a to +a and a mesh.wall out of range warn,
    and fail under --strict. modal_summary.json, the name before 0.14, fails
    declared_files.

12. What 0.15 adds, SPEC 2.1, 3.3, 3.6, 4.2, 4.2.2, 4.7 and 4.8. A capsule
    whose manifest declares 0.15 passes with a formation in the header of
    its plane and of samples.csv, two spans and a windows_note, a discarded
    candidate with its cause and a kept one that names a published key, a
    replica whose alias carries its number, and a signed colorbar in 255
    levels; written with CRLF line ends it passes too. A header without a
    formation, two spans and no note, a candidate without status, cause or
    target, a kept one that repeats the value, a replica whose alias says
    another number, and a signed bar in 256 levels warn, and fail under
    --strict. The same defects in a capsule that declares 0.14, or no
    version, are reported as information and fail nothing. A diff measured
    on 255 levels passes when its contract is marked signed and is an error
    when it is not.

13. What 0.16 adds, SPEC 4.2, 4.2.4 and 4.3.1. A capsule whose manifest
    declares 0.16 passes with a symmetry block that lists what it leaves
    out, a domain given as pairs, a study of the domain and a line in
    lines/ named by the coordinate it holds; written with CRLF line ends it
    passes too. A part that is neither half nor quarter, a symmetry
    without planes or note, a key listed as not applicable and published
    all the same, an extent that is not low then high, a study outside the
    eight names, sizes out of order, a studied quantity nobody publishes or
    without its values and delta, and a line whose stem or header says too
    little warn, and fail under --strict. In a capsule that declares 0.15,
    or no version, the same defects are information.
14. What 0.17 adds, SPEC 4.7 and 4.8. A capsule whose manifest declares
    0.17 passes with modes/ and snapshots/ recorded file by file, each with
    its sha256, the colorbar of every image and the chain of postprocess;
    written with CRLF line ends it passes too, on the hashes of the LF
    text. A file without its entry, a hash that is not the file's, an image
    without colorbar, range or colormap, an entry for a file the capsule
    does not carry, a block without its card, a folder without its block
    and a chain that is missing or names a tool without path or sha256
    warn, and fail under --strict. A pair of diff.json measured on tables
    passes with its tables, hashes, window, areas and fraction; a source
    outside table and image, a table block under source image, and a table
    pair without a hash, a window, its areas, its fraction or, on two
    meshes, the floor of the remap warn, and fail under --strict. In a
    capsule that declares 0.16, or no version, the same defects are
    information, and a pair without source is read as measured on the
    image.

Run: python test_check_capsule.py
Exit 0 when all hold. Standard library only, temporary files, nothing
written outside the system temp directory.
"""

import hashlib
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_capsule  # noqa: E402
import setup_v2  # noqa: E402

EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "examples")


def write_png(path, width=1024, height=576, exif=False, text=None):
    raw = b"".join(b"\x00" + bytes((x + y) % 256 for x in range(width))
                   for y in range(height))

    def chunk(ctype, body):
        return (struct.pack(">I", len(body)) + ctype + body
                + struct.pack(">I", zlib.crc32(ctype + body)))

    parts = [b"\x89PNG\r\n\x1a\n",
             chunk(b"IHDR", struct.pack(">IIBBBBB", width, height,
                                        8, 0, 0, 0, 0))]
    if text:
        parts.append(chunk(b"tEXt", text.encode("latin-1")))
    if exif:
        parts.append(chunk(b"eXIf", b"MM\x00\x2a\x00\x00\x00\x08"))
    parts.append(chunk(b"IDAT", zlib.compress(raw, 6)))
    parts.append(chunk(b"IEND", b""))
    with open(path, "wb") as handle:
        handle.write(b"".join(parts))


def write_rgb_png(path, width, height, pixel):
    """A view whose pixel at (x, y) is pixel(x, y), an RGB tuple."""
    raw = b"".join(b"\x00" + bytes(c for x in range(width)
                                    for c in pixel(x, y))
                   for y in range(height))

    def chunk(ctype, body):
        return (struct.pack(">I", len(body)) + ctype + body
                + struct.pack(">I", zlib.crc32(ctype + body)))

    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(b"\x89PNG\r\n\x1a\n"
                     + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height,
                                                  8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 6))
                     + chunk(b"IEND", b""))


def build_view(root, pixel, name="view_u_z0.png", levels=None):
    write(os.path.join(root, "setup.txt"), "Case: synthetic_view\n")
    write(os.path.join(root, "summary.json"), json.dumps(
        {"case": "synthetic_view", "environment": ENVIRONMENT,
         "reference": {"side_m": 1.0, "re": 100}}, indent=2))
    write_rgb_png(os.path.join(root, "views", name), 1024, 96, pixel)
    if levels:
        write(os.path.join(root, "manifest.json"), json.dumps(
            {"views": [{"file": "views/" + name,
                        "colorbar": {"range": [0.0, 1.0],
                                     "levels": levels}}]}, indent=2))


PLAIN_SETUP = "\n".join([
    "=" * 60,
    "REGIONS",
    "=" * 60,
    "Region fluid",
    "  Type: Fluid Region",
    "  Boundary inlet",
    "    Physics Conditions",
    "      Velocity Specification",
    "        Method: Components",
    "      Turbulence Specification",
    "        Method: Intensity and Viscosity Ratio",
    "  Boundary outlet",
    "    Physics Conditions",
    "      Velocity Specification",
    "        Method: Components",
    "      Turbulence Specification",
    "        Method: Intensity and Viscosity Ratio",
    "Monitors",
    "  Probe 1 at x 0.5",
    "  Probe 2 at x 1.0",
    "  Probe 3 at x 1.5",
    "  Probe 4 at x 2.0",
    "",
])

# Two earlier subtrees named Inlet under a parent X: "Inlet ^X" cannot tell
# which one it repeats.
AMBIGUOUS_SETUP = "\n".join([
    "Regions",
    " X",
    "  Inlet\tType: velocity",
    "Physics",
    " X",
    "  Inlet\tType: velocity",
    "Boundaries",
    " Y",
    "  Inlet ^X",
    "",
])


# Two subtrees named Inlet under the same full path Regions > X: a reference
# to that path cannot tell which one it repeats.
DUPLICATE_PATH_SETUP = "\n".join([
    "Regions",
    " X",
    "  Inlet\tType: velocity",
    " X",
    "  Inlet\tType: inflow",
    "Boundaries",
    " Y",
    "  Inlet ^Regions > X",
    "",
])

# A property after a child subtree, and one right after a banner.
PROPERTY_AFTER_SUBTREE = "\n".join([
    "=" * 60,
    "REGIONS",
    "=" * 60,
    "  Note: right after a banner",
    "Region fluid",
    "  Boundary inlet",
    "    Physics Conditions",
    "  Type: Fluid Region",
    "",
])

# The same subtree twice under one full path, then once elsewhere.
REPEATED_PATH = "\n".join(
    ["Region fluid"]
    + ["  Boundary wall", "    Physics Conditions",
       "      Shear Stress Specification", "        Method No-Slip"] * 2
    + ["Region solid", "  Boundary wall", "    Physics Conditions",
       "      Shear Stress Specification", "        Method No-Slip", ""])


def build_setup(root, setup):
    write(os.path.join(root, "setup.txt"), setup)
    write(os.path.join(root, "summary.json"), json.dumps(
        {"case": "synthetic_setup", "environment": ENVIRONMENT,
         "reference": {"side_m": 1.0, "re": 100}}, indent=2))


def blank_view(x, y):
    """White page, one black bar 307 px long: a blank render."""
    return (0, 0, 0) if 600 <= x < 907 and 40 <= y < 56 else (255, 255, 255)


def field_view(x, y):
    """White margins around a band of 200 shades."""
    return (x % 200, 40, 255 - x % 200) if 100 <= x < 924 \
        else (255, 255, 255)


def sparse_view(x, y):
    """A near-empty difference: short marks, no long stretch."""
    return (0, 0, 0) if x % 64 < 20 else (255, 255, 255)


def saturated_view(x, y):
    """One color edge to edge but a white title band: it reads as
    background and leaves no long stretch."""
    return (255, 255, 255) if y < 12 else (68, 1, 84)


def banded_view(x, y):
    """White margins around 5 flat bands, as a contour plot draws them."""
    return (40 * ((x - 100) // 165), 90, 120) if 100 <= x < 924 \
        else (255, 255, 255)


def write(path, text, encoding="utf-8"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding=encoding) as handle:
        handle.write(text)


ENVIRONMENT = {"solver": "Simcenter STAR-CCM+", "version": "2602",
               "build": "21.02.007", "platform": "win64",
               "precision": "double"}


GOOD_HEADER = ("# plane y_D = 0 | grid 33 x 13, spacing 0.25 D | "
               "419 of 429 nodes | fields %.3f | nondimensional\n"
               "x_D,z_D,u_U,cp\n-2.000,-1.500,0.993,0.031\n")


def build_jet(root, defective):
    write(os.path.join(root, "setup.txt"), "Case: jet_r2_re100\n")
    trailing = "," if defective else ""
    write(os.path.join(root, "summary.json"),
          '{\n  "case": "jet_r2_re100",\n'
          '  "environment": %s,\n'
          '  "reference": {"length_scale_D_m": 2.0, "re_D": 100}%s\n}\n'
          % (json.dumps(ENVIRONMENT), trailing))
    for tag in ("y0", "x5", "x10"):
        write(os.path.join(root, "planes", "plane_%s.csv" % tag), GOOD_HEADER)
        name = ("jet_r2_re100_scene_%s.png" % tag) if defective \
            else ("plane_%s.png" % tag)
        os.makedirs(os.path.join(root, "planes"), exist_ok=True)
        write_png(os.path.join(root, "planes", name))


def build_torture(root):
    """One capsule that trips everything the jet does not."""
    write(os.path.join(root, "setup.txt"), "Case: torture\n")
    write(os.path.join(root, "README.md"), "not allowed inside a capsule\n")
    write(os.path.join(root, "features.json"), "")
    write(os.path.join(root, "summary.json"), json.dumps({
        "case": "torture",
        "status": "draft",
        "note": "a line with an em dash \u2014 inside it",
        "forces": {"cl": 0.5, "cd": 0.012, "drag_n": 1.2},
    }, indent=2))
    write(os.path.join(root, "planes", "plane_y0.csv"),
          "# plane y_D = 0 | fields %.3f\nx_D,cp\n0.0,0.1\n")
    write_png(os.path.join(root, "planes", "plane_y0.png"),
              width=512, height=288, exif=True, text="Software:starccm")
    with open(os.path.join(root, "samples.csv"), "wb") as handle:
        handle.write(b"x_D,cp\n0.0,\xff\xfe not utf8\n")


def build_from_example(root, name, edit):
    """A copy of examples/<name> with edit(root) applied."""
    shutil.copytree(os.path.join(EXAMPLES, name), root)
    edit(root)


def declare_summary(version, drop_manifest=False):
    """summary.json declares the version; the manifest is kept or dropped."""
    def edit(root):
        spath = os.path.join(root, "summary.json")
        with open(spath, encoding="utf-8") as fh:
            summary = json.load(fh)
        summary["spec_version"] = version
        with open(spath, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(summary, fh, indent=2)
            fh.write("\n")
        if drop_manifest:
            os.remove(os.path.join(root, "manifest.json"))
    return edit


def set_profile(value):
    """summary.json carries the given profile."""
    def edit(root):
        spath = os.path.join(root, "summary.json")
        with open(spath, encoding="utf-8") as fh:
            summary = json.load(fh)
        summary["profile"] = value
        with open(spath, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(summary, fh, indent=2)
            fh.write("\n")
    return edit


def drop_convergence(root):
    """summary.json without its convergence block."""
    spath = os.path.join(root, "summary.json")
    with open(spath, encoding="utf-8") as fh:
        summary = json.load(fh)
    summary.pop("convergence", None)
    with open(spath, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(summary, fh, indent=2)
        fh.write("\n")


def give_n_eff(value):
    """samples.csv gives n_eff in its second header line."""
    def edit(root):
        spath = os.path.join(root, "samples.csv")
        with open(spath, encoding="utf-8", newline="") as fh:
            lines = fh.read().split("\n")
        lines[1] = lines[1] + " | n_eff " + value
        with open(spath, "w", encoding="utf-8", newline="") as fh:
            fh.write("\n".join(lines))
    return edit


def tamper_plane(root):
    """One digit of a sealed plane changed, and tokens/total off by one."""
    path = os.path.join(root, "planes", "plane_y0.csv")
    with open(path, "rb") as fh:
        data = fh.read()
    at = data.rindex(b"0.")
    with open(path, "wb") as fh:
        fh.write(data[:at] + b"1." + data[at + 2:])
    mpath = os.path.join(root, "manifest.json")
    with open(mpath, encoding="utf-8") as fh:
        manifest = json.load(fh)
    manifest["tokens"]["total"] += 1
    with open(mpath, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")


def put_nan(root):
    """A coefficient written as NaN, which Python's parser accepts."""
    path = os.path.join(root, "summary.json")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    text = re.sub(r'("cd"\s*:\s*)[-0-9.eE+]+', r"\1NaN", text, count=1)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def say_formation(regime=None, scalars=None, fields=None):
    """Change what the manifest says about how the values were formed."""
    def edit(root):
        mpath = os.path.join(root, "manifest.json")
        with open(mpath, encoding="utf-8") as fh:
            manifest = json.load(fh)
        body = manifest["body"]
        if regime is not None:
            body["regime"]["value"] = regime
        if scalars is not None:
            body["formation"]["scalars"] = scalars
        if fields is not None:
            body["formation"]["fields"] = fields
        with open(mpath, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(manifest, fh, indent=2)
            fh.write("\n")
    return edit


def say_status(status):
    """Change convergence/status in summary.json."""
    def edit(root):
        spath = os.path.join(root, "summary.json")
        with open(spath, encoding="utf-8") as fh:
            summary = json.load(fh)
        summary["convergence"]["status"] = status
        with open(spath, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(summary, fh, indent=2)
            fh.write("\n")
    return edit


def edit_summary(root, change):
    """Change summary.json in place, whatever version it declares."""
    target = os.path.join(root, "summary.json")
    with open(target, "rb") as handle:
        doc = json.loads(handle.read().decode("utf-8"))
    change(doc)
    with open(target, "wb") as handle:
        handle.write((json.dumps(doc, indent=1) + "\n").encode("utf-8"))


def declare(version):
    def edit(root):
        mpath = os.path.join(root, "manifest.json")
        with open(mpath, encoding="utf-8") as fh:
            manifest = json.load(fh)
        manifest["spec_version"] = version
        with open(mpath, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(manifest, fh, indent=2)
            fh.write("\n")
    return edit


def edit_manifest(change, declared=None):
    """Apply change(manifest) to manifest.json, and declare a version."""
    def edit(root):
        mpath = os.path.join(root, "manifest.json")
        with open(mpath, encoding="utf-8") as fh:
            manifest = json.load(fh)
        if declared is not None:
            manifest["spec_version"] = declared
        if change is not None:
            change(manifest)
        with open(mpath, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(manifest, fh, indent=2)
            fh.write("\n")
    return edit


def bar_drawn(manifest):
    """The first colorbar of the AcuSolve cube, named as it is drawn."""
    manifest["planes"][0]["png"]["recipe"]["field"] = "u/U"


def bar_unnamed(manifest):
    del manifest["planes"][0]["png"]["recipe"]["field"]


def build_wall_bad(root):
    """A wall_topology block (4.5.1) whose index_sum disagrees with its
    points: one node, one saddle, index_sum 2."""
    write(os.path.join(root, "setup.txt"), "Case: wall\n")
    write(os.path.join(root, "features.json"), json.dumps({"wall_topology": {
        "surface": ["body"], "field": "wall_shear_stress",
        "statistic": "instantaneous", "sampling": "cell",
        "euler_characteristic": 2,
        "basis": "closed body, one piece, no holes",
        "points": [
            {"kind": "node", "role": "attachment", "x_D": -0.5, "y_D": 0.0,
             "z_D": 0.0, "index": 1, "on_edge": False, "tau_over_max": 0.0},
            {"kind": "saddle", "x_D": 0.5, "y_D": 0.0, "z_D": 0.5,
             "index": -1, "on_edge": True, "tau_over_max": 0.01}],
        "counts": {"nodes": 1, "foci": 0, "saddles": 1, "on_edge": 1},
        "index_sum": 2, "cancelled_pairs": 0,
        "thresholds": {"merge_distance_D": 0.1, "sharp_edge_deg": 30.0,
                       "focus_swirl_min": 0.25},
        "edge_convention": "index by winding over the unfolded cone of "
                           "faces at each vertex"}}, indent=2))


def build_no_summary(root):
    write(os.path.join(root, "setup.txt"), "Case: anchorless\n")


def build_no_setup(root):
    write(os.path.join(root, "summary.json"),
          '{"case": "blind", "reference": {"chord_m": 1.0}}\n')


def build_bad_name(root):
    """Wrong root name, and reference scales shipped as bare numbers in a
    container the SPEC does not name."""
    write(os.path.join(root, "setup.txt"), "Case: backup\n")
    write(os.path.join(root, "summary.json"), json.dumps({
        "case": "backup",
        "scales": {"length_L": 2.0, "velocity_U": 15.0},
    }, indent=2))


def build_suffix_grammar(root, wrong):
    """The suffixes migrate_reference 1.0 wrote, against the ones SPEC 3.1
    asks for. Units in capitals warn; inside reference, velocity_m_s and
    density_kg_m3 are not checked against their dimension."""
    write(os.path.join(root, "setup.txt"), "Case: suffixes\n")
    if wrong:
        reference = {"chord_m": 1.0, "velocity_m_s": 15.0,
                     "density_kg_m3": 1.18, "viscosity_Pa_s": 1.77e-05,
                     "q_inf_Pa": 0.5}
    else:
        reference = {"chord_m": 1.0, "velocity_m_per_s": 15.0,
                     "density_kg_per_m3": 1.18, "viscosity_pa_s": 1.77e-05,
                     "q_inf_pa": 0.5, "kinematic_viscosity_m2_per_s": 1.5e-05,
                     "re_c": 1.0e6}
    write(os.path.join(root, "summary.json"), json.dumps({
        "case": "suffixes", "reference": reference}, indent=2))


def build_angles(root):
    """What the Ahmed and NACA capsules taught: an angle in degrees is a
    group, a width named W is not a power, and a units line is not an
    object form."""
    write(os.path.join(root, "setup.txt"), "Case: angles\n")
    write(os.path.join(root, "summary.json"), json.dumps({
        "case": "angles",
        "geometry": {"width_W": 0.389, "slant_angle_deg": 25.0},
        "regime": {"angle_of_attack_deg": 5.0},
        "reference": {"length_scale_L_m": 1.044, "units": "SI"},
    }, indent=2))


def build_legacy(root):
    """The Part 2 and 3 form: reference quantities as {value, unit_flag}
    objects, plus one bare number. Legal until Part 7, never an error."""
    write(os.path.join(root, "setup.txt"), "Case: legacy\n")
    write(os.path.join(root, "summary.json"), json.dumps({
        "case": "legacy",
        "reference": {
            "chord": {"value": 1.0, "unit_flag": "m"},
            "velocity_inf": 25.0,
            "re_c": 1.0e6,
            "velocity_ratio": 2.0,
        },
    }, indent=2))


def build_environment(root):
    """A precision the SPEC does not name, a render scope pointing at a
    directory the capsule does not carry, and a numerics block left over."""
    write(os.path.join(root, "setup.txt"), "Case: environment\n")
    write(os.path.join(root, "summary.json"), json.dumps({
        "case": "environment",
        "reference": {"chord_m": 1.0, "re_c": 1.0e6},
        "numerics": {"precision": "double"},
        "environment": dict(ENVIRONMENT, precision="quad",
                            renders={"scope": ["views/"],
                                     "precision": "double"}),
    }, indent=2))


def windowed_summary(**overrides):
    """A summary.json in the shape the T7 chain writes, stationary run."""
    def quintet(name, value, statistic="iteration_mean"):
        out = {name: value, name + "_window_iterations": 4000,
               name + "_n_windows": 2, name + "_statistic": statistic}
        if statistic == "iteration_mean":
            out[name + "_sd"] = 0.05
        return out
    summary = {
        "case": "cube_re3000",
        "environment": ENVIRONMENT,
        "reference": {"side_m": 1.0, "re_D": 3000},
        "mesh": {"cells": 501860, "designed_for_Re_range": [100, 3000]},
        "convergence": {"status": "stationary", "iterations": 5000,
                        "uncertainty": {
                            "cd_relative": 0.004, "source": "measured",
                            "basis": "two independent runs of the same case"}},
        "forces": dict(quintet("cd", 1.12), **quintet("cd_pressure", 1.14)),
        "pressure": dict(quintet("cp_base", -0.42),
                         **quintet("cp_min", -2.03, "window_min")),
        "wake": quintet("recirculation_length_D", 2.27),
        "mass": dict(quintet("mdot_in_over_rhoUD2", -100.0),
                     **quintet("mass_imbalance", 5.3e-06)),
        "probes": {"u_over_U_axis_x2D": {
            "value": 0.21, "sd": 0.20, "window_iterations": 4000,
            "n_windows": 2, "statistic": "iteration_mean",
            "position_D": [2.0, 0.0, 0.0]}},
        "plane_extremes": {"y0": {"cp": [-1.79, 1.04]},
                           "statistic": "window_min_max",
                           "window_iterations": 4000, "n_windows": 2},
    }
    summary.update(overrides)
    return summary


def build_windowed(root, summary):
    write(os.path.join(root, "setup.txt"), "Case: cube_re3000\n")
    write(os.path.join(root, "summary.json"), json.dumps(summary, indent=2))


def diff_manifest(**overrides):
    """A diff.json that satisfies SPEC 4.7, before the overrides a fixture
    applies to break exactly one thing."""
    manifest = {
        "schema_version": "0.4",
        "base": {
            "alias": "naca0012_aoa5",
            "repo": "https://github.com/example/simulation-capsule",
            "commit": hashlib.sha1(b"fixture base commit").hexdigest(),
            "path": "examples/capsule_naca0012_aoa5",
            "frozen_copy_path": "examples/as-published/capsule_naca0012_aoa5",
        },
        "variant": {"capsule": "capsule_naca0012_aoa8", "case": "aoa 8 deg"},
        "difference": {
            "parameter": "angle_of_attack",
            "base_value_deg": 5.0,
            "variant_value_deg": 8.0,
            "delta_deg": 3.0,
            "implementation": "inlet direction rotated",
            "mesh_identical": True,
        },
        "view_contract": {
            "camera": "nearfield",
            "width_px": 1024,
            "export_height_px": 576,
            "artifact_height_px": 576,
            "crop_rows_top": 48,
            "colorbar_levels": 256,
            "contour_style": "banded",
            "body_fill": "magenta",
            "colormap_published": "viridis",
            "colormap_measured": "grayscale",
            "colorbar": {"cp": [-2.0, 1.0], "u_over_u": [0.0, 1.6]},
        },
        "pipeline": {
            "order": "crop_then_mask_then_diff",
            "body_dilation_px": 3,
            "colorbar_box_excluded_px": 8200,
            "pixels_evaluated": 512000,
            "tool": "diff_capsule.py",
            "tool_version": "1.0",
        },
        "pairs": [{
            "name": "cp_nearfield",
            "question": "where does the suction peak move?",
            "base_view": "view_cp_nearfield.png",
            "variant_view": "view_cp_nearfield.png",
            "output": "diff_cp_nearfield.png",
            "threshold_physical": 0.05,
            "threshold_comparison": ">=",
            "threshold_levels": 4,
            "level_size": 0.0117,
            "changed_pixel_fraction": 0.081,
            "max_delta_levels": 71,
            "max_delta_physical": 0.83,
        }],
        "scalar_deltas": {
            "delta_cl": {"base": 0.55, "variant": 0.88, "relative": 0.6},
            "delta_cm_quarter_chord": {"base": -0.003, "variant": -0.004},
        },
        "known_differences": ["render date", "solver build"],
    }
    manifest.update(overrides)
    return manifest


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def build_base(workspace):
    """The base capsule where diff_manifest()['base']['path'] says it is,
    relative to the workspace, which stands in for the repository root."""
    view = os.path.join(workspace, "examples", "capsule_naca0012_aoa5",
                        "views", "view_cp_nearfield.png")
    os.makedirs(os.path.dirname(view), exist_ok=True)
    write_png(view, height=512)
    return check_capsule.sha256_of(view)


def build_variant(root, declare=True, manifest=True, images=True,
                  instrument=False, overrides=None, base_sha=None,
                  variant_sha=None):
    """A section 4 capsule that also carries the diff extension. Each flag
    removes one half of the contract so a fixture can break it. With
    base_sha the pair records the four hashes of SPEC 4.7; variant_sha
    replaces the one of its own view."""
    write(os.path.join(root, "setup.txt"), "Case: naca0012_aoa8\n")
    summary = {
        "case": "naca0012_aoa8",
        "reference": {"chord_m": 1.0, "re_c": 1.0e6},
        "forces": {"cl": 0.88, "cd": 0.0141},
    }
    if declare:
        summary["extensions"] = ["diff"]
    write(os.path.join(root, "summary.json"), json.dumps(summary, indent=2))
    os.makedirs(os.path.join(root, "views"), exist_ok=True)
    write_png(os.path.join(root, "views", "view_cp_nearfield.png"))
    if images:
        os.makedirs(os.path.join(root, "diff"), exist_ok=True)
        write_png(os.path.join(root, "diff", "diff_cp_nearfield.png"))
    if manifest:
        data = diff_manifest(**(overrides or {}))
        if base_sha:
            own = check_capsule.sha256_of(
                os.path.join(root, "views", "view_cp_nearfield.png"))
            data["pairs"][0]["source_sha256"] = {
                "base_view": base_sha, "variant_view": variant_sha or own}
            data["pairs"][0]["instrument_sha256"] = {
                "base_frame": sha256_hex(b"grayscale base frame"),
                "variant_frame": sha256_hex(b"grayscale variant frame")}
        write(os.path.join(root, "diff.json"), json.dumps(data, indent=2))
    if instrument:
        os.makedirs(os.path.join(root, "diffsrc"), exist_ok=True)
        write_png(os.path.join(root, "diffsrc", "gray_cp_nearfield.png"))


class FakeGit:
    """Stands in for subprocess.run: a repository whose remote names the
    base, which does not hold the commit, shallow or not."""

    def __init__(self, shallow):
        self.shallow = shallow

    def __call__(self, argv, **kwargs):
        class Done:
            returncode = 0
            stdout = ""
        done = Done()
        if "remote" in argv:
            done.stdout = "origin\thttps://github.com/example/simulation-capsule"
        elif "cat-file" in argv:
            done.returncode = 1
        elif "--is-shallow-repository" in argv:
            done.stdout = "true\n" if self.shallow else "false\n"
        return done


def resolve_with(fake):
    real = check_capsule.subprocess.run
    check_capsule.subprocess.run = fake
    try:
        return check_capsule.resolve_commit(
            ".", "https://github.com/example/simulation-capsule",
            hashlib.sha1(b"fixture base commit").hexdigest())
    finally:
        check_capsule.subprocess.run = real


def transient_files(bad):
    """The text artifacts of a periodic capsule with signals/ and modes/."""
    plane_rows = "".join("%.3f,0.000,1.000,0.000\n" % (0.25 * i)
                         for i in range(6))
    plane = ("# plane z_D = 0 | grid 3 x 2, spacing 0.25 D | 6 of 6 nodes "
             "| time_mean and time_rms over tU/D 100 to 300 | fields %.3f "
             "| nondimensional\nx_D,y_D,u_over_U_mean,cp_mean\n" + plane_rows)
    pattern_rows = 5 if bad else 6
    patterns = ("# modes of z0 | nondimensional\nx_D,y_D,m01_u,m01_v\n"
                + "".join("%.3f,0.000,0.100,0.200\n" % (0.25 * i)
                          for i in range(pattern_rows)))
    header = ("# signals over tU/D 100 to 300 | 32 periods, St 0.16 "
              "| 4 phases | nondimensional\n")
    phases = header + "phase,cl_mean,cl_sd\n" + "".join(
        "%g,0.000,0.001\n" % (j / 4.0) for j in range(4))
    coefficients = header + "# decomposition: pod\nphase,a01_mean,a01_sd\n" \
        + "".join("%g,0.000,0.001\n" % (j / 4.0)
                  for j in range(3 if bad else 4))
    signals = {"reference": "cl", "search_tU_over_L": [100.0, 300.0],
               "window_tU_over_L": [100.0, 300.0], "n_periods": 32,
               "st": 0.16, "phases": 4, "st_max": 2.0, "signals": ["cl"],
               "period_tU_over_L": {"mean": 6.0 if bad else 6.25,
                                    "sd": 0.01, "first": 6.24,
                                    "last": 6.25}}
    modes = {"method": "pod", "reference": "cl", "n_periods": 32,
             "total_energy": 0.08, "modes": [
                 {"mode": 1, "energy_fraction": 0.48, "cumulative": 0.48,
                  "st": 0.16, "st_bin": 31 if bad else 32, "pair": 1},
                 {"mode": 2, "energy_fraction": 0.47,
                  "cumulative": 0.90 if bad else 0.95,
                  "st": 0.16, "st_bin": 32, "pair": 1},
                 {"mode": 3, "energy_fraction": 0.0491 if not bad else 0.02,
                  "cumulative": 0.9991 if not bad else 0.97,
                  "st": 0.32, "st_bin": 64, "pair": None}]}
    bar = {"colormap": "viridis",
           "range": [-0.5, 0.4] if bad else [-0.5, 0.5], "signed": True}
    manifest = {"capsule": "capsule_transient", "modes": [
        {"file": "modes/mode_01_u.png", "field": "m01_u", "colorbar": bar}]}
    summary = {"case": "transient", "environment": ENVIRONMENT,
               "reference": {"length_scale_D_m": 1.0, "re": 100},
               "mesh": {"cells": 179040, "wall": {
                   "layers": 12, "layer_coverage": 1.4 if bad else 0.97,
                   "first_layer_D": 0.002}},
               "convergence": {"status": "stationary"},
               "probes": {"v_over_U_p1_phase25": {
                   "value": 0.3, "sd": 0.02,
                   "window_tU_over_L": [100.0, 300.0], "n_windows": 32,
                   "statistic": "phase_mean",
                   "position_D": [2.0, 0.5, 0.0]}}}
    return {"setup.txt": "Case: transient\n",
            "summary.json": json.dumps(summary, indent=2),
            "manifest.json": json.dumps(manifest, indent=2),
            "planes/plane_z0.csv": plane,
            "signals/phase_average.csv": phases,
            "signals/spectrum.csv": header + "St,psd_cl\n0,0.0\n",
            "signals/signals.json": json.dumps(signals, indent=2),
            "modes/modes.json": json.dumps(modes, indent=2),
            "modes/coefficients.csv": coefficients,
            "modes/modes_z0.csv": patterns}


def build_transient(root, bad=False, crlf=False, old_name=False):
    for rel, text in transient_files(bad).items():
        if crlf:
            text = text.replace("\n", "\r\n")
        if old_name and rel == "modes/modes.json":
            rel = "modes/modal_summary.json"
        write(os.path.join(root, *rel.split("/")), text)
    for rel in ("planes/plane_z0.png", "modes/mode_01_u.png",
                "snapshots/snapshot_u_over_U_p25.png"):
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        write_png(os.path.join(root, *rel.split("/")))


def v015_files(bad, declared):
    """A capsule that uses what SPEC 0.15 adds: a replica with candidates,
    two spans, a signed bar and tables that say how they were formed."""
    formation = "" if bad else "| iteration_mean over iterations 1000-5000 "
    plane = ("# plane y_D = 0 | grid 3 x 2, spacing 0.25 D | 6 of 6 nodes "
             + formation + "| fields %.3f | nondimensional\n"
             "x_D,z_D,u_over_U,cp\n"
             + "".join("%.3f,0.000,1.000,0.000\n" % (0.25 * i)
                       for i in range(6)))
    samples = ("# samples | importance-weighted sample of the volume\n"
               + ("" if bad else "# formed: instantaneous at iteration "
                  "5000 | nondimensional\n")
               + "x_D,y_D,z_D,u_over_U,weight\n0.000,0.000,0.000,1.000,1.0\n")

    def quintet(name, value, span):
        return {name: value, name + "_sd": 0.05,
                name + "_window_iterations": span, name + "_n_windows": 2,
                name + "_statistic": "iteration_mean"}
    candidates = {
        "bl_thickness_D_xm1": {
            "status": "discarded", "value": 0.4 if bad else None,
            "note": "" if bad else "u_over_U never reaches 0.99 on the "
                                   "line x = -1, its maximum is 0.962"},
        "recirculation_length_D": dict(
            {"status": "kept", "symmetry_check_ratio": 0.00003},
            **({"value": 2.27} if bad
               else {"published_as": "wake.recirculation_length_D"})),
        "cp_min_x06": {"status": "kept",
                       "published_as": "pressure.cp_floor" if bad
                       else "pressure.cp_min_x06"},
        "st_secondary": {"status": "maybe" if bad else "discarded",
                         "value": None,
                         "note": "no second line above the noise of the "
                                 "spectrum"}}
    summary = {
        "case": "replica", "environment": ENVIRONMENT,
        "reference": {"side_m": 1.0, "re": 800},
        "realization": {"index": 4 if bad else 3, "count": 12,
                        "seed": 20261122},
        "convergence": {"status": "stationary"},
        "forces": quintet("cd", 1.12, 4000),
        "pressure": quintet("cp_min_x06", -1.5, 4000),
        "wake": quintet("recirculation_length_D", 2.27, 2000),
        "candidates": candidates}
    if not bad:
        summary["windows_note"] = ("recirculation_length_D spans the last "
                                   "2000 iterations, where the bubble has "
                                   "stopped growing; the rest span 4000.")
    manifest = {"capsule": "capsule_replica_re0800_rep03", "views": [{
        "file": "views/view_w_y0.png", "colorbar": {
            "colormap": "viridis", "range": [-0.5, 0.5], "signed": True,
            "levels": 256 if bad else 255}}]}
    if declared:
        manifest["spec_version"] = declared
    return {"setup.txt": "Case: replica\n",
            "summary.json": json.dumps(summary, indent=2),
            "manifest.json": json.dumps(manifest, indent=2),
            "planes/plane_y0.csv": plane,
            "samples.csv": samples}


def build_v015(root, bad=False, declared="0.15", crlf=False):
    for rel, text in v015_files(bad, declared).items():
        if crlf:
            text = text.replace("\n", "\r\n")
        write(os.path.join(root, *rel.split("/")), text)
    write_png(os.path.join(root, "planes", "plane_y0.png"))


def v016_files(bad, declared):
    """A wake computed on half the body: what SPEC 0.16 adds."""
    line = ("# line x_D = 2 | 5 points, spacing 0.05 D | 5 of 5 points "
            "| instantaneous at iteration 4000 | fields %.4f "
            "| nondimensional\ny_D,u_over_U\n"
            + "".join("%.4f,%.4f\n" % (0.05 * i, 0.2 * i) for i in range(5)))
    if bad:
        line = "# wake profile | fields %.4f\ny_D,u_over_U\n0.0000,0.1000\n"
    study = {"parameter": "y_D, half-height of the domain",
             "sizes": [40, 20] if bad else [20, 40],
             "method": "two-level difference",
             "quantities": {"drag": {"values": [1.07]}} if bad
             else {"cd": {"values": [1.07, 1.05], "delta": -0.019}}}
    summary = {
        "case": "wake", "environment": ENVIRONMENT,
        "reference": {"length_scale_D_m": 1.0, "re": 600},
        "symmetry": {"modeled": "third" if bad else "half",
                     "planes": [] if bad else ["y_D = 0"],
                     "not_applicable": ["cl", "cd"] if bad else ["cl", "st"],
                     "note": "" if bad else "The model cannot break the "
                     "symmetry, so no vortex is shed."},
        "domain": {"x_D": [80, -20] if bad else [-20, 80],
                   "y_D": [0, 40]},
        "convergence": {"status": "converged",
                        "criterion": "fixed_point_drift"},
        "forces": {"cd": 1.05},
        "wake": {"u_over_U_min_x2": -0.12,
                 "u_over_U_min_x2_sampling": {"line_points": 5}},
        "discretization": {"study": "domain_space" if bad else "domain",
                           "domain": study}}
    manifest = {"capsule": "capsule_wake_re0600_h40"}
    if declared:
        manifest["spec_version"] = declared
    name = "lines/profile_wake.csv" if bad else "lines/line_x2.csv"
    return {"setup.txt": "Case: wake\n",
            "summary.json": json.dumps(summary, indent=2),
            "manifest.json": json.dumps(manifest, indent=2),
            name: line}


def build_v016(root, bad=False, declared="0.16", crlf=False):
    for rel, text in v016_files(bad, declared).items():
        if crlf:
            text = text.replace("\n", "\r\n")
        write(os.path.join(root, *rel.split("/")), text)


def build_v017(root, bad=False, declared="0.17", crlf=False, bare=False):
    """The transient capsule with its layers recorded as SPEC 0.17 asks.
    Hashes of text files are those of the LF text, so the CRLF copy proves
    that rewritten line ends do not break the record."""
    texts = transient_files(False)
    del texts["manifest.json"]
    for rel, content in texts.items():
        # Written as bytes: the hashes below are those of the LF text on
        # every platform, and the CRLF copy holds CRLF and nothing else.
        data = content.encode("utf-8")
        target = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as handle:
            handle.write(data.replace(b"\n", b"\r\n") if crlf else data)
    images = ("planes/plane_z0.png", "modes/mode_01_u.png",
              "snapshots/snapshot_u_over_U_p25.png")
    for rel in images:
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        write_png(os.path.join(root, *rel.split("/")))
    bar = {"colormap": "viridis", "range": [-0.5, 0.5], "signed": True,
           "levels": 255}

    def entry(rel):
        if rel in texts:
            digest = sha256_hex(texts[rel].encode("utf-8"))
        else:
            digest = check_capsule.sha256_of(
                os.path.join(root, *rel.split("/")))
        out = {"file": rel, "sha256": digest}
        if rel.endswith(".png"):
            out["colorbar"] = dict(bar)
        return out
    modes = [entry(rel) for rel in sorted(list(texts) + list(images))
             if rel.startswith("modes/")]
    snapshots = [entry("snapshots/snapshot_u_over_U_p25.png")]
    chain = [{"file": "pod_modes", "path": "macros/modes/pod_modes.py",
              "sha256": sha256_hex(b"fixture pod_modes")},
             {"file": "render_table", "path": "macros/modes/render_table.java",
              "sha256": sha256_hex(b"fixture render_table")}]
    manifest = {
        "capsule": "capsule_transient_modes",
        "modes": {"card": {"method": "pod", "station": "z0",
                           "source": "user"}, "files": modes},
        "snapshots": {"card": {"field": "u_over_U", "phases": [0.25],
                               "source": "user"}, "files": snapshots},
        "postprocess": {"chain": chain}}
    if bad:
        by_name = {e["file"]: e for e in modes}
        modes.remove(by_name["modes/coefficients.csv"])
        by_name["modes/modes.json"]["sha256"] = sha256_hex(b"another file")
        del by_name["modes/modes_z0.csv"]["sha256"]
        by_name["modes/mode_01_u.png"]["colorbar"] = {"note": "by eye"}
        modes.append({"file": "modes/mode_03_u.png",
                      "sha256": sha256_hex(b"not carried"),
                      "colorbar": dict(bar)})
        manifest["modes"]["card"] = None
        del snapshots[0]["colorbar"]
        chain[0] = {"step": "decomposition", "tool": "pod_modes"}
    if bare:
        manifest = {"capsule": "capsule_transient_modes"}
    if declared:
        manifest["spec_version"] = declared
    write(os.path.join(root, "manifest.json"), json.dumps(manifest, indent=2))


def table_pair(**changes):
    """The pair of diff_manifest(), measured on tables (SPEC 4.7 since
    0.17), before the changes a fixture applies to its table block."""
    pair = dict(diff_manifest()["pairs"][0], source="table")
    pair["table"] = {
        "base_table": "table_cp_nearfield.csv",
        "variant_table": "table_cp_nearfield.csv",
        "sha256": {"base_table": sha256_hex(b"fixture base table"),
                   "variant_table": sha256_hex(b"fixture variant table")},
        "area_source": "exported",
        "window": {"x": [-0.5, 1.5], "y": [-0.6, 0.6]},
        "area_evaluated": 2.4, "area_unmatched": 0.0,
        "changed_area_fraction": 0.075}
    pair["table"].update(changes)
    return pair


def build_table_diff(root, pair, declared="0.17", mesh_identical=True):
    """A variant whose diff.json carries that pair, in a capsule that
    declares a version of the SPEC."""
    difference = dict(diff_manifest()["difference"],
                      mesh_identical=mesh_identical)
    build_variant(root, overrides={"pairs": [pair],
                                   "difference": difference})
    manifest = {"capsule": "capsule_naca0012_aoa8"}
    if declared:
        manifest["spec_version"] = declared
    write(os.path.join(root, "manifest.json"), json.dumps(manifest, indent=2))


def pair_findings(root):
    """What diff_manifest says of the pairs: the base of these fixtures is
    not a repository, and its warning is not the subject."""
    return [f for f in findings(root, "diff_manifest")
            if f["message"].startswith("pairs/")]


def v019_files(bad=False, declared="0.19"):
    """A capsule with what SPEC 0.19 adds: the drift of the period, how a
    value was taken at a point, and the background of an image."""
    manifest = {"planes": [{"png": {
        "file": "planes/plane_y0.png", "background": "#f2f2f2",
        "colorbar": {"range": [0.0, 1.5], "colormap": "viridis"}}}],
        "views": [{"file": "views/view_u_y0.png",
                   "colorbar": {"range": [0.0, 1.5], "colormap": "viridis"}}]}
    if not bad:
        manifest["views"][0]["background"] = "#f2f2f2"
    if declared:
        manifest["spec_version"] = declared
    slope = -2e-5
    period = {"mean": 6.25, "sd": 0.0004, "first": 6.2503, "last": 6.2497,
              "slope_per_period": slope,
              "rel_change": slope * 31 / 6.25 * (3 if bad else 1)}
    signals = {"reference": "cl", "search_tU_over_L": [50, 300],
               "window_tU_over_L": [100, 300], "n_periods": 32,
               "st": 0.16, "phases": 32, "st_max": 1.0,
               "period_tU_over_L": period, "signals": ["cd", "cl", "p1_v"],
               "probes": {"p1": {"x_D": 2, "y_D": 0,
                                 "sampling": "nearest" if bad else "cell",
                                 "cell_centre_D": [1.975, 0.025]}},
               "files": {}}
    entry = {"window_means": [6.2501, 6.2499], "window_sds": [3e-4, 3e-4],
             "n_cycles_last": 16, "drift_last": -0.0002,
             "drift_over_mean": -0.0002 / 6.25 * (10 if bad else 1),
             "pass": not bad}
    if bad:
        entry["drift_over_se"] = -9.5
    summary = {"forces": {"cd": 1.34, "cl": 0.0},
               "mass": {"mdot_in_over_rhoUD2": -1.0,
                        "mdot_out_over_rhoUD2": 0.99999,
                        "mass_imbalance": 0.5 if bad else -1e-5},
               "convergence": {"status": "converged", "k_gate": 2.0,
                               "period_drift_tolerance": 0.001,
                               "quantities": {"cd": {"pass": True},
                                              "period_tU_over_L": entry}}}
    taken = "| fields %.3f" if bad else \
        "| values interpolated to the nodes | fields %.3f"
    return {
        "manifest.json": json.dumps(manifest, indent=1) + "\n",
        "summary.json": json.dumps(summary, indent=1) + "\n",
        "signals/signals.json": json.dumps(signals, indent=1) + "\n",
        "planes/plane_y0.csv": ("# plane y_D = 0 | grid 3 x 1, spacing 0.25 "
                                "D | 3 of 3 nodes %s | nondimensional\n"
                                "x_D,z_D,u_U\n0.000,0.000,0.500\n" % taken),
        "modes/modes_y0.csv": ("# modes at plane y_D = 0 | 3 nodes | values "
                               "of the cell holding each node | fields %.4f"
                               " | nondimensional\n"
                               "x_D,z_D,m01_u\n0.000,0.000,0.1000\n"),
    }


def build_v019(root, bad=False, declared="0.19", crlf=False):
    for rel, content in v019_files(bad, declared).items():
        if crlf:
            content = content.replace("\n", "\r\n")
        target = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as handle:
            handle.write(content.encode("utf-8"))
    grey, white = (242, 242, 242), (255, 255, 255)
    for rel in ("planes/plane_y0.png", "views/view_u_y0.png"):
        edge = white if bad and rel.startswith("planes/") else grey
        write_rgb_png(os.path.join(root, *rel.split("/")), 48, 32,
                      lambda x, y, edge=edge: edge
                      if x < 4 or y < 4 or x > 43 or y > 27
                      else (40, 120, 200))


V019_CHECKS = ("period_drift", "point_values", "image_layout")


def v019_results(root):
    entries = check_capsule.walk_capsule(root)
    return {c.id: c for c in (check_capsule.check_period_drift(root, entries),
                              check_capsule.check_point_values(root, entries),
                              check_capsule.check_image_layout(root, entries))}


def build_v020(root, bad=False, declared="0.20", crlf=False,
               unresolved=False):
    """A capsule with what SPEC 0.20 adds: who wrote the card, its
    signature, and the time step of a transient run."""
    build_v019(root, declared=declared, crlf=crlf)
    end = "\r\n" if crlf else "\n"

    def rewrite(rel, change):
        target = os.path.join(root, *rel.split("/"))
        with open(target, "rb") as handle:
            doc = json.loads(handle.read().decode("utf-8"))
        change(doc)
        with open(target, "wb") as handle:
            handle.write((json.dumps(doc, indent=1) + "\n")
                         .replace("\n", end).encode("utf-8"))

    def card(doc):
        doc["card_source"] = "llm_proposed"
        doc["card"] = {"file": "card.json", "sha256": "0" * 64, "version": 0,
                       "proposed_by": "" if bad else "claude-fable-5-2",
                       "inputs": [{"file": "setup.txt",
                                   "sha256": "not-a-hash" if bad
                                   else "1" * 64}],
                       "corrections": "none" if bad else []}
        if not bad:
            doc["card"].update({"reviewed_by": "pacoEzq",
                                "reviewed": "2026-12-06"})

    def step(doc):
        doc["time_step"] = {"tU_over_L": -1 if bad else 0.01,
                            "steps_per_period": 625,
                            "courant_max": 0.2 if bad else 0.9,
                            "courant_mean": 0.3 if bad else 0.2,
                            "courant_statistic": "max and mean over the "
                                                 "last step"}
        if unresolved:
            doc["time_step"]["courant_definition"] = (
                "UNRESOLVED: field and formula not declared by the adapter")
        elif not bad:
            doc["time_step"]["courant_definition"] = (
                "convective Courant number of the solver, |u| dt / dx per "
                "cell")

    rewrite("manifest.json", card)
    rewrite("summary.json", step)


def v020_results(root):
    entries = check_capsule.walk_capsule(root)
    return {c.id: c for c in (check_capsule.check_card_source(root, entries),
                              check_capsule.check_published_card(root,
                                                                 entries),
                              check_capsule.check_time_step(root, entries))}


def build_v021(root, bad=False, declared="0.21", crlf=False, absent=False,
               component="v"):
    """A periodic capsule with modes/ and what SPEC 0.21 adds: how the
    wavelength of a pair was taken."""
    build_transient(root, crlf=crlf)
    end = "\r\n" if crlf else "\n"

    def rewrite(rel, change):
        target = os.path.join(root, *rel.split("/"))
        with open(target, "rb") as handle:
            doc = json.loads(handle.read().decode("utf-8"))
        change(doc)
        with open(target, "wb") as handle:
            handle.write((json.dumps(doc, indent=1) + "\n")
                         .replace("\n", end).encode("utf-8"))

    def declare(doc):
        doc["spec_version"] = declared

    def wavelength(doc):
        if absent:
            return
        doc["wavelength"] = {"component": "" if bad else component,
                             "nodes": "tabulated" if bad else "region",
                             "amplitude_fraction": 1.5 if bad else 0.5}

    rewrite("manifest.json", declare)
    rewrite("modes/modes.json", wavelength)


def v021_results(root):
    entries = check_capsule.walk_capsule(root)
    check = check_capsule.check_mode_wavelength(root, entries)
    return {check.id: check}


def build_v022(root, kind="ok", declared="0.22", crlf=False):
    """A capsule with what SPEC 0.22 adds: a convergence block that names
    one of the three criteria and shows the residuals it stopped on."""
    build_v019(root, declared=declared, crlf=crlf)
    end = "\r\n" if crlf else "\n"
    basis = ("STAR-CCM+ residuals, each normalised by its largest value "
             "over the first five iterations.")
    blocks = {
        "ok": {"solver": "steady segregated",
               "criterion": "residual_tolerance", "status": "converged",
               "stop_reason": "Residuals below 1e-6 at iteration 812.",
               "iterations": 812, "max_iterations": 2000,
               "residuals": {"continuity": {"value": 8e-07,
                                            "tolerance": 1e-06},
                             "x_momentum": {"value": 2e-07,
                                            "tolerance": 1e-06},
                             "tke": {"value": 3e-11}},
               "residual_basis": basis},
        "bad": {"solver": "steady segregated",
                "criterion": "residual_tolerance", "status": "converged",
                "iterations": 812, "max_iterations": 2000,
                "residuals": {"continuity": 8e-07,
                              "x_momentum": {"value": "small"}}},
        "short": {"iterations": 2285, "monitors_flat": True,
                  "residuals": {"continuity": 3.97e-07}},
        "free": {"criterion": "solver convergence_tolerance on residual "
                              "and solution ratios",
                 "status": "converged", "iterations": 400}}
    target = os.path.join(root, "summary.json")
    with open(target, "rb") as handle:
        doc = json.loads(handle.read().decode("utf-8"))
    doc["convergence"] = blocks[kind]
    with open(target, "wb") as handle:
        handle.write((json.dumps(doc, indent=1) + "\n")
                     .replace("\n", end).encode("utf-8"))


def v022_results(root):
    entries = check_capsule.walk_capsule(root)
    check = check_capsule.check_convergence_residuals(root, entries)
    return {check.id: check}


def build_box(root, bad=False, declared="0.28", by_design=False,
              fields=None):
    """A box with no body read at one instant, on a copy of an example:
    what SPEC 0.28 adds."""
    shutil.copytree(os.path.join(EXAMPLES, "capsule_cube_re0300_acu"), root)
    declare(declared)(root)
    if fields is not None:
        say_formation(fields=fields)(root)
    reynolds, cells, steps, inner = 1600, 262144, 900, 10
    kinetic, enstrophy, rate, source = 0.0623, 5.13, 0.0071, 0.0125
    resolved = 2 * enstrophy / reynolds
    rows = [0.03, 0.02, 0.0123]
    spath = os.path.join(root, "summary.json")
    with open(spath, encoding="utf-8") as fh:
        summary = json.load(fh)
    summary["reference"]["re"] = reynolds
    summary["mesh"].update({"cells": cells, "cell_over_L": 0.05})
    summary["instants"] = [{
        "token": "t9", "tU_over_L": 9.0,
        "reason": "where the source has the peak of its dissipation"}]
    summary["energy"] = {
        "kinetic_energy_t9": kinetic,
        "enstrophy_t9": enstrophy,
        "enstrophy_t9_statistic": "instantaneous",
        "dissipation_dkdt_t9": rate,
        "dissipation_dkdt_t9_expected": {
            "value": source,
            "ref": "reference_history.csv of the source, a spectral run "
                   "on 512 points a side",
            "difference": round(rate - source, 6)},
        "dissipation_resolved_t9": round(resolved, 7),
        "dissipation_numerical_fraction_t9":
            round((rate - resolved) / rate, 4),
        "cell_over_kolmogorov_t9":
            round(0.05 * reynolds ** 0.75 * rate ** 0.25, 3)}
    summary["numerics"] = {
        "space_order": 2, "time_order": 2, "limiter": "none",
        "subgrid_viscosity_max": 0, "inner_iterations": inner,
        "inner_change_max": 0.01, "inner_change_key": "u"}
    summary["time_step"] = {
        "tU_over_L": 0.01, "courant_max": 0.5, "courant_mean": 0.2,
        "courant_statistic": "max and mean over the last step",
        "courant_definition": "convective Courant number of the solver, "
                              "|u| dt / dx per cell",
        "steps": steps, "end_tU_over_L": 9.0}
    if by_design:
        summary.pop("convergence", None)
    each = 2.5e6 / (cells * steps * inner)
    if bad:
        summary["instants"][0]["tU_over_L"] = 7.0
        summary["energy"]["enstrophy_t12"] = 4.0
        summary["energy"]["dissipation_dkdt_t9_expected"]["difference"] = 0.5
        summary["energy"]["dissipation_resolved_t9"] = 0.02
        summary["numerics"]["limiter"] = ""
        del summary["time_step"]
        rows = [0.03, 0.02, 0.2]
        each *= 3
    with open(spath, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(summary, fh, indent=2)
        fh.write("\n")
    mpath = os.path.join(root, "manifest.json")
    with open(mpath, encoding="utf-8") as fh:
        manifest = json.load(fh)
    manifest["cost"] = {"core_seconds": 2.5e6, "cores": 64,
                        "core_seconds_per_cell_iteration": each}
    with open(mpath, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")
    os.makedirs(os.path.join(root, "spectra"))
    with open(os.path.join(root, "spectra", "energy_t9.csv"), "w",
              encoding="utf-8", newline="\n") as fh:
        fh.write("# energy spectrum | instantaneous at tU/L 9 | velocity on "
                 "the grid of 64 points a side | shells of width 1 | rows "
                 "add up to kinetic_energy_t9 | 0 of the energy outside | "
                 "nondimensional\nwavenumber,energy\n")
        for shell, energy in enumerate(rows, 1):
            fh.write("%d,%.4f\n" % (shell, energy))


def build_gate(root, change=None, declared="0.29"):
    """The cube at Re 600, whose windows hold 27 and then 28 cycles of cd,
    with the count its gate used: what SPEC 0.29 adds to 4.2.3."""
    def both(doc):
        block = doc["convergence"]
        for name, count in (("cd", 27), ("cl", 15), ("cy", 13),
                            ("cp_base", 25)):
            block["quantities"][name]["n_cycles_gate"] = count
        block["fixed_point_against_regime_expected"] = \
            block.pop("solver_regime_mismatch", None)
        doc["spec_version"] = declared
        if change is not None:
            change(block)
    build_from_example(root, "capsule_cube_re0600",
                       lambda r: edit_summary(r, both))
    return root


def build_audited(root, change=None, declared=None):
    """An audited copy of an example: every file listed with its sha256,
    one finding accepted and one open, as SPEC 4.10 writes it."""
    shutil.copytree(os.path.join(EXAMPLES, "capsule_cube_re0300_acu"), root)
    if declared is not None:
        declare(declared)(root)
    artifacts = []
    for rel in sorted(e.replace("\\", "/")
                      for e in check_capsule.walk_capsule(root)):
        entry = {"file": rel, "exposes": {"method": "stated",
                                          "geometry": "inferable"}}
        if rel != "manifest.json":
            with open(os.path.join(root, *rel.split("/")), "rb") as fh:
                entry["sha256"] = sha256_hex(fh.read())
        artifacts.append(entry)
    audit = {"capsule": os.path.basename(root), "cleared_for": "public",
             "cleared": False, "artifacts": artifacts,
             "findings": [
                 {"file": "summary.json", "kind": "geometry",
                  "what": "the proportions of the body",
                  "resolution": "accepted",
                  "reason": "a cube is a public shape"},
                 {"file": "setup.txt", "kind": "provenance",
                  "what": "a session date", "resolution": "open"}]}
    if change is not None:
        change(audit)
    with open(os.path.join(root, "disclosure.json"), "w", encoding="utf-8",
              newline="\n") as fh:
        json.dump(audit, fh, indent=2)
        fh.write("\n")
    return root


def add_time_chunk(path):
    """A tIME chunk with a valid CRC, before IEND."""
    with open(path, "rb") as fh:
        data = fh.read()
    body = b"tIME" + struct.pack(">HBBBBB", 2026, 12, 27, 0, 0, 0)
    chunk = struct.pack(">I", 7) + body + struct.pack(
        ">I", zlib.crc32(body) & 0xffffffff)
    end = data.rindex(b"IEND") - 4
    with open(path, "wb") as fh:
        fh.write(data[:end] + chunk + data[end:])


def only(root, check):
    """The findings of one check: the fixtures of 0.29 are many, and each
    asks one question."""
    return [(f["severity"], f["message"]) for f in
            check(root, check_capsule.walk_capsule(root)).findings]


def by_id(root):
    return {check.id: check for check in check_capsule.validate(root)}


def status_of(root, check_id, strict=False):
    for check in check_capsule.validate(root):
        if check.id == check_id:
            return check.status(strict)
    return None


def failed_checks(root, strict=False):
    checks = check_capsule.validate(root)
    return {c.id for c in checks if c.status(strict) == "FAIL"}


def findings(root, check_id):
    for check in check_capsule.validate(root):
        if check.id == check_id:
            return check.findings
    return []


def main():
    workspace = tempfile.mkdtemp(prefix="capsule_selftest_")
    failures = []
    try:
        jet_bad = os.path.join(workspace, "capsule_jet_r2_re100_defective")
        jet_ok = os.path.join(workspace, "capsule_jet_r2_re100")
        torture = os.path.join(workspace, "capsule_torture")
        wall_bad = os.path.join(workspace, "capsule_wall_bad")
        integ_bad = os.path.join(workspace, "capsule_integ_bad")
        nan_bad = os.path.join(workspace, "capsule_nan_bad")
        disc_023 = os.path.join(workspace, "capsule_disc_023")
        ver_split = os.path.join(workspace, "capsule_ver_split")
        ver_bare = os.path.join(workspace, "capsule_ver_bare")
        ver_quiet = os.path.join(workspace, "capsule_ver_quiet")
        form_ok = os.path.join(workspace, "capsule_form_ok")
        form_bad = os.path.join(workspace, "capsule_form_bad")
        form_026 = os.path.join(workspace, "capsule_form_026")
        form_time = os.path.join(workspace, "capsule_form_time")
        form_not = os.path.join(workspace, "capsule_form_not")
        box_ok = os.path.join(workspace, "capsule_box_ok")
        box_bad = os.path.join(workspace, "capsule_box_bad")
        box_027 = os.path.join(workspace, "capsule_box_027")
        box_design = os.path.join(workspace, "capsule_box_design")
        box_end = os.path.join(workspace, "capsule_box_end")
        conv_024 = os.path.join(workspace, "capsule_conv_024")
        conv_023 = os.path.join(workspace, "capsule_conv_023")
        conv_time = os.path.join(workspace, "capsule_conv_time")
        prof_ok = os.path.join(workspace, "capsule_prof_ok")
        prof_bad = os.path.join(workspace, "capsule_prof_bad")
        prof_new = os.path.join(workspace, "capsule_prof_new")
        neff_ok = os.path.join(workspace, "capsule_neff_ok")
        neff_bad = os.path.join(workspace, "capsule_neff_bad")
        disc_022 = os.path.join(workspace, "capsule_disc_022")
        anchorless = os.path.join(workspace, "capsule_anchorless")
        blind = os.path.join(workspace, "capsule_blind")
        badname = os.path.join(workspace, "jet_capsule_backup")
        legacy = os.path.join(workspace, "capsule_legacy")
        angles_ok = os.path.join(workspace, "capsule_angles")
        variant_ok = os.path.join(workspace, "capsule_naca0012_aoa8")
        undeclared = os.path.join(workspace, "capsule_undeclared")
        promised = os.path.join(workspace, "capsule_promised")
        instrument = os.path.join(workspace, "capsule_instrument")
        bad_sign = os.path.join(workspace, "capsule_bad_sign")
        bad_colormap = os.path.join(workspace, "capsule_bad_colormap")
        zero_base = os.path.join(workspace, "capsule_zero_base")
        suffix_bad = os.path.join(workspace, "capsule_suffix_bad")
        suffix_ok = os.path.join(workspace, "capsule_suffix_ok")
        environment = os.path.join(workspace, "capsule_environment")
        bad_hash = os.path.join(workspace, "capsule_bad_hash")
        far_base = os.path.join(workspace, "capsule_far_base")
        short_sha = os.path.join(workspace, "capsule_short_sha")
        windowed_ok = os.path.join(workspace, "capsule_windowed_ok")
        windowed_bad = os.path.join(workspace, "capsule_windowed_bad")
        no_steady = os.path.join(workspace, "capsule_no_steady")
        odd_status = os.path.join(workspace, "capsule_odd_status")
        pre_status = os.path.join(workspace, "capsule_pre_status")
        timed_ok = os.path.join(workspace, "capsule_timed_ok")
        studied_ok = os.path.join(workspace, "capsule_studied_ok")
        studied_bad = os.path.join(workspace, "capsule_studied_bad")
        split_ok = os.path.join(workspace, "capsule_split_ok")
        split_gap = os.path.join(workspace, "capsule_split_gap")
        signals_ok = os.path.join(workspace, "capsule_signals_ok")
        signals_old = os.path.join(workspace, "capsule_signals_old")
        view_blank = os.path.join(workspace, "capsule_view_blank")
        view_field = os.path.join(workspace, "capsule_view_field")
        view_sparse = os.path.join(workspace, "capsule_view_sparse")
        view_empty = os.path.join(workspace, "capsule_view_empty")
        view_saturated = os.path.join(workspace, "capsule_view_saturated")
        view_bands = os.path.join(workspace, "capsule_view_bands")
        view_bands_bare = os.path.join(workspace, "capsule_view_bands_bare")
        transient_ok = os.path.join(workspace, "capsule_transient_ok")
        transient_crlf = os.path.join(workspace, "capsule_transient_crlf")
        transient_bad = os.path.join(workspace, "capsule_transient_bad")
        transient_old = os.path.join(workspace, "capsule_transient_old")
        v015_ok = os.path.join(workspace, "ok", "capsule_replica_re0800_rep03")
        v015_crlf = os.path.join(workspace, "crlf",
                                 "capsule_replica_re0800_rep03")
        v015_bad = os.path.join(workspace, "bad",
                                "capsule_replica_re0800_rep03")
        v015_bad_crlf = os.path.join(workspace, "bad_crlf",
                                     "capsule_replica_re0800_rep03")
        v015_before = os.path.join(workspace, "before",
                                   "capsule_replica_re0800_rep03")
        v015_silent = os.path.join(workspace, "silent",
                                   "capsule_replica_re0800_rep03")
        signed_diff = os.path.join(workspace, "capsule_signed_diff")
        unsigned_diff = os.path.join(workspace, "capsule_unsigned_diff")
        v016 = {}
        for label, options in (
                ("ok", {}), ("crlf", {"crlf": True}), ("bad", {"bad": True}),
                ("bad_crlf", {"bad": True, "crlf": True}),
                ("before", {"bad": True, "declared": "0.15"}),
                ("silent", {"bad": True, "declared": None})):
            v016[label] = os.path.join(workspace, "v016_" + label,
                                       "capsule_wake_re0600_h40")
            build_v016(v016[label], **options)
        v016_bad = v016["bad"]
        v017 = {}
        for label, options in (
                ("ok", {}), ("crlf", {"crlf": True}), ("bad", {"bad": True}),
                ("bad_crlf", {"bad": True, "crlf": True}),
                ("bare", {"bare": True}),
                ("before", {"bad": True, "declared": "0.16"}),
                ("silent", {"bad": True, "declared": None})):
            v017[label] = os.path.join(workspace, "v017_" + label,
                                       "capsule_transient_modes")
            build_v017(v017[label], **options)
        v017_bad = v017["bad"]
        v019 = {}
        for label, options in (
                ("ok", {}), ("crlf", {"crlf": True}), ("bad", {"bad": True}),
                ("bad_crlf", {"bad": True, "crlf": True}),
                ("before", {"bad": True, "declared": "0.18"}),
                ("silent", {"bad": True, "declared": None})):
            v019[label] = os.path.join(workspace, "v019_" + label,
                                       "capsule_cylinder_re0100")
            build_v019(v019[label], **options)
        v019_bad = v019["bad"]
        v020 = {}
        for label, options in (
                ("ok", {}), ("crlf", {"crlf": True}), ("bad", {"bad": True}),
                ("bad_crlf", {"bad": True, "crlf": True}),
                ("before", {"bad": True, "declared": "0.19"}),
                ("unresolved", {"unresolved": True})):
            v020[label] = os.path.join(workspace, "v020_" + label,
                                       "capsule_cylinder_re0100")
            build_v020(v020[label], **options)
        v020_bad = v020["bad"]
        v021 = {}
        for label, options in (
                ("ok", {}), ("crlf", {"crlf": True}), ("bad", {"bad": True}),
                ("bad_crlf", {"bad": True, "crlf": True}),
                ("absent", {"absent": True}),
                ("suffix", {"component": "v_over_U"}),
                ("before", {"absent": True, "declared": "0.20"})):
            v021[label] = os.path.join(workspace, "v021_" + label,
                                       "capsule_transient")
            build_v021(v021[label], **options)
        v021_bad = v021["bad"]
        v022 = {}
        for label, options in (
                ("ok", {}), ("crlf", {"crlf": True}), ("bad", {"kind": "bad"}),
                ("bad_crlf", {"kind": "bad", "crlf": True}),
                ("short", {"kind": "short"}), ("free", {"kind": "free"}),
                ("before", {"kind": "short", "declared": "0.21"})):
            v022[label] = os.path.join(workspace, "v022_" + label,
                                       "capsule_v022")
            build_v022(v022[label], **options)
        v022_bad = v022["bad"]
        broken_table = {"sha256": {"base_table": sha256_hex(b"only one")},
                        "area_source": "guessed", "window": {"x": [1.5, -0.5]},
                        "area_evaluated": 0, "area_unmatched": None,
                        "changed_area_fraction": 1.4}
        tables = {}
        for label, pair, options in (
                ("ok", table_pair(), {}),
                ("two_meshes", table_pair(remap_floor=0.004),
                 {"mesh_identical": False}),
                ("bad", table_pair(**broken_table),
                 {"mesh_identical": False}),
                ("before", table_pair(**broken_table),
                 {"mesh_identical": False, "declared": "0.16"}),
                ("raster", dict(table_pair(), source="raster"), {}),
                ("both", dict(table_pair(), source="image"), {}),
                ("blockless", dict(diff_manifest()["pairs"][0],
                                   source="table"), {}),
                ("image", dict(diff_manifest()["pairs"][0], source="image"),
                 {}),
                ("unsaid", diff_manifest()["pairs"][0], {})):
            tables[label] = os.path.join(workspace, "tables_" + label,
                                         "capsule_naca0012_aoa8")
            build_table_diff(tables[label], pair, **options)
        build_v015(v015_ok)
        build_v015(v015_crlf, crlf=True)
        build_v015(v015_bad, bad=True)
        build_v015(v015_bad_crlf, bad=True, crlf=True)
        build_v015(v015_before, bad=True, declared="0.14")
        build_v015(v015_silent, bad=True, declared=None)
        build_transient(transient_ok)
        build_transient(transient_crlf, crlf=True)
        build_transient(transient_bad, bad=True)
        build_transient(transient_old, old_name=True)
        build_view(view_blank, blank_view)
        build_view(view_field, field_view)
        build_view(view_sparse, sparse_view, name="view_u_z0_diff.png")
        build_view(view_empty, sparse_view)
        build_view(view_saturated, saturated_view)
        build_view(view_bands, banded_view, levels=5)
        build_view(view_bands_bare, banded_view)
        compact = setup_v2.encode(PLAIN_SETUP)
        notation_plain = os.path.join(workspace, "capsule_notation_plain")
        notation_ok = os.path.join(workspace, "capsule_notation_ok")
        notation_header = os.path.join(workspace, "capsule_notation_header")
        notation_bare = os.path.join(workspace, "capsule_notation_bare")
        notation_ambiguous = os.path.join(workspace,
                                          "capsule_notation_ambiguous")
        build_setup(notation_plain, PLAIN_SETUP)
        build_setup(notation_ok, compact)
        build_setup(notation_header, compact.replace(
            "one space per tree level", "two spaces per tree level", 1))
        build_setup(notation_bare, compact[len(setup_v2.HEADER):])
        build_setup(notation_ambiguous, setup_v2.HEADER + AMBIGUOUS_SETUP)
        notation_duplicate = os.path.join(workspace,
                                          "capsule_notation_duplicate")
        build_setup(notation_duplicate,
                    setup_v2.HEADER + DUPLICATE_PATH_SETUP)

        build_jet(jet_bad, True)
        build_jet(jet_ok, False)
        build_torture(torture)
        build_wall_bad(wall_bad)
        build_from_example(integ_bad, "capsule_cube_re0300_acu",
                           lambda root: (tamper_plane(root), declare("0.23")(root)))
        build_from_example(nan_bad, "capsule_cube_re0300_acu", put_nan)
        build_from_example(disc_023, "capsule_cube_re0300_acu", declare("0.23"))
        build_from_example(disc_022, "capsule_cube_re0300_acu", declare("0.22"))
        build_from_example(ver_split, "capsule_cube_re0300_acu",
                           lambda root: (declare("0.22")(root),
                                         declare_summary("0.23")(root)))
        build_from_example(ver_bare, "capsule_cube_re0300_acu",
                           declare_summary("0.23", drop_manifest=True))
        build_from_example(ver_quiet, "capsule_cube_re0300_acu", declare("0.23"))
        for target, example, version in (
                (conv_024, "capsule_cube_re0100", "0.24"),
                (conv_023, "capsule_cube_re0100", "0.23"),
                (conv_time, "capsule_cylinder_re0100", "0.24")):
            build_from_example(target, example,
                               lambda root, v=version: (
                                   drop_convergence(root),
                                   declare_summary(v)(root)))
        build_from_example(prof_ok, "capsule_cube_re0300_acu",
                           set_profile(["fluids"]))
        build_from_example(prof_bad, "capsule_cube_re0300_acu",
                           set_profile("fluids"))
        build_from_example(prof_new, "capsule_cube_re0300_acu",
                           lambda root: (declare("0.23")(root),
                                         declare_summary("0.23")(root),
                                         set_profile(["thermal"])(root)))
        build_from_example(neff_ok, "capsule_jet_r2_re100", give_n_eff("43"))
        other_run = say_formation(
            regime="steady solver, converged",
            scalars="window_mean over iterations 101-300",
            fields="instantaneous")
        build_from_example(form_ok, "capsule_cube_re0300_acu", declare("0.27"))
        build_from_example(form_bad, "capsule_cube_re0300_acu",
                           lambda root: (other_run(root),
                                         declare("0.27")(root)))
        build_from_example(form_026, "capsule_cube_re0300_acu",
                           lambda root: (other_run(root),
                                         declare("0.26")(root)))
        build_from_example(form_time, "capsule_cylinder_re0100",
                           declare("0.27"))
        build_from_example(form_not, "capsule_cube_re0300_acu",
                           lambda root: (
                               say_formation(
                                   regime="transient solver, flow not "
                                          "stationary")(root),
                               say_status("not_stationary")(root),
                               declare("0.27")(root)))
        build_box(box_ok)
        build_box(box_bad, bad=True)
        build_box(box_027, bad=True, declared="0.27")
        build_box(box_design, by_design=True)
        build_box(box_end, fields="instantaneous at tU/L 7")
        build_from_example(neff_bad, "capsule_jet_r2_re100", give_n_eff("50"))
        build_no_summary(anchorless)
        build_no_setup(blind)
        build_bad_name(badname)
        build_legacy(legacy)
        build_angles(angles_ok)
        build_suffix_grammar(suffix_bad, True)
        build_suffix_grammar(suffix_ok, False)
        build_environment(environment)
        base_sha = build_base(workspace)
        build_variant(variant_ok, base_sha=base_sha)
        build_variant(bad_hash, base_sha=base_sha, variant_sha="0" * 64)
        far = dict(diff_manifest()["base"], path="elsewhere/capsule_x")
        build_variant(far_base, base_sha=base_sha, overrides={"base": far})
        short = dict(diff_manifest()["base"], commit="9a805f3")
        build_variant(short_sha, base_sha=base_sha, overrides={"base": short})
        build_windowed(windowed_ok, windowed_summary())
        good = windowed_summary()
        build_windowed(windowed_bad, windowed_summary(
            forces={"cd": 1.12, "cd_statistic": "median", "cl": -0.006,
                    "cl_statistic": "iteration_mean"},
            pressure=dict(good["pressure"], cp_min_sd=0.1),
            mass=dict(good["mass"], mdot_inlet=-6.0),
            mesh={"cells": 501860.0, "designed_for_Re": 3000,
                  "designed_for_Re_range": [3000]},
            uncertainty=good["convergence"]["uncertainty"],
            convergence={"status": "stationary", "uncertainty": {
                "cd_relative": "0.4 percent", "basis": "two runs",
                "source": "guessed"}}))
        build_windowed(pre_status, windowed_summary(
            convergence={"iterations": 5000}, forces={"cd": 1.12}))
        build_windowed(no_steady, windowed_summary(
            convergence=dict(good["convergence"], status="no_steady_state")))
        build_windowed(odd_status, windowed_summary(
            convergence=dict(good["convergence"], status="not_steady")))
        span = [50.0, 150.0]
        build_windowed(timed_ok, windowed_summary(
            forces={"cd": 1.33, "cd_sd": 0.01, "cd_window_tU_over_L": span,
                    "cd_n_windows": 4, "cd_statistic": "time_mean",
                    "cl_rms": 0.23, "cl_rms_window_tU_over_L": span,
                    "cl_rms_n_windows": 4, "cl_rms_statistic": "time_rms"},
            probes={"u_over_U_wake_x2D": {
                "value": 0.4, "sd": 0.1, "window_tU_over_L": span,
                "n_windows": 4, "statistic": "time_mean",
                "position_D": [2.0, 0.0, 0.0]}},
            plane_extremes={"y0": {"cp": [-1.5, 1.0]},
                            "statistic": "window_min_max",
                            "window_tU_over_L": span, "n_windows": 4}))
        mono = {"behaviour": "monotone"}
        study = {"study": "space_time", "space": {
            "family": ["coarse", "medium", "fine"],
            "cells": [100000, 200000, 400000], "ratios": [1.26, 1.26],
            "method": "Celik 2008, Fs 1.25", "order_band": 0.5,
            "iteration_error": [{"key": "cd", "value": 1.0e-6},
                                {"key": "cd", "value": 2.0e-6},
                                {"key": "cd", "value": None}],
            "quantities": {
                "cd": dict(mono, values=[1.30, 1.25, 1.24], p=2.0,
                           extrapolated=1.235, gci_fine=0.005,
                           status="converged"),
                "cp_base": dict(mono, values=[-0.50, -0.45, -0.42], p=1.0,
                                extrapolated=-0.40, gci_fine=0.05,
                                status="reduced_order", assumed=True,
                                note="p below the band, constant ratio"),
                "st1": dict(mono, values=[0.200, 0.201, 0.2015], p=2.0,
                            extrapolated=0.202, gci_fine=0.002,
                            status="nominal", note="below resolution"),
                "cl": dict(mono, values=[0.10, 0.09, 0.08], p=0.1,
                           status="not_asymptotic", note="no order"),
                "cs": dict(mono, values=[1.000, 0.990, 0.988], p=7.0,
                           gci_fine=0.01, gci_order=2, gci_fs=3,
                           status="above_order", note="p above the band"),
                "cy": {"values": [0.01, 0.02, 0.015],
                       "behaviour": "oscillatory", "p": 1.0,
                       "gci_fine": 0.3, "status": "converged"}}},
            "time": {"levels": ["dt1", "dt2"],
                     "deltas_tU_over_L": [0.05, 0.025],
                     "method": "two-level difference",
                     "max_delta": {"key": "st1", "value": 0.0001}}}
        build_windowed(studied_ok, windowed_summary(discretization=study))
        bad = json.loads(json.dumps(study))
        q = bad["space"]["quantities"]
        q["cd"]["status"] = "independent"
        q["cl"].update(extrapolated=0.07, gci_fine=0.02)
        q["cy"]["extrapolated"] = 0.015
        del q["cp_base"]["assumed"]
        bad["space"]["iteration_error"].pop()
        bad["space"]["iteration_error"][0]["value"] = "n/a"
        del bad["space"]["order_band"]
        q["cs"]["extrapolated"] = 0.987
        del q["cs"]["gci_order"]
        q["cy"]["status"] = "reduced_order"
        q["cy"]["assumed"] = True
        build_windowed(studied_bad, windowed_summary(discretization=bad))
        split = {"case": "synthetic_split", "environment": ENVIRONMENT,
                 "reference": {"side_m": 1.0, "re": 1000},
                 "forces": {"cd": 1.000, "cd_pressure": 0.930,
                            "cd_friction": 0.040,
                            "cd_viscous_normal": 0.030}}
        gap = json.loads(json.dumps(split))
        del gap["forces"]["cd_viscous_normal"]
        for where, summary in ((split_ok, split), (split_gap, gap)):
            write(os.path.join(where, "setup.txt"), "Case: synthetic_split\n")
            write(os.path.join(where, "summary.json"),
                  json.dumps(summary, indent=2))
        header = ("# signals over tU/D 100 to 300 | 32 periods, St 0.16 "
                  "| 32 phases | nondimensional\n")
        periodic = {"case": "synthetic_signals", "environment": ENVIRONMENT,
                    "reference": {"side_m": 1.0, "re": 100}}
        for where in (signals_ok, signals_old):
            write(os.path.join(where, "setup.txt"),
                  "Case: synthetic_signals\n")
            write(os.path.join(where, "summary.json"),
                  json.dumps(periodic, indent=2))
            os.makedirs(os.path.join(where, "signals"))
        write(os.path.join(signals_ok, "signals", "phase_average.csv"),
              header + "phase,cl_mean,cl_sd\n0,0.000,0.001\n")
        write(os.path.join(signals_ok, "signals", "spectrum.csv"),
              header + "St,psd_cl\n0,0.0\n")
        write(os.path.join(signals_ok, "signals", "signals.json"),
              json.dumps({"reference": "cl", "n_periods": 32, "st": 0.16}))
        write(os.path.join(signals_old, "signals", "signal_cl.csv"),
              header + "t,cl\n0,0.000\n")
        build_variant(undeclared, declare=False)
        build_variant(promised, manifest=False)
        build_variant(instrument, declare=False, manifest=False,
                      images=False, instrument=True)
        contract = diff_manifest()["view_contract"]
        pair = dict(diff_manifest()["pairs"][0])
        pair["threshold_comparison"] = "approx"
        build_variant(bad_sign, overrides={"pairs": [pair]})
        build_variant(bad_colormap, overrides={
            "view_contract": dict(contract, colormap_measured="viridis")})
        build_variant(signed_diff, overrides={
            "view_contract": dict(contract, colorbar_levels=255,
                                  signed=True)})
        build_variant(unsigned_diff, overrides={
            "view_contract": dict(contract, colorbar_levels=255)})
        build_variant(zero_base, overrides={"scalar_deltas": {
            "delta_cl": {"base": 0.55, "variant": 0.88, "relative": 0.6},
            "delta_cm_quarter_chord": {"base": 0.0, "variant": 0.004,
                                       "relative": 4.0e6}}})

        # 1. The jet regression.
        got = failed_checks(jet_bad)
        expected = {"json_parses", "plane_pairs"}
        if got != expected:
            failures.append("jet regression: expected %s, got %s"
                            % (sorted(expected), sorted(got)))
        else:
            print("PASS  jet before correction fails in exactly two places: "
                  "%s" % ", ".join(sorted(got)))

        got = failed_checks(jet_ok, strict=True)
        if got:
            failures.append("corrected jet should pass under --strict, "
                            "failed %s" % sorted(got))
        else:
            print("PASS  jet after correction passes every check, strict")

        # 2. Coverage.
        gate_bad = build_gate(
            os.path.join(workspace, "capsule_gate_bad"),
            lambda block: block.update(windows_closed=3))
        cut = os.path.join(gate_bad, "planes", "plane_x1.csv")
        with open(cut, encoding="utf-8", newline="") as fh:
            lines = fh.read().splitlines(True)
        with open(cut, "w", encoding="utf-8", newline="") as fh:
            fh.write("".join(lines[:-1]))
        audit_bad = build_audited(
            os.path.join(workspace, "capsule_audit_bad"),
            lambda doc: doc.update(cleared=True))
        bar_bad = os.path.join(workspace, "capsule_bar_bad")
        build_from_example(bar_bad, "capsule_cube_re0300_acu",
                           edit_manifest(bar_drawn, "0.30"))
        fired = set()
        for root in (bar_bad, jet_bad, torture, anchorless, blind, badname, legacy,
                     undeclared, promised, instrument, bad_sign,
                     bad_colormap, environment, bad_hash, windowed_bad,
                     view_blank, notation_bare, transient_bad, v015_bad,
                     v016_bad, v017_bad, v019_bad, v020_bad, v021_bad,
                     v022_bad, wall_bad, integ_bad, form_bad,
                     box_bad, gate_bad, audit_bad):
            fired |= failed_checks(root, strict=True)
        all_ids = {c(workspace, []).id for c in check_capsule.CHECKS}
        silent = sorted(all_ids - fired)
        if silent:
            failures.append("checks that never fired on any fixture: %s"
                            % ", ".join(silent))
        else:
            print("PASS  all %d checks fire on at least one fixture"
                  % len(all_ids))

        # 3. The dimensional rule.
        outside = [f for f in findings(torture, "dimensional_flags")
                   if "outside the reference block" in f["message"]]
        if not outside or outside[0]["severity"] != check_capsule.WARN:
            failures.append("unit suffix outside reference should warn")
        else:
            print("PASS  unit suffix outside reference warns, fails strict")

        angles = [f["message"] for f in findings(angles_ok, "dimensional_flags")]
        if angles:
            failures.append("angles and named symbols fired: %s" % angles)
        else:
            print("PASS  _deg angles and width_W stay silent")

        if "dimensional_flags" in failed_checks(legacy):
            failures.append("legacy forms should not fail in normal mode")
        elif "dimensional_flags" not in failed_checks(legacy, strict=True):
            failures.append("legacy forms should fail under --strict")
        else:
            print("PASS  legacy object and bare number warn, fail strict")

        msgs = [f["message"] for f in findings(legacy, "dimensional_flags")]
        if not any("legacy object form" in m for m in msgs):
            failures.append("object form not reported as legacy")
        if not any("no unit suffix" in m and "velocity_inf" in m
                   for m in msgs):
            failures.append("bare number not reported as legacy")
        if any("re_c" in m or "velocity_ratio" in m for m in msgs):
            failures.append("dimensionless group inside reference fired")
        else:
            print("PASS  dimensionless groups inside reference stay silent")

        msgs = [f["message"] for f in findings(suffix_bad, "dimensional_flags")]
        wrong = ("viscosity_Pa_s", "q_inf_Pa")
        exempt = ("velocity_m_s", "density_kg_m3")
        missed = [k for k in wrong if not any(k in m for m in msgs)]
        fired = [k for k in exempt if any(k in m for m in msgs)]
        if missed:
            failures.append("capital units not reported for %s" % missed)
        elif fired:
            failures.append("reference is exempt from the dimension of the "
                            "suffix, yet %s fired" % fired)
        elif "dimensional_flags" in failed_checks(suffix_bad):
            failures.append("suffix grammar should warn, not fail, in normal mode")
        elif "dimensional_flags" not in failed_checks(suffix_bad, strict=True):
            failures.append("suffix grammar should fail under --strict")
        else:
            print("PASS  capital units warn, fail strict; _m_s inside "
                  "reference stays silent")
        msgs = [f["message"] for f in findings(suffix_ok, "dimensional_flags")]
        if msgs:
            failures.append("grammatical suffixes fired: %s" % msgs)
        else:
            print("PASS  _m_per_s, _kg_per_m3, _pa_s and kinematic viscosity stay silent")

        # 4. The diff extension.
        got = failed_checks(variant_ok)
        if got:
            failures.append("a declared and complete diff extension should "
                            "pass, failed %s" % sorted(got))
        else:
            print("PASS  declared and complete diff extension passes")

        # The fixture is not a git checkout, so the base commit cannot be
        # resolved here. SPEC 4.7 asks for a warning and not an error: an
        # unreachable base repository is the normal case for a capsule that
        # travels, and a validator that fails on it fails on every copy.
        left = [f for f in findings(variant_ok, "diff_manifest")]
        unresolved = [f for f in left if "could not be resolved" in
                      f["message"]]
        if len(left) != len(unresolved) or not unresolved:
            failures.append("a complete manifest should leave only the "
                            "unresolved base commit: %s"
                            % [f["message"] for f in left])
        elif unresolved[0]["severity"] != check_capsule.WARN:
            failures.append("an unreachable base repository should warn, "
                            "not error")
        else:
            print("PASS  an unreachable base repository warns, never errors")

        if "extensions" not in failed_checks(undeclared):
            failures.append("diff/ and diff.json without the declaration "
                            "should fail the extensions check")
        else:
            print("PASS  diff artifacts without the declaration fail")

        if "extensions" not in failed_checks(promised):
            failures.append("'diff' declared without diff.json should fail "
                            "the extensions check")
        elif status_of(promised, "diff_manifest") != "SKIP":
            failures.append("diff_manifest should skip when the manifest is "
                            "missing: the extensions check owns that finding")
        else:
            print("PASS  'diff' declared without diff.json fails in one "
                  "place")

        got = failed_checks(instrument)
        if "no_instrument_dir" not in got:
            failures.append("diffsrc/ inside a capsule should fail")
        elif status_of(instrument, "no_instrument_dir") == "SKIP":
            failures.append("no_instrument_dir should never skip")
        elif "declared_files" in got:
            failures.append("diffsrc/ should fail in one place, not two: %s"
                            % sorted(got))
        else:
            print("PASS  diffsrc/ fails with nothing declared, one place")

        if status_of(jet_ok, "no_instrument_dir") == "SKIP":
            failures.append("no_instrument_dir skipped on a clean capsule")
        else:
            print("PASS  no_instrument_dir never skips")

        if "diff_manifest" not in failed_checks(bad_sign):
            failures.append("threshold_comparison 'approx' should fail")
        else:
            print("PASS  a comparison sign outside >= and > fails")

        colormap = [f for f in findings(bad_colormap, "diff_manifest")
                    if "colormap_measured" in f["message"]]
        if not colormap or colormap[0]["severity"] != check_capsule.WARN:
            failures.append("colormap_measured other than grayscale should "
                            "warn, got %s" % colormap)
        elif "diff_manifest" in failed_checks(bad_colormap):
            failures.append("colormap_measured should warn, not fail")
        else:
            print("PASS  colormap_measured not grayscale warns, fails strict")

        zero = [f for f in findings(zero_base, "diff_manifest")
                if "practically zero" in f["message"]]
        if not zero or zero[0]["severity"] != check_capsule.WARN:
            failures.append("a relative delta against a zero base should "
                            "warn, got %s" % zero)
        elif any("delta_cl" in f["message"] for f in zero):
            failures.append("a relative delta against a real base fired")
        else:
            print("PASS  relative delta against a zero base warns, only it")

        if status_of(jet_ok, "extensions") != "SKIP":
            failures.append("extensions should skip on a capsule that "
                            "declares none and carries none")
        elif status_of(jet_ok, "diff_manifest") != "SKIP":
            failures.append("diff_manifest should skip when 'diff' is not "
                            "declared")
        else:
            print("PASS  a 0.2 capsule skips both diff checks, unchanged")

        # 5. The environment block.
        missing = findings(legacy, "environment")
        if not missing or missing[0]["severity"] != check_capsule.WARN:
            failures.append("a capsule without environment should warn, got "
                            "%s" % missing)
        elif "environment" in failed_checks(legacy):
            failures.append("a missing environment should warn, not fail")
        else:
            print("PASS  no environment block warns, fails strict")

        msgs = [f["message"] for f in findings(environment, "environment")]
        wanted = ("'quad'", "views/", "numerics")
        absent = [w for w in wanted if not any(w in m for m in msgs)]
        if absent:
            failures.append("environment findings missing %s: %s"
                            % (absent, msgs))
        elif "environment" not in failed_checks(environment, strict=True):
            failures.append("a bad environment should fail under --strict")
        else:
            print("PASS  bad precision, absent scope directory and numerics "
                  "warn, fail strict")

        # 6. The hash chain.
        if status_of(variant_ok, "diff_view_hashes") != "PASS":
            failures.append("hashes matching both views should pass: %s"
                            % findings(variant_ok, "diff_view_hashes"))
        else:
            print("PASS  recorded hashes that match both views pass")

        wrong = findings(bad_hash, "diff_view_hashes")
        if [f["severity"] for f in wrong] != [check_capsule.ERROR] \
                or "variant_view" not in wrong[0]["message"]:
            failures.append("a variant view that does not match its hash "
                            "should be one error: %s" % wrong)
        else:
            print("PASS  a view that does not match its hash fails")

        far = findings(far_base, "diff_view_hashes")
        if [f["severity"] for f in far] != [check_capsule.WARN]:
            failures.append("an unreachable base should warn once: %s" % far)
        else:
            print("PASS  an unreachable base warns, never errors")

        # 7. The base commit.
        short = [f for f in findings(short_sha, "diff_manifest")
                 if "abbreviated" in f["message"]]
        if not short or short[0]["severity"] != check_capsule.WARN:
            failures.append("an abbreviated base commit should warn: %s"
                            % short)
        else:
            print("PASS  an abbreviated base commit warns, fails strict")

        states = (resolve_with(FakeGit(shallow=True)),
                  resolve_with(FakeGit(shallow=False)))
        if states != ("shallow", "unknown"):
            failures.append("a commit missing from a shallow clone should "
                            "resolve 'shallow', from a full one 'unknown': "
                            "got %s" % (states,))
        else:
            print("PASS  a missing commit is 'shallow' in a shallow clone, "
                  "'unknown' in a full one")

        # 8. Window statistics.
        got = failed_checks(windowed_ok, strict=True)
        if got:
            failures.append("a stationary run with its quintets should pass "
                            "strict, failed %s: %s"
                            % (sorted(got), findings(windowed_ok,
                                                     "summary_blocks")))
        else:
            print("PASS  a stationary run with its quintets passes strict")

        got = failed_checks(no_steady, strict=True)
        if got:
            failures.append("a no_steady_state run with its quintets should "
                            "pass strict, failed %s: %s"
                            % (sorted(got), findings(no_steady,
                                                     "summary_blocks")))
        else:
            print("PASS  a no_steady_state run with its quintets passes strict")

        got = failed_checks(timed_ok, strict=True)
        if got:
            failures.append("a run judged over physical time should pass "
                            "strict, failed %s: %s"
                            % (sorted(got), findings(timed_ok,
                                                     "summary_blocks")))
        else:
            print("PASS  time_mean, time_rms and a tU/L window pass strict")

        got = failed_checks(studied_ok, strict=True)
        if got:
            failures.append("a discretization study in its four states "
                            "should pass strict, failed %s: %s"
                            % (sorted(got), findings(studied_ok,
                                                     "summary_blocks")))
        else:
            print("PASS  a discretization study in its four states passes "
                  "strict")

        msgs = [f["message"] for f in findings(studied_bad, "summary_blocks")]
        wanted = ("'independent'", "not_asymptotic carries no",
                  "oscillatory quantity carries", "assumed: true",
                  "one entry per mesh", "above_order carries no",
                  "gci_order", "order_band is missing",
                  "oscillatory quantity is", "neither a number nor null")
        absent = [w for w in wanted if not any(w in m for m in msgs)]
        if absent:
            failures.append("discretization missed %s: %s" % (absent, msgs))
        elif "summary_blocks" in failed_checks(studied_bad):
            failures.append("discretization should warn, not fail")
        elif "summary_blocks" not in failed_checks(studied_bad, strict=True):
            failures.append("discretization should fail under --strict")
        else:
            print("PASS  status, extrapolate, assumed, band and "
                  "iteration_error warn, fail strict")

        got = failed_checks(split_ok, strict=True)
        if got:
            failures.append("a split that closes with cd_viscous_normal "
                            "should pass strict, failed %s: %s"
                            % (sorted(got), findings(split_ok,
                                                     "summary_blocks")))
        else:
            print("PASS  a split that closes with cd_viscous_normal passes "
                  "strict")

        msgs = [f["message"] for f in findings(split_gap, "summary_blocks")]
        if not any("relative gap 0.03" in m for m in msgs):
            failures.append("a split that does not close should name its "
                            "gap: %s" % msgs)
        elif "summary_blocks" in failed_checks(split_gap):
            failures.append("an open split should warn, not fail")
        elif "summary_blocks" not in failed_checks(split_gap, strict=True):
            failures.append("an open split should fail under --strict")
        else:
            print("PASS  a split that does not close warns with its gap, "
                  "fails strict")

        got = failed_checks(signals_ok, strict=True)
        if got:
            failures.append("signals/ with its three files should pass "
                            "strict, failed %s: %s"
                            % (sorted(got), findings(signals_ok,
                                                     "declared_files")))
        elif "declared_files" not in failed_checks(signals_old):
            failures.append("signal_cl.csv in signals/ should fail "
                            "declared_files since SPEC 0.11")
        else:
            print("PASS  signals/ takes phase_average, spectrum and "
                  "signals.json, refuses the old names")

        if "view_field" in failed_checks(view_blank):
            failures.append("a blank view should warn, not fail")
        elif "view_field" not in failed_checks(view_blank, strict=True):
            failures.append("a blank view should fail under --strict: %s"
                            % findings(view_blank, "view_field"))
        elif failed_checks(view_field, strict=True):
            failures.append("a view with a field should pass strict, "
                            "failed %s" % sorted(failed_checks(view_field,
                                                               strict=True)))
        elif failed_checks(view_sparse, strict=True):
            failures.append("a *_diff view without long stretches should "
                            "pass strict, failed %s"
                            % sorted(failed_checks(view_sparse, strict=True)))
        elif "view_field" not in failed_checks(view_empty, strict=True):
            failures.append("a view without long stretches, not named "
                            "*_diff, should fail under --strict")
        elif "view_field" not in failed_checks(view_saturated, strict=True):
            failures.append("a render saturated in one color should fail "
                            "under --strict")
        elif failed_checks(view_bands, strict=True):
            failures.append("5 bands with 5 declared levels should pass "
                            "strict, failed %s" % findings(view_bands,
                                                           "view_field"))
        elif "view_field" not in failed_checks(view_bands_bare, strict=True):
            failures.append("5 bands with no declared levels should fail "
                            "under --strict")
        else:
            print("PASS  a blank or saturated view warns, fails strict; a "
                  "field, a near-empty *_diff and bands at their declared "
                  "levels pass")

        property_compact = setup_v2.encode(PROPERTY_AFTER_SUBTREE)
        repeated_compact = setup_v2.encode(REPEATED_PATH)
        trips = []
        for name in sorted(os.listdir(EXAMPLES)):
            path = os.path.join(EXAMPLES, name, "setup.txt")
            if not name.startswith("capsule_") or not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8", newline="") as handle:
                plain = handle.read()
            encoded = setup_v2.encode(plain)
            if setup_v2.decode_verified(encoded) != plain \
                    or setup_v2.decode(encoded[len(setup_v2.HEADER):]) \
                    != plain:
                trips.append(name)
        if "^" not in compact or "@k=0..3 " not in compact:
            failures.append("the synthetic setup should encode with a back "
                            "reference and a template:\n%s" % compact)
        elif status_of(notation_plain, "setup_notation") != "SKIP":
            failures.append("a plain setup.txt should skip setup_notation")
        elif failed_checks(notation_ok, strict=True):
            failures.append("a compact setup.txt should pass strict, "
                            "failed %s" % sorted(failed_checks(notation_ok,
                                                               strict=True)))
        elif "setup_notation" not in failed_checks(notation_header):
            failures.append("an altered notation header should fail")
        elif "setup_notation" in failed_checks(notation_bare):
            failures.append("compact marks without the header should warn, "
                            "not fail")
        elif "setup_notation" not in failed_checks(notation_bare,
                                                   strict=True):
            failures.append("compact marks without the header should fail "
                            "under --strict")
        elif not any("line 15" in f["message"] and "2 earlier" in f["message"]
                     for f in findings(notation_duplicate, "setup_notation")):
            failures.append("a reference to a full path registered twice "
                            "should fail naming its line: %s"
                            % findings(notation_duplicate, "setup_notation"))
        elif "\tType: Fluid Region" not in property_compact \
                or "  Physics Conditions\tType: Fluid Region" \
                not in property_compact \
                or "== REGIONS ==\n Note: right after" not in property_compact \
                or setup_v2.decode(property_compact) \
                != PROPERTY_AFTER_SUBTREE:
            failures.append("a property after a child subtree joins the node "
                            "line it follows, one after a banner stays "
                            "unjoined:\n%s" % property_compact)
        elif "^" in repeated_compact[len(setup_v2.HEADER):] \
                or setup_v2.decode(repeated_compact) != REPEATED_PATH:
            failures.append("a subtree under a full path seen twice should "
                            "not be referenced:\n%s" % repeated_compact)
        elif "setup_notation" not in failed_checks(notation_ambiguous):
            failures.append("an ambiguous back reference should fail")
        elif not any("line 16" in f["message"]
                     for f in findings(notation_ambiguous, "setup_notation")):
            failures.append("an ambiguous back reference should name its "
                            "line: %s" % findings(notation_ambiguous,
                                                  "setup_notation"))
        elif not os.path.isdir(EXAMPLES):
            failures.append("examples/ not found next to tools/")
        elif trips:
            failures.append("round trip not exact for %s" % trips)
        else:
            print("PASS  compact setup.txt decodes; altered header and an "
                  "ambiguous ^ fail, bare marks warn; properties and repeated "
                  "paths encode as stated; examples round trip exact")

        msgs = [f["message"] for f in findings(odd_status, "summary_blocks")]
        if not any("the SPEC allows" in m for m in msgs):
            failures.append("a status outside the enum should warn: %s" % msgs)
        elif "summary_blocks" in failed_checks(odd_status):
            failures.append("a status outside the enum should warn, not fail")
        else:
            print("PASS  a status outside the enum warns, fails strict")

        msgs = [f["message"] for f in findings(windowed_bad, "summary_blocks")]
        wanted = ("cl_sd", "'median'", "no sd", "mdot_inlet", "mesh/cells",
                  "designed_for_Re is replaced", "designed_for_Re_range is",
                  "belongs inside convergence", "cd_relative is not",
                  "'guessed'")
        absent = [w for w in wanted if not any(w in m for m in msgs)]
        if absent:
            failures.append("summary_blocks missed %s: %s" % (absent, msgs))
        elif "summary_blocks" in failed_checks(windowed_bad):
            failures.append("summary_blocks should warn, not fail")
        elif "summary_blocks" not in failed_checks(windowed_bad, strict=True):
            failures.append("summary_blocks should fail under --strict")
        else:
            print("PASS  missing quintet, bad statistic, sd on an extreme, "
                  "mdot, cells and Re range warn, fail strict")

        if findings(pre_status, "summary_blocks"):
            failures.append("a convergence block without status asks for no "
                            "quintet: %s" % findings(pre_status,
                                                     "summary_blocks"))
        else:
            print("PASS  a block without status predates 0.4, stays silent")
        # 11. Transient layers and signed fields.
        for root, label in ((transient_ok, "LF"), (transient_crlf, "CRLF")):
            got = failed_checks(root, strict=True)
            ran = {c.id for c in check_capsule.validate(root)
                   if c.status() != "SKIP"}
            wanted = {"transient_layers", "signed_range"}
            if got:
                failures.append("a transient capsule that adds up (%s) "
                                "should pass strict, failed %s: %s"
                                % (label, sorted(got),
                                   [findings(root, c) for c in got]))
            elif not wanted <= ran:
                failures.append("transient_layers and signed_range should "
                                "run on it (%s), ran %s" % (label, sorted(ran)))
            else:
                print("PASS  signals/, modes/, snapshots/, phase_mean, "
                      "mesh.wall and a signed range pass strict (%s)" % label)

        wanted = {"transient_layers": [
                      "T / n_periods", "so far sum to", "before 0.999",
                      "fundamental pair", "rows of patterns",
                      "rows of coefficients"],
                  "signed_range": ["not -a to +a"],
                  "summary_blocks": ["layer_coverage"]}
        missed = {}
        for check_id, words in wanted.items():
            msgs = [f["message"] for f in findings(transient_bad, check_id)]
            absent = [w for w in words if not any(w in m for m in msgs)]
            if absent:
                missed[check_id] = (absent, msgs)
        loose = failed_checks(transient_bad)
        tight = failed_checks(transient_bad, strict=True)
        if missed:
            failures.append("transient fixture missed %s" % missed)
        elif loose & set(wanted):
            failures.append("transient findings should warn, not fail: %s"
                            % sorted(loose & set(wanted)))
        elif not set(wanted) <= tight:
            failures.append("transient findings should fail under --strict, "
                            "failed %s" % sorted(tight))
        else:
            print("PASS  period, cumulative, 0.999, fundamental bin, pattern "
                  "and coefficient rows, signed range and mesh.wall warn, "
                  "fail strict")

        bad_crlf = os.path.join(workspace, "capsule_transient_bad_crlf")
        build_transient(bad_crlf, bad=True, crlf=True)
        if failed_checks(bad_crlf, strict=True) != tight:
            failures.append("CRLF changes the transient findings: %s vs %s"
                            % (sorted(failed_checks(bad_crlf, strict=True)),
                               sorted(tight)))
        else:
            print("PASS  the same defects with CRLF line ends give the same "
                  "failures")

        if "declared_files" not in failed_checks(transient_old):
            failures.append("modal_summary.json in modes/ should fail "
                            "declared_files since SPEC 0.14")
        else:
            print("PASS  modes/ refuses modal_summary.json, the name before "
                  "0.14")

        # 12. What 0.15 adds.
        new_checks = {"plane_formation", "window_consistency", "candidates"}
        for root, label in ((v015_ok, "LF"), (v015_crlf, "CRLF")):
            got = failed_checks(root, strict=True)
            ran = {c.id for c in check_capsule.validate(root)
                   if c.status() != "SKIP"}
            if got:
                failures.append("a 0.15 capsule in order (%s) should pass "
                                "strict, failed %s: %s"
                                % (label, sorted(got),
                                   [findings(root, c) for c in got]))
            elif not (new_checks | {"signed_range"}) <= ran:
                failures.append("the 0.15 checks should run on it (%s), ran "
                                "%s" % (label, sorted(ran)))
            else:
                print("PASS  formation, windows_note, candidates, a replica "
                      "and 255 signed levels pass strict (%s)" % label)

        wanted = {"plane_formation": ["planes/plane_y0.csv", "samples.csv"],
                  "window_consistency": ["2 different spans"],
                  "candidates": ["carries a value", "without a note",
                                 "kept without published_as",
                                 "repeats the value", "has no such key",
                                 "status is 'maybe'"],
                  "signed_range": ["256 levels"],
                  "summary_blocks": ["the alias says replica 03"]}
        missed = {}
        for check_id, words in wanted.items():
            said = ["%s %s" % (f["path"], f["message"])
                    for f in findings(v015_bad, check_id)]
            absent = [w for w in words if not any(w in m for m in said)]
            if absent:
                missed[check_id] = (absent, said)
        loose = failed_checks(v015_bad)
        tight = failed_checks(v015_bad, strict=True)
        if missed:
            failures.append("0.15 fixture missed %s" % missed)
        elif loose:
            failures.append("0.15 findings should warn, not fail: %s"
                            % sorted(loose))
        elif tight != set(wanted):
            failures.append("0.15 findings should fail under --strict in "
                            "%s, failed %s" % (sorted(wanted), sorted(tight)))
        else:
            print("PASS  no formation, two spans without a note, candidates "
                  "out of form, a replica off its alias and 256 signed "
                  "levels warn, fail strict")

        if failed_checks(v015_bad_crlf, strict=True) != tight:
            failures.append("CRLF changes the 0.15 findings: %s vs %s"
                            % (sorted(failed_checks(v015_bad_crlf,
                                                    strict=True)),
                               sorted(tight)))
        else:
            print("PASS  the same 0.15 defects with CRLF line ends give the "
                  "same failures")

        for root, label in ((v015_before, "declares 0.14"),
                            (v015_silent, "declares no version")):
            got = failed_checks(root, strict=True)
            told = [f for check_id in wanted
                    for f in findings(root, check_id)]
            if got:
                failures.append("a capsule that %s is not held to 0.15, yet "
                                "failed %s" % (label, sorted(got)))
            elif len(told) < 10 or any(f["severity"] != check_capsule.INFO
                                       for f in told):
                failures.append("a capsule that %s should be told what 0.15 "
                                "asks, as information: %s" % (label, told))
            else:
                print("PASS  a capsule that %s is told what 0.15 asks and "
                      "fails nothing" % label)

        levels = [f for f in findings(signed_diff, "diff_manifest")
                  if "colorbar_levels" in f["message"]]
        refused = [f for f in findings(unsigned_diff, "diff_manifest")
                   if "not marked signed" in f["message"]]
        if levels:
            failures.append("a signed diff on 255 levels should pass: %s"
                            % levels)
        elif not refused or refused[0]["severity"] != check_capsule.ERROR:
            failures.append("255 levels without signed should be an error, "
                            "got %s" % findings(unsigned_diff,
                                                "diff_manifest"))
        else:
            print("PASS  a diff on 255 levels passes when marked signed, "
                  "fails when not")

        # 13. What 0.16 adds.
        for label in ("ok", "crlf"):
            got = failed_checks(v016[label], strict=True)
            ran = {c.id for c in check_capsule.validate(v016[label])
                   if c.status() != "SKIP"}
            if got:
                failures.append("a 0.16 capsule in order (%s) should pass "
                                "strict, failed %s: %s"
                                % (label, sorted(got),
                                   [findings(v016[label], c) for c in got]))
            elif not {"line_tables", "plane_formation"} <= ran:
                failures.append("line_tables and plane_formation should run "
                                "on it (%s), ran %s" % (label, sorted(ran)))
            else:
                print("PASS  a symmetry, a domain, its study and a line "
                      "pass strict (%s)" % label)

        wanted = {"summary_blocks": [
                      "modeled is 'third'", "symmetry without planes",
                      "symmetry without a note", "not_applicable lists cd",
                      "domain/x_D", "study is 'domain_space'",
                      "smallest first", "publishes no key of that name",
                      "one number per entry", "without delta"],
                  "line_tables": ["does not name the coordinates",
                                  "header omits"],
                  "plane_formation": ["lines/profile_wake.csv"]}
        missed = {}
        for check_id, words in wanted.items():
            said = ["%s %s" % (f["path"], f["message"])
                    for f in findings(v016_bad, check_id)]
            absent = [w for w in words if not any(w in m for m in said)]
            if absent:
                missed[check_id] = (absent, said)
        loose = failed_checks(v016_bad)
        tight = failed_checks(v016_bad, strict=True)
        if missed:
            failures.append("0.16 fixture missed %s" % missed)
        elif loose:
            failures.append("0.16 findings should warn, not fail: %s"
                            % sorted(loose))
        elif tight != set(wanted):
            failures.append("0.16 findings should fail under --strict in "
                            "%s, failed %s" % (sorted(wanted), sorted(tight)))
        elif failed_checks(v016["bad_crlf"], strict=True) != tight:
            failures.append("CRLF changes the 0.16 findings: %s"
                            % sorted(failed_checks(v016["bad_crlf"],
                                                   strict=True)))
        else:
            print("PASS  a symmetry, a domain, a study and a line out of "
                  "form warn, fail strict, the same with CRLF line ends")

        for label, said in (("before", "declares 0.15"),
                            ("silent", "declares no version")):
            got = failed_checks(v016[label], strict=True)
            told = [f for check_id in wanted
                    for f in findings(v016[label], check_id)]
            if got:
                failures.append("a capsule that %s is not held to 0.16, yet "
                                "failed %s" % (said, sorted(got)))
            elif len(told) < 13 or any(f["severity"] != check_capsule.INFO
                                       for f in told):
                failures.append("a capsule that %s should be told what 0.16 "
                                "asks, as information: %s" % (said, told))
            else:
                print("PASS  a capsule that %s is told what 0.16 asks and "
                      "fails nothing" % said)

        # 14. What 0.17 adds.
        for label in ("ok", "crlf"):
            got = failed_checks(v017[label], strict=True)
            said = findings(v017[label], "layers_recorded")
            if got or said:
                failures.append("a 0.17 capsule with its layers recorded "
                                "(%s) should pass strict in silence, failed "
                                "%s: %s" % (label, sorted(got),
                                            [findings(v017[label], c)
                                             for c in got] or said))
            elif status_of(v017[label], "layers_recorded") != "PASS":
                failures.append("layers_recorded should run on it (%s)"
                                % label)
            else:
                print("PASS  modes/ and snapshots/ recorded with hashes, "
                      "colorbars and their chain pass strict (%s)" % label)

        wanted = ["modes/card is None", "not in modes/files",
                  "is not the file's", "records no sha256 for "
                  "modes/modes_z0.csv", "has no [min, max] range",
                  "names no colormap", "lists modes/mode_03_u.png",
                  "records no colorbar for snapshots/",
                  "postprocess/chain/0 names no path",
                  "postprocess/chain/0 carries no sha256"]
        said = ["%s %s" % (f["path"], f["message"])
                for f in findings(v017_bad, "layers_recorded")]
        absent = [w for w in wanted if not any(w in m for m in said)]
        tight = failed_checks(v017_bad, strict=True)
        if absent:
            failures.append("0.17 fixture missed %s in %s" % (absent, said))
        elif failed_checks(v017_bad):
            failures.append("0.17 findings should warn, not fail: %s"
                            % sorted(failed_checks(v017_bad)))
        elif tight != {"layers_recorded"}:
            failures.append("layers out of the record should fail only "
                            "layers_recorded under --strict, failed %s"
                            % sorted(tight))
        elif failed_checks(v017["bad_crlf"], strict=True) != tight:
            failures.append("CRLF changes the 0.17 findings: %s"
                            % sorted(failed_checks(v017["bad_crlf"],
                                                   strict=True)))
        else:
            print("PASS  a file without entry, a wrong hash, an image "
                  "without colorbar and a tool without path or sha256 "
                  "warn, fail strict, the same with CRLF line ends")

        said = [f["message"] for f in findings(v017["bare"],
                                                "layers_recorded")]
        wanted = ["no 'modes' block", "no 'snapshots' block",
                  "postprocess/chain is missing"]
        absent = [w for w in wanted if not any(w in m for m in said)]
        if absent or status_of(v017["bare"], "layers_recorded",
                               strict=True) != "FAIL":
            failures.append("layers nobody recorded should fail strict "
                            "with %s, said %s" % (wanted, said))
        else:
            print("PASS  layer folders without their blocks and without "
                  "chain warn, fail strict")

        for label, said in (("before", "declares 0.16"),
                            ("silent", "declares no version")):
            got = failed_checks(v017[label], strict=True)
            told = findings(v017[label], "layers_recorded")
            if got:
                failures.append("a capsule that %s is not held to 0.17, yet "
                                "failed %s" % (said, sorted(got)))
            elif len(told) < 10 or any(f["severity"] != check_capsule.INFO
                                       for f in told):
                failures.append("a capsule that %s should be told what 0.17 "
                                "asks, as information: %s" % (said, told))
            else:
                print("PASS  a capsule that %s is told what 0.17 asks and "
                      "fails nothing" % said)

        quiet = {label: pair_findings(tables[label])
                 for label in ("ok", "two_meshes", "image", "unsaid")}
        if any(quiet.values()):
            failures.append("a pair on tables in order, a pair on the image "
                            "and a pair without source should pass: %s"
                            % quiet)
        else:
            print("PASS  a pair measured on tables passes with its tables, "
                  "window, areas and fraction; a pair without source is "
                  "read as measured on the image")

        wanted = ["sha256/variant_table is not a sha256",
                  "area_source is 'guessed'", "window/x is [1.5, -0.5]",
                  "area_evaluated is 0", "area_unmatched is None",
                  "changed_area_fraction is 1.4",
                  "remap_floor is missing and mesh_identical is false"]
        told = pair_findings(tables["bad"])
        said = [f["message"] for f in told]
        absent = [w for w in wanted if not any(w in m for m in said)]
        if absent:
            failures.append("table fixture missed %s in %s" % (absent, said))
        elif any(f["severity"] != check_capsule.WARN for f in told) \
                or status_of(tables["bad"], "diff_manifest",
                             strict=True) != "FAIL":
            failures.append("a table block out of form should warn and "
                            "fail strict, got %s" % told)
        else:
            print("PASS  a table pair without a hash, a window, its areas, "
                  "its fraction or the floor of the remap warns, fails "
                  "strict")

        told = pair_findings(tables["before"])
        if len(told) < 7 or any(f["severity"] != check_capsule.INFO
                                for f in told):
            failures.append("a 0.16 capsule should be told what 0.17 asks "
                            "of a table pair, as information: %s" % told)
        else:
            print("PASS  a capsule that declares 0.16 is told what 0.17 "
                  "asks of a table pair and fails nothing")

        wanted = {"raster": "source is 'raster'",
                  "both": "carries a table block and its source is 'image'",
                  "blockless": "carries no table block"}
        missed = {label: pair_findings(tables[label])
                  for label, words in wanted.items()
                  if [f["severity"] for f in pair_findings(tables[label])
                      if words in f["message"]] != [check_capsule.WARN]}
        if missed:
            failures.append("a source outside table and image, a table "
                            "under source image and source table without "
                            "its block should fail strict: %s" % missed)
        else:
            print("PASS  a source outside table and image, a table block "
                  "under source image and source table without its block "
                  "warn, fail strict")

        # 15. What 0.19 adds.
        for label in ("ok", "crlf"):
            got = v019_results(v019[label])
            wrong = {k: (c.status(True), c.findings) for k, c in got.items()
                     if c.status(True) != "PASS" or c.findings}
            if wrong:
                failures.append("a 0.19 capsule in order (%s) should pass "
                                "the three new checks: %s" % (label, wrong))
            else:
                print("PASS  a 0.19 capsule in order passes period_drift, "
                      "point_values and image_layout strict (%s)" % label)
        wanted = {"period_drift": ["rel_change is", "carries drift_over_se",
                                   "drift_over_mean is", "pass is False"],
                  "point_values": ["how the values were taken",
                                   "sampling is 'nearest'",
                                   "mass_imbalance is 0.5"],
                  "image_layout": ["the corners are #ffffff",
                                   "no background as #rrggbb"]}
        said = {}
        for label in ("bad", "bad_crlf"):
            got = v019_results(v019[label])
            said[label] = {k: sorted("%s %s" % (f["path"], f["message"])
                                     for f in c.findings)
                           for k, c in got.items()}
            missed = {k: [w for w in words
                          if not any(w in m for m in said[label][k])]
                      for k, words in wanted.items()}
            missed = {k: v for k, v in missed.items() if v}
            states = {k: (c.status(), c.status(True)) for k, c in got.items()}
            if missed:
                failures.append("0.19 fixture (%s) missed %s in %s"
                                % (label, missed, said[label]))
            elif any(s != ("WARN", "FAIL") for s in states.values()):
                failures.append("0.19 findings (%s) should warn and fail "
                                "strict: %s" % (label, states))
        if said.get("bad") and said.get("bad") == said.get("bad_crlf") \
                and not any("0.19 fixture" in f or "0.19 findings" in f
                            for f in failures):
            print("PASS  a drift, a point value and a background out of "
                  "form warn, fail strict, the same with CRLF line ends")
        elif said.get("bad") != said.get("bad_crlf"):
            failures.append("CRLF changes the 0.19 findings")
        for label, words in (("before", "declares 0.18"),
                             ("silent", "declares no version")):
            got = v019_results(v019[label])
            told = [f for c in got.values() for f in c.findings]
            if any(c.status(True) == "FAIL" for c in got.values()) \
                    or len(told) < 9 \
                    or any(f["severity"] != check_capsule.INFO for f in told):
                failures.append("a capsule that %s should be told what "
                                "0.19 asks, as information: %s"
                                % (words, told))
            else:
                print("PASS  a capsule that %s is told what 0.19 asks and "
                      "fails nothing" % words)

        # 16. What 0.20 adds.
        for label in ("ok", "crlf"):
            got = v020_results(v020[label])
            wrong = {k: (c.status(True), c.findings) for k, c in got.items()
                     if c.status(True) != "PASS" or c.findings}
            if wrong:
                failures.append("a 0.20 capsule in order (%s) should pass "
                                "the three new checks: %s" % (label, wrong))
            else:
                print("PASS  a 0.20 capsule in order passes card_source, "
                      "published_card and time_step strict (%s)" % label)
        wanted = {"card_source": ["without card.proposed_by",
                                  "without card.inputs"],
                  "published_card": ["card.corrections is not a list",
                                     "are not signed"],
                  "time_step": ["tU_over_L is -1",
                                "without courant_definition",
                                "is above courant_max"]}
        said020 = {}
        for label in ("bad", "bad_crlf"):
            got = v020_results(v020[label])
            said020[label] = {k: sorted(f["message"] for f in c.findings)
                              for k, c in got.items()}
            missed = {k: [w for w in words
                          if not any(w in m for m in said020[label][k])]
                      for k, words in wanted.items()}
            missed = {k: v for k, v in missed.items() if v}
            states = {k: (c.status(), c.status(True)) for k, c in got.items()}
            if missed:
                failures.append("0.20 fixture (%s) missed %s in %s"
                                % (label, missed, said020[label]))
            elif any(s != ("WARN", "FAIL") for s in states.values()):
                failures.append("0.20 findings (%s) should warn and fail "
                                "strict: %s" % (label, states))
        if said020.get("bad") != said020.get("bad_crlf"):
            failures.append("CRLF changes the 0.20 findings")
        elif not any("0.20 fixture" in f or "0.20 findings" in f
                     for f in failures):
            print("PASS  an unsigned proposed card and a time step out of "
                  "form warn, fail strict, the same with CRLF line ends")
        got = v020_results(v020["before"])
        told = [f for c in got.values() for f in c.findings]
        if any(c.status(True) == "FAIL" for c in got.values()) \
                or len(told) < 7 \
                or any(f["severity"] != check_capsule.INFO for f in told):
            failures.append("a capsule that declares 0.19 should be told "
                            "what 0.20 asks, as information: %s" % told)
        else:
            print("PASS  a capsule that declares 0.19 is told what 0.20 "
                  "asks and fails nothing")

        # 17. What 0.21 adds.
        for label in ("ok", "crlf"):
            got = v021_results(v021[label])
            wrong = {k: (c.status(True), c.findings) for k, c in got.items()
                     if c.status(True) != "PASS" or c.findings}
            if wrong:
                failures.append("a 0.21 capsule in order (%s) should pass "
                                "mode_wavelength: %s" % (label, wrong))
            else:
                print("PASS  a 0.21 capsule in order passes mode_wavelength "
                      "strict (%s)" % label)
        wanted = {"bad": ["wavelength/component is",
                          "wavelength/nodes is 'tabulated'",
                          "wavelength/amplitude_fraction is 1.5"],
                  "bad_crlf": ["wavelength/component is",
                               "wavelength/nodes is 'tabulated'",
                               "wavelength/amplitude_fraction is 1.5"],
                  "absent": ["modes.json without wavelength"],
                  "suffix": ["wavelength/component is 'v_over_U', not a "
                             "column suffix"]}
        said021 = {}
        for label, words in wanted.items():
            check = v021_results(v021[label])["mode_wavelength"]
            said021[label] = sorted(f["message"] for f in check.findings)
            missed = [w for w in words
                      if not any(w in m for m in said021[label])]
            if missed:
                failures.append("0.21 fixture (%s) missed %s in %s"
                                % (label, missed, said021[label]))
            elif (check.status(), check.status(True)) != ("WARN", "FAIL"):
                failures.append("0.21 findings (%s) should warn and fail "
                                "strict: %s" % (label, check.status(True)))
        if said021.get("bad") != said021.get("bad_crlf"):
            failures.append("CRLF changes the 0.21 findings")
        elif not any("0.21 fixture" in f or "0.21 findings" in f
                     for f in failures):
            print("PASS  a wavelength missing or out of form warns, fails "
                  "strict, the same with CRLF line ends")
        check = v021_results(v021["before"])["mode_wavelength"]
        told = check.findings
        if check.status(True) == "FAIL" or not told \
                or any(f["severity"] != check_capsule.INFO for f in told):
            failures.append("a capsule that declares 0.20 should be told "
                            "what 0.21 asks, as information: %s" % told)
        else:
            print("PASS  a capsule that declares 0.20 is told what 0.21 "
                  "asks and fails nothing")

        # 18. What 0.22 adds.
        for label in ("ok", "crlf"):
            got = v022_results(v022[label])
            wrong = {k: (c.status(True), c.findings) for k, c in got.items()
                     if c.status(True) != "PASS" or c.findings}
            if wrong:
                failures.append("a 0.22 capsule in order (%s) should pass "
                                "convergence_residuals: %s" % (label, wrong))
            else:
                print("PASS  a 0.22 capsule in order passes "
                      "convergence_residuals strict (%s)" % label)
        wanted = {"bad": ["residuals without residual_basis",
                          "convergence/residuals/continuity is 8e-07",
                          "convergence/residuals/x_momentum/value is 'small'",
                          "no residual carries its tolerance"],
                  "short": ["convergence is the block of before 0.4"],
                  "free": ["convergence/criterion is 'solver convergence"]}
        wanted["bad_crlf"] = wanted["bad"]
        said022 = {}
        missed022 = False
        for label, words in wanted.items():
            check = v022_results(v022[label])["convergence_residuals"]
            said022[label] = sorted(f["message"] for f in check.findings)
            missed = [w for w in words
                      if not any(w in m for m in said022[label])]
            if missed:
                missed022 = True
                failures.append("0.22 fixture (%s) missed %s in %s"
                                % (label, missed, said022[label]))
            elif (check.status(), check.status(True)) != ("WARN", "FAIL"):
                missed022 = True
                failures.append("0.22 findings (%s) should warn and fail "
                                "strict: %s" % (label, check.status(True)))
        if said022.get("bad") != said022.get("bad_crlf"):
            failures.append("CRLF changes the 0.22 findings")
        elif not missed022:
            print("PASS  a 0.22 convergence block out of form warns, fails "
                  "strict, the same with CRLF line ends")
        check = v022_results(v022["before"])["convergence_residuals"]
        told = check.findings
        if check.status(True) == "FAIL" or not told \
                or any(f["severity"] != check_capsule.INFO for f in told):
            failures.append("a capsule that declares 0.21 should be told "
                            "what 0.22 asks, as information: %s" % told)
        else:
            print("PASS  a capsule that declares 0.21 is told what 0.22 "
                  "asks and fails nothing")
        # 4.8 and 3.5: what the manifest says about the capsule's files.
        clean = os.path.join(EXAMPLES, "capsule_cube_re0300_acu")
        said = [f["message"] for f in findings(integ_bad, "manifest_integrity")]
        if status_of(clean, "manifest_integrity", True) != "PASS":
            failures.append("a sealed example should pass manifest_integrity")
        elif not (any("is not the sha256 of planes/plane_y0.csv" in m for m in said)
                  and any("tokens/total" in m for m in said)):
            failures.append("a changed plane and a wrong token total should "
                            "both be reported: %s" % said)
        else:
            print("PASS  a plane changed after sealing and a token total off "
                  "by one fail manifest_integrity; the sealed example passes")

        # RFC 8259: NaN is not a JSON number.
        said = [f["message"] for f in findings(nan_bad, "json_parses")]
        if status_of(clean, "json_parses", True) != "PASS" \
                or not any("NaN is not a JSON number" in m for m in said):
            failures.append("NaN in summary.json should fail json_parses: %s" % said)
        else:
            print("PASS  NaN in summary.json fails json_parses")

        # 4.2.4: discretization is never absent, held from 0.23 on.
        def disc(root):
            return [f for f in findings(root, "summary_blocks")
                    if "has no discretization" in f["message"]]
        d23, d22 = disc(disc_023), disc(disc_022)
        if [f["severity"] for f in d23] != [check_capsule.WARN] or d22:
            failures.append("a missing discretization should warn at 0.23 "
                            "and say nothing at 0.22: %s / %s" % (d23, d22))
        else:
            print("PASS  a missing discretization warns where 0.23 is "
                  "declared and is not raised before")

        # 4.2 and 4.8 since 0.23: summary.json declares the version, the
        # manifest repeats it, and a capsule that declares 0.23 has one.
        split = [f["message"] for f in findings(ver_split, "manifest_integrity")]
        bare = [f["message"] for f in findings(ver_bare, "manifest_integrity")]
        if not any("the two agree" in m for m in split) \
                or not any("no manifest.json" in m for m in bare) \
                or check_capsule.built_to(ver_split) != (0, 23):
            failures.append("two versions that differ, and 0.23 without a "
                            "manifest, should fail manifest_integrity: %s / %s"
                            % (split, bare))
        else:
            print("PASS  summary.json declares the version: two that differ, "
                  "or 0.23 without a manifest, fail manifest_integrity")

        # 4.2 since 0.23: a manifest that declares 0.23 asks summary.json for
        # the key too.
        quiet = [f for f in findings(ver_quiet, "manifest_integrity")
                 if "does not declare spec_version" in f["message"]]
        if [f["severity"] for f in quiet] != [check_capsule.WARN]:
            failures.append("a manifest at 0.23 with no spec_version in "
                            "summary.json should warn: %s" % quiet)
        else:
            print("PASS  a manifest at 0.23 and a summary.json without "
                  "spec_version warn in manifest_integrity")

        # 4.2 since 0.23: profile is a non-empty list, fluids the one known.
        def said(root):
            return [f for f in findings(root, "summary_blocks")
                    if "profile" in f["message"]]
        if said(prof_ok) or [f["severity"] for f in said(prof_bad)] \
                != [check_capsule.ERROR] \
                or [f["severity"] for f in said(prof_new)] != [check_capsule.WARN]:
            failures.append("profile: [fluids] passes, a bare string fails, "
                            "an unknown profile at 0.23 warns: %s / %s / %s"
                            % (said(prof_ok), said(prof_bad), said(prof_new)))
        else:
            print("PASS  profile [fluids] passes, a bare string fails, and "
                  "an unknown profile at 0.23 warns")

        # 4.2.3 since 0.24: a run solved by iterations writes convergence.
        def conv(root):
            return [f["severity"] for f in findings(root, "convergence_residuals")
                    if "no convergence block" in f["message"]]
        if conv(conv_024) != [check_capsule.WARN] \
                or check_capsule.WARN in conv(conv_023) \
                or status_of(conv_time, "convergence_residuals", False) != "SKIP":
            failures.append("a run by iterations without convergence should "
                            "warn at 0.24 only, a time-accurate one skip: "
                            "%s / %s / %s" % (conv(conv_024), conv(conv_023),
                            status_of(conv_time, "convergence_residuals", False)))
        else:
            print("PASS  a run by iterations without convergence warns at "
                  "0.24, not at 0.23; a time-accurate run is skipped")

        # 4.2: a courant_definition that begins UNRESOLVED is none.
        got = v020_results(v020["unresolved"])["time_step"]
        if [f["severity"] for f in got.findings] != [check_capsule.WARN] \
                or "begins UNRESOLVED" not in got.findings[0]["message"]:
            failures.append("a courant_definition that begins UNRESOLVED "
                            "should warn in time_step: %s" % got.findings)
        else:
            print("PASS  a courant_definition that begins UNRESOLVED warns "
                  "in time_step")

        # 3.6 since 0.27: what the manifest says about how the values were
        # formed is what summary.json holds.
        def formed(root):
            return [(f["severity"], f["message"])
                    for f in findings(root, "formation_agrees")]
        words = ("iterations 101 to 300, 200 of them",
                 "says instantaneous and gives no iteration",
                 "names converged")
        bad = formed(form_bad)
        old = formed(form_026)
        span = formed(form_time)
        if formed(form_ok) \
                or status_of(form_ok, "formation_agrees", True) != "PASS":
            failures.append("a manifest that says what summary.json holds "
                            "should pass formation_agrees: %s"
                            % formed(form_ok))
        elif [s for s, _ in bad] != [check_capsule.WARN] * 3 \
                or [w for w in words if not any(w in m for _, m in bad)]:
            failures.append("a manifest with the formation of another run "
                            "should warn three times at 0.27: %s" % bad)
        elif [s for s, _ in old] != [check_capsule.INFO] * 3 \
                or status_of(form_026, "formation_agrees", True) != "PASS":
            failures.append("the same manifest at 0.26 should be told, as "
                            "information: %s" % old)
        elif [s for s, _ in span] != [check_capsule.WARN] \
                or "tU 100 to 300" not in span[0][1]:
            failures.append("a span of time that is no span of summary.json "
                            "should warn at 0.27: %s" % span)
        elif formed(form_not):
            failures.append("a regime that says not stationary should not "
                            "name stationary: %s" % formed(form_not))
        else:
            print("PASS  formation_agrees: the formation of another run "
                  "warns at 0.27 and is information at 0.26; a span of "
                  "time that summary.json does not hold warns; a state "
                  "after not is not named")

        # 4.2 since 0.28: the Reynolds number is reference.re, a positive
        # number, in the profile fluids; mesh.wall/edge_layers is one of
        # three words where it is there, and nothing is said where it is not.
        def edited(name, version, change):
            root = os.path.join(workspace, name)

            def both(doc):
                change(doc)
                doc["spec_version"] = version
            build_from_example(root, "capsule_cube_re0300_acu",
                               lambda r: edit_summary(r, both))
            return root

        def said(root, check_id, word):
            return [f["severity"] for f in findings(root, check_id)
                    if word in f["message"]]

        def re_is(value):
            return lambda doc: doc["reference"].update({"re": value})

        def layers_are(word):
            def change(doc):
                doc["reference"]["re"] = 300
                doc["mesh"]["wall"] = {"layers": 8, "layer_coverage": 1.0,
                                       "first_layer_D": 0.01}
                if word is not None:
                    doc["mesh"]["wall"]["edge_layers"] = word
            return change
        warn, info = [check_capsule.WARN], [check_capsule.INFO]
        got = [said(edited("capsule_re_%d" % i, version, change),
                    "reference_block", word)
               for i, (version, change, word) in enumerate((
                   ("0.28", re_is(300), "re"),
                   ("0.28", lambda doc: None, "no re in reference"),
                   ("0.28", re_is("300"), "reference/re is"),
                   ("0.28", re_is(0), "reference/re is"),
                   ("0.27", lambda doc: None, "no re in reference"),
                   ("0.28", lambda doc: doc.update(
                       {"profile": ["thermal"]}), "no re in reference")))]
        if [g for i, g in enumerate(got) if i] != [warn, warn, warn, info, []] \
                or [s for s in got[0] if s != check_capsule.INFO]:
            failures.append("reference.re: absent, text and zero should warn "
                            "at 0.28, absent be information at 0.27, and "
                            "nothing be said outside fluids: %s" % got)
        else:
            print("PASS  reference.re: absent, text or zero warns at 0.28, "
                  "absent is information at 0.27, another profile is not "
                  "asked")
        got = [said(edited("capsule_edge_%d" % i, "0.28", layers_are(word)),
                    "summary_blocks", "edge_layers")
               for i, word in enumerate(("wrapped", "cut", "mixed", None,
                                         "folded"))]
        if got != [[], [], [], [], warn]:
            failures.append("mesh.wall/edge_layers: three words pass, none "
                            "passes, another warns: %s" % got)
        else:
            print("PASS  mesh.wall/edge_layers: wrapped, cut, mixed or none "
                  "passes, another word warns")

        # 0.28: instants, expected values, the spectrum in space, the energy
        # block, numerics and cost, on a box with no body read at an instant.
        new = ("instants", "expected_values", "spectra", "energy_block",
               "numerics_cost")
        ok, bad, old = by_id(box_ok), by_id(box_bad), by_id(box_027)

        def kinds(checks, name):
            return {f["severity"] for f in checks[name].findings}
        said = [f["message"] for f in by_id(box_end)["formation_agrees"]
                .findings]
        if [c for c in new + ("time_step",) if ok[c].findings] \
                or [c for c in new if ok[c].status(True) != "PASS"]:
            failures.append("a box that says what 0.28 asks should pass: %s"
                            % {c: ok[c].findings for c in new
                               + ("time_step",) if ok[c].findings})
        elif [c for c in new + ("time_step",)
              if check_capsule.WARN not in kinds(bad, c)]:
            failures.append("a box that breaks what 0.28 asks should warn "
                            "in each of its checks: %s"
                            % {c: bad[c].findings for c in new})
        elif "transient run without time_step" not in " ".join(
                f["message"] for f in bad["time_step"].findings):
            failures.append("a transient run without signals/ and without "
                            "time_step should be told: %s"
                            % bad["time_step"].findings)
        elif [c for c in new if kinds(old, c) != {check_capsule.INFO}]:
            failures.append("the same box at 0.27 should be told, as "
                            "information: %s"
                            % {c: old[c].findings for c in new})
        elif by_id(box_design)["convergence_residuals"].findings:
            failures.append("a run that says when it ended may leave "
                            "convergence out: %s" % by_id(box_design)[
                                "convergence_residuals"].findings)
        elif not [m for m in said if "says tU 7" in m]:
            failures.append("a field said to be read at tU 7 in a run that "
                            "ends at 9 should warn: %s" % said)
        else:
            print("PASS  0.28: a box read at an instant passes its five "
                  "checks; each warns when broken and is information at "
                  "0.27; a transient run without signals/ is asked for "
                  "time_step; a run that says when it ended may leave "
                  "convergence out; an instant given as a time is checked")

        # 4.2.3 since 0.29: the gate formed again from its own block.
        def gate(name, change=None, declared="0.29"):
            root = build_gate(os.path.join(workspace, name), change, declared)
            return only(root, check_capsule.check_window_gate)

        def of(name, **values):
            return lambda block: block["quantities"][name].update(values)

        def no_count(block):
            del block["quantities"]["cd"]["n_cycles_gate"]

        def unsettled(reason, **passes):
            def change(block):
                block["status"] = "no_steady_state"
                block["stop_reason"] = reason
                for name, value in passes.items():
                    block["quantities"][name]["pass"] = value
            return change
        reached = "Reached 5000 iterations; "
        broken = (
            (no_count, "without n_cycles_gate"),
            (of("cd", n_cycles_gate=28), "drift_over_se is"),
            (lambda b: b["quantities"]["cd"].update(
                drift_over_se=-b["quantities"]["cd"]["drift_over_se"]),
             "drift_over_se is"),
            (of("cd", n_cycles_gate=29), "above n_cycles_last"),
            (of("cy", n_cycles_gate=0), "not a count of cycles"),
            (of("cp_base", sd_log_ratio_over_tol=0.9), "sd_log_ratio_over_tol is"),
            (lambda b: b.update(windows_closed=3), "windows_closed is 3"),
            (of("cl", **{"pass": False}), "status is stationary and cl"),
            (lambda b: b.update(status="not_stationary"), "every entry"),
            (lambda b: b.update(solver_regime_mismatch=False),
             "is fixed_point_against_regime_expected"),
            (lambda b: b.update(
                fixed_point_against_regime_expected=True),
             "fixed_point_against_regime_expected is True"),
            (unsettled(reached + "cl failed the stationarity gate in windows "
                       "1000-3000 and 3000-5000 (n = 4 cycles < 10)."),
             "says that cl failed"),
            (unsettled(reached + "cd passed the stationarity gate in windows "
                       "1000-3000 and 3000-5000 but its signal is not flat "
                       "(sd = 1, n = 27 cycles).", cd=False),
             "says that cd passed"),
            (unsettled(reached + "cl failed the stationarity gate in windows "
                       "1000-3000 and 3000-5000 (n = 4 cycles < 10).",
                       cl=False, cy=False), "does not name it"))
        good = gate("capsule_gate_ok")
        wrong = [word for i, (change, word) in enumerate(broken)
                 if not any(s == check_capsule.WARN and word in m for s, m
                            in gate("capsule_gate_%d" % i, change))]
        old = gate("capsule_gate_old", no_count, "0.28")
        if good or wrong \
                or {s for s, _ in old} != {check_capsule.INFO}:
            failures.append("window_gate: the count of the gate gives both "
                            "ratios; these should warn and did not: %s; "
                            "clean %s; at 0.28 %s" % (wrong, good, old))
        else:
            print("PASS  window_gate: 27 cycles give the ratios of the cube "
                  "at Re 600 and 28 do not; %d ways to break the block warn; "
                  "at 0.28 it is information" % len(broken))

        # 4.3 since 0.29: the nodes returned are the rows.
        def rows(name, old, new, declared):
            def change(root):
                declare(declared)(root)
                path = os.path.join(root, "planes", "plane_x1.csv")
                with open(path, encoding="utf-8", newline="") as fh:
                    text = fh.read()
                with open(path, "w", encoding="utf-8", newline="") as fh:
                    fh.write(text.replace(old, new, 1))
            root = os.path.join(workspace, name)
            build_from_example(root, "capsule_cube_re0300_acu", change)
            return [s for s, _ in only(root, check_capsule.check_plane_rows)]
        got = [rows("capsule_rows_0", "169 of 169", "169 of 169", "0.29"),
               rows("capsule_rows_1", "169 of 169", "161 of 169", "0.29"),
               rows("capsule_rows_2", "169 of 169", "169 of 161", "0.29"),
               rows("capsule_rows_3", "169 of 169", "161 of 169", "0.28")]
        if got != [[], [check_capsule.WARN], [check_capsule.WARN],
                   [check_capsule.INFO]]:
            failures.append("plane_rows: 169 rows pass, 161 in the header "
                            "warns at 0.29 only: %s" % got)
        else:
            print("PASS  plane_rows: a header that says eight nodes fewer "
                  "than the table holds warns at 0.29, information at 0.28")

        # 3.3 since 0.30: every image with a colorbar names its field.
        def bars(name, example, declared, change=None):
            root = os.path.join(workspace, name)
            build_from_example(root, example,
                               edit_manifest(change, declared))
            return only(root, check_capsule.check_colorbar_field)

        def plane(value):
            def change(manifest):
                manifest["planes"][0]["png"]["recipe"]["field"] = value
            return change

        def view(value, recipe=None):
            def change(manifest):
                entry = manifest["views"][0]
                for holder, name in ((entry, value),
                                     (entry["recipe"], recipe)):
                    if name is None:
                        holder.pop("field", None)
                    else:
                        holder["field"] = name
            return change
        acu = "capsule_cube_re0300_acu"
        other = "vorticity_L_over_U"
        cases = [(None, []),                       # as published
                 (plane("u/U"), ["no column"]),
                 (plane(other), ["no column"]),    # a key, not of its table
                 (view("CP", "CP"), ["the name of the column"]),
                 (view(other, other), []),         # a field with no table
                 (view("cp", other), ["two fields"]),
                 (view(None, "cp"), []),           # one entry is enough
                 (view(None, None), ["no field"])]
        got = []
        for i, (change, words) in enumerate(cases):
            found = bars("capsule_bar_%d" % i, acu, "0.30", change)
            got.append([s for s, _ in found] == [check_capsule.WARN]
                       * len(words) and all(word in m for word, (_, m)
                                            in zip(words, found)))
        old = [s for s, _ in bars("capsule_bar_old", acu, "0.29",
                                  plane("u/U"))]
        naca = bars("capsule_bar_naca", "capsule_naca0012_aoa5_xtr", "0.30")
        keys = [m for s, m in naca if s == check_capsule.WARN]
        if not all(got) or old != [check_capsule.INFO] or len(keys) != 1 \
                or "'Pressure Coefficient', not a key" not in keys[0]:
            failures.append("colorbar_field: of eight manifests of the "
                            "AcuSolve cube these gave their verdict: %s; "
                            "u/U at 0.29: %s; the NACA with no table: %s"
                            % (got, old, naca))
        else:
            print("PASS  colorbar_field: a column of the table beside the "
                  "image, a key with no table, and one entry of two pass; "
                  "u/U, a key of another table, CP for cp, two fields and "
                  "no field warn at 0.30; u/U is information at 0.29; "
                  "Pressure Coefficient is not a key")

        # 4.10 since 0.29: form is an error at any declared version.
        def audit(name, change=None, touch=None, declared=None):
            root = build_audited(os.path.join(workspace, name), change,
                                 declared)
            if touch is not None:
                touch(root)
            return only(root, check_capsule.check_disclosure), root

        def clear(doc):
            doc["findings"][1]["resolution"] = "removed"
            doc.update(cleared=True, cleared_by="owner of the case",
                       cleared_on="2026-12-27")

        def cleared_but(**values):
            def change(doc):
                clear(doc)
                doc.update(values)
            return change

        def finding(**values):
            return lambda doc: doc["findings"][0].update(values)

        def artifact(rel, **values):
            def change(doc):
                next(a for a in doc["artifacts"]
                     if a["file"] == rel).update(values)
            return change

        def append_line(root):
            with open(os.path.join(root, "setup.txt"), "a",
                      encoding="utf-8", newline="") as fh:
                fh.write("one line more\n")
        broken = (
            (lambda d: d.update(capsule="cube"), None, "the capsule is"),
            (lambda d: d.update(cleared_for="friends"), None, "cleared_for"),
            (lambda d: d.update(cleared="yes"), None, "not true or false"),
            (lambda d: d["artifacts"].pop(0), None, "does not list it"),
            (lambda d: d["artifacts"].append(dict(d["artifacts"][0])), None,
             "twice"),
            (lambda d: d["artifacts"].append(
                {"file": "views/none.png", "exposes": {}}), None,
             "does not hold"),
            (None, append_line, "not the file that was audited"),
            (artifact("setup.txt", sha256=None), None, "no sha256"),
            (artifact("manifest.json", sha256="0" * 64), None,
             "gives manifest.json a sha256"),
            (artifact("setup.txt", exposes={"cost": "stated"}), None,
             "exposes 'cost'"),
            (artifact("setup.txt", exposes={"method": "guessed"}), None,
             "not stated or inferable"),
            (finding(kind="shape"), None, "kind is"),
            (finding(what=" "), None, "what was found"),
            (finding(resolution="ignored"), None, "resolution is"),
            (finding(reason=""), None, "without a reason"),
            (finding(resolution="withheld"), None, "withholds"),
            (finding(file="views/none.png"), None, "names views/none.png"),
            (finding(file="nolayer/"), None, "names nolayer/"),
            (finding(file="planes/", resolution="withheld"), None,
             "withholds planes/"),
            (lambda d: d.update(cleared=True, cleared_by="owner",
                                cleared_on="2026-12-27"), None, "1 finding open"),
            (cleared_but(cleared_by=""), None, "without cleared_by"),
            (cleared_but(cleared_on="27.12.2026"), None, "cleared_on is"))
        good, root = audit("capsule_audit_ok")
        done, _ = audit("capsule_audit_done", clear)
        layer, _ = audit("capsule_audit_layer",
                         lambda d: d["findings"][1].update(file="planes/"))
        wrong = [word for i, (change, touch, word) in enumerate(broken)
                 if not any(s == check_capsule.ERROR and word in m for s, m
                            in audit("capsule_audit_%d" % i, change,
                                     touch)[0])]
        if good or done or layer or wrong \
                or status_of(root, "declared_files") != "PASS":
            failures.append("disclosure: an open audit, a cleared one and "
                            "a finding on a layer pass; these should fail "
                            "and did not: %s; open %s; cleared %s; layer %s"
                            % (wrong, good, done, layer))
        else:
            print("PASS  disclosure: an open audit, a cleared one and a "
                  "finding on a layer pass, and %d ways to break the file "
                  "fail" % len(broken))

        # 4.2.1, 3.3 and 4.8 since 0.29.
        def told(name, check, word, declared, summary=None, manifest=None,
                 touch=None):
            def change(root):
                declare(declared)(root)
                if summary is not None:
                    edit_summary(root, summary)
                if manifest is not None:
                    path = os.path.join(root, "manifest.json")
                    with open(path, encoding="utf-8") as fh:
                        doc = json.load(fh)
                    manifest(doc)
                    with open(path, "w", encoding="utf-8",
                              newline="\n") as fh:
                        json.dump(doc, fh, indent=2)
                if touch is not None:
                    touch(root)
            root = os.path.join(workspace, name)
            build_from_example(root, "capsule_cube_re0300_acu", change)
            return [s for s, m in only(root, check) if word in m]

        def solved(**more):
            return lambda doc: doc.update(
                numerics=dict({"space_order": 2, "limiter": "none"}, **more))
        cited = {"url": "https://example.org/r", "commit": "0" * 40,
                 "path": "case/build.card.json", "sha256": "0" * 64}
        short = {k: v for k, v in cited.items() if k != "commit"}

        def stamp(root):
            folder = os.path.join(root, "views")
            add_time_chunk(os.path.join(folder, sorted(
                n for n in os.listdir(folder) if n.endswith(".png"))[0]))
        single = lambda doc: doc["adapter"].update(precision="single")
        warn, info = [check_capsule.WARN], [check_capsule.INFO]
        environment = check_capsule.check_environment
        png = check_capsule.check_png_metadata
        integrity = check_capsule.check_manifest_integrity
        asked = (
            (environment, "numerics", "0.28", dict(summary=solved()), []),
            (environment, "numerics", "0.27", dict(summary=solved()), warn),
            (environment, "numerics", "0.29",
             dict(summary=solved(precision="double")), warn),
            (environment, "adapter/precision", "0.29", {}, []),
            (environment, "adapter/precision", "0.29",
             dict(manifest=single), warn),
            (environment, "adapter/precision", "0.28",
             dict(manifest=single), info),
            (png, "tIME", "0.29", {}, []),
            (png, "tIME", "0.29", dict(touch=stamp), warn),
            (png, "tIME", "0.28", dict(touch=stamp), info),
            (integrity, "case", "0.29", dict(
                manifest=lambda d: d.update(
                    case={"build_card": cited, "builder": cited})), []),
            (integrity, "case/builder without commit", "0.29",
             dict(manifest=lambda d: d.update(case={"builder": short})), warn),
            (integrity, "neither", "0.29",
             dict(manifest=lambda d: d.update(case={})), warn))
        wrong = [(i, got) for i, got in enumerate(
            told("capsule_told_%d" % i, check, word, declared, **how)
            for i, (check, word, declared, how, _) in enumerate(asked))
            if got != asked[i][4]]
        if wrong:
            failures.append("numerics, the precision of the manifest, tIME "
                            "and case: %s" % wrong)
        else:
            print("PASS  numerics is asked for at 0.28 and is a leftover "
                  "before it or with a precision; the manifest's precision "
                  "is that of environment; a tIME chunk and a case without "
                  "its fields warn")

        # 4.4 since 0.23: n_eff is the one the weight column gives.
        good = [f for f in findings(neff_ok, "plane_formation")
                if "n_eff" in f["message"]]
        bad = [f for f in findings(neff_bad, "plane_formation")
               if "n_eff" in f["message"]]
        if good or [f["severity"] for f in bad] != [check_capsule.ERROR]:
            failures.append("n_eff 43 should pass and n_eff 50 fail on the "
                            "jet: %s / %s" % (good, bad))
        else:
            print("PASS  samples.csv: n_eff 43 matches the jet's weights, "
                  "n_eff 50 fails")
    finally:
        shutil.rmtree(workspace, ignore_errors=True)

    if failures:
        for line in failures:
            print("FAIL  %s" % line)
        return 1
    print("\nself test OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
