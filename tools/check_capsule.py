#!/usr/bin/env python3
"""check_capsule.py: validate a Simulation Capsule against the SPEC.

A Simulation Capsule is a self-contained, token-budgeted distillation of a
simulation case, designed to be consumed by a language model. This script
turns the parts of the SPEC that can be checked mechanically into a program.

Standard library only. No Pillow, no third party packages: a validator that
needs an install is a validator nobody runs.

Usage:
    python check_capsule.py capsule_naca0012_aoa5
    python check_capsule.py examples/*/            # several at once
    python check_capsule.py capsule_x --strict     # warnings count as failures
    python check_capsule.py capsule_x --json       # machine readable report

Exit codes:
    0  every check passed (warnings allowed unless --strict)
    1  at least one check failed
    2  usage error, or a path that is not a directory

Reporting model: findings are grouped into checks. A capsule fails in as many
places as it has failing checks, not as many as it has findings. Three orphan
plane files are one broken pairing, not three.

Every check cites the SPEC section it enforces. A check with nothing to cite
is a check to remove.
"""

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import setup_v2  # noqa: E402

SPEC_VERSION = "0.30"
TOOL_VERSION = "1.31"

ERROR = "ERROR"
WARN = "WARN"
INFO = "INFO"

# Files allowed at the capsule root, mapped to the part that introduces them.
ROOT_FILES = {
    "setup.txt": "T1",
    "summary.json": "T2",
    "samples.csv": "T4",
    "features.json": "T5",
    "manifest.json": "T7",
    "disclosure.json": "T10",
    "diff.json": "T6",
}

# Subdirectories allowed, and the filename patterns allowed inside each.
# Only the file type is policed here, because this check answers one question:
# does this file belong in a capsule at all. Naming and pairing inside
# planes/ belong to the plane_pairs check, so a badly named plane fails in
# one place and not in two.
SUBDIRS = {
    "planes": [r"^.+\.(csv|png)$"],
    # SPEC 4.3.1 since 0.16: a line is a table with no image. The stem is
    # policed by the line_tables check, as plane_pairs does for planes/.
    "lines": [r"^.+\.csv$"],
    "views": [r"^[a-z0-9_]+\.png$"],
    # diff/ holds the published difference images and nothing else. The
    # manifest that describes them is diff.json at the root, per SPEC 4.7,
    # so the pattern here is as strict as the one for views/.
    "diff": [r"^[a-z0-9_]+\.png$"],
    # SPEC 4.9.1 since 0.11: the phase average, the spectrum and their
    # machine readable twin, nothing else.
    "signals": [r"^(phase_average|spectrum)\.csv$", r"^signals\.json$"],
    # SPEC 4.9.2 since 0.14: the decomposition's summary, its coefficients,
    # its patterns at a station of planes/ and one picture per pair.
    "modes": [r"^modes\.json$", r"^coefficients\.csv$",
              r"^modes_[A-Za-z0-9_]+\.csv$",
              r"^mode_\d{2,}_[A-Za-z0-9_]+\.png$"],
    # SPEC 4.9.3 since 0.14: snapshot_<field>_p<ff>.png, ff in hundredths.
    "snapshots": [r"^snapshot_[A-Za-z0-9_]+_p\d{2}\.png$"],
    # SPEC 4.9.4 since 0.28: the energy spectrum at an instant of a run in
    # a periodic box, energy_<token>.csv, and nothing else.
    "spectra": [r"^energy_t\d+(p\d+)?\.csv$"],
}

TEXT_SUFFIXES = {".json", ".txt", ".csv", ".java", ".md"}

# Forbidden punctuation: em dash, en dash, minus sign. These break expression
# parsers downstream and are a series wide rule for published material.
FORBIDDEN_CHARS = {
    "\u2014": "em dash",
    "\u2013": "en dash",
    "\u2212": "minus sign",
}

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_LONG_SIDE = 1024

# Keys that name a reference quantity. SPEC 3.1 asks that every one of them
# carries its unit as a suffix and lives in the reference block.
REFERENCE_ROOTS = ("length", "velocity", "density", "viscosity", "pressure",
                   "temperature", "time", "chord", "side", "diameter", "span",
                   "area", "frequency")

# The one container SPEC 3.1 names. The others were seen in capsules
# published before v0.2 and are reported as legacy locations.
REFERENCE_BLOCK = "reference"
LEGACY_CONTAINERS = ("references", "reference_quantities",
                     "nondimensionalization", "nondimensionalisation",
                     "scales")

# A key that says it is a ratio, a group or a coefficient is nondimensional by
# name and is never a reference quantity, however it starts. Without this,
# velocity_ratio reads as a velocity scale and the validator invents a defect.
NONDIM_MARKERS = ("ratio", "number", "coefficient", "coeff", "fraction",
                  "exponent", "index", "nondim", "_over_", "count",
                  "reynolds", "mach", "strouhal", "normalized", "normalised",
                  "rel_error", "relative", "imbalance", "residual", "percent")

# Unit suffix grammar, SPEC 3.1: SI symbol in lowercase, joined with
# underscores, _per_ for division, trailing digit for a power.
# length_scale_D_m, u_inf_m_per_s, rho_kg_per_m3, mu_pa_s.
# Matched on the key as written: width_W is a width named W, not watts.
_UNIT = r"(?:m|mm|s|kg|pa|k|n|j|w|hz)\d?"
UNIT_SUFFIX = re.compile(r"(?:_%s)+(?:_per(?:_%s)+)?$" % (_UNIT, _UNIT))

# Inside reference a unit suffix is not checked against the dimension of its
# root: reference is where dimensional keys are allowed, and velocity_m_s and
# velocity_m_per_s both pass. Removed in 1.5; 1.4.1 warned on the first.

# A unit written in its SI capitals. Only the symbols that cannot be a name:
# a single capital such as W or N is how a width or a count is named.
UPPERCASE_UNIT = re.compile(r"_(Pa|kPa|MPa|Hz|kHz)(?=_|\d|$)")

# An angle is already dimensionless. _deg and _rad declare the convention,
# not a dimension, and may appear anywhere in the capsule.
ANGLE_SUFFIX = re.compile(r"_(deg|rad)$")

# Keys that mark the pre v0.2 object form {value, unit_flag}.
LEGACY_UNIT_KEYS = ("unit", "units", "unit_flag", "dimensional", "flag")

# SPEC 4.2.1. The root block that says which build produced the numbers.
ENVIRONMENT_BLOCK = "environment"
ENVIRONMENT_KEYS = ("solver", "version", "build", "platform", "precision")
PRECISIONS = ("single", "double", "mixed")

# SPEC 4.2.2 and 4.2.3. A run judged by window statistics publishes each
# scalar with its window. The value, then four companions.
CONVERGENCE_STATUSES = ("converged", "stationary", "not_stationary",
                        "no_steady_state")
STATISTICS = ("iteration_mean", "window_min", "window_max",
              "window_min_max", "instantaneous", "time_mean", "time_rms",
              "phase_mean")
EXTREME_STATISTICS = ("window_min", "window_max", "window_min_max")
QUINTET_SUFFIXES = ("_sd", "_window_iterations", "_n_windows", "_statistic")
# SPEC 4.2.2 since 0.8: a span over physical time replaces the iteration
# count, so a windowed value carries one of these two.
WINDOW_SUFFIXES = ("_window_iterations", "_window_tU_over_L")
WINDOWED_BLOCKS = ("forces", "pressure", "wake", "mass")
UNCERTAINTY_SOURCES = ("measured", "declared")
DISCRETIZATION_STATUSES = ("converged", "reduced_order", "above_order",
                           "nominal", "not_asymptotic")
# SPEC 4.2.4 since 0.10: behaviour and status are separate statements, and an
# oscillation is judged by whether it shrinks, not by an order.
OSCILLATORY_STATUSES = ("converged", "nominal", "not_asymptotic")
# The statuses that lean on the band, so a monotone quantity in one of them
# needs space.order_band.
BANDED_STATUSES = ("converged", "reduced_order", "above_order")
# SPEC 4.2 since 0.10: a split coefficient closes to within this fraction.
SPLIT_TOLERANCE = 0.001
# SPEC 4.9 since 0.14. Published numbers are rounded, so a sum or a ratio
# that should hold exactly holds to within this fraction.
TRANSIENT_TOLERANCE = 0.001
# SPEC 4.9.2: the table of modes runs until the cumulative fraction of the
# energy reaches this.
MODES_CUMULATIVE = 0.999
# SPEC 4.2 since 0.14: what mesh.wall carries, besides first_layer_<L>.
MESH_WALL_KEYS = ("layers", "layer_coverage")

# SPEC 4.2 since 0.28: what the layers do at the sharp edges of the body.
EDGE_LAYERS = ("wrapped", "cut", "mixed")
# SPEC 3.3 since 0.14: a signed range is symmetric about zero to within this
# fraction of its half width.
SIGNED_TOLERANCE = 1e-6

# SPEC 4.8 since 0.15: manifest.json says which version of the SPEC the
# capsule was built to, and what 0.15 or a later version adds counts only
# from that version on. Below it, or with no version declared, the finding
# is reported as information: a published capsule is never patched to meet
# a rule that arrived after it.
SINCE_0_15 = (0, 15)
SINCE_0_16 = (0, 16)
SINCE_0_17 = (0, 17)
SINCE_0_19 = (0, 19)
SINCE_0_20 = (0, 20)
SINCE_0_21 = (0, 21)
SINCE_0_22 = (0, 22)
SINCE_0_23 = (0, 23)
SINCE_0_24 = (0, 24)
SINCE_0_27 = (0, 27)
SINCE_0_28 = (0, 28)
SINCE_0_29 = (0, 29)
SINCE_0_30 = (0, 30)
# 4.2: the profiles this validator knows; a capsule without the key is
# read as ["fluids"].
PROFILES = ("fluids",)
# SPEC 3.6 since 0.19: how a table of a field took its values at the nodes.
POINT_SAMPLING = ("values of the cell holding each node",
                  "values interpolated to the nodes",
                  "values at the solver's nodes")
# SPEC 3.6 and 4.2 since 0.19: how a value was taken at one point.
SAMPLINGS = ("cell", "interpolated", "node")
# SPEC 4.2 since 0.19: mass_imbalance rebuilt from the two flows beside it
# holds to this much over the inflow, plus this fraction of its own size.
MASS_FLOOR = 1e-6
MASS_FRACTION = 0.01
# SPEC 3.3 since 0.19: a background is written as #rrggbb.
HEX_COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")
SPEC_VERSION_FORM = re.compile(r"^(\d+)\.(\d+)$")
# SPEC 4.2 since 0.15: a candidate was dropped or it sustained a scalar.
CANDIDATE_STATUSES = ("discarded", "kept")
# SPEC 2.1 since 0.15: a replica carries _rep<nn> after every other suffix.
REPLICA_SUFFIX = re.compile(r"_rep(\d+)$")
# SPEC 3.6: a table of a field names a statistic of 4.2.2 and then its
# instant or its span, 'instantaneous at iteration 15000' or 'time_mean and
# time_rms over tU/D 100 to 300', inside one segment of its header.
FORMATION = re.compile(r"\b(?:%s)\b[^|]*?\b(?:at|over)\b"
                       % "|".join(STATISTICS))
# Two spans are the same span when they agree to this fraction.
SPAN_TOLERANCE = 1e-9
# SPEC 4.2 since 0.16: which part of a symmetric body was computed.
SYMMETRY_PARTS = ("half", "quarter")
# SPEC 4.2.4 since 0.16: what was studied, in the order space, time,
# domain, joined by underscores.
STUDIES = ("none", "space", "time", "space_time", "domain", "space_domain",
           "time_domain", "space_time_domain")
# SPEC 4.3.1 since 0.16: the stem of a line names every coordinate held
# constant, in the order x, y, z, each written by the number rules of 2.1:
# line_x2, line_x0p5_ym1.
_COORDINATE = r"m?\d+(?:p\d+)?"
LINE_STEM = re.compile(r"^line(?:_x%s)?(?:_y%s)?(?:_z%s)?$"
                       % (_COORDINATE, _COORDINATE, _COORDINATE))
# SPEC 4.2 since 0.16: an extent of the domain along an axis, x_L or y_D.
DOMAIN_EXTENT = re.compile(r"^[xyz]_[A-Za-z]+$")

# Extensions SPEC 3.4 defines. An extension is additive: what it adds is
# checked only when summary.json declares it.
KNOWN_EXTENSIONS = {"diff": "SPEC 4.7"}

# SPEC 4.7. The grayscale renders the measurement runs on are the
# instrument, not the result, and stay outside the capsule.
INSTRUMENT_DIR = "diffsrc"

# Top level keys diff.json carries. The schema below them is case driven in
# the same way summary.json is, so only the frame is fixed here.
DIFF_REQUIRED_KEYS = ("schema_version", "base", "variant", "difference",
                      "view_contract", "pipeline", "pairs", "scalar_deltas",
                      "known_differences")

# The base is declared by alias, repository, commit and path, and carries a
# pointer to the as-published copy it was measured against.
DIFF_BASE_KEYS = ("repo", "commit", "path", "frozen_copy_path")

# A commit is named by its SHA. SPEC 0.4 asks for all 40 characters: a short
# form unique today stops being unique as the history grows. Seven to 39
# still reads as a SHA and warns; anything else is not a commit.
COMMIT_SHA = re.compile(r"^[0-9a-f]{7,40}$")
FULL_SHA_LENGTH = 40

# SPEC 4.7: the chain is view, grayscale frame, diff, and every link carries
# its sha256 in the pair that uses it.
SOURCE_HASH_KEYS = ("base_view", "variant_view")
INSTRUMENT_HASH_KEYS = ("base_frame", "variant_frame")
SHA256 = re.compile(r"^[0-9a-f]{64}$")

# SPEC 4.7: a pixel distance is a field distance only when the render is
# quantized to the levels the PNG carries. Since 0.15 a signed field is
# measured on 255, so that zero keeps a level of its own (SPEC 3.3).
COLORBAR_LEVELS = 256
SIGNED_LEVELS = 255
MEASURED_COLORMAP = "grayscale"

# The comparison sign is not cosmetic: '>' cuts at the next level up and
# roughly halves the reported fraction.
THRESHOLD_COMPARISONS = (">=", ">")

# SPEC 4.7 since 0.17: a pair says whether its number comes from the tables
# behind the views or from the image, and a table pair declares its tables.
PAIR_SOURCES = ("table", "image")
AREA_SOURCES = ("exported", "estimated")
TABLE_NAME_KEYS = ("base_table", "variant_table")
SHA256_HEX = re.compile(r"^[0-9a-f]{64}$")

# SPEC 4.8 since 0.17: the layer folders the manifest records file by file.
LAYER_DIRS = ("modes", "snapshots")

# Below this a base value is practically zero and a relative delta computed
# against it reports the divisor, not the difference.
PRACTICALLY_ZERO = 1e-9

# How a key announces that it holds a relative quantity, and how the entry it
# is measured against announces itself.
RELATIVE_MARKERS = ("relative", "_rel", "percent", "pct", "_frac")
BASE_VALUE_KEYS = ("base", "base_value", "value_base", "reference")


class Check:
    """One named check. Holds its findings and resolves to a single status."""

    def __init__(self, check_id, title, spec_ref):
        self.id = check_id
        self.title = title
        self.spec_ref = spec_ref
        self.findings = []
        self.skipped = False
        self.skip_reason = ""
        # Set when a rule newer than the capsule is reported, not counted.
        self.later = False

    def add(self, severity, message, path=""):
        self.findings.append({"severity": severity, "message": message,
                              "path": path})

    def error(self, message, path=""):
        self.add(ERROR, message, path)

    def warn(self, message, path=""):
        self.add(WARN, message, path)

    def info(self, message, path=""):
        self.add(INFO, message, path)

    def skip(self, reason):
        self.skipped = True
        self.skip_reason = reason

    def status(self, strict=False):
        if self.skipped:
            return "SKIP"
        severities = [f["severity"] for f in self.findings]
        if ERROR in severities:
            return "FAIL"
        if WARN in severities:
            return "FAIL" if strict else "WARN"
        return "PASS"


# ---------------------------------------------------------------------------
# Low level readers
# ---------------------------------------------------------------------------

def read_png_chunks(path):
    """Return (width, height, chunk_types) or raise ValueError."""
    with open(path, "rb") as handle:
        data = handle.read()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("not a PNG file (signature missing)")
    offset = len(PNG_SIGNATURE)
    width = height = None
    chunk_types = []
    while offset + 8 <= len(data):
        length = int.from_bytes(data[offset:offset + 4], "big")
        ctype = data[offset + 4:offset + 8].decode("ascii", "replace")
        chunk_types.append(ctype)
        body = data[offset + 8:offset + 8 + length]
        if ctype == "IHDR" and len(body) >= 8:
            width = int.from_bytes(body[0:4], "big")
            height = int.from_bytes(body[4:8], "big")
        if ctype == "IEND":
            break
        offset += 12 + length
    if width is None:
        raise ValueError("IHDR chunk not found")
    return width, height, chunk_types


def decode_png_rows(path):
    """Return (width, height, rows), each row a list of RGB tuples.

    Standard library only, so the validator still needs no install. Covers
    what a renderer writes: 8 or 16 bit gray, RGB, palette, gray with alpha
    and RGBA, not interlaced. Alpha is dropped and 16 bit samples keep their
    high byte, which is what a reader converting to RGB would see. Anything
    else raises ValueError.
    """
    with open(path, "rb") as handle:
        data = handle.read()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("not a PNG file (signature missing)")
    offset = len(PNG_SIGNATURE)
    header = None
    palette = None
    idat = []
    while offset + 8 <= len(data):
        length = int.from_bytes(data[offset:offset + 4], "big")
        ctype = data[offset + 4:offset + 8]
        body = data[offset + 8:offset + 8 + length]
        if ctype == b"IHDR":
            header = body
        elif ctype == b"PLTE":
            palette = [tuple(body[i:i + 3]) for i in range(0, len(body), 3)]
        elif ctype == b"IDAT":
            idat.append(body)
        elif ctype == b"IEND":
            break
        offset += 12 + length
    if header is None or len(header) < 13:
        raise ValueError("IHDR chunk not found")
    width = int.from_bytes(header[0:4], "big")
    height = int.from_bytes(header[4:8], "big")
    depth, ctype, interlace = header[8], header[9], header[12]
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if channels is None or interlace or depth not in (8, 16) \
            or (ctype == 3 and (depth != 8 or palette is None)):
        raise ValueError("color type %d at %d bit%s is not decoded here"
                         % (ctype, depth, ", interlaced" if interlace else ""))
    raw = zlib.decompress(b"".join(idat))
    bpp = channels * depth // 8
    stride = width * bpp
    rows = []
    prev = bytearray(stride)
    pos = 0
    for _ in range(height):
        kind = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + stride])
        pos += 1 + stride
        if kind == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif kind == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif kind == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif kind == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 255
        elif kind != 0:
            raise ValueError("unknown PNG filter type %d" % kind)
        prev = line
        step = depth // 8
        samples = line[::step] if step > 1 else line
        if ctype == 0:
            row = [(g, g, g) for g in samples]
        elif ctype == 4:
            row = [(g, g, g) for g in samples[0::2]]
        elif ctype == 3:
            row = [palette[i] if i < len(palette) else (0, 0, 0)
                   for i in samples]
        else:
            row = list(zip(samples[0::channels], samples[1::channels],
                           samples[2::channels]))
        rows.append(row)
    return width, height, rows


def read_text(path):
    """Return (text, had_bom) or raise ValueError on a decode failure."""
    with open(path, "rb") as handle:
        raw = handle.read()
    had_bom = raw.startswith(b"\xef\xbb\xbf")
    if had_bom:
        raw = raw[3:]
    try:
        return raw.decode("utf-8"), had_bom
    except UnicodeDecodeError as exc:
        raise ValueError("not valid UTF-8: %s" % exc)


def walk_capsule(root):
    """Return a list of paths relative to the capsule root, files only."""
    entries = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            entries.append(os.path.relpath(full, root))
    return entries


def iter_leaves(node, trail=()):
    """Yield (trail, key, value) for every scalar leaf of a parsed JSON tree."""
    if isinstance(node, dict):
        for key, value in node.items():
            if isinstance(value, (dict, list)):
                yield from iter_leaves(value, trail + (key,))
            else:
                yield trail, key, value
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from iter_leaves(value, trail + (str(index),))


def iter_nodes(node, trail=()):
    """Yield (trail, key, value) for every key of a parsed JSON tree,
    including the ones whose value is a dict or a list."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield trail, key, value
            yield from iter_nodes(value, trail + (key,))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from iter_nodes(value, trail + (str(index),))


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

def check_root(root, entries):
    check = Check("root", "Capsule root is a directory named capsule_<alias>",
                  "SPEC 2")
    name = os.path.basename(os.path.normpath(root))
    if not name.startswith("capsule_"):
        check.error("directory name does not start with 'capsule_'", name)
    elif name == "capsule_":
        check.error("alias is empty", name)
    if not entries:
        check.error("capsule is empty", name)
    return check


def check_declared_files(root, entries):
    check = Check("declared_files",
                  "Every file is an artifact the SPEC defines", "SPEC 2")
    for rel in entries:
        parts = rel.replace("\\", "/").split("/")
        if INSTRUMENT_DIR in parts:
            continue  # owned by no_instrument_dir, reported in one place
        if len(parts) == 1:
            if parts[0] not in ROOT_FILES:
                check.error("file not declared by the SPEC at capsule root",
                            rel)
            continue
        if len(parts) > 2:
            check.error("nesting deeper than one subdirectory", rel)
            continue
        folder, filename = parts
        patterns = SUBDIRS.get(folder)
        if patterns is None:
            check.error("subdirectory not declared by the SPEC", rel)
            continue
        if not any(re.match(p, filename) for p in patterns):
            check.error("filename does not match the pattern for %s/" % folder,
                        rel)
    return check


def check_required_files(root, entries):
    check = Check("required_files",
                  "The minimum capsule is present: setup.txt and "
                  "summary.json (manifest.json, from 0.23, in "
                  "manifest_integrity)", "SPEC 2")
    names = {e.replace("\\", "/").split("/")[0] for e in entries}
    if "summary.json" not in names:
        check.error("summary.json is missing: the capsule has no anchor")
    if "setup.txt" not in names:
        check.error("setup.txt is missing: the capsule cannot be audited "
                    "against what the solver was told")
    return check


def check_not_empty(root, entries):
    check = Check("not_empty", "No zero byte artifacts", "SPEC 2")
    for rel in entries:
        if os.path.getsize(os.path.join(root, rel)) == 0:
            check.error("file is empty", rel)
    return check


def check_json_parses(root, entries):
    check = Check("json_parses", "Every JSON artifact parses",
                  "SPEC 4.2, 4.5")
    targets = [e for e in entries if e.lower().endswith(".json")]
    if not targets:
        check.skip("no JSON artifacts")
        return check
    for rel in targets:
        path = os.path.join(root, rel)
        try:
            text, had_bom = read_text(path)
        except ValueError as exc:
            check.error(str(exc), rel)
            continue
        if had_bom:
            check.warn("byte order mark present: strict parsers reject it",
                       rel)
        try:
            json.loads(text, parse_constant=_reject_constant)
        except json.JSONDecodeError as exc:
            check.error("invalid JSON at line %d column %d: %s"
                        % (exc.lineno, exc.colno, exc.msg), rel)
        except ValueError as exc:
            check.error("%s is not a JSON number: a value that is not known "
                        "is written null and the reason is said beside it"
                        % exc, rel)
    return check


def _reject_constant(name):
    """NaN, Infinity and -Infinity are not JSON (RFC 8259). Python's parser
    accepts them unless told otherwise, and a strict reader then fails on a
    capsule this validator passed."""
    raise ValueError(name)


# Top-level folders of a capsule: a manifest path under one of them names a
# file that must be in the capsule.
CAPSULE_FOLDERS = ("planes", "lines", "views", "modes", "snapshots",
                   "signals", "spectra", "diff", "diffsrc")
COMMIT_FORM = re.compile(r"^[0-9a-f]{7,40}$")


def _data_rows(text):
    """Rows of a CSV after its comment header and its column line."""
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
    return max(len(lines) - 1, 0)


def check_manifest_integrity(root, entries):
    check = Check("manifest_integrity", "What the manifest records about the "
                  "capsule's own files is true", "SPEC 3.5, 4.8")
    names = {e.replace("\\", "/") for e in entries}
    in_summary, in_manifest = declared_versions(root)
    if "manifest.json" not in names:
        # 4.8 since 0.23: the version a capsule declares asks for the record.
        if in_summary is not None and in_summary >= SINCE_0_23:
            check.error("summary.json declares SPEC %d.%d and the capsule has "
                        "no manifest.json, which 4.8 asks for from 0.23 on"
                        % in_summary, "summary.json")
            return check
        check.skip("no manifest.json")
        return check
    rel = "manifest.json"
    manifest = load_json(root, rel)
    if not isinstance(manifest, dict):
        check.skip("manifest.json does not parse: json_parses reports it")
        return check
    if None not in (in_summary, in_manifest) and in_summary != in_manifest:
        check.error("summary.json declares SPEC %d.%d and manifest.json %d.%d: "
                    "the two agree (4.2, 4.8)" % (in_summary + in_manifest), rel)
    # New in 0.23: a capsule built to an earlier version is told, not failed.
    flag = since(check, root, SINCE_0_23)
    if in_summary is None and in_manifest is not None \
            and in_manifest >= SINCE_0_23:
        flag("summary.json does not declare spec_version, which 4.2 asks "
             "for from 0.23 on", "summary.json")

    def inside(path):
        return (isinstance(path, str) and path in names
                and not path.startswith(("/", "../")) and "/../" not in path)

    def walk(node, where):
        if isinstance(node, list):
            for i, item in enumerate(node):
                walk(item, "%s[%d]" % (where, i))
            return
        if not isinstance(node, dict):
            return
        for key, value in node.items():
            if key.startswith("sha256") and isinstance(value, str) \
                    and not SHA256_HEX.match(value):
                flag("%s/%s is not a sha256: 64 lowercase hex digits"
                            % (where, key), rel)
            if key == "commit" and isinstance(value, str) \
                    and not COMMIT_FORM.match(value):
                flag("%s/commit is not a git commit" % where, rel)
        for file_key, hash_key in (("file", "sha256"), ("raw_file", "sha256_raw")):
            path = node.get(file_key)
            if not isinstance(path, str):
                continue
            if inside(path):
                recorded = node.get(hash_key)
                if isinstance(recorded, str) and SHA256_HEX.match(recorded) \
                        and not hash_matches(os.path.join(root, *path.split("/")),
                                             recorded):
                    flag("%s: %s %s is not the sha256 of %s; the file "
                         "changed after the manifest sealed it"
                         % (where, hash_key, recorded[:12], path), rel)
                if file_key == "file" and isinstance(node.get("rows_written"), int) \
                        and path.lower().endswith(".csv"):
                    try:
                        text, _ = read_text(os.path.join(root, *path.split("/")))
                    except (ValueError, OSError):
                        text = None
                    if text is not None and _data_rows(text) != node["rows_written"]:
                        flag("%s: rows_written is %d and %s holds %d rows"
                                    % (where, node["rows_written"], path,
                                       _data_rows(text)), rel)
            elif file_key == "file" and "/" in path \
                    and path.split("/")[0] in CAPSULE_FOLDERS:
                # raw_file names the table before masking, kept outside.
                flag("%s names %s, which the capsule does not hold"
                            % (where, path), rel)
        for key, value in node.items():
            walk(value, "%s/%s" % (where, key) if where else key)

    walk(manifest, "")

    case = manifest.get("case")
    if "case" in manifest:
        # 4.8 since 0.29: what the case was built from. The form of commit
        # and sha256 is read above with every other.
        late = since(check, root, SINCE_0_29)
        cited = [k for k in ("build_card", "builder")
                 if isinstance(case, dict) and k in case]
        if not cited:
            late("case cites neither build_card nor builder", rel)
        for key in cited:
            entry = case[key] if isinstance(case[key], dict) else {}
            missing = [f for f in ("url", "commit", "path", "sha256")
                       if not (isinstance(entry.get(f), str)
                               and entry[f].strip())]
            if missing:
                late("case/%s without %s" % (key, ", ".join(missing)), rel)

    tokens = manifest.get("tokens")
    if isinstance(tokens, dict) and isinstance(tokens.get("files"), dict):
        files = tokens["files"]
        counts = [v for v in files.values()]
        if all(isinstance(v, int) and not isinstance(v, bool) for v in counts) \
                and tokens.get("total") != sum(counts):
            flag("tokens/total is %r and the files add up to %d"
                        % (tokens.get("total"), sum(counts)), rel)
        for path in files:
            if path not in names:
                flag("tokens/files counts %s, which the capsule does "
                            "not hold" % path, rel)
        for path in sorted(names):
            if path not in files:
                flag("%s is in the capsule and tokens/files does not "
                            "count it: the budget of 3.5 is measured on every "
                            "file" % path, rel)
    return check


def check_plane_pairs(root, entries):
    check = Check("plane_pairs",
                  "Each plane ships as a CSV and PNG sharing one root",
                  "SPEC 4.3")
    members = [e.replace("\\", "/") for e in entries
               if e.replace("\\", "/").startswith("planes/")]
    if not members:
        check.skip("no planes/ directory")
        return check
    csv_roots, png_roots = {}, {}
    for rel in members:
        filename = rel.split("/", 1)[1]
        stem, _, ext = filename.rpartition(".")
        if ext.lower() == "csv":
            csv_roots[stem] = rel
        elif ext.lower() == "png":
            png_roots[stem] = rel
        else:
            check.error("planes/ holds a file that is neither CSV nor PNG",
                        rel)
            continue
        if not stem.startswith("plane_"):
            check.error("plane artifact is not named plane_<id>", rel)
    for stem, rel in sorted(csv_roots.items()):
        if stem not in png_roots:
            check.error("CSV has no PNG with the same root: the pair is "
                        "what ties the machine layer to the vision layer",
                        rel)
    for stem, rel in sorted(png_roots.items()):
        if stem not in csv_roots:
            check.error("PNG has no CSV with the same root", rel)
    return check


def check_png_geometry(root, entries):
    check = Check("png_geometry", "Every PNG is 1024 px on the long side",
                  "SPEC 3.3")
    targets = [e for e in entries if e.lower().endswith(".png")]
    if not targets:
        check.skip("no PNG artifacts")
        return check
    for rel in targets:
        try:
            width, height, _ = read_png_chunks(os.path.join(root, rel))
        except (ValueError, OSError) as exc:
            check.error(str(exc), rel)
            continue
        if max(width, height) != PNG_LONG_SIDE:
            check.error("long side is %d px, the contract says %d: images "
                        "of different size cannot be subtracted"
                        % (max(width, height), PNG_LONG_SIDE), rel)
    return check


def check_png_metadata(root, entries):
    check = Check("png_metadata", "No metadata rides along inside a PNG",
                  "SPEC 3.3")
    targets = [e for e in entries if e.lower().endswith(".png")]
    if not targets:
        check.skip("no PNG artifacts")
        return check
    for rel in targets:
        try:
            _, _, chunk_types = read_png_chunks(os.path.join(root, rel))
        except (ValueError, OSError):
            continue
        if "eXIf" in chunk_types:
            check.error("EXIF chunk present: strip it before the capsule "
                        "leaves the building", rel)
        carriers = [c for c in chunk_types if c in ("tEXt", "iTXt", "zTXt")]
        if carriers:
            check.error("text chunk %s present: it can carry a machine path "
                        "or a user name, and costs nothing to strip"
                        % ", ".join(sorted(set(carriers))), rel)
        if "tIME" in chunk_types:
            since(check, root, SINCE_0_29)(
                "tIME chunk present: it carries the date the image was "
                "written, and costs nothing to strip", rel)
    return check


# A stretch of a row with no background pixel, at least this fraction of
# the width, is where a field would be drawn. A rendered field shows many
# colors along such a stretch; a frame, a title band or a black colorbar
# shows one or two. Calibrated on examples/: views carry 57 colors or more
# on their richest stretch, a blank render carries 1.
FIELD_RUN_FRACTION = 10
FIELD_MIN_COLORS = 8


def field_colors(rows, width):
    """Return (colors, longest): distinct colors on the richest long
    stretch without background, and the longest such stretch in pixels."""
    sample = {}
    for row in rows[::4]:
        for pixel in row[::4]:
            sample[pixel] = sample.get(pixel, 0) + 1
    background = max(sample, key=sample.get)
    floor = width // FIELD_RUN_FRACTION
    best = longest = 0
    for row in rows:
        seen, n = set(), 0
        for pixel in row + [background]:
            if pixel == background:
                longest = max(longest, n)
                if n >= floor:
                    best = max(best, len(seen))
                seen, n = set(), 0
            else:
                seen.add(pixel)
                n += 1
    return best, longest


def declared_levels(root):
    """Map each view in manifest.json to the colorbar levels it declares."""
    manifest = load_json(root, "manifest.json")
    levels = {}
    views = manifest.get("views") if isinstance(manifest, dict) else None
    for view in views if isinstance(views, list) else []:
        if not isinstance(view, dict) or not isinstance(view.get("file"), str):
            continue
        for bar in (view.get("colorbar"),
                    (view.get("recipe") or {}).get("colorbar")
                    if isinstance(view.get("recipe"), dict) else None):
            value = bar.get("levels") if isinstance(bar, dict) else None
            if isinstance(value, int) and not isinstance(value, bool) \
                    and value > 0:
                levels[view["file"].replace("\\", "/")] = value
                break
    return levels


def check_view_field(root, entries):
    check = Check("view_field", "Every view shows a field", "SPEC 4.6")
    targets = [e for e in entries if e.lower().endswith(".png")
               and e.replace("\\", "/").startswith("views/")]
    if not targets:
        check.skip("no views/")
        return check
    levels = declared_levels(root)
    for rel in targets:
        try:
            width, _, rows = decode_png_rows(os.path.join(root, rel))
        except (ValueError, OSError, zlib.error) as exc:
            check.warn("cannot decode the pixels: %s" % exc, rel)
            continue
        colors, longest = field_colors(rows, width)
        needed = min(FIELD_MIN_COLORS,
                     levels.get(rel.replace("\\", "/"), FIELD_MIN_COLORS))
        stem = os.path.splitext(os.path.basename(rel))[0]
        if longest < width // FIELD_RUN_FRACTION:
            if not stem.endswith("_diff"):
                check.warn("no stretch without background reaches a tenth "
                           "of the width: a render saturated in one color "
                           "reads as background; only a view named *_diff "
                           "may be this empty", rel)
        elif colors < needed:
            check.warn("no field drawn: the richest stretch without "
                       "background holds %d color(s), a field needs %d; "
                       "the render came out blank" % (colors, needed), rel)
    return check

def check_csv_header(root, entries):
    check = Check("csv_header", "Every plane CSV opens with a header that "
                  "closes its world", "SPEC 4.3")
    targets = [e for e in entries
               if e.replace("\\", "/").startswith("planes/")
               and e.lower().endswith(".csv")]
    if not targets:
        check.skip("no plane CSV artifacts")
        return check
    for rel in targets:
        try:
            text, _ = read_text(os.path.join(root, rel))
        except (ValueError, OSError) as exc:
            check.error(str(exc), rel)
            continue
        first = text.splitlines()[0] if text.splitlines() else ""
        if not first.startswith("#"):
            check.error("first line is not a comment header", rel)
            continue
        if "nondimensional" not in first.lower():
            check.error("header does not declare the values nondimensional",
                        rel)
        segments = [s.strip() for s in first.lstrip("#").split("|")]
        missing = []
        if not any(re.search(r"grid\s", s) for s in segments):
            missing.append("grid")
        if not any("spacing" in s for s in segments):
            missing.append("spacing")
        if not any(re.search(r"\d+\s+of\s+\d+\s+nodes", s) for s in segments):
            missing.append("nodes returned of nodes requested")
        if not any("%" in s for s in segments):
            missing.append("field precision")
        if missing:
            check.warn("header omits %s" % ", ".join(missing), rel)
    return check


def is_nondimensional_name(key):
    """True when the key declares itself a group, a ratio or a coefficient."""
    lowered = key.lower()
    return any(marker in lowered for marker in NONDIM_MARKERS)


def is_reference_root(key):
    lowered = key.lower()
    return (lowered.startswith(REFERENCE_ROOTS)
            and not is_nondimensional_name(lowered))


def is_legacy_object(value):
    """True for the pre v0.2 form {value, unit_flag}: a value key next to a
    unit key. A block that merely lists its units is not one."""
    if not isinstance(value, dict):
        return False
    keys = {k.lower() for k in value}
    return "value" in keys and bool(keys & set(LEGACY_UNIT_KEYS))


def find_reference_block(node, trail=()):
    """Return a list of (path, convention) for reference quantities found."""
    hits = []
    if isinstance(node, dict):
        for key, value in node.items():
            lowered = key.lower()
            here = trail + (key,)
            if lowered == REFERENCE_BLOCK and isinstance(value, dict):
                hits.append(("/".join(here), "reference block"))
            elif lowered in LEGACY_CONTAINERS and isinstance(value, dict):
                hits.append(("/".join(here), "legacy container"))
            elif is_reference_root(lowered):
                if is_legacy_object(value):
                    hits.append(("/".join(here), "value plus unit flag"))
                elif UNIT_SUFFIX.search(key):
                    hits.append(("/".join(here), "unit in the key name"))
                elif isinstance(value, (int, float)):
                    hits.append(("/".join(here), "bare number"))
            if isinstance(value, (dict, list)):
                hits.extend(find_reference_block(value, here))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            hits.extend(find_reference_block(value, trail + (str(index),)))
    return hits


def check_reference_block(root, entries):
    check = Check("reference_block", "summary.json declares its reference "
                  "quantities, the Reynolds number among them",
                  "SPEC 3.1, 4.2")
    if "summary.json" not in entries:
        check.skip("no summary.json")
        return check
    path = os.path.join(root, "summary.json")
    try:
        text, _ = read_text(path)
        data = json.loads(text)
    except (ValueError, OSError):
        check.skip("summary.json does not parse: see the json_parses check")
        return check
    # 4.2 since 0.28: the Reynolds number is reference.re in the profile
    # fluids, the one a capsule that declares none is read as.
    profile = data.get("profile") if isinstance(data, dict) else None
    if not isinstance(profile, list) or "fluids" in profile:
        block = data.get(REFERENCE_BLOCK) if isinstance(data, dict) else None
        block = block if isinstance(block, dict) else {}
        if "re" not in block:
            since(check, root, SINCE_0_28)(
                "no re in reference: the Reynolds number has one place and "
                "one name", "summary.json")
        elif not (is_number(block["re"]) and block["re"] > 0):
            since(check, root, SINCE_0_28)(
                "reference/re is %r, not a positive number"
                % (block["re"],), "summary.json")
    hits = find_reference_block(data)
    if not hits:
        check.error("no reference quantities found: coefficients without an "
                    "anchor are numbers the model cannot check",
                    "summary.json")
        return check
    containers = ("reference block", "legacy container")
    conventions = sorted({convention for _, convention in hits})
    leaves = sorted(p for p, c in hits if c not in containers)
    where = ", ".join(leaves[:4]) if leaves else \
        ", ".join(sorted(p for p, _ in hits))
    check.info("reference quantities declared by '%s' at %s"
               % ("', '".join(conventions), where), "summary.json")
    leaf_conventions = sorted({c for _, c in hits if c not in containers})
    if len(leaf_conventions) > 1:
        check.info("this capsule mixes %d conventions in one file; the "
                   "dimensional_flags check reports which are legacy"
                   % len(leaf_conventions))
    return check


def check_dimensional_flags(root, entries):
    check = Check("dimensional_flags", "Dimensional values carry the unit as "
                  "a key suffix and live in the reference block", "SPEC 3.1")
    targets = [e for e in entries if e.lower().endswith(".json")]
    if not targets:
        check.skip("no JSON artifacts")
        return check
    legacy = 0
    for rel in targets:
        try:
            text, _ = read_text(os.path.join(root, rel))
            data = json.loads(text)
        except (ValueError, OSError):
            continue
        for trail, key, value in iter_nodes(data):
            lowered = key.lower()
            where = "/".join(trail + (key,))
            in_reference = bool(trail) and trail[0].lower() == REFERENCE_BLOCK
            in_legacy = any(t.lower() in LEGACY_CONTAINERS for t in trail)
            has_suffix = bool(UNIT_SUFFIX.search(key))
            if ANGLE_SUFFIX.search(lowered):
                continue  # an angle is a group; _deg names the convention

            # Rule 1: a unit suffix outside reference. New in SPEC 0.2, so
            # legal in a capsule published under 0.1: a warning here, an
            # error under --strict. Only numeric leaves count: _n and _k
            # are also how a counter or an index ends.
            numeric = isinstance(value, (int, float)) \
                and not isinstance(value, bool)
            if has_suffix and numeric and not in_reference \
                    and not is_nondimensional_name(lowered):
                legacy += 1
                check.warn("dimensional key outside the reference block, "
                           "the SPEC names only 'reference': %s" % where, rel)
                continue

            # Rule 2: the object form {value, unit_flag} is legacy.
            if is_legacy_object(value):
                legacy += 1
                check.warn("legacy object form, migrate to a unit suffix on "
                           "the key: %s" % where, rel)
                continue

            # Rule 3: a known reference quantity as a bare number is legacy.
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                continue

            # Rule 4: units in lowercase, SPEC 3.1. Added in 1.4.1 together
            # with a check of the suffix against the dimension of its root,
            # which 1.5 drops inside reference.
            if in_reference and UPPERCASE_UNIT.search(key):
                legacy += 1
                check.warn("unit symbol in capitals, SPEC 3.1 writes units "
                           "in lowercase: %s" % where, rel)
                continue
            if any(t.lower() in LEGACY_UNIT_KEYS for t in trail):
                continue  # the leaf inside a legacy object, reported above
            if (in_reference or in_legacy) and is_reference_root(lowered) \
            and not has_suffix:
                legacy += 1
                check.warn("reference quantity carries no unit suffix: %s"
                           % where, rel)
    if legacy:
        check.info("%d legacy form(s) accepted until Part 7 migrates the "
                   "published capsules; run with --strict to see the "
                   "post migration verdict" % legacy)
    return check


def load_json(root, rel):
    """Return the parsed artifact, or None when it is absent or broken.
    A parse failure is the json_parses check's finding, not this one's."""
    path = os.path.join(root, rel)
    try:
        text, _ = read_text(path)
        return json.loads(text)
    except (ValueError, OSError):
        return None


def declared_versions(root):
    """The spec_version each of summary.json and manifest.json declares,
    as pairs of integers, None where a file declares none. SPEC 4.2, 4.8."""
    found = []
    for rel in ("summary.json", "manifest.json"):
        doc = load_json(root, rel)
        value = doc.get("spec_version") if isinstance(doc, dict) else None
        match = SPEC_VERSION_FORM.match(value) if isinstance(value, str) \
            else None
        found.append((int(match.group(1)), int(match.group(2)))
                     if match else None)
    return tuple(found)


def built_to(root):
    """The version of the SPEC the capsule declares, as a pair of
    integers, or None when it declares none: the one in summary.json,
    failing that the one in manifest.json. SPEC 4.2, 4.8."""
    summary, manifest = declared_versions(root)
    return summary if summary is not None else manifest


def since(check, root, version=SINCE_0_15):
    """How a rule new in that version is reported for this capsule: a
    warning where the capsule was built to it, information otherwise."""
    built = built_to(root)
    if built is not None and built >= version:
        return check.warn
    check.later = True
    return check.info


def declared_extensions(root, entries):
    """Return the extensions summary.json declares, SPEC 3.4. The
    declaration lives in that file and nowhere else: a validator reads it
    first, and discovery cannot depend on the file being discovered."""
    if "summary.json" not in entries:
        return []
    data = load_json(root, "summary.json")
    if not isinstance(data, dict):
        return []
    declared = data.get("extensions")
    if not isinstance(declared, list):
        return []
    return declared


def diff_artifacts(entries):
    """Return (has_manifest, diff_members) for the diff extension."""
    normalised = [e.replace("\\", "/") for e in entries]
    return ("diff.json" in normalised,
            [e for e in normalised if e.startswith("diff/")])


def check_extensions(root, entries):
    check = Check("extensions", "Extensions are declared in summary.json and "
                  "match what the capsule carries", "SPEC 3.4")
    declared = declared_extensions(root, entries)
    has_manifest, members = diff_artifacts(entries)

    data = load_json(root, "summary.json") if "summary.json" in entries \
        else None
    raw = data.get("extensions") if isinstance(data, dict) else None
    if raw is not None and not isinstance(raw, list):
        check.error("'extensions' is not an array of names", "summary.json")
        raw = None
    for name in declared:
        if not isinstance(name, str):
            check.error("extension name is not a string: %r" % (name,),
                        "summary.json")
        elif name not in KNOWN_EXTENSIONS:
            check.error("unknown extension '%s': the SPEC defines %s"
                        % (name, ", ".join(sorted(KNOWN_EXTENSIONS))),
                        "summary.json")

    names = [n for n in declared if isinstance(n, str)]
    if len(set(names)) != len(names):
        check.error("an extension is declared more than once", "summary.json")

    if "diff" in names:
        if not has_manifest:
            check.error("extension 'diff' is declared and diff.json is "
                        "missing: the declaration promises the manifest",
                        "summary.json")
        if not members:
            check.error("extension 'diff' is declared and diff/ is missing: "
                        "the manifest describes images nobody receives",
                        "summary.json")
    else:
        if has_manifest:
            check.error("diff.json is present and 'diff' is not declared in "
                        "summary.json: an undeclared artifact is invisible "
                        "to a reader who starts at the anchor", "diff.json")
        if members:
            check.error("diff/ is present and 'diff' is not declared in "
                        "summary.json", "diff")

    if raw is None and not has_manifest and not members:
        check.skip("no extensions declared and none carried")
    return check


def check_no_instrument_dir(root, entries):
    check = Check("no_instrument_dir", "The instrument does not travel: no "
                  "diffsrc/ inside a capsule", "SPEC 4.7")
    # Never skips. The grayscale renders are the measurement rig, and SPEC
    # 4.7 refuses them whether or not the extension is declared: a capsule
    # that declares nothing is exactly where they would go unnoticed.
    seen = set()
    for rel in entries:
        parts = rel.replace("\\", "/").split("/")
        if INSTRUMENT_DIR not in parts:
            continue
        cut = parts.index(INSTRUMENT_DIR)
        seen.add("/".join(parts[:cut + 1]))
        check.error("the measurement renders live outside the capsule; "
                    "diff.json declares the recipe to regenerate them", rel)
    # An emptied instrument directory is still one. walk_capsule lists files,
    # so the directory itself is looked for here.
    for dirpath, dirnames, _ in os.walk(root):
        for name in sorted(dirnames):
            if name != INSTRUMENT_DIR:
                continue
            where = os.path.relpath(os.path.join(dirpath, name),
                                    root).replace("\\", "/")
            if where not in seen:
                check.error("instrument directory present, empty or not: it "
                            "is working state and never ships", where)
    return check


def practically_zero(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) \
        and abs(value) < PRACTICALLY_ZERO


def is_relative_key(key):
    lowered = key.lower()
    return any(marker in lowered for marker in RELATIVE_MARKERS)


def relative_against_zero(node, trail=()):
    """Return the paths of relative deltas whose base value is practically
    zero, SPEC 4.7: absolute always, relative only where the base is not
    practically zero. Two shapes are read, the entry object that carries its
    own base and the flat key that names a sibling."""
    hits = []
    if isinstance(node, dict):
        bases = {k.lower(): v for k, v in node.items()
                 if k.lower() in BASE_VALUE_KEYS or k.lower().endswith("_base")
                 or k.lower().startswith("base_")}
        zero_base = any(practically_zero(v) for v in bases.values())
        for key, value in node.items():
            here = trail + (key,)
            if isinstance(value, (dict, list)):
                hits.extend(relative_against_zero(value, here))
                continue
            if zero_base and is_relative_key(key) and value is not None:
                hits.append("/".join(here))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            hits.extend(relative_against_zero(value, trail + (str(index),)))
    return hits


def is_span(value):
    """A [low, high] pair of numbers, low first."""
    return (isinstance(value, list) and len(value) == 2
            and all(is_number(v) for v in value) and value[0] < value[1])


def check_pair_table(check, root, rel, where, pair, difference):
    """SPEC 4.7 since 0.17: a pair measured on tables declares them, the
    window, the areas and the fraction. A pair with neither key was measured
    on the image, as every pair before 0.17 was."""
    source = pair.get("source")
    table = pair.get("table")
    if source is None and table is None:
        return
    flag = since(check, root, SINCE_0_17)
    if source not in PAIR_SOURCES:
        flag("%s/source is %r, the SPEC allows %s: a pair says where its "
             "number comes from" % (where, source,
                                    " or ".join(PAIR_SOURCES)), rel)
        return
    if source != "table":
        if table is not None:
            flag("%s carries a table block and its source is %r: the number "
                 "of the pair has one origin" % (where, source), rel)
        return
    if not isinstance(table, dict):
        flag("%s/source is table and the pair carries no table block"
             % where, rel)
        return
    hashes = table.get("sha256")
    for key in TABLE_NAME_KEYS:
        if not (isinstance(table.get(key), str) and table[key]):
            flag("%s/table/%s does not name a table" % (where, key), rel)
        digest = hashes.get(key) if isinstance(hashes, dict) else None
        if not (isinstance(digest, str) and SHA256_HEX.match(digest)):
            flag("%s/table/sha256/%s is not a sha256: the tables are a link "
                 "of the chain and are hashed like the rest" % (where, key),
                 rel)
    if table.get("area_source") not in AREA_SOURCES:
        flag("%s/table/area_source is %r, the SPEC allows %s: an estimated "
             "area is declared as estimated"
             % (where, table.get("area_source"), " or ".join(AREA_SOURCES)),
             rel)
    window = table.get("window")
    if not (isinstance(window, dict) and window):
        flag("%s/table/window is missing: the changed fraction is a "
             "fraction of the area inside it" % where, rel)
    else:
        for axis in sorted(window):
            if not is_span(window[axis]):
                flag("%s/table/window/%s is %r, not a [low, high] pair"
                     % (where, axis, window[axis]), rel)
    evaluated = table.get("area_evaluated")
    if not (is_number(evaluated) and evaluated > 0):
        flag("%s/table/area_evaluated is %r, not a positive area: a "
             "fraction without its denominator cannot be checked"
             % (where, evaluated), rel)
    unmatched = table.get("area_unmatched")
    if not (is_number(unmatched) and unmatched >= 0):
        flag("%s/table/area_unmatched is %r: the area left without a pair "
             "is published, zero included" % (where, unmatched), rel)
    fraction = table.get("changed_area_fraction")
    if not (is_number(fraction) and 0 <= fraction <= 1):
        flag("%s/table/changed_area_fraction is %r, not a share between 0 "
             "and 1: with source table it is the number of the pair"
             % (where, fraction), rel)
    floor = table.get("remap_floor")
    identical = difference.get("mesh_identical") \
        if isinstance(difference, dict) else None
    if floor is None:
        if identical is False:
            flag("%s/table/remap_floor is missing and mesh_identical is "
                 "false: on two meshes the pair publishes what the pairing "
                 "alone changes" % where, rel)
    elif not (is_number(floor) and 0 <= floor <= 1):
        flag("%s/table/remap_floor is %r, not a share between 0 and 1"
             % (where, floor), rel)


def resolve_commit(root, repo, sha):
    """Return 'known', 'unknown', 'shallow' or 'unavailable' for a base
    commit.

    Unavailable is the common case and never an error: the base lives in
    another repository, or this copy was unpacked from an archive with no
    git objects at all. Shallow is a commit missing from a clone that was
    cut at a fixed depth: absence proves nothing there, so it is a warning
    with its reason and not the error of 'unknown'.
    """
    try:
        remotes = subprocess.run(
            ["git", "-C", root, "remote", "-v"],
            capture_output=True, text=True, timeout=10)
        if remotes.returncode != 0:
            return "unavailable"
        here = remotes.stdout.lower()
        stem = str(repo).lower().rstrip("/").removesuffix(".git")
        stem = stem.split("//")[-1]
        if not stem or stem not in here:
            return "unavailable"  # this is not the repository base names
        found = subprocess.run(
            ["git", "-C", root, "cat-file", "-e", "%s^{commit}" % sha],
            capture_output=True, text=True, timeout=10)
        if found.returncode == 0:
            return "known"
        shallow = subprocess.run(
            ["git", "-C", root, "rev-parse", "--is-shallow-repository"],
            capture_output=True, text=True, timeout=10)
        if shallow.returncode == 0 and shallow.stdout.strip() == "true":
            return "shallow"
        return "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unavailable"


def check_diff_manifest(root, entries):
    check = Check("diff_manifest", "diff.json describes a measurable "
                  "relation between two capsules", "SPEC 4.7")
    if "diff" not in declared_extensions(root, entries):
        check.skip("extension 'diff' not declared")
        return check
    if "diff.json" not in [e.replace("\\", "/") for e in entries]:
        check.skip("no diff.json: see the extensions check")
        return check
    data = load_json(root, "diff.json")
    if not isinstance(data, dict):
        check.skip("diff.json does not parse: see the json_parses check")
        return check
    rel = "diff.json"

    for key in DIFF_REQUIRED_KEYS:
        if key not in data:
            check.error("required key missing: %s" % key, rel)

    # The base is never edited, so it has to be nameable: alias, repository,
    # commit and path, plus the as-published copy it was measured against.
    base = data.get("base")
    if not isinstance(base, dict):
        if "base" in data:
            check.error("'base' is not an object", rel)
    else:
        if not (base.get("alias") or base.get("capsule")):
            check.error("base names neither 'alias' nor 'capsule'", rel)
        for key in DIFF_BASE_KEYS:
            if not base.get(key):
                check.error("base/%s is missing: the base has to be "
                            "retrievable, not remembered" % key, rel)
        sha = base.get("commit")
        if isinstance(sha, str) and sha:
            if not COMMIT_SHA.match(sha.strip().lower()):
                check.error("base/commit does not look like a commit SHA, "
                            "7 to 40 hex characters: %s" % sha, rel)
            else:
                if len(sha.strip()) < FULL_SHA_LENGTH:
                    check.warn("base/commit %s is abbreviated: SPEC 4.7 asks "
                               "for the full %d-character SHA"
                               % (sha, FULL_SHA_LENGTH), rel)
                state = resolve_commit(root, base.get("repo", ""), sha.strip())
                if state == "unknown":
                    check.error("base/commit %s is not in this repository, "
                                "which base/repo names" % sha, rel)
                elif state == "shallow":
                    check.warn("base/commit %s is not in this clone, which is "
                               "shallow: the commit may lie beyond the "
                               "fetched depth; fetch the full history to "
                               "verify it" % sha, rel)
                elif state == "unavailable":
                    check.warn("base/commit %s could not be resolved here: "
                               "the base repository is not available" % sha,
                               rel)

    # The shared view contract. Without it the difference measures the
    # renderer and not the flow.
    contract = data.get("view_contract")
    if not isinstance(contract, dict):
        if "view_contract" in data:
            check.error("'view_contract' is not an object", rel)
        contract = {}
    levels = contract.get("colorbar_levels")
    if levels is None:
        check.error("view_contract/colorbar_levels is missing: a pixel "
                    "distance is a field distance only when the quantization "
                    "is declared", rel)
    elif levels == SIGNED_LEVELS:
        if contract.get("signed") is not True:
            check.error("view_contract/colorbar_levels is %d, the count for "
                        "a signed field, and the contract is not marked "
                        "signed: the PNG carries %d"
                        % (SIGNED_LEVELS, COLORBAR_LEVELS), rel)
    elif levels != COLORBAR_LEVELS:
        check.error("view_contract/colorbar_levels is %r, the PNG carries %d"
                    % (levels, COLORBAR_LEVELS), rel)
    elif contract.get("signed") is True:
        since(check, root)("view_contract is marked signed and measured on "
                           "%d levels: a signed field is measured on %d, so "
                           "that zero keeps a level of its own"
                           % (COLORBAR_LEVELS, SIGNED_LEVELS), rel)
    measured = contract.get("colormap_measured")
    if measured != MEASURED_COLORMAP:
        check.warn("view_contract/colormap_measured is %r: the comparison "
                   "runs on a %s render, so a pixel distance is a field "
                   "distance" % (measured, MEASURED_COLORMAP), rel)

    pipeline = data.get("pipeline")
    if not isinstance(pipeline, dict):
        if "pipeline" in data:
            check.error("'pipeline' is not an object", rel)
        pipeline = {}
    evaluated = pipeline.get("pixels_evaluated")
    if evaluated is None:
        check.error("pipeline/pixels_evaluated is missing: a changed "
                    "fraction without its denominator cannot be checked", rel)
    elif not isinstance(evaluated, (int, float)) or isinstance(evaluated,
                                                               bool):
        check.error("pipeline/pixels_evaluated is not a number: %r"
                    % (evaluated,), rel)

    published = {e.replace("\\", "/").split("/", 1)[1]
                 for e in entries if e.replace("\\", "/").startswith("diff/")}
    pairs = data.get("pairs")
    if pairs is not None and not isinstance(pairs, list):
        check.error("'pairs' is not an array", rel)
        pairs = []
    for index, pair in enumerate(pairs or []):
        where = "pairs/%d" % index
        if not isinstance(pair, dict):
            check.error("%s is not an object" % where, rel)
            continue
        threshold = pair.get("threshold_physical")
        if not isinstance(threshold, (int, float)) \
                or isinstance(threshold, bool):
            check.error("%s/threshold_physical is not a number: a threshold "
                        "in RGB describes the instrument, not the flow: %r"
                        % (where, threshold), rel)
        comparison = pair.get("threshold_comparison")
        if comparison not in THRESHOLD_COMPARISONS:
            check.error("%s/threshold_comparison is %r, the SPEC allows %s: "
                        "the sign is not cosmetic, '>' cuts at the next "
                        "level up" % (where, comparison,
                                      " or ".join(THRESHOLD_COMPARISONS)),
                        rel)
        output = pair.get("output")
        if not isinstance(output, str) or not output:
            check.error("%s/output does not name a file" % where, rel)
        else:
            name = output.replace("\\", "/")
            name = name.split("/", 1)[1] if name.startswith("diff/") else name
            if "/" in name:
                check.error("%s/output points outside diff/: %s"
                            % (where, output), rel)
            elif name not in published:
                check.error("%s/output is not in diff/: %s" % (where, output),
                            rel)
        for side in ("base_view", "variant_view"):
            value = pair.get(side)
            if not isinstance(value, str) or not value:
                check.error("%s/%s does not name a view" % (where, side), rel)
            elif "/" in value.replace("\\", "/"):
                check.error("%s/%s is a path, the contract says both capsules "
                            "use the same filename in their views/: %s"
                            % (where, side, value), rel)
            elif not re.match(r"^[a-z0-9_]+\.png$", value):
                check.error("%s/%s is not a snake_case PNG filename: %s"
                            % (where, side, value), rel)
        check_pair_table(check, root, rel, where, pair,
                         data.get("difference"))

    deltas = data.get("scalar_deltas")
    if deltas is not None and not isinstance(deltas, (dict, list)):
        check.error("'scalar_deltas' is not an object", rel)
    else:
        for path in relative_against_zero(deltas or {}):
            check.warn("relative delta against a base that is practically "
                       "zero: scalar_deltas/%s reports the divisor, not the "
                       "difference" % path, rel)

    known = data.get("known_differences")
    if known is not None and not isinstance(known, list):
        check.error("'known_differences' is not an array", rel)
    return check


def check_environment(root, entries):
    check = Check("environment", "summary.json declares the build the numbers "
                  "came from", "SPEC 4.2.1")
    if "summary.json" not in entries:
        check.skip("no summary.json")
        return check
    data = load_json(root, "summary.json")
    if not isinstance(data, dict):
        check.skip("summary.json does not parse: see the json_parses check")
        return check
    rel = "summary.json"
    # New in SPEC 0.4, so every finding is a warning: legal in a capsule
    # written under 0.3, a failure under --strict.
    # The numerics of 4.2, from 0.28 on, is another block and has no
    # precision; the one of before 0.4 held it.
    old, built = data.get("numerics"), built_to(root)
    if "numerics" in data and (
            built is None or built < SINCE_0_28
            or not isinstance(old, dict) or "precision" in old):
        check.warn("root block 'numerics' is absorbed by 'environment' in "
                   "SPEC 0.4: precision is a property of the build", rel)
    env = data.get(ENVIRONMENT_BLOCK)
    if env is None:
        check.warn("no 'environment' block: two builds of the same case are "
                   "two measurements, and nothing says which one this is", rel)
        return check
    if not isinstance(env, dict):
        check.warn("'environment' is not an object", rel)
        return check
    for key in ENVIRONMENT_KEYS:
        if key not in env:
            check.warn("environment/%s is missing" % key, rel)
    precision = env.get("precision")
    if "precision" in env and precision not in PRECISIONS:
        check.warn("environment/precision is %r, the SPEC allows %s: read it "
                   "from BuildEnv in setup.txt, -r8 is double"
                   % (precision, ", ".join(PRECISIONS)), rel)
    manifest = load_json(root, "manifest.json")
    for block in ("session", "adapter"):
        said = manifest.get(block) if isinstance(manifest, dict) else None
        if isinstance(said, dict) and "precision" in said \
                and "precision" in env and said["precision"] != precision:
            since(check, root, SINCE_0_29)(
                "%s/precision is %r and environment/precision is %r"
                % (block, said["precision"], precision), "manifest.json")
    if "renders" not in env:
        return check
    renders = env["renders"]
    if not isinstance(renders, dict):
        check.warn("environment/renders is not an object", rel)
        return check
    if "precision" in renders and renders["precision"] not in PRECISIONS:
        check.warn("environment/renders/precision is %r, the SPEC allows %s"
                   % (renders["precision"], ", ".join(PRECISIONS)), rel)
    scope = renders.get("scope")
    if not isinstance(scope, list) or not scope:
        check.warn("environment/renders/scope does not list the directories "
                   "the render environment produced", rel)
        return check
    for name in scope:
        folder = name.strip("/") if isinstance(name, str) else ""
        if not folder or "/" in folder or ".." in folder:
            check.warn("environment/renders/scope names %r, not a capsule "
                       "directory" % (name,), rel)
        elif not os.path.isdir(os.path.join(root, folder)):
            check.warn("environment/renders/scope names %s, which is not in "
                       "the capsule" % name, rel)
    return check


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def find_base_capsule(root, path):
    """Return the directory base/path names, looked up from the capsule and
    each of its parents, or None. base/path is relative to the repository
    root, and a capsule checked out with its repository sits somewhere
    below that root."""
    if not isinstance(path, str) or not path or os.path.isabs(path):
        return None
    here = os.path.abspath(root)
    while True:
        candidate = os.path.join(here, path)
        if os.path.isdir(candidate):
            return candidate
        parent = os.path.dirname(here)
        if parent == here:
            return None
        here = parent


def check_diff_view_hashes(root, entries):
    check = Check("diff_view_hashes", "The views diff.json measured are the "
                  "views both capsules carry", "SPEC 4.7")
    if "diff" not in declared_extensions(root, entries):
        check.skip("extension 'diff' not declared")
        return check
    if "diff.json" not in [e.replace("\\", "/") for e in entries]:
        check.skip("no diff.json: see the extensions check")
        return check
    data = load_json(root, "diff.json")
    if not isinstance(data, dict):
        check.skip("diff.json does not parse: see the json_parses check")
        return check
    rel = "diff.json"
    pairs = data.get("pairs")
    if not isinstance(pairs, list) or not pairs:
        check.skip("no pairs: see the diff_manifest check")
        return check

    base = data.get("base") if isinstance(data.get("base"), dict) else {}
    base_dir = find_base_capsule(root, base.get("path"))
    if base_dir is None:
        # The capsule travels without its base: the same case as a base
        # commit that cannot be resolved, a warning and never an error.
        check.warn("base/path %r is not reachable from here: the base views "
                   "were not hashed" % (base.get("path"),), rel)
    sides = {"base_view": base_dir, "variant_view": os.path.abspath(root)}

    for index, pair in enumerate(pairs):
        where = "pairs/%d" % index
        if not isinstance(pair, dict):
            continue  # reported by diff_manifest
        declared = {}
        for block, keys in (("source_sha256", SOURCE_HASH_KEYS),
                            ("instrument_sha256", INSTRUMENT_HASH_KEYS)):
            hashes = pair.get(block)
            if not isinstance(hashes, dict):
                check.warn("%s/%s is missing: SPEC 4.7 hashes both views and "
                           "both grayscale frames" % (where, block), rel)
                continue
            for key in keys:
                value = hashes.get(key)
                if not isinstance(value, str) \
                        or not SHA256.match(value.lower()):
                    check.warn("%s/%s/%s is not a sha256: %r"
                               % (where, block, key, value), rel)
                elif block == "source_sha256":
                    declared[key] = value.lower()
        for side, capsule_dir in sides.items():
            name = pair.get(side)
            if side not in declared or capsule_dir is None \
                    or not isinstance(name, str) or "/" in name:
                continue
            view = os.path.join(capsule_dir, "views", name)
            owner = "base" if side == "base_view" else "variant"
            if not os.path.isfile(view):
                check.error("%s/%s: %s is not in the views/ of the %s"
                            % (where, side, name, owner), rel)
            elif sha256_of(view) != declared[side]:
                check.error("%s/%s: views/%s of the %s does not match its "
                            "recorded sha256: the diff measured another image"
                            % (where, side, name, owner), rel)
    return check


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def check_window_entry(check, rel, where, entry, prefix, windowed):
    """One published scalar and its companions. With prefix the keys are
    <name>_sd and so on inside a block; without, sd and so on inside the
    scalar's own object, which is how probes carry them."""
    def key(suffix):
        return prefix + suffix if prefix else suffix.lstrip("_")
    statistic = entry.get(key("_statistic"))
    if key("_statistic") in entry and statistic not in STATISTICS:
        check.warn("%s: statistic %r is not one of %s"
                   % (where, statistic, ", ".join(STATISTICS)), rel)
    if statistic in EXTREME_STATISTICS and key("_sd") in entry:
        check.warn("%s: an extreme carries no sd, a minimum over a span has "
                   "no spread of its own" % where, rel)
    if not windowed:
        return
    missing = [key(s) for s in ("_n_windows", "_statistic")
               if key(s) not in entry]
    if not any(key(s) in entry for s in WINDOW_SUFFIXES):
        missing.insert(0, " or ".join(key(s) for s in WINDOW_SUFFIXES))
    if statistic == "iteration_mean" and key("_sd") not in entry:
        missing.insert(0, key("_sd"))
    if missing:
        check.warn("%s: a windowed value without %s cannot be checked"
                   % (where, ", ".join(missing)), rel)


def check_summary_blocks(root, entries):
    check = Check("summary_blocks", "Windowed scalars carry their window, "
                  "mass and mesh their 0.4 form, a discretization study "
                  "its five states, a split coefficient closes, a replica "
                  "its number, a symmetry what it leaves out",
                  "SPEC 2.1, 4.2, 4.2.2, 4.2.3, 4.2.4")
    if "summary.json" not in entries:
        check.skip("no summary.json")
        return check
    data = load_json(root, "summary.json")
    if not isinstance(data, dict):
        check.skip("summary.json does not parse: see the json_parses check")
        return check
    rel = "summary.json"
    # 4.2 since 0.23: profile names the vocabularies of the capsule.
    if "profile" in data:
        profile = data["profile"]
        if not (isinstance(profile, list) and profile
                and all(isinstance(p, str) and p for p in profile)):
            check.error("profile is %r: 4.2 asks for a non-empty list of "
                        "profile names" % (profile,), rel)
        else:
            unknown = [p for p in profile if p not in PROFILES]
            if unknown:
                since(check, root, SINCE_0_23)(
                    "profile names %s, a profile this validator does not "
                    "know: its keys are not checked" % ", ".join(unknown), rel)
    # New in SPEC 0.4: warnings, failures under --strict.

    convergence = data.get("convergence")
    convergence = convergence if isinstance(convergence, dict) else {}
    status = convergence.get("status")
    if "status" in convergence and status not in CONVERGENCE_STATUSES:
        check.warn("convergence/status is %r, the SPEC allows %s"
                   % (status, ", ".join(CONVERGENCE_STATUSES)), rel)
    # A block without status predates 4.2.3 and is read as it was written.
    windowed = "status" in convergence and status != "converged"
    if "uncertainty" in data:
        check.warn("root block 'uncertainty' belongs inside convergence, "
                   "SPEC 4.2.3", rel)

    for block in WINDOWED_BLOCKS:
        values = data.get(block)
        if not isinstance(values, dict):
            continue
        for name, value in values.items():
            if not is_number(value) or any(
                    name.endswith(s) and name[:-len(s)] in values
                    for s in QUINTET_SUFFIXES + WINDOW_SUFFIXES):
                continue
            check_window_entry(check, rel, "%s/%s" % (block, name), values,
                               name, windowed)

    probes = data.get("probes")
    if isinstance(probes, dict):
        for name, probe in probes.items():
            if not isinstance(probe, dict):
                continue
            where = "probes/%s" % name
            if windowed and "value" not in probe:
                check.warn("%s: no value" % where, rel)
            check_window_entry(check, rel, where, probe, "", windowed)

    extremes = data.get("plane_extremes")
    if isinstance(extremes, dict):
        statistic = extremes.get("statistic")
        if "statistic" in extremes and statistic not in STATISTICS:
            check.warn("plane_extremes: statistic %r is not one of %s"
                       % (statistic, ", ".join(STATISTICS)), rel)
        missing = [k for k in ("statistic", "n_windows") if k not in extremes]
        if not any(k in extremes
                   for k in ("window_iterations", "window_tU_over_L")):
            missing.insert(1, "window_iterations or window_tU_over_L")
        if windowed and missing:
            check.warn("plane_extremes: the block carries %s once for all "
                       "planes" % ", ".join(missing), rel)

    mass = data.get("mass")
    if isinstance(mass, dict):
        for name in mass:
            lowered = name.lower()
            if lowered.startswith("mdot") and "_over_" not in lowered:
                check.warn("mass/%s: a dimensional mass flow, SPEC 4.2.2 "
                           "writes mdot over rho U D^2" % name, rel)

    mesh = data.get("mesh")
    if isinstance(mesh, dict):
        if "cells" in mesh and not is_integer(mesh["cells"]):
            check.warn("mesh/cells is %r, not an integer" % (mesh["cells"],),
                       rel)
        if "designed_for_Re" in mesh:
            check.warn("mesh/designed_for_Re is replaced by "
                       "designed_for_Re_range, [low, high]", rel)
        if "designed_for_Re_range" in mesh:
            span = mesh["designed_for_Re_range"]
            if not (isinstance(span, list) and len(span) == 2
                    and all(is_integer(v) for v in span)
                    and span[0] <= span[1]):
                check.warn("mesh/designed_for_Re_range is %r, not two "
                           "integers low then high" % (span,), rel)
        if "wall" in mesh:
            check_mesh_wall(check, rel, mesh["wall"])

    uncertainty = convergence.get("uncertainty")
    if "uncertainty" in convergence:
        if not isinstance(uncertainty, dict):
            check.warn("convergence/uncertainty is not an object", rel)
        else:
            if not is_number(uncertainty.get("cd_relative")):
                check.warn("convergence/uncertainty/cd_relative is not a "
                           "number", rel)
            if not isinstance(uncertainty.get("basis"), str):
                check.warn("convergence/uncertainty/basis does not say how it "
                           "was obtained", rel)
            if uncertainty.get("source") not in UNCERTAINTY_SOURCES:
                check.warn("convergence/uncertainty/source is %r, the SPEC "
                           "allows %s"
                           % (uncertainty.get("source"),
                              " or ".join(UNCERTAINTY_SOURCES)), rel)

    # New in SPEC 0.9, and only where the block exists: a capsule published
    # before 0.9 carries none and is read as it was written.
    if "discretization" in data:
        check_discretization(check, rel, data["discretization"])
    else:
        # 4.2.4 has said since 0.9 that the key is never absent; the
        # validator holds a capsule to it from 0.23 on, and says nothing to
        # one built before, whose block was optional in practice.
        built = built_to(root)
        if built is not None and built >= SINCE_0_23:
            check.warn("summary.json has no discretization: 4.2.4 asks for "
                       "the block, with study: \"none\" and nothing else "
                       "where nothing was measured, because absence reads "
                       "as an oversight", rel)

    # New in SPEC 0.10, a warning: every capsule published before it closes
    # well inside the tolerance.
    check_split_closure(check, rel, data)

    # New in SPEC 0.15, and only where the block exists.
    if "realization" in data:
        check_realization(since(check, root), rel, data["realization"],
                          os.path.basename(os.path.normpath(root)))

    # New in SPEC 0.16, and only where the blocks exist.
    if "symmetry" in data:
        check_symmetry(since(check, root, SINCE_0_16), rel, data)
    if "domain" in data:
        check_domain(since(check, root, SINCE_0_16), rel, data["domain"])
    if isinstance(data.get("discretization"), dict):
        check_domain_study(since(check, root, SINCE_0_16), rel, data)
    return check


def carries_key(node, name):
    """Whether a key of that name sits anywhere under the node."""
    if isinstance(node, dict):
        return name in node or any(carries_key(v, name)
                                   for v in node.values())
    if isinstance(node, list):
        return any(carries_key(v, name) for v in node)
    return False


def published(data, name, apart):
    """Whether summary.json publishes a key: a dotted path from its root,
    or a bare key anywhere outside the blocks set apart."""
    if "." in name:
        return resolve_key(data, name) is not None
    return any(carries_key(value, name) or key == name
               for key, value in data.items() if key not in apart)


def check_symmetry(flag, rel, data):
    """SPEC 4.2 since 0.16: the capsule describes the whole case, says
    which part was computed and lists what the symmetry leaves out."""
    block = data["symmetry"]
    if not isinstance(block, dict):
        flag("symmetry is not an object", rel)
        return
    if block.get("modeled") not in SYMMETRY_PARTS:
        flag("symmetry/modeled is %r, the SPEC allows %s"
             % (block.get("modeled"), " or ".join(SYMMETRY_PARTS)), rel)
    planes = block.get("planes")
    if not (isinstance(planes, list) and planes
            and all(isinstance(p, str) and p.strip() for p in planes)):
        flag("symmetry without planes: the planes of symmetry, named as "
             "the header of a plane names its plane", rel)
    note = block.get("note")
    if not (isinstance(note, str) and note.strip()):
        flag("symmetry without a note saying what the symmetry rules out",
             rel)
    left_out = block.get("not_applicable", [])
    if not isinstance(left_out, list):
        flag("symmetry/not_applicable is not a list of keys", rel)
        return
    for name in left_out:
        if isinstance(name, str) and published(data, name,
                                               ("symmetry", "candidates")):
            flag("symmetry/not_applicable lists %s, and summary.json "
                 "publishes it: a quantity the symmetry fixes is omitted"
                 % name, rel)


def check_domain(flag, rel, block):
    """SPEC 4.2 since 0.16: the extent of the domain along each axis, in
    reference lengths, as a pair. Keys of another form are left alone:
    capsules published before 0.16 give the domain in their own."""
    if not isinstance(block, dict):
        flag("domain is not an object", rel)
        return
    for key, value in block.items():
        if not DOMAIN_EXTENT.match(key):
            continue
        if not (isinstance(value, list) and len(value) == 2
                and all(is_number(v) for v in value)
                and value[0] < value[1]):
            flag("domain/%s is %r, not a pair low then high" % (key, value),
                 rel)


def check_domain_study(flag, rel, data):
    """SPEC 4.2.4 since 0.16: study names what was studied, and a study
    of the domain gives each published quantity in every domain."""
    block = data["discretization"]
    study = block.get("study")
    if "study" in block and study not in STUDIES:
        flag("discretization/study is %r, the SPEC allows %s"
             % (study, ", ".join(STUDIES)), rel)
    named = isinstance(study, str) and "domain" in study.split("_")
    domain = block.get("domain")
    if named != ("domain" in block) and study in STUDIES:
        flag("discretization/study is %r and the block %s a domain study"
             % (study, "carries" if "domain" in block else "lacks"), rel)
    if "domain" not in block:
        return
    if not isinstance(domain, dict):
        flag("discretization/domain is not an object", rel)
        return
    sizes = domain.get("sizes")
    ordered = isinstance(sizes, list) and len(sizes) >= 2 \
        and all(is_number(v) for v in sizes) \
        and all(a < b for a, b in zip(sizes, sizes[1:]))
    if not ordered:
        flag("discretization/domain/sizes is %r, not two or more values, "
             "smallest first" % (sizes,), rel)
    for key in ("parameter", "method"):
        if not (isinstance(domain.get(key), str) and domain[key].strip()):
            flag("discretization/domain without %s" % key, rel)
    quantities = domain.get("quantities")
    if not isinstance(quantities, dict) or not quantities:
        flag("discretization/domain without quantities", rel)
        return
    for name, entry in quantities.items():
        where = "discretization/domain/quantities/%s" % name
        if not published(data, name, ("discretization", "candidates")):
            flag("%s: summary.json publishes no key of that name" % where,
                 rel)
        if not isinstance(entry, dict):
            flag("%s is not an object" % where, rel)
            continue
        values = entry.get("values")
        if not (isinstance(values, list)
                and all(is_number(v) for v in values)
                and (not isinstance(sizes, list)
                     or len(values) == len(sizes))):
            flag("%s/values is %r, not one number per entry of sizes"
                 % (where, values), rel)
        if not is_number(entry.get("delta")):
            flag("%s without delta, the relative change between the two "
                 "largest domains" % where, rel)


def check_realization(flag, rel, block, alias):
    """SPEC 2.1 since 0.15: a replica says which one of how many it is and
    what seeded it, and its alias carries the same number."""
    if not isinstance(block, dict):
        flag("realization is not an object", rel)
        return
    index, count = block.get("index"), block.get("count")
    counted = is_integer(index) and is_integer(count)
    if not (counted and 1 <= index <= count):
        flag("realization/index and count are %r and %r, not 1 <= index <= "
             "count" % (index, count), rel)
    if block.get("seed") is None:
        flag("realization without seed: the seed is a value, and this is "
             "where it goes", rel)
    match = REPLICA_SUFFIX.search(alias)
    if not match:
        flag("a realization block, and the alias carries no _rep<nn> after "
             "its other suffixes", rel)
        return
    if is_integer(index) and int(match.group(1)) != index:
        flag("the alias says replica %s, realization/index says %r"
             % (match.group(1), index), rel)
    if counted and count >= 1 and len(match.group(1)) != len(str(count)):
        flag("_rep%s is not padded to the width of a set of %d"
             % (match.group(1), count), rel)


def check_mesh_wall(check, rel, wall):
    """SPEC 4.2 since 0.14: optional, and when present it says what a reader
    needs to judge a wall quantity."""
    if not isinstance(wall, dict):
        check.warn("mesh/wall is not an object", rel)
        return
    missing = [k for k in MESH_WALL_KEYS if k not in wall]
    first = [k for k in wall if k.startswith("first_layer_")]
    if not first:
        missing.append("first_layer_L")
    if missing:
        check.warn("mesh/wall without %s" % ", ".join(missing), rel)
    layers = wall.get("layers")
    if "layers" in wall and not (is_integer(layers) and layers >= 0):
        check.warn("mesh/wall/layers is %r, not a count of layers"
                   % (layers,), rel)
    coverage = wall.get("layer_coverage")
    if "layer_coverage" in wall and not (is_number(coverage)
                                         and 0.0 <= coverage <= 1.0):
        check.warn("mesh/wall/layer_coverage is %r, not a share between 0 "
                   "and 1" % (coverage,), rel)
    for key in first:
        if not (is_number(wall[key]) and wall[key] > 0):
            check.warn("mesh/wall/%s is %r, not a positive height"
                       % (key, wall[key]), rel)
    if "edge_layers" in wall and wall["edge_layers"] not in EDGE_LAYERS:
        check.warn("mesh/wall/edge_layers is %r, the SPEC allows %s"
                   % (wall["edge_layers"], ", ".join(EDGE_LAYERS)), rel)


def check_split_closure(check, rel, data):
    for trail, key, node in iter_nodes(data):
        if not isinstance(node, dict):
            continue
        for coef, value in node.items():
            parts = [node.get(coef + suffix)
                     for suffix in ("_pressure", "_friction")]
            if not (is_number(value) and all(is_number(v) for v in parts)):
                continue
            normal = node.get(coef + "_viscous_normal", 0.0)
            if not is_number(normal):
                continue
            gap = value - parts[0] - parts[1] - normal
            if abs(gap) > SPLIT_TOLERANCE * abs(value):
                where = "/".join(trail + (key,))
                gap_relative = abs(gap) / abs(value) if value else float("inf")
                check.warn("%s: %s does not close with its parts, relative "
                           "gap %.3g, SPEC 4.2 allows %g"
                           % (where, coef, gap_relative, SPLIT_TOLERANCE), rel)


def check_discretization(check, rel, block):
    if not isinstance(block, dict):
        check.warn("discretization is not an object", rel)
        return
    space = block.get("space")
    if not isinstance(space, dict):
        return
    family = space.get("family")
    errors = space.get("iteration_error")
    if "iteration_error" in space and isinstance(family, list) and not (
            isinstance(errors, list) and len(errors) == len(family)):
        check.warn("discretization/space/iteration_error needs one entry "
                   "per mesh, %d in family" % len(family), rel)
    if isinstance(errors, list):
        for index, item in enumerate(errors):
            value = item.get("value") if isinstance(item, dict) else item
            if value is not None and not is_number(value):
                check.warn("discretization/space/iteration_error/%d: value "
                           "%r is neither a number nor null" % (index, value),
                           rel)
    quantities = space.get("quantities")
    if not isinstance(quantities, dict):
        return
    banded = [name for name, entry in quantities.items()
              if isinstance(entry, dict)
              and entry.get("behaviour") == "monotone"
              and entry.get("status") in BANDED_STATUSES]
    if banded and "order_band" not in space:
        check.warn("discretization/space/order_band is missing: %s reads "
                   "an order against a band nobody declared"
                   % ", ".join(sorted(banded)), rel)
    for name, entry in quantities.items():
        if not isinstance(entry, dict):
            continue
        where = "discretization/space/quantities/%s" % name
        status = entry.get("status")
        if status not in DISCRETIZATION_STATUSES:
            check.warn("%s: status %r, the SPEC allows %s"
                       % (where, status, ", ".join(DISCRETIZATION_STATUSES)),
                       rel)
        if status == "not_asymptotic":
            extra = [k for k in ("extrapolated", "gci_fine") if k in entry]
            if extra:
                check.warn("%s: not_asymptotic carries no %s"
                           % (where, " or ".join(extra)), rel)
        if status == "above_order":
            if "extrapolated" in entry:
                check.warn("%s: above_order carries no extrapolated" % where,
                           rel)
            if "gci_order" not in entry:
                check.warn("%s: above_order names the order its GCI used in "
                           "gci_order" % where, rel)
        if entry.get("behaviour") == "oscillatory":
            if "extrapolated" in entry:
                check.warn("%s: an oscillatory quantity carries no "
                           "extrapolated" % where, rel)
            if status in DISCRETIZATION_STATUSES and \
                    status not in OSCILLATORY_STATUSES:
                check.warn("%s: an oscillatory quantity is %s, not %s"
                           % (where, ", ".join(OSCILLATORY_STATUSES),
                              status), rel)
        if status == "reduced_order" and entry.get("assumed") is not True:
            check.warn("%s: reduced_order publishes its extrapolate with "
                       "assumed: true" % where, rel)


def check_publication_residue(root, entries):
    check = Check("publication_residue", "No working state left in a "
                  "published capsule", "SPEC 2")
    targets = [e for e in entries if e.lower().endswith(".json")]
    if not targets:
        check.skip("no JSON artifacts")
        return check
    for rel in targets:
        try:
            text, _ = read_text(os.path.join(root, rel))
            data = json.loads(text)
        except (ValueError, OSError):
            continue
        for trail, key, _ in iter_leaves(data):
            lowered = key.lower()
            # A status nested inside a declared block is content, not residue:
            # a candidates block records what was tried and rejected, and the
            # capsule is better for carrying it. Only a top level marker is a
            # leftover.
            top_level = not trail
            if (top_level and lowered in ("status", "_pending")) \
                    or lowered.startswith("_"):
                check.warn("working key survives publication: %s"
                           % "/".join(trail + (key,)), rel)
    return check


def check_punctuation(root, entries):
    check = Check("punctuation", "No em dash, en dash or minus sign",
                  "SPEC 3.2")
    targets = [e for e in entries
               if os.path.splitext(e)[1].lower() in TEXT_SUFFIXES]
    if not targets:
        check.skip("no text artifacts")
        return check
    for rel in targets:
        try:
            text, _ = read_text(os.path.join(root, rel))
        except (ValueError, OSError) as exc:
            check.error(str(exc), rel)
            continue
        verbatim = os.path.basename(rel) == "setup.txt"
        for char, label in FORBIDDEN_CHARS.items():
            count = text.count(char)
            if not count:
                continue
            message = "%d occurrence(s) of %s: expression parsers read it as "\
                      "punctuation, not as a sign" % (count, label)
            if verbatim:
                check.warn(message + " (verbatim solver export, so this is a "
                           "report, not an edit)", rel)
            else:
                check.error(message, rel)
    return check


def check_setup_notation(root, entries):
    check = Check("setup_notation", "setup.txt notation decodes", "SPEC 4.1")
    if "setup.txt" not in entries:
        check.skip("no setup.txt")
        return check
    try:
        text, _ = read_text(os.path.join(root, "setup.txt"))
    except (ValueError, OSError) as exc:
        check.skip("setup.txt unreadable: %s" % exc)
        return check
    text = text.replace("\r\n", "\n")
    if text.startswith(setup_v2.HEADER_BEGIN):
        try:
            setup_v2.decode_verified(text)
        except ValueError as exc:
            check.error("compact notation does not decode: %s" % exc,
                        "setup.txt")
    elif setup_v2.has_compact_marks(text):
        check.warn("a TAB, an @k template line or a ' ^' reference without "
                   "the notation header: a compact setup.txt opens with the "
                   "header verbatim, and a plain one that carries these "
                   "marks is ambiguous to a reader", "setup.txt")
    else:
        check.skip("plain form")
    return check


def data_rows(root, rel):
    """Rows of values in a capsule CSV: comment lines and the row of names
    left out. None when the file is unreadable."""
    try:
        text, _ = read_text(os.path.join(root, rel))
    except (ValueError, OSError):
        return None
    lines = [line for line in text.splitlines()
             if line.strip() and not line.startswith("#")]
    return max(len(lines) - 1, 0)


def close_to(value, target):
    return abs(value - target) <= TRANSIENT_TOLERANCE * abs(target)


def window_length(block):
    window = block.get("window_tU_over_L")
    if (isinstance(window, list) and len(window) == 2
            and all(is_number(v) for v in window) and window[1] > window[0]):
        return window[1] - window[0]
    return None


def check_period(check, signals):
    """SPEC 4.9.1 since 0.14: the period cycle by cycle, when declared."""
    rel = "signals/signals.json"
    if "period_tU_over_L" not in signals:
        return
    period = signals["period_tU_over_L"]
    if not isinstance(period, dict):
        check.warn("period_tU_over_L is not an object", rel)
        return
    missing = [k for k in ("mean", "sd", "first", "last")
               if not is_number(period.get(k))]
    if missing:
        check.warn("period_tU_over_L without %s" % ", ".join(missing), rel)
    length = window_length(signals)
    n = signals.get("n_periods")
    mean = period.get("mean")
    if length and is_integer(n) and n > 0 and is_number(mean) \
            and not close_to(mean, length / n):
        check.warn("period_tU_over_L/mean is %.6g, the window gives "
                   "T / n_periods = %.6g" % (mean, length / n), rel)
    if is_number(period.get("sd")) and period["sd"] < 0:
        check.warn("period_tU_over_L/sd is negative", rel)


def check_mode_table(check, rel, data):
    """The energy fractions run up to their cumulative and stop at 0.999."""
    modes = data.get("modes")
    if not isinstance(modes, list) or not modes:
        check.warn("modes.json carries no modes[]", rel)
        return []
    if not (is_number(data.get("total_energy"))
            and data["total_energy"] > 0):
        check.warn("total_energy is %r, not a positive number"
                   % (data.get("total_energy"),), rel)
    running, last = 0.0, None
    for i, mode in enumerate(modes):
        if not isinstance(mode, dict):
            check.warn("modes[%d] is not an object" % i, rel)
            continue
        fraction = mode.get("energy_fraction")
        cumulative = mode.get("cumulative")
        if not (is_number(fraction) and 0.0 <= fraction <= 1.0):
            check.warn("modes[%d]/energy_fraction is %r, not a share "
                       "between 0 and 1" % (i, fraction), rel)
            continue
        running += fraction
        if not is_number(cumulative):
            check.warn("modes[%d]/cumulative is %r, not a number"
                       % (i, cumulative), rel)
            continue
        if abs(cumulative - running) > TRANSIENT_TOLERANCE:
            check.warn("modes[%d]/cumulative is %.6g, the energy fractions "
                       "so far sum to %.6g" % (i, cumulative, running), rel)
        last = cumulative
    if last is not None:
        if last > 1.0 + TRANSIENT_TOLERANCE:
            check.warn("the energy fractions sum to %.6g of total_energy, "
                       "more than all of it" % last, rel)
        elif last < MODES_CUMULATIVE - TRANSIENT_TOLERANCE:
            check.warn("modes[] stops at cumulative %.6g, before %g"
                       % (last, MODES_CUMULATIVE), rel)
    return [m for m in modes if isinstance(m, dict)]


def check_modes(check, root, files, signals):
    """SPEC 4.9.2 since 0.14: the table adds up, the fundamental pair sits
    on the bin of signals.json and every pattern row matches a plane row."""
    rel = "modes/modes.json"
    if rel not in files:
        check.warn("modes/ without modes.json: the decomposition has no "
                   "summary", "modes/")
        return
    data = load_json(root, rel)
    if not isinstance(data, dict):
        check.warn("modes.json does not parse to an object", rel)
        return
    modes = check_mode_table(check, rel, data)

    n_periods = data.get("n_periods")
    if isinstance(signals, dict) and "n_periods" in signals:
        if "n_periods" in data and n_periods != signals["n_periods"]:
            check.warn("n_periods is %r here and %r in signals.json: a "
                       "capsule has one window"
                       % (n_periods, signals["n_periods"]), rel)
        n_periods = signals["n_periods"]
    paired = [m for m in modes if m.get("pair") not in (None, False, "")]
    if paired and is_integer(n_periods) \
            and paired[0].get("st_bin") != n_periods:
        check.warn("the fundamental pair (mode %r) has st_bin %r, the bin "
                   "of signals.json is n_periods = %r"
                   % (paired[0].get("mode"), paired[0].get("st_bin"),
                      n_periods), rel)

    for name in files:
        match = re.match(r"^modes/modes_([A-Za-z0-9_]+)\.csv$", name)
        if not match:
            continue
        plane = "planes/plane_%s.csv" % match.group(1)
        if plane not in files:
            check.warn("no station %s in planes/ to match its rows"
                       % match.group(1), name)
            continue
        rows, plane_rows = data_rows(root, name), data_rows(root, plane)
        if None not in (rows, plane_rows) and rows != plane_rows:
            check.warn("%d rows of patterns, %d rows in %s: a row of a mode "
                       "matches a row of the plane"
                       % (rows, plane_rows, plane), name)
    coefficients = "modes/coefficients.csv"
    phases = "signals/phase_average.csv"
    if coefficients in files and phases in files:
        rows = data_rows(root, coefficients)
        phase_rows = data_rows(root, phases)
        if None not in (rows, phase_rows) and rows != phase_rows:
            check.warn("%d rows of coefficients, %d phases in "
                       "phase_average.csv" % (rows, phase_rows),
                       coefficients)


def check_transient_layers(root, entries):
    check = Check("transient_layers", "The transient layers add up",
                  "SPEC 4.9.1, 4.9.2")
    files = [e.replace("\\", "/") for e in entries]
    has_signals = any(f.startswith("signals/") for f in files)
    has_modes = any(f.startswith("modes/") for f in files)
    if not (has_signals or has_modes):
        check.skip("no signals/ or modes/")
        return check
    signals = load_json(root, "signals/signals.json")
    if isinstance(signals, dict):
        check_period(check, signals)
    if has_modes:
        check_modes(check, root, files, signals)
    return check


def hash_matches(path, recorded):
    """The recorded sha256 is the file's, or that of the same text with LF
    line ends: a checkout that rewrote the line ends of a table has not
    changed the capsule, and the rest of the validator reads it the same."""
    if sha256_of(path) == recorded:
        return True
    if os.path.splitext(path)[1].lower() not in TEXT_SUFFIXES:
        return False
    with open(path, "rb") as handle:
        raw = handle.read()
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest() == recorded


def check_layer_block(flag, root, layer, block, present):
    """One layer folder against its block of the manifest."""
    rel = "manifest.json"
    if not isinstance(block.get("card"), dict):
        flag("%s/card is %r, not the block of the extraction card that asked for "
             "the layer" % (layer, block.get("card")), rel)
    listed = block.get("files")
    if not isinstance(listed, list):
        flag("%s/files is not a list: every file of %s/ has an entry with "
             "its path and sha256" % (layer, layer), rel)
        return
    recorded = {}
    for index, entry in enumerate(listed):
        name = entry.get("file") if isinstance(entry, dict) else None
        if not (isinstance(name, str) and name):
            flag("%s/files/%d names no file" % (layer, index), rel)
            continue
        recorded[name.replace("\\", "/")] = entry
    for name in present:
        entry = recorded.get(name)
        if entry is None:
            flag("not in %s/files of the manifest: every file of the "
                 "folder has its entry" % layer, name)
            continue
        digest = entry.get("sha256")
        if not (isinstance(digest, str) and SHA256_HEX.match(digest)):
            flag("%s/files records no sha256 for %s" % (layer, name), rel)
        elif not hash_matches(os.path.join(root, *name.split("/")), digest):
            flag("the sha256 that %s/files records is not the file's"
                 % layer, name)
        if not name.lower().endswith(".png"):
            continue
        bar = entry.get("colorbar")
        if not isinstance(bar, dict):
            flag("%s/files records no colorbar for %s: a picture whose "
                 "scale is not written down cannot be compared with "
                 "anything" % (layer, name), rel)
            continue
        if not is_span(bar.get("range")):
            flag("the colorbar of %s has no [min, max] range" % name, rel)
        if not (isinstance(bar.get("colormap"), str) and bar["colormap"]):
            flag("the colorbar of %s names no colormap" % name, rel)
    for name in sorted(set(recorded) - set(present)):
        flag("%s/files lists %s, which the capsule does not carry"
             % (layer, name), rel)


def check_layers_recorded(root, entries):
    check = Check("layers_recorded", "The manifest records modes/ and "
                  "snapshots/ and the chain that produced them", "SPEC 4.8")
    files = [e.replace("\\", "/") for e in entries]
    carried = {layer: sorted(f for f in files if f.startswith(layer + "/"))
               for layer in LAYER_DIRS}
    if not any(carried.values()):
        check.skip("no modes/ or snapshots/")
        return check
    flag = since(check, root, SINCE_0_17)
    rel = "manifest.json"
    manifest = load_json(root, rel)
    if not isinstance(manifest, dict):
        flag("the capsule carries %s and no manifest.json that records them"
             % " and ".join(layer + "/" for layer in LAYER_DIRS
                            if carried[layer]), rel)
        return check
    for layer in LAYER_DIRS:
        if not carried[layer]:
            continue
        block = manifest.get(layer)
        if not isinstance(block, dict):
            flag("no '%s' block with card and files: the manifest records "
                 "each layer folder under its name" % layer, rel)
            continue
        check_layer_block(flag, root, layer, block, carried[layer])
    post = manifest.get("postprocess")
    chain = post.get("chain") if isinstance(post, dict) else None
    if not (isinstance(chain, list) and chain):
        flag("postprocess/chain is missing or empty: the tools that "
             "produced the layers outside the adapter are named by path and "
             "sha256, apart from the main chain", rel)
        return check
    for index, tool in enumerate(chain):
        if not isinstance(tool, dict):
            flag("postprocess/chain/%d is not an object" % index, rel)
            continue
        if not (isinstance(tool.get("path"), str) and tool["path"]):
            flag("postprocess/chain/%d names no path" % index, rel)
        digest = tool.get("sha256")
        if not (isinstance(digest, str) and SHA256_HEX.match(digest)):
            flag("postprocess/chain/%d carries no sha256" % index, rel)
    return check


def colorbars(node, trail=()):
    """Every colorbar object in the manifest, with where it sits."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "colorbar" and isinstance(value, dict):
                yield "/".join(trail + (key,)), value
            else:
                for found in colorbars(value, trail + (str(key),)):
                    yield found
    elif isinstance(node, list):
        for i, value in enumerate(node):
            for found in colorbars(value, trail + (str(i),)):
                yield found


def check_signed_range(root, entries):
    check = Check("signed_range", "A signed field is drawn on a range "
                  "symmetric about zero", "SPEC 3.3")
    manifest = load_json(root, "manifest.json")
    marked = [(where, bar) for where, bar in colorbars(manifest)
              if "signed" in bar]
    if not marked:
        check.skip("no colorbar marked signed")
        return check
    for where, bar in marked:
        if not isinstance(bar["signed"], bool):
            check.warn("%s/signed is %r, not true or false"
                       % (where, bar["signed"]), "manifest.json")
            continue
        if not bar["signed"]:
            continue
        span = bar.get("range")
        if not (isinstance(span, list) and len(span) == 2
                and all(is_number(v) for v in span)):
            check.warn("%s: a signed colorbar without a [min, max] range"
                       % where, "manifest.json")
            continue
        low, high = span
        if not (low < 0 < high and abs(low + high)
                <= SIGNED_TOLERANCE * (high - low) / 2.0):
            check.warn("%s: signed, but its range %r is not -a to +a; zero "
                       "sits at mid-scale only on a symmetric range"
                       % (where, span), "manifest.json")
        # New in SPEC 0.15: zero falls inside a level, not between two.
        levels = bar.get("levels")
        if is_integer(levels) and levels > 0 and levels % 2 == 0:
            since(check, root)("%s: signed, and drawn in %d levels; with an "
                               "even number zero is the border between two "
                               "levels. Use an odd one, 255 in an 8-bit PNG"
                               % (where, levels), "manifest.json")
    return check


# New in SPEC 0.30: the key of the field a colorbar shows. A key is letters,
# digits and underscores; the name a solver gives a field has spaces.
FIELD_KEY_FORM = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def colorbar_holders(node, trail=(), image=None):
    """Every object of the manifest that records a colorbar: where it sits,
    the image it describes and the object. The field drawn is written beside
    the colorbar, not inside it. A recipe that names no file describes the
    image of the entry that holds it."""
    if isinstance(node, dict):
        name = node.get("file")
        if isinstance(name, str) and name.lower().endswith(".png"):
            image = name.replace("\\", "/")
        if isinstance(node.get("colorbar"), dict):
            yield "/".join(trail) or "manifest.json", image, node
        for key, value in node.items():
            for found in colorbar_holders(value, trail + (str(key),), image):
                yield found
    elif isinstance(node, list):
        for i, value in enumerate(node):
            for found in colorbar_holders(value, trail + (str(i),), image):
                yield found


def colorbar_images(manifest):
    """[(image, [(where, object), ...])] in the order the manifest gives
    them: several entries may describe one image, and they are read
    together. An entry that names no image stands alone."""
    order, groups = [], {}
    for where, image, holder in colorbar_holders(manifest):
        key = image if image is not None else "entry " + where
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append((where, holder))
    return [(key, groups[key]) for key in order]


def csv_columns(root, rel):
    """The column names of one CSV table: its first line that is neither a
    comment nor empty. None when the file cannot be read."""
    try:
        text, _ = read_text(os.path.join(root, rel))
    except (ValueError, OSError):
        return None
    for line in text.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        return [name.strip() for name in line.split(",")]
    return []


def bare_key(text):
    """A key without its capitals and its underscores."""
    return "".join(c for c in text.lower() if c.isalnum())


def check_colorbar_field(root, entries):
    check = Check("colorbar_field", "Every image with a colorbar names the "
                  "field it shows by its key", "SPEC 3.3")
    if "manifest.json" not in entries:
        check.skip("no manifest.json")
        return check
    images = colorbar_images(load_json(root, "manifest.json"))
    if not images:
        check.skip("no colorbar recorded")
        return check
    flag = since(check, root, SINCE_0_30)
    present = {e.replace("\\", "/"): e for e in entries}
    columns = {}         # column name -> the table that holds it
    for rel in sorted(present):
        if rel.lower().endswith(".csv"):
            for name in csv_columns(root, present[rel]) or []:
                columns.setdefault(name, rel)
    for image, records in images:
        fields = [h["field"] for _, h in records if "field" in h]
        if not fields:
            flag("%s has a colorbar and no field in any entry that "
                 "describes it: a scale that does not say what it measures"
                 % image, "manifest.json")
            continue
        if any(not isinstance(f, str) or not f for f in fields):
            flag("%s: field is %r, not the key of a field"
                 % (image, [f for f in fields
                            if not isinstance(f, str) or not f][0]),
                 "manifest.json")
            continue
        if len(set(fields)) > 1:
            flag("%s is given two fields, %s: the entries that describe one "
                 "image agree" % (image, " and ".join(
                     repr(f) for f in sorted(set(fields)))),
                 "manifest.json")
            continue
        field = fields[0]
        table = os.path.splitext(image)[0] + ".csv"
        if table in present:
            own = csv_columns(root, present[table])
            if own is not None and field not in own:
                flag("%s: field is %r, and %s beside it has no column of "
                     "that name" % (image, field, table), "manifest.json")
        elif not FIELD_KEY_FORM.match(field):
            flag("%s: field is %r, not a key: an image with no table of "
                 "its own still names the field by its key, in letters, "
                 "digits and underscores" % (image, field), "manifest.json")
        elif field not in columns:
            near = sorted(name for name in columns
                          if bare_key(name) == bare_key(field))
            if near:
                flag("%s: field is %r, and %s writes that field %r: the "
                     "key is the name of the column"
                     % (image, field, columns[near[0]], near[0]),
                     "manifest.json")
    return check


def header_lines(text):
    """The comment lines a CSV opens with. A blank line among them does not
    end the header: a file whose CRLF line ends were written in text mode
    on Windows carries one after every line."""
    lines = []
    for line in text.splitlines():
        if not line.strip():
            continue
        if not line.startswith("#"):
            break
        lines.append(line)
    return lines


def check_plane_formation(root, entries):
    check = Check("plane_formation", "Every table of a field says how its "
                  "values were formed", "SPEC 3.6, 4.3, 4.3.1, 4.4")
    names = [e.replace("\\", "/") for e in entries]
    targets = [n for n in names
               if (n.startswith(("planes/", "lines/"))
                   and n.lower().endswith(".csv"))
               or n == "samples.csv"]
    if not targets:
        check.skip("no plane or line CSV and no samples.csv")
        return check
    for rel in targets:
        # lines/ arrived with 0.16, the rest of the rule with 0.15.
        flag = since(check, root, SINCE_0_16 if rel.startswith("lines/")
                     else SINCE_0_15)
        try:
            text, _ = read_text(os.path.join(root, *rel.split("/")))
        except (ValueError, OSError):
            continue  # the encoding check reports it
        if not any(FORMATION.search(line) for line in header_lines(text)):
            flag("the header does not say how the values were formed: one "
                 "instant, 'instantaneous at iteration <n>', or a statistic "
                 "of 4.2.2 and its span, 'time_mean over tU/D <a> to <b>'. "
                 "A reader given no statement supplies one", rel)
        if rel == "samples.csv":
            effective_size(check, root, rel, text)
    return check


N_EFF = re.compile(r"\bn_eff\s+(\d+(?:\.(\d+))?)\b")


def effective_size(check, root, rel, text):
    """SPEC 4.4 since 0.23: the header gives n_eff, (sum w)^2 / sum(w^2)
    over the weight column, and the value is the one the column gives at
    the precision written."""
    head = header_lines(text)
    found = [N_EFF.search(line) for line in head]
    found = [m for m in found if m]
    rows = [line for line in text.splitlines()
            if line.strip() and not line.lstrip().startswith("#")]
    if not found:
        since(check, root, SINCE_0_23)(
            "the header does not give n_eff, the effective size of the "
            "sample over its weight column (4.4)", rel)
        return
    columns = [c.strip() for c in rows[0].split(",")] if rows else []
    weights = [i for i, c in enumerate(columns) if "weight" in c]
    if len(weights) != 1:
        check.error("the header gives n_eff and the table has %d weight "
                    "columns, not one (4.4)" % len(weights), rel)
        return
    k = weights[0]
    try:
        w = [float(line.split(",")[k]) for line in rows[1:]]
    except (ValueError, IndexError):
        return  # csv_header reports a malformed table
    total, squares = sum(w), sum(x * x for x in w)
    if squares <= 0:
        return
    computed = total * total / squares
    declared = float(found[0].group(1))
    places = len(found[0].group(2) or "")
    if abs(declared - computed) > 0.5 * 10 ** -places + 1e-9:
        check.error("the header gives n_eff %s and the weight column %s gives "
                    "%.4g (4.4)" % (found[0].group(1), columns[k], computed),
                    rel)


# SPEC 4.5.1: the critical points of the wall friction on a closed body.
WALL_KINDS = ("node", "focus", "saddle", "degenerate")
WALL_ROLES = ("attachment", "separation")
WALL_SAMPLING = ("cell", "node")
# SPEC 4.2.2: the names a statistic takes.
WALL_STATISTICS = ("iteration_mean", "window_min", "window_max",
                   "window_min_max", "instantaneous", "time_mean", "time_rms",
                   "phase_mean")
# The characteristic a basis implies, where the words fix it.
WALL_BASES = {"closed body, one piece, no holes": 2}


# SPEC 3.6 since 0.27: what the manifest says in words about how the
# values were formed is what summary.json holds.
FORMED_NUMBER = r"(\d+(?:\.\d+)?)"
FORMED_SPAN_TIME = re.compile(r"tU/\w+\s+%s\s+to\s+%s"
                              % (FORMED_NUMBER, FORMED_NUMBER))
FORMED_SPAN_ITERATIONS = re.compile(r"iterations\s+(\d+)\s*(?:to|-)\s*(\d+)")
FORMED_AT_ITERATION = re.compile(r"\bat iteration\s+(\d+)")
FORMED_AT_TIME = re.compile(r"\binstantaneous\b[^|]*?\btU/\w+\s+%s"
                            % FORMED_NUMBER)
# A state written after not, non or no is denied, not named: "flow not
# stationary" is the prose of not_stationary.
FORMED_NEGATED = re.compile(r"(?:^|\W)(?:not|non|no)[\s-]+$", re.IGNORECASE)


def as_written(text, value):
    """True when the text is the value at the decimals it was written
    with: 104.7 is 104.698, and 100 is not 105.521."""
    places = len(text.partition(".")[2])
    return abs(float(text) - value) <= 0.5 * 10 ** -places + 1e-9


def values_of_keys(node, suffix):
    """Every value in a parsed JSON tree whose key ends in the suffix."""
    found = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key.endswith(suffix):
                found.append(value)
            found += values_of_keys(value, suffix)
    elif isinstance(node, list):
        for value in node:
            found += values_of_keys(value, suffix)
    return found


def check_formation_agrees(root, entries):
    check = Check("formation_agrees", "What the manifest says about how "
                  "the values were formed is what summary.json holds",
                  "SPEC 3.6, 4.8")
    names = {e.replace("\\", "/") for e in entries}
    rel = "manifest.json"
    manifest = load_json(root, rel) if rel in names else None
    summary = load_json(root, "summary.json") \
        if "summary.json" in names else None
    body = manifest.get("body") if isinstance(manifest, dict) else None
    formation = body.get("formation") if isinstance(body, dict) else None
    if not isinstance(formation, dict) or not isinstance(summary, dict):
        check.skip("no formation in the body of manifest.json")
        return check
    flag = since(check, root, SINCE_0_27)
    scalars, fields = [value if isinstance(value, str) else ""
                       for value in (formation.get("scalars"),
                                     formation.get("fields"))]
    spans = [span for span in values_of_keys(summary, "window_tU_over_L")
             if isinstance(span, list) and len(span) == 2
             and all(is_number(end) for end in span)]
    for start, end in FORMED_SPAN_TIME.findall(scalars):
        if spans and not any(as_written(start, span[0])
                             and as_written(end, span[1]) for span in spans):
            flag("body/formation/scalars gives tU %s to %s, and no span of "
                 "summary.json is that one: %s" % (start, end, ", ".join(
                     sorted({"%.6g to %.6g" % tuple(span)
                             for span in spans}))), rel)
    lengths = sorted({count for count
                      in values_of_keys(summary, "_window_iterations")
                      if isinstance(count, int)
                      and not isinstance(count, bool)})
    for start, end in FORMED_SPAN_ITERATIONS.findall(scalars):
        covered = int(end) - int(start) + 1
        if lengths and covered not in lengths:
            flag("body/formation/scalars gives iterations %s to %s, %d of "
                 "them, and the spans of summary.json hold %s"
                 % (start, end, covered,
                    ", ".join(str(count) for count in lengths)), rel)
    block = summary.get("convergence")
    block = block if isinstance(block, dict) else {}
    last = block.get("iterations")
    for name, text in (("scalars", scalars), ("fields", fields)):
        for at in FORMED_AT_ITERATION.findall(text):
            if isinstance(last, int) and not isinstance(last, bool) \
                    and int(at) != last:
                flag("body/formation/%s says iteration %s, and the run of "
                     "summary.json stopped at %d" % (name, at, last), rel)
    # 4.2 since 0.28: an instant given as a time is the end of the run or
    # one of the instants it declares.
    step = summary.get("time_step")
    finish = step.get("end_tU_over_L") if isinstance(step, dict) else None
    times = [time for time in [finish]
             + list(declared_instants(summary).values()) if is_number(time)]
    for at in FORMED_AT_TIME.findall(fields):
        if is_number(finish) and not any(as_written(at, time)
                                         for time in times):
            since(check, root, SINCE_0_28)(
                "body/formation/fields says tU %s, and the run of "
                "summary.json ends at %.6g and declares no instant there"
                % (at, finish), rel)
    if "instantaneous" in fields and not (
            FORMED_AT_ITERATION.search(fields)
            or FORMED_AT_TIME.search(fields)):
        flag("body/formation/fields says instantaneous and gives no "
             "iteration and no time", rel)
    regime = body.get("regime")
    regime = regime.get("value") if isinstance(regime, dict) else regime
    regime = regime if isinstance(regime, str) else ""
    named = [status for status in CONVERGENCE_STATUSES
             if any(not FORMED_NEGATED.search(regime[:match.start()])
                    for match in re.finditer(r"(?<!\w)%s(?!\w)" % status,
                                             regime))]
    status = block.get("status")
    if isinstance(status, str) and named and status not in named:
        flag("body/regime names %s, and convergence/status in summary.json "
             "is %s" % (" and ".join(named), status), rel)
    return check


# SPEC 4.2 since 0.28: instants, the stations of a run in time.
INSTANT_TOKEN = re.compile(r"^t(\d+(?:p\d+)?)$")
INSTANT_IN_KEY = re.compile(r"_(t\d+(?:p\d+)?)(?=_|$)")
INSTANT_IN_STEM = re.compile(r"_(t\d+(?:p\d+)?)$")
INSTANT_IN_HEADER = re.compile(r"\binstantaneous at tU/L\s+%s" % FORMED_NUMBER)
INSTANT_FOLDERS = ("planes", "lines", "spectra")
# More instants than these follow the run, and its history stays outside.
INSTANTS_MOST = 4


def declared_instants(summary):
    """The instants summary.json lists: token -> tU_over_L."""
    listed = summary.get("instants") if isinstance(summary, dict) else None
    found = {}
    for entry in listed if isinstance(listed, list) else []:
        if isinstance(entry, dict) and isinstance(entry.get("token"), str):
            found[entry["token"]] = entry.get("tU_over_L")
    return found


def instant_keys(node, trail=()):
    """Every key of summary.json that carries the token of an instant,
    with where it sits and the statistic it declares, if any."""
    if isinstance(node, dict):
        for key, value in node.items():
            if not trail and key == "instants":
                continue
            match = INSTANT_IN_KEY.search(str(key))
            if match:
                ends = str(key).endswith(match.group(1))
                yield (match.group(1), "/".join(trail + (str(key),)),
                       node.get("%s_statistic" % key) if ends else None)
            for found in instant_keys(value, trail + (str(key),)):
                yield found
    elif isinstance(node, list):
        for i, value in enumerate(node):
            for found in instant_keys(value, trail + (str(i),)):
                yield found


def is_transient(root, summary):
    """True when summary.json or the layers say the run marched in time."""
    if not isinstance(summary, dict):
        return False
    return (isinstance(summary.get("time_step"), dict)
            or isinstance(summary.get("instants"), list)
            or time_accurate(summary)
            or isinstance(load_json(root, "signals/signals.json"), dict))


def ends_by_design(summary):
    """True when the run says at what time it ended (4.2): it stopped at a
    time set before it started, and may leave convergence out."""
    step = summary.get("time_step") if isinstance(summary, dict) else None
    return isinstance(step, dict) and is_number(step.get("end_tU_over_L"))


def check_instants(root, entries):
    check = Check("instants", "Every instant a capsule is read at is "
                  "declared, and its tables say it", "SPEC 4.2")
    rel = "summary.json"
    names = sorted(e.replace("\\", "/") for e in entries)
    summary = load_json(root, rel) if rel in names else None
    if not isinstance(summary, dict):
        check.skip("no summary.json")
        return check
    used = list(instant_keys(summary))
    tables = []
    for name in names:
        folder, _, base = name.partition("/")
        if folder in INSTANT_FOLDERS and base.endswith(".csv"):
            match = INSTANT_IN_STEM.search(base[:-4])
            if match:
                tables.append((match.group(1), name))
    listed = summary.get("instants")
    if listed is None and not used and not tables:
        check.skip("no instants")
        return check
    flag = since(check, root, SINCE_0_28)
    if not isinstance(listed, list):
        if listed is not None:
            flag("instants is not a list of instants", rel)
        listed = []
    seen = set()
    for i, entry in enumerate(listed):
        token = entry.get("token") if isinstance(entry, dict) else None
        match = INSTANT_TOKEN.match(token) if isinstance(token, str) else None
        if not match:
            flag("instants/%d has no token of the form t<time>: %r"
                 % (i, token), rel)
            continue
        if token in seen:
            flag("instants lists %s twice" % token, rel)
        seen.add(token)
        time = entry.get("tU_over_L")
        if not is_number(time):
            flag("instants/%d (%s) has no tU_over_L, the time of the step "
                 "that was read" % (i, token), rel)
        elif not as_written(match.group(1).replace("p", "."), time):
            flag("instants/%d: the token %s is not its tU_over_L %.6g"
                 % (i, token, time), rel)
        reason = entry.get("reason")
        if not (isinstance(reason, str) and reason.strip()):
            flag("instants/%d (%s) has no reason: one line saying why the "
                 "instant was chosen" % (i, token), rel)
    if len(listed) > INSTANTS_MOST:
        flag("%d instants: more than %d follow the run, and its history "
             "stays outside the capsule (4.9)"
             % (len(listed), INSTANTS_MOST), rel)
    declared = declared_instants(summary)
    missing = {}
    for token, where, statistic in used:
        if token not in declared:
            missing.setdefault(token, where)
        elif statistic is not None and statistic != "instantaneous":
            flag("%s is read at an instant and its statistic is %r, not "
                 "instantaneous" % (where, statistic), rel)
    for token in sorted(missing):
        flag("%s carries the token %s, and instants does not list it"
             % (missing[token], token), rel)
    for token, name in tables:
        if token not in declared:
            flag("the stem ends in %s, and instants does not list it"
                 % token, name)
            continue
        try:
            text, _ = read_text(os.path.join(root, name))
        except (ValueError, OSError):
            continue
        said = INSTANT_IN_HEADER.search(" ".join(header_lines(text)))
        if not said:
            flag("the header does not say instantaneous at tU/L <time>",
                 name)
        elif is_number(declared[token]) \
                and not as_written(said.group(1), declared[token]):
            flag("the header says tU/L %s, and %s is read at %.6g"
                 % (said.group(1), token, declared[token]), name)
    return check


def expected_blocks(node, trail=()):
    """Every <name>_expected block of summary.json, with its parent."""
    if isinstance(node, dict):
        for key, value in node.items():
            if isinstance(value, dict) and str(key).endswith("_expected"):
                yield node, str(key), value, "/".join(trail + (str(key),))
            for found in expected_blocks(value, trail + (str(key),)):
                yield found
    elif isinstance(node, list):
        for i, value in enumerate(node):
            for found in expected_blocks(value, trail + (str(i),)):
                yield found


def check_expected_values(root, entries):
    check = Check("expected_values", "The value of a source carried beside "
                  "a scalar names its source, and the difference is the "
                  "difference", "SPEC 4.2")
    rel = "summary.json"
    summary = load_json(root, rel) if rel in entries else None
    flag = since(check, root, SINCE_0_28)
    read = 0
    for parent, key, block, where in expected_blocks(summary):
        history = key.endswith("_history_expected")
        scalar = parent.get(key[:-len("_expected")])
        if not history and not (is_number(scalar)
                                and not isinstance(scalar, bool)):
            # regime_expected and its like hold a state, not a number: 4.2.3.
            continue
        read += 1
        ref = block.get("ref")
        if not (isinstance(ref, str) and ref.strip()):
            flag("%s has no ref: the source, so that a reader can find it"
                 % where, rel)
        if history:
            distance = block.get("rms_difference")
            if not (is_number(distance) and distance >= 0):
                flag("%s/rms_difference is %r, not a distance"
                     % (where, distance), rel)
            if not is_span(block.get("window_tU_over_L")):
                flag("%s has no window_tU_over_L, the span the two "
                     "histories were compared over" % where, rel)
            samples = block.get("samples")
            if not (is_integer(samples) and samples > 0):
                flag("%s/samples is %r, not a count of instants"
                     % (where, samples), rel)
            continue
        value, difference = block.get("value"), block.get("difference")
        if not is_number(value):
            flag("%s/value is %r, not the number of the source"
                 % (where, value), rel)
        elif not is_number(difference):
            flag("%s has no difference, the scalar minus value" % where, rel)
        elif abs(difference - (scalar - value)) > 1e-12 \
                + TRANSIENT_TOLERANCE * max(abs(scalar), abs(value)):
            flag("%s/difference is %.6g, and the scalar minus value is %.6g"
                 % (where, difference, scalar - value), rel)
    if not read:
        check.skip("no expected values")
    return check


# SPEC 4.9.4 since 0.28: the spectrum in space of a run in a periodic box.
SPECTRUM_NAME = re.compile(r"^spectra/energy_(t\d+(?:p\d+)?)\.csv$")
SPECTRUM_COLUMNS = ["wavenumber", "energy"]
SPECTRUM_SUM = re.compile(r"\brows add up to\s+([A-Za-z0-9_.]+)")
SPECTRUM_WIDTH = re.compile(r"\bshells of width\s+%s" % FORMED_NUMBER)
SPECTRUM_OUTSIDE = re.compile(r"%s of the energy outside" % FORMED_NUMBER)
SPECTRUM_TOLERANCE = 0.01


def table_of_numbers(text):
    """The names and the rows of numbers of a capsule CSV, or None."""
    lines = [line for line in text.splitlines()
             if line.strip() and not line.startswith("#")]
    if not lines:
        return None
    try:
        return ([name.strip() for name in lines[0].split(",")],
                [[float(cell) for cell in line.split(",")]
                 for line in lines[1:]])
    except ValueError:
        return None


def named_scalar(summary, name):
    """The number a key names in summary.json: a dotted path from the root,
    or a key that sits in one place only."""
    if "." in name:
        found = [resolve_key(summary, name)]
    else:
        found = values_of_exact_key(summary, name)
    found = [v for v in found if is_number(v) and not isinstance(v, bool)]
    return found[0] if len(found) == 1 else None


def values_of_exact_key(node, name):
    """Every value in a parsed JSON tree under a key of that name."""
    found = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key == name:
                found.append(value)
            found += values_of_exact_key(value, name)
    elif isinstance(node, list):
        for value in node:
            found += values_of_exact_key(value, name)
    return found


def check_spectra(root, entries):
    check = Check("spectra", "A spectrum in space adds up to the kinetic "
                  "energy of its instant", "SPEC 4.9.4")
    names = sorted(e.replace("\\", "/") for e in entries)
    tables = [name for name in names if SPECTRUM_NAME.match(name)]
    flag = since(check, root, SINCE_0_28)
    other = "signals/spectrum.csv"
    if other in names:
        try:
            table = table_of_numbers(read_text(os.path.join(root, other))[0])
        except (ValueError, OSError):
            table = None
        if table and "wavenumber" in table[0]:
            flag("a column wavenumber: this file is the spectrum in "
                 "frequency of a periodic run (4.9.1), and a spectrum in "
                 "space is spectra/energy_<token>.csv", other)
        elif not tables:
            check.skip("no spectra/")
            return check
    elif not tables:
        check.skip("no spectra/")
        return check
    summary = load_json(root, "summary.json")
    for name in tables:
        try:
            text, _ = read_text(os.path.join(root, name))
        except (ValueError, OSError):
            continue
        table = table_of_numbers(text)
        if not table or table[0] != SPECTRUM_COLUMNS:
            flag("the columns are not %s, numbers in every row"
                 % ",".join(SPECTRUM_COLUMNS), name)
            continue
        header = " ".join(header_lines(text))
        key, width = SPECTRUM_SUM.search(header), SPECTRUM_WIDTH.search(header)
        if not key or not width:
            flag("the header does not say the width of a shell and the key "
                 "the rows add up to: shells of width <number>, rows add "
                 "up to <key>", name)
            continue
        target = named_scalar(summary, key.group(1).rstrip("."))
        if target is None:
            flag("the rows add up to %s, and summary.json holds no one "
                 "number under that key" % key.group(1), name)
            continue
        outside = SPECTRUM_OUTSIDE.search(header)
        inside = 1.0 - (float(outside.group(1)) if outside else 0.0)
        total = sum(row[1] for row in table[1]) * float(width.group(1))
        if abs(total - target * inside) > SPECTRUM_TOLERANCE * abs(target):
            flag("the rows add up to %.6g, and %s less the share outside "
                 "is %.6g" % (total, key.group(1), target * inside), name)
    return check


# SPEC 4.2 since 0.28: the block energy of a box with no body. Three of its
# rows are formed from the others, and are formed again here.
ENERGY_TOLERANCE = 0.005


def near(value, target, tolerance=ENERGY_TOLERANCE):
    return abs(value - target) <= 1e-12 + tolerance * abs(target)


def check_energy_block(root, entries):
    check = Check("energy_block", "The energy block of a box with no body "
                  "agrees with itself", "SPEC 4.2")
    rel = "summary.json"
    summary = load_json(root, rel) if rel in entries else None
    block = summary.get("energy") if isinstance(summary, dict) else None
    if not isinstance(block, dict):
        check.skip("no energy block")
        return check
    flag = since(check, root, SINCE_0_28)
    reference, mesh = summary.get("reference"), summary.get("mesh")
    reynolds = reference.get("re") if isinstance(reference, dict) else None
    cell = mesh.get("cell_over_L") if isinstance(mesh, dict) else None
    reynolds = reynolds if is_number(reynolds) and reynolds > 0 else None
    cell = cell if is_number(cell) and cell > 0 else None

    def number(name):
        value = block.get(name)
        return value if is_number(value) and not isinstance(value, bool) \
            else None

    suffixes = {""}
    for key in block:
        match = INSTANT_IN_STEM.search(str(key))
        if match:
            suffixes.add("_" + match.group(1))
    for suffix in sorted(suffixes):
        resolved = number("dissipation_resolved" + suffix)
        rate = number("dissipation_dkdt" + suffix)
        enstrophy = number("enstrophy" + suffix)
        share = number("dissipation_numerical_fraction" + suffix)
        size = number("cell_over_kolmogorov" + suffix)
        if None not in (resolved, enstrophy, reynolds) \
                and not near(resolved, 2 * enstrophy / reynolds):
            flag("energy/dissipation_resolved%s is %.6g, and twice enstrophy"
                 "%s over reference/re is %.6g"
                 % (suffix, resolved, suffix, 2 * enstrophy / reynolds), rel)
        if None not in (share, rate, resolved) and rate != 0 \
                and abs(share - (rate - resolved) / rate) > ENERGY_TOLERANCE:
            flag("energy/dissipation_numerical_fraction%s is %.6g, and the "
                 "share of dissipation_dkdt%s that dissipation_resolved%s "
                 "does not account for is %.6g"
                 % (suffix, share, suffix, suffix, (rate - resolved) / rate),
                 rel)
        formed = [cell * reynolds ** 0.75 * taken ** 0.25
                  for taken in (rate, resolved)
                  if None not in (cell, reynolds, taken) and taken > 0]
        if size is not None and formed \
                and not any(near(size, value) for value in formed):
            flag("energy/cell_over_kolmogorov%s is %.6g, and mesh/"
                 "cell_over_L times re to the 3/4 times the dissipation to "
                 "the 1/4 is %s" % (suffix, size, " or ".join(
                     "%.6g" % value for value in formed)), rel)
    return check


# SPEC 4.2, 4.8 since 0.28: what a transient run was solved with, and what
# it cost.
COST_TOLERANCE = 0.01


def check_numerics_cost(root, entries):
    check = Check("numerics_cost", "A transient run says what it was "
                  "solved with, and its cost is the cost it says",
                  "SPEC 4.2, 4.8")
    rel = "summary.json"
    summary = load_json(root, rel) if rel in entries else None
    manifest = load_json(root, "manifest.json") \
        if "manifest.json" in entries else None
    if not isinstance(summary, dict):
        check.skip("no summary.json")
        return check
    numerics = summary.get("numerics")
    cost = manifest.get("cost") if isinstance(manifest, dict) else None
    if numerics is None and cost is None and not is_transient(root, summary):
        check.skip("not a transient run")
        return check
    flag = since(check, root, SINCE_0_28)
    if not isinstance(numerics, dict):
        if is_transient(root, summary):
            flag("a transient run without numerics: the orders, the limiter "
                 "and the inner iterations it was solved with", rel)
        numerics = {}
    else:
        limiter = numerics.get("limiter")
        if not (isinstance(limiter, str) and limiter.strip()):
            flag("numerics/limiter is empty: none, or one line naming what "
                 "limits the gradients or the fluxes", rel)
    if isinstance(cost, dict):
        each = cost.get("core_seconds_per_cell_iteration")
        mesh, step = summary.get("mesh"), summary.get("time_step")
        terms = (("cost/core_seconds", cost.get("core_seconds")),
                 ("mesh/cells", mesh.get("cells")
                  if isinstance(mesh, dict) else None),
                 ("time_step/steps", step.get("steps")
                  if isinstance(step, dict) else None),
                 ("numerics/inner_iterations",
                  numerics.get("inner_iterations")))
        missing = [name for name, value in terms
                   if not (is_number(value) and value > 0)]
        if is_number(each) and missing:
            flag("cost/core_seconds_per_cell_iteration cannot be formed "
                 "again: no %s" % ", ".join(missing), "manifest.json")
        elif is_number(each):
            total, cells, steps, inner = (value for _, value in terms)
            formed = total / (cells * steps * inner)
            if not near(each, formed, COST_TOLERANCE):
                flag("cost/core_seconds_per_cell_iteration is %.6g, and "
                     "core_seconds over the cells, the time steps and the "
                     "inner iterations is %.6g" % (each, formed),
                     "manifest.json")
    return check


def check_wall_topology(root, entries):
    check = Check("wall_topology", "The critical points of the wall friction "
                  "add up and are counted as the block says", "SPEC 4.5.1")
    if "features.json" not in [e.replace("\\", "/") for e in entries]:
        check.skip("no features.json")
        return check
    rel = "features.json"
    data = load_json(root, rel)
    if not isinstance(data, dict) or "wall_topology" not in data:
        check.skip("no wall_topology block")
        return check
    block = data["wall_topology"]
    if not isinstance(block, dict):
        check.error("wall_topology is not an object", rel)
        return check

    def number(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool)

    surface = block.get("surface")
    if not (isinstance(surface, list) and surface
            and all(isinstance(n, str) and n.strip() for n in surface)):
        check.error("wall_topology/surface is not a list of the surface names", rel)
    if block.get("sampling") not in WALL_SAMPLING:
        check.error("wall_topology/sampling is %r, the SPEC allows %s"
                    % (block.get("sampling"), " or ".join(WALL_SAMPLING)), rel)
    for key in ("field", "statistic", "basis", "edge_convention"):
        if not (isinstance(block.get(key), str) and block[key].strip()):
            check.error("wall_topology/%s is missing or empty" % key, rel)
    chi = block.get("euler_characteristic")
    if not isinstance(chi, int) or isinstance(chi, bool):
        check.error("wall_topology/euler_characteristic is not an integer", rel)
        chi = None
    basis = block.get("basis")
    if chi is not None and basis in WALL_BASES and WALL_BASES[basis] != chi:
        check.error("wall_topology/basis is %r, whose characteristic is %d, and "
                    "euler_characteristic is %d" % (basis, WALL_BASES[basis], chi), rel)

    # The reference length of the case names every position and distance key:
    # x_<L>, y_<L>, z_<L> and merge_distance_<L>, one <L> throughout (3.1).
    suffix = None
    thresholds = block.get("thresholds")
    if not isinstance(thresholds, dict):
        check.error("wall_topology/thresholds is not an object", rel)
    else:
        merge = [k for k in thresholds if k.startswith("merge_distance_")]
        if len(merge) != 1 or not number(thresholds.get(merge[0])):
            check.error("wall_topology/thresholds carries no merge_distance_<L>: "
                        "the cancelling distance travels with the block (4.5)", rel)
        else:
            suffix = merge[0][len("merge_distance_"):]
        for key in ("sharp_edge_deg", "focus_swirl_min"):
            if not number(thresholds.get(key)):
                check.error("wall_topology/thresholds/%s is missing: the "
                            "threshold travels with the block (4.5)" % key, rel)

    statistic = block.get("statistic")
    if isinstance(statistic, str) and statistic.strip():
        if statistic not in WALL_STATISTICS:
            check.error("wall_topology/statistic is %r, not a name of 4.2.2 "
                        "(3.6)" % statistic, rel)
        elif statistic != "instantaneous":
            pair = block.get("window_tU_over_L")
            spanned = number(block.get("window_iterations")) or (
                isinstance(pair, list) and len(pair) == 2
                and all(number(v) for v in pair) and pair[0] < pair[1])
            if not spanned or not number(block.get("n_windows")):
                check.error("wall_topology/statistic is %s and the block does not "
                            "say its span: window_iterations, or window_tU_over_L "
                            "as a pair [a, b], and n_windows (4.2.2)"
                            % statistic, rel)

    cancelled = block.get("cancelled_pairs")
    if not (isinstance(cancelled, int) and not isinstance(cancelled, bool)
            and cancelled >= 0):
        check.error("wall_topology/cancelled_pairs is not a count", rel)
    for word in ("consistent", "complete"):
        if word in block:
            check.warn("wall_topology/%s: the block promises completeness up to "
                       "the cancelled pairs, in 4.5.1's words, not by a flag" % word, rel)

    points = block.get("points")
    if not isinstance(points, list):
        check.error("wall_topology/points is not a list", rel)
        return check
    tally = {"nodes": 0, "foci": 0, "saddles": 0, "on_edge": 0, "degenerate": 0}
    index_total = 0
    for i, p in enumerate(points):
        where = "wall_topology/points[%d]" % i
        if not isinstance(p, dict):
            check.error("%s is not an object" % where, rel)
            continue
        kind = p.get("kind")
        if kind not in WALL_KINDS:
            check.error("%s/kind is %r, the SPEC allows %s"
                        % (where, kind, ", ".join(WALL_KINDS)), rel)
            continue
        index = p.get("index")
        whole = isinstance(index, int) and not isinstance(index, bool)
        if whole:
            index_total += index
        if kind == "degenerate":
            if not (whole and abs(index) >= 2):
                check.error("%s: a degenerate point carries an index of 2 or "
                            "more in size, not %r" % (where, index), rel)
            check.warn("%s: a degenerate point of index %r, where the mesh "
                       "cannot tell apart the points it stands for"
                       % (where, index), rel)
        else:
            want = -1 if kind == "saddle" else 1
            if index != want:
                check.error("%s: a %s has index %d, not %r"
                            % (where, kind, want, index), rel)
        if kind in ("saddle", "degenerate"):
            if "role" in p:
                check.error("%s: a %s has no role" % (where, kind), rel)
        elif p.get("role") not in WALL_ROLES:
            check.error("%s/role is %r, a %s is %s"
                        % (where, p.get("role"), kind, " or ".join(WALL_ROLES)), rel)
        if suffix:
            for axis in ("x", "y", "z"):
                key = "%s_%s" % (axis, suffix)
                if not number(p.get(key)):
                    check.error("%s/%s is not a number: positions use the "
                                "reference length of merge_distance_%s"
                                % (where, key, suffix), rel)
        on_edge = p.get("on_edge")
        if not isinstance(on_edge, bool):
            check.error("%s/on_edge is not true or false" % where, rel)
        elif on_edge:
            tally["on_edge"] += 1
            if kind == "focus":
                check.error("%s: a focus on a sharp edge; the edge convention "
                            "allows only nodes and saddles there" % where, rel)
        tau = p.get("tau_over_max")
        if not (number(tau) and 0.0 <= tau <= 1.0):
            check.error("%s/tau_over_max is not a ratio between 0 and 1" % where, rel)
        tally[{"node": "nodes", "focus": "foci", "saddle": "saddles",
               "degenerate": "degenerate"}[kind]] += 1

    counts = block.get("counts")
    if not isinstance(counts, dict):
        check.error("wall_topology/counts is not an object", rel)
    else:
        for key, n in tally.items():
            if key == "degenerate" and n == 0 and key not in counts:
                continue
            if counts.get(key) != n:
                check.error("wall_topology/counts/%s is %r and points hold %d"
                            % (key, counts.get(key), n), rel)
    index_sum = block.get("index_sum")
    if index_sum != index_total:
        check.error("wall_topology/index_sum is %r and the indices of points add "
                    "up to %d" % (index_sum, index_total), rel)
    elif chi is not None and index_sum != chi:
        check.error("wall_topology/index_sum is %d and euler_characteristic %d: on "
                    "a closed mesh they are equal whatever the field, so the mesh "
                    "is not the body that basis describes" % (index_sum, chi), rel)
    return check


def check_line_tables(root, entries):
    check = Check("line_tables", "Every line is named by the coordinates "
                  "it holds and opens with a header that closes its world",
                  "SPEC 4.3.1")
    targets = [n for n in (e.replace("\\", "/") for e in entries)
               if n.startswith("lines/")]
    if not targets:
        check.skip("no lines/")
        return check
    flag = since(check, root, SINCE_0_16)
    for rel in targets:
        stem = os.path.splitext(rel.split("/", 1)[1])[0]
        if stem == "line" or not LINE_STEM.match(stem):
            flag("the stem %r does not name the coordinates held constant, "
                 "in the order x, y, z: line_x2, line_x2_y0, line_xm1"
                 % stem, rel)
        try:
            text, _ = read_text(os.path.join(root, *rel.split("/")))
        except (ValueError, OSError):
            continue  # the encoding check reports it
        header = header_lines(text)
        if not header:
            flag("first line is not a comment header", rel)
            continue
        segments = [s.strip() for s in header[0].lstrip("#").split("|")]
        missing = []
        if "nondimensional" not in header[0].lower():
            missing.append("that the values are nondimensional")
        if not any("spacing" in s for s in segments):
            missing.append("spacing")
        if not any(re.search(r"\d+\s+of\s+\d+\s+points", s)
                   for s in segments):
            missing.append("points returned of points requested")
        if not any("%" in s for s in segments):
            missing.append("field precision")
        if missing:
            flag("header omits %s" % ", ".join(missing), rel)
    return check


def spans(node, trail=()):
    """Every span a summary.json declares for a statistic, with where it
    sits: _window_iterations as a count, _window_tU_over_L as a pair.
    convergence describes the gate, candidates what was not published and
    discretization another study, so their windows are left out."""
    if isinstance(node, dict):
        for key, value in node.items():
            if not trail and key in ("convergence", "candidates",
                                     "discretization"):
                continue
            where = "/".join(trail + (str(key),))
            if key == "window_iterations" \
                    or key.endswith("_window_iterations"):
                if is_number(value):
                    yield ("iterations", (float(value),)), where
            elif key == "window_tU_over_L" \
                    or key.endswith("_window_tU_over_L"):
                if isinstance(value, list) and len(value) == 2 \
                        and all(is_number(v) for v in value):
                    yield ("tU_over_L", tuple(float(v) for v in value)), where
            else:
                for found in spans(value, trail + (str(key),)):
                    yield found
    elif isinstance(node, list):
        for i, value in enumerate(node):
            for found in spans(value, trail + (str(i),)):
                yield found


def same_span(a, b):
    return a[0] == b[0] and all(
        abs(x - y) <= SPAN_TOLERANCE * max(1.0, abs(x), abs(y))
        for x, y in zip(a[1], b[1]))


def written_span(span):
    kind, values = span
    if kind == "iterations":
        return "%g iterations" % values[0]
    return "tU/L %g to %g" % values


def check_window_consistency(root, entries):
    check = Check("window_consistency", "The statistics share one span, or "
                  "windows_note says which use which", "SPEC 4.2.2, 4.9.1")
    data = load_json(root, "summary.json")
    if not isinstance(data, dict):
        check.skip("no summary.json that parses")
        return check
    found = [(span, "summary.json " + where) for span, where in spans(data)]
    signals = load_json(root, "signals/signals.json")
    if isinstance(signals, dict):
        found += [(span, "signals/signals.json " + where)
                  for span, where in spans(signals)]
    if not found:
        check.skip("no statistic declares a span")
        return check
    flag = since(check, root)
    note = data.get("windows_note")
    if "windows_note" in data and not (isinstance(note, str)
                                       and note.strip()):
        flag("windows_note is %r, not a sentence" % (note,), "summary.json")
    distinct = []
    for span, where in found:
        for group in distinct:
            if same_span(group[0], span):
                group[2] += 1
                break
        else:
            distinct.append([span, where, 1])
    if len(distinct) > 1 and not (isinstance(note, str) and note.strip()):
        flag("%d different spans and no windows_note: %s. One sentence in "
             "summary.json says which quantities use which span and why"
             % (len(distinct),
                "; ".join("%s (%s, %d key%s)"
                          % (written_span(span), where, n,
                             "" if n == 1 else "s")
                          for span, where, n in distinct[:4])),
             "summary.json")
    return check


def resolve_key(data, path):
    """The node a dotted path names from the root of summary.json, or
    None. candidates itself is not a place a scalar is published."""
    parts = path.split(".")
    if not all(parts) or parts[0] == "candidates":
        return None
    node = data
    for part in parts:
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def check_candidates(root, entries):
    check = Check("candidates", "A candidate says whether it was dropped "
                  "or which published scalar it sustained", "SPEC 4.2")
    data = load_json(root, "summary.json")
    if not isinstance(data, dict) or "candidates" not in data:
        check.skip("no candidates block")
        return check
    rel = "summary.json"
    flag = since(check, root)
    block = data["candidates"]
    if not isinstance(block, dict):
        flag("candidates is not an object", rel)
        return check
    for name, entry in block.items():
        where = "candidates/%s" % name
        if not isinstance(entry, dict):
            flag("%s is not an object" % where, rel)
            continue
        status = entry.get("status")
        if status not in CANDIDATE_STATUSES:
            flag("%s/status is %r, the SPEC allows %s"
                 % (where, status, " or ".join(CANDIDATE_STATUSES)), rel)
            continue
        note = entry.get("note")
        if status == "discarded":
            if entry.get("value") is not None:
                flag("%s: discarded, and it carries a value" % where, rel)
            if not (isinstance(note, str) and note.strip()):
                flag("%s: discarded without a note giving the cause"
                     % where, rel)
            continue
        target = entry.get("published_as")
        if not (isinstance(target, str) and target):
            flag("%s: kept without published_as, the key the scalar is "
                 "published under" % where, rel)
        elif resolve_key(data, target) is None:
            flag("%s/published_as names %r, and summary.json has no such "
                 "key" % (where, target), rel)
        if entry.get("value") is not None:
            flag("%s: kept, and it repeats the value; the scalar is "
                 "published once, under published_as" % where, rel)
    return check


def check_encoding(root, entries):
    check = Check("encoding", "Every text artifact is valid UTF-8",
                  "SPEC 3.2")
    targets = [e for e in entries
               if os.path.splitext(e)[1].lower() in TEXT_SUFFIXES]
    if not targets:
        check.skip("no text artifacts")
        return check
    for rel in targets:
        try:
            read_text(os.path.join(root, rel))
        except ValueError as exc:
            check.error(str(exc), rel)
        except OSError as exc:
            check.error("cannot read: %s" % exc, rel)
    return check


def agrees(value, target):
    """A rounded value against what it should equal, near zero too."""
    return abs(value - target) <= 1e-12 + TRANSIENT_TOLERANCE * abs(target)


def check_period_drift(root, entries):
    check = Check("period_drift", "The drift of a period adds up and is "
                  "gated on its size", "SPEC 4.2.3, 4.9.1")
    signals = load_json(root, "signals/signals.json")
    if not isinstance(signals, dict):
        check.skip("no signals/signals.json")
        return check
    flag = since(check, root, SINCE_0_19)
    rel = "signals/signals.json"
    period = signals.get("period_tU_over_L")
    mean = None
    if isinstance(period, dict):
        mean = period.get("mean") if is_number(period.get("mean")) else None
        slope, change = period.get("slope_per_period"), \
            period.get("rel_change")
        n = signals.get("n_periods")
        if not (is_number(slope) and is_number(change)):
            flag("period_tU_over_L without slope_per_period and "
                 "rel_change, the trend of the period along the window",
                 rel)
        elif is_integer(n) and n > 1 and mean:
            if not agrees(change, slope * (n - 1) / mean):
                flag("period_tU_over_L/rel_change is %.6g; "
                     "slope_per_period (n_periods - 1) / mean gives %.6g"
                     % (change, slope * (n - 1) / mean), rel)
    summary = load_json(root, "summary.json")
    gate = summary.get("convergence") if isinstance(summary, dict) else None
    quantities = gate.get("quantities") if isinstance(gate, dict) else None
    if not isinstance(quantities, dict) or not quantities:
        return check
    where = "summary.json"
    entry = quantities.get("period_tU_over_L")
    if not isinstance(entry, dict):
        flag("a periodic run gated on its two halves without the entry "
             "period_tU_over_L in convergence.quantities: the period is "
             "gated with the means", where)
        return check
    for key in ("drift_over_se", "sd_log_ratio_over_tol"):
        if key in entry:
            flag("convergence.quantities.period_tU_over_L carries %s; the "
                 "period is gated on drift_over_mean, and the key is "
                 "absent, never null" % key, where)
    tolerance = gate.get("period_drift_tolerance")
    if not (is_number(tolerance) and tolerance > 0):
        flag("convergence without period_drift_tolerance, the fraction "
             "the period is gated on", where)
        tolerance = None
    means = entry.get("window_means")
    drift = entry.get("drift_last")
    ratio = entry.get("drift_over_mean")
    if not (isinstance(means, list) and len(means) == 2
            and all(is_number(v) for v in means)):
        flag("period_tU_over_L/window_means is not the mean period of "
             "each half", where)
    elif not is_number(drift) or not agrees(drift, means[1] - means[0]):
        flag("period_tU_over_L/drift_last is %r; the second half minus "
             "the first gives %.6g" % (drift, means[1] - means[0]), where)
    if not is_number(ratio):
        flag("period_tU_over_L without drift_over_mean", where)
        return check
    if is_number(drift) and mean and not agrees(ratio, drift / mean):
        flag("period_tU_over_L/drift_over_mean is %.6g; drift_last over "
             "the mean period of signals.json gives %.6g"
             % (ratio, drift / mean), where)
    if tolerance is not None and isinstance(entry.get("pass"), bool) \
            and entry["pass"] != (abs(ratio) < tolerance):
        flag("period_tU_over_L/pass is %s, but |drift_over_mean| %.6g is "
             "%s period_drift_tolerance %.6g"
             % (entry["pass"], abs(ratio),
                "below" if abs(ratio) < tolerance else "not below",
                tolerance), where)
    return check


def check_point_values(root, entries):
    check = Check("point_values", "A value read at a point says how it "
                  "was taken, and a derived one how it was formed",
                  "SPEC 3.6, 4.2, 4.3, 4.9")
    names = [e.replace("\\", "/") for e in entries]
    tables = [n for n in names if n.startswith(("planes/", "modes/"))
              and n.lower().endswith(".csv")]
    signals = load_json(root, "signals/signals.json")
    summary = load_json(root, "summary.json")
    mass = summary.get("mass") if isinstance(summary, dict) else None
    if not tables and not isinstance(signals, dict) \
            and not isinstance(mass, dict):
        check.skip("no plane, no mode table, no signals and no mass")
        return check
    flag = since(check, root, SINCE_0_19)
    for rel in tables:
        try:
            text, _ = read_text(os.path.join(root, *rel.split("/")))
        except (ValueError, OSError):
            continue  # the encoding check reports it
        header = " ".join(header_lines(text)).lower()
        if not any(words in header for words in POINT_SAMPLING):
            flag("the header does not say how the values were taken at "
                 "the nodes: 'values of the cell holding each node', "
                 "'values interpolated to the nodes' or 'values at the "
                 "solver's nodes'", rel)
    if isinstance(signals, dict):
        rel = "signals/signals.json"
        listed = signals.get("signals")
        probed = sorted(set(
            name.rsplit("_", 1)[0] for name in
            (listed if isinstance(listed, list) else [])
            if isinstance(name, str) and "_" in name
            and not carries_key(summary, name)))
        probes = signals.get("probes")
        if probed and not isinstance(probes, dict):
            flag("signals from %s without a probes block that places each "
                 "probe and says how it was read" % ", ".join(probed), rel)
        for name, probe in sorted((probes if isinstance(probes, dict)
                                   else {}).items()):
            if not isinstance(probe, dict):
                flag("probes/%s is not an object" % name, rel)
                continue
            if probe.get("sampling") not in SAMPLINGS:
                flag("probes/%s/sampling is %r, not 'cell', "
                     "'interpolated' or 'node'" % (name, probe.get("sampling")), rel)
            if not any(k.startswith("x_") and is_number(v)
                       for k, v in probe.items()):
                flag("probes/%s without its position" % name, rel)
            centre = probe.get("cell_centre_D")
            if centre is not None and not (
                    isinstance(centre, list) and centre
                    and all(is_number(v) for v in centre)):
                flag("probes/%s/cell_centre_D is not a list of "
                     "coordinates" % name, rel)
        for name in probed:
            if isinstance(probes, dict) and name not in probes:
                flag("no probes/%s for the signals it gives" % name, rel)
    if isinstance(mass, dict) and "mass_imbalance" in mass \
            and "mass_imbalance_definition" not in mass:
        inflow = mass.get("mdot_in_over_rhoUD2")
        outflow = mass.get("mdot_out_over_rhoUD2")
        value = mass.get("mass_imbalance")
        if all(is_number(v) for v in (inflow, outflow, value)) and inflow:
            formed = (inflow + outflow) / abs(inflow)
            if abs(value - formed) > MASS_FLOOR + MASS_FRACTION * abs(formed):
                flag("mass/mass_imbalance is %.6g; the two flows beside it "
                     "give %.6g. Form it from them, or say how it was "
                     "formed in mass_imbalance_definition"
                     % (value, formed), "summary.json")
    return check


def images_declared(node):
    """Every image entry of the manifest: a file ending .png next to a
    colorbar."""
    if isinstance(node, dict):
        if isinstance(node.get("colorbar"), dict) \
                and isinstance(node.get("file"), str) \
                and node["file"].lower().endswith(".png"):
            yield node
        for value in node.values():
            for found in images_declared(value):
                yield found
    elif isinstance(node, list):
        for value in node:
            for found in images_declared(value):
                yield found


def check_image_layout(root, entries):
    check = Check("image_layout", "Every image declares its background and "
                  "keeps it at its corners", "SPEC 3.3")
    images = list(images_declared(load_json(root, "manifest.json")))
    if not images:
        check.skip("no image with a colorbar in manifest.json")
        return check
    flag = since(check, root, SINCE_0_19)
    present = set(e.replace("\\", "/") for e in entries)
    for image in images:
        rel = image["file"].replace("\\", "/")
        colour = image.get("background")
        if not (isinstance(colour, str) and HEX_COLOUR.match(colour)):
            flag("%s: no background as #rrggbb next to its colorbar"
                 % rel, "manifest.json")
            continue
        if rel not in present:
            continue  # declared_files reports it
        try:
            width, height, rows = decode_png_rows(
                os.path.join(root, *rel.split("/")))
        except (ValueError, OSError):
            continue  # png_geometry reports it
        want = tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))
        corners = [rows[0][0], rows[0][-1], rows[-1][0], rows[-1][-1]]
        if any(tuple(c[:3]) != want for c in corners):
            flag("the corners are %s, not the declared background %s"
                 % (", ".join("#%02x%02x%02x" % tuple(c[:3])
                              for c in corners), colour), rel)
    return check


CARD_SOURCES = ("user", "llm_proposed")


def check_card_source(root, entries):
    check = Check("card_source", "The manifest says who wrote the card",
                  "SPEC 4.8, 4.11")
    manifest = load_json(root, "manifest.json")
    if not isinstance(manifest, dict):
        check.skip("no manifest.json")
        return check
    flag = since(check, root, SINCE_0_20)
    source = manifest.get("card_source")
    if source not in CARD_SOURCES:
        flag("card_source is %r, not 'user' or 'llm_proposed'" % (source,),
             "manifest.json")
        return check
    if source != "llm_proposed":
        return check
    card = manifest.get("card")
    card = card if isinstance(card, dict) else {}
    model = card.get("proposed_by")
    if not (isinstance(model, str) and model.strip()):
        flag("a card a model proposed without card.proposed_by, the model "
             "and its id", "manifest.json")
    inputs = card.get("inputs")
    if not (isinstance(inputs, list) and inputs and all(
            isinstance(i, dict) and isinstance(i.get("file"), str)
            and isinstance(i.get("sha256"), str)
            and re.match(r"^[0-9a-f]{64}$", i["sha256"]) for i in inputs)):
        flag("a card a model proposed without card.inputs, each file with "
             "its sha256", "manifest.json")
    return check


def check_published_card(root, entries):
    check = Check("published_card", "A card a model proposed is signed by "
                  "a person", "SPEC 4.8, 4.11")
    manifest = load_json(root, "manifest.json")
    if not isinstance(manifest, dict) \
            or manifest.get("card_source") != "llm_proposed":
        check.skip("the card is not one a model proposed")
        return check
    flag = since(check, root, SINCE_0_20)
    card = manifest.get("card")
    card = card if isinstance(card, dict) else {}
    if not isinstance(card.get("corrections"), list):
        flag("card.corrections is not a list, empty if nothing changed",
             "manifest.json")
    who, when = card.get("reviewed_by"), card.get("reviewed")
    if not (isinstance(who, str) and who.strip()
            and isinstance(when, str) and when.strip()):
        flag("the corrections of a card a model proposed are not signed: "
             "card.reviewed_by and card.reviewed", "manifest.json")
    return check


# SPEC 4.2: what a chain writes where it could not read a definition.
UNRESOLVED = "UNRESOLVED"


def check_time_step(root, entries):
    check = Check("time_step", "A transient run declares its time step "
                  "and how its Courant number is formed", "SPEC 4.2")
    summary = load_json(root, "summary.json")
    step = summary.get("time_step") if isinstance(summary, dict) else None
    signals = load_json(root, "signals/signals.json")
    if step is None and not isinstance(signals, dict):
        if is_transient(root, summary):
            # 4.2 asks it of every transient run, with signals/ or without.
            since(check, root, SINCE_0_20)(
                "a transient run without time_step: the step in reference "
                "times and the Courant number", "summary.json")
            return check
        check.skip("no signals/ and no time_step")
        return check
    flag = since(check, root, SINCE_0_20)
    where = "summary.json"
    if not isinstance(step, dict):
        flag("a run with signals/ without time_step: the step in "
             "reference times and the Courant number", where)
        return check
    value = step.get("tU_over_L")
    if not (is_number(value) and value > 0):
        flag("time_step/tU_over_L is %r, not a positive step in reference "
             "times" % (value,), where)
    definition = step.get("courant_definition")
    if not (isinstance(definition, str) and definition.strip()):
        flag("time_step without courant_definition, the field of the "
             "solver and its formula", where)
    elif definition.lstrip().startswith(UNRESOLVED):
        # The mark of a chain that could not read it is not a definition.
        flag("time_step/courant_definition begins %s: it does not name the "
             "field of the solver and its formula, and is read as missing"
             % UNRESOLVED, where)
    high, mean = step.get("courant_max"), step.get("courant_mean")
    if is_number(high) and is_number(mean) and mean > high:
        flag("time_step/courant_mean %.6g is above courant_max %.6g"
             % (mean, high), where)
    # 4.2 since 0.28: how many steps the run took, and when it ended.
    late = since(check, root, SINCE_0_28)
    steps, end = step.get("steps"), step.get("end_tU_over_L")
    if "steps" in step and not (is_integer(steps) and steps > 0):
        late("time_step/steps is %r, not a count of time steps" % (steps,),
             where)
    if "end_tU_over_L" in step and not (is_number(end) and end > 0):
        late("time_step/end_tU_over_L is %r, not the time the run ended at"
             % (end,), where)
    elif "end_tU_over_L" in step:
        for (kind, span), place in spans(summary):
            if kind == "tU_over_L" and span[1] > end + 1e-9 * abs(end):
                late("%s ends at %.6g, after time_step/end_tU_over_L %.6g"
                     % (place, span[1], end), where)
    return check


# SPEC 4.9.2 since 0.21: wavelength_L is taken on the nodes of the
# decomposition, those of region, and modes.json says so.
WAVELENGTH_NODES = "region"


def mode_suffixes(root, files):
    """The column suffixes of the station tables in modes/: v for m01_v."""
    found = set()
    for name in files:
        if not re.match(r"^modes/modes_[A-Za-z0-9_]+\.csv$", name):
            continue
        try:
            text, _ = read_text(os.path.join(root, name))
        except (ValueError, OSError):
            continue
        for line in text.splitlines():
            if line.strip() and not line.startswith("#"):
                for column in line.strip().split(","):
                    match = re.match(r"^m[0-9]+_(.+)$", column.strip())
                    if match:
                        found.add(match.group(1))
                break
    return found


def check_mode_wavelength(root, entries):
    check = Check("mode_wavelength", "The modes say how the wavelength of "
                  "a pair was taken", "SPEC 4.9.2")
    rel = "modes/modes.json"
    data = load_json(root, rel)
    if not isinstance(data, dict):
        check.skip("no modes/modes.json")
        return check
    flag = since(check, root, SINCE_0_21)
    block = data.get("wavelength")
    if not isinstance(block, dict):
        flag("modes.json without wavelength: the component, the nodes and "
             "the amplitude fraction wavelength_L was taken over", rel)
        return check
    component = block.get("component")
    suffixes = mode_suffixes(root, [e.replace("\\", "/") for e in entries])
    if not (isinstance(component, str) and component.strip()):
        flag("wavelength/component is %r, not the component whose phase "
             "is followed" % (component,), rel)
    elif suffixes and component not in suffixes:
        flag("wavelength/component is %r, not a column suffix of the "
             "stations (%s)" % (component, ", ".join(sorted(suffixes))), rel)
    nodes = block.get("nodes")
    if nodes != WAVELENGTH_NODES:
        flag("wavelength/nodes is %r, not 'region', the nodes of the "
             "decomposition" % (nodes,), rel)
    fraction = block.get("amplitude_fraction")
    if not (is_number(fraction) and 0 < fraction < 1):
        flag("wavelength/amplitude_fraction is %r, not a fraction between "
             "0 and 1" % (fraction,), rel)
    return check


# SPEC 4.2.3 since 0.22: the block names one of the three criteria, and the
# residuals have a key of their own.
CRITERIA = ("window_stationarity", "residual_tolerance", "fixed_point_drift")


TIME_STATISTICS = ("time_mean", "time_rms", "phase_mean")


def time_accurate(node):
    """True when some scalar of summary.json carries a span in tU/L, or a
    statistic over physical time: the run is time-accurate. SPEC 4.2.2."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "window_tU_over_L" or key.endswith("_window_tU_over_L"):
                return True
            if (key == "statistic" or key.endswith("_statistic")) \
                    and value in TIME_STATISTICS:
                return True
            if time_accurate(value):
                return True
    elif isinstance(node, list):
        return any(time_accurate(v) for v in node)
    return False


def check_convergence_residuals(root, entries):
    check = Check("convergence_residuals", "The run names how it stopped "
                  "and shows the residuals it stopped on", "SPEC 4.2.3")
    rel = "summary.json"
    data = load_json(root, rel) if rel in entries else None
    block = data.get("convergence") if isinstance(data, dict) else None
    if not isinstance(block, dict):
        # 4.2.3 since 0.24: a run solved by iterations writes the block.
        if isinstance(data, dict) and not time_accurate(data) \
                and not ends_by_design(data):
            since(check, root, SINCE_0_24)(
                "no convergence block: a run solved by iterations writes it "
                "(4.2.3); a time-accurate run declares its spans in tU/L", rel)
            return check
        check.skip("no convergence block in summary.json")
        return check
    flag = since(check, root, SINCE_0_22)
    if "status" not in block:
        flag("convergence is the block of before 0.4: from 0.22 it has a "
             "status and a criterion named in 4.2.3", rel)
        return check
    criterion = block.get("criterion")
    if criterion not in CRITERIA:
        flag("convergence/criterion is %r, not one of %s"
             % (criterion, ", ".join(CRITERIA)), rel)
    residuals = block.get("residuals")
    if criterion == "residual_tolerance" and not residuals:
        flag("stopped on residual_tolerance without residuals: the "
             "residuals the rule read are not shown", rel)
    if residuals is None:
        return check
    if not isinstance(residuals, dict):
        flag("convergence/residuals is not an object, one entry per "
             "residual", rel)
        return check
    basis = block.get("residual_basis")
    if not (isinstance(basis, str) and basis.strip()):
        flag("residuals without residual_basis: what they are and how "
             "they are scaled", rel)
    gated = 0
    for name in sorted(residuals):
        entry = residuals[name]
        if not isinstance(entry, dict):
            flag("convergence/residuals/%s is %r, not an entry with value"
                 % (name, entry), rel)
            continue
        if not is_number(entry.get("value")):
            flag("convergence/residuals/%s/value is %r, not a number"
                 % (name, entry.get("value")), rel)
        if "tolerance" in entry:
            if is_number(entry["tolerance"]):
                gated += 1
            else:
                flag("convergence/residuals/%s/tolerance is %r, not a "
                     "number" % (name, entry["tolerance"]), rel)
    if criterion == "residual_tolerance" and residuals and not gated:
        flag("stopped on residual_tolerance and no residual carries its "
             "tolerance", rel)
    return check


# SPEC 4.2.3 since 0.29: the gate of a run judged by window statistics can be
# formed again from the block that states it.
FAILED_GATE = re.compile(r"(\w+) failed the stationarity gate")
PASSED_GATE = re.compile(r"(\w+) passed the stationarity gate")
PERIOD_ENTRY = "period_tU_over_L"


def last_two(values):
    """The last two of a list of numbers, or None."""
    if isinstance(values, list) and len(values) >= 2 \
            and all(is_number(v) for v in values[-2:]):
        return values[-2], values[-1]
    return None


def check_gate_entry(flag, name, entry, k_sd):
    """The two ratios of one gated quantity, formed again from its windows
    and the cycle count of the gate. One cycle more or less moves either
    ratio by 0.5 / n of itself, and half of that is the tolerance."""
    rel = "summary.json"
    where = "convergence.quantities.%s" % name
    ratio, swing = entry.get("drift_over_se"), entry.get("sd_log_ratio_over_tol")
    if not (is_number(ratio) or is_number(swing)):
        return
    count = entry.get("n_cycles_gate")
    if "n_cycles_gate" not in entry:
        flag("%s without n_cycles_gate, the cycle count its drift_over_se and "
             "its sd_log_ratio_over_tol are formed with" % where, rel)
        return
    if not (is_integer(count) and count > 0):
        flag("%s/n_cycles_gate is %r, not a count of cycles" % (where, count),
             rel)
        return
    last = entry.get("n_cycles_last")
    if is_integer(last) and count > last:
        flag("%s/n_cycles_gate is %d, above n_cycles_last %d: it is the "
             "smaller count of the last two windows" % (where, count, last), rel)
    sds = last_two(entry.get("window_sds"))
    if sds is None:
        return
    within = 0.25 / count
    drift = entry.get("drift_last")
    error = ((sds[0] ** 2 + sds[1] ** 2) / count) ** 0.5
    if is_number(ratio) and is_number(drift) and error > 0:
        formed = abs(drift / error)
        if abs(ratio - formed) > within * formed + 1e-12:
            flag("%s/drift_over_se is %.6g; drift_last, window_sds and "
                 "n_cycles_gate %d give %.6g" % (where, ratio, count, formed),
                 rel)
    if is_number(swing) and is_number(k_sd) and k_sd > 0 and min(sds) > 0:
        formed = abs(math.log(sds[1] / sds[0])) * count ** 0.5 / k_sd
        if abs(swing - formed) > within * formed + 1e-12:
            flag("%s/sd_log_ratio_over_tol is %.6g; window_sds, k_sd and "
                 "n_cycles_gate %d give %.6g" % (where, swing, count, formed),
                 rel)


def check_window_gate(root, entries):
    check = Check("window_gate", "The gate of a run judged by its windows "
                  "says what its numbers give", "SPEC 4.2.3")
    rel = "summary.json"
    data = load_json(root, rel)
    block = data.get("convergence") if isinstance(data, dict) else None
    if not isinstance(block, dict) \
            or block.get("criterion") != "window_stationarity":
        check.skip("no convergence judged by window_stationarity")
        return check
    flag = since(check, root, SINCE_0_29)
    status = block.get("status")
    expected = block.get("regime_expected")
    if isinstance(expected, dict):
        expected = expected.get("value")
    if "solver_regime_mismatch" in block and flag == check.warn:
        flag("convergence/solver_regime_mismatch is "
             "fixed_point_against_regime_expected from 0.29 on", rel)
    name = "fixed_point_against_regime_expected"
    if name in block:
        if not isinstance(expected, str):
            formed = None
        else:
            formed = status == "converged" \
                and not expected.strip().lower().startswith("steady")
        if block[name] is not formed:
            flag("convergence/%s is %r; status %r with the regime expected %r "
                 "gives %r" % (name, block[name], status, expected, formed),
                 rel)
    quantities = block.get("quantities")
    if not isinstance(quantities, dict):
        return check
    gated = {k: v for k, v in quantities.items() if isinstance(v, dict)}
    closed = block.get("windows_closed")
    for key in sorted(gated):
        entry = gated[key]
        # The one window of a periodic run is read in two halves.
        if is_integer(closed) and PERIOD_ENTRY not in gated:
            for listed in ("window_means", "window_sds"):
                held = entry.get(listed)
                if isinstance(held, list) and len(held) != closed:
                    flag("convergence.quantities.%s/%s holds %d windows and "
                         "windows_closed is %d" % (key, listed, len(held),
                                                   closed), rel)
        if key != PERIOD_ENTRY:
            check_gate_entry(flag, key, entry, block.get("k_sd"))
    failed = {k for k in gated if gated[k].get("pass") is False}
    if status == "stationary" and failed:
        flag("convergence/status is stationary and %s did not pass the gate"
             % ", ".join(sorted(failed)), rel)
    if status == "not_stationary" and gated and not failed:
        flag("convergence/status is not_stationary and every entry of "
             "quantities passed the gate", rel)
    reason = block.get("stop_reason")
    if status == "no_steady_state" and isinstance(reason, str):
        named = set(FAILED_GATE.findall(reason))
        passed = set(PASSED_GATE.findall(reason))
        for key in sorted((named - failed) & set(gated)):
            flag("stop_reason says that %s failed the gate and its pass is "
                 "%r" % (key, gated[key].get("pass")), rel)
        for key in sorted(passed & failed):
            flag("stop_reason says that %s passed the gate and its pass is "
                 "False" % key, rel)
        if named:
            for key in sorted(failed - named):
                flag("%s did not pass the gate and stop_reason does not name "
                     "it" % key, rel)
    return check


# SPEC 4.3 since 0.29: the nodes a plane says it returned are its rows.
NODES_RETURNED = re.compile(r"\b(\d+)\s+of\s+(\d+)\s+nodes\b")


def check_plane_rows(root, entries):
    check = Check("plane_rows", "A plane holds the nodes its header says it "
                  "returned", "SPEC 4.3")
    targets = [n for n in (e.replace("\\", "/") for e in entries)
               if n.startswith("planes/") and n.lower().endswith(".csv")]
    if not targets:
        check.skip("no plane CSV")
        return check
    flag = since(check, root, SINCE_0_29)
    for rel in targets:
        try:
            text, _ = read_text(os.path.join(root, *rel.split("/")))
        except (ValueError, OSError):
            continue  # the encoding check reports it
        found = [NODES_RETURNED.search(line) for line in header_lines(text)]
        found = [m for m in found if m]
        if not found:
            continue
        returned, asked = int(found[0].group(1)), int(found[0].group(2))
        rows = _data_rows(text)
        if rows != returned:
            flag("the header says %d nodes returned and the table holds %d "
                 "rows" % (returned, rows), rel)
        if returned > asked:
            flag("the header says %d nodes returned of %d requested"
                 % (returned, asked), rel)
    return check


# SPEC 4.10 since 0.29: the audit of what a capsule exposes.
DISCLOSURE = "disclosure.json"
EXPOSURES = ("geometry", "operating_point", "method", "performance",
             "provenance")
EXPOSED_HOW = ("stated", "inferable")
CLEARED_FOR = ("internal", "under_agreement", "public")
RESOLUTIONS = ("open", "removed", "accepted", "withheld")
ISO_DATE = re.compile(r"^\d{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])$")


def check_disclosure(root, entries):
    """Form, not judgement. The file is optional, and a clearance that is
    wrong in form must not pass, so every finding is an error whatever
    version the capsule declares."""
    check = Check("disclosure", "The audit lists every file as it is, and "
                  "clears nothing that is open", "SPEC 4.10")
    names = {e.replace("\\", "/") for e in entries}
    if DISCLOSURE not in names:
        check.skip("no disclosure.json")
        return check
    rel = DISCLOSURE
    audit = load_json(root, rel)
    if not isinstance(audit, dict):
        check.skip("disclosure.json does not hold an object: json_parses "
                   "reports what does not parse")
        if audit is not None:
            check.skipped = False
            check.error("disclosure.json is not an object", rel)
        return check

    def sentence(value):
        return isinstance(value, str) and bool(value.strip())

    folder = os.path.basename(os.path.abspath(root))
    if folder.startswith("capsule_") and audit.get("capsule") != folder:
        check.error("capsule is %r and the capsule is %s"
                    % (audit.get("capsule"), folder), rel)
    if audit.get("cleared_for") not in CLEARED_FOR:
        check.error("cleared_for is %r, not one of %s"
                    % (audit.get("cleared_for"), ", ".join(CLEARED_FOR)), rel)
    cleared = audit.get("cleared")
    if not isinstance(cleared, bool):
        check.error("cleared is %r, not true or false" % (cleared,), rel)

    listed = set()
    artifacts = audit.get("artifacts")
    if not isinstance(artifacts, list):
        check.error("artifacts is not a list with one entry per file", rel)
        artifacts = []
    for i, entry in enumerate(artifacts):
        path = entry.get("file") if isinstance(entry, dict) else None
        if not isinstance(path, str):
            check.error("artifacts[%d] names no file" % i, rel)
            continue
        if path in listed:
            check.error("artifacts lists %s twice" % path, rel)
        listed.add(path)
        if path not in names or path == DISCLOSURE:
            check.error("artifacts lists %s, which %s" % (
                path, "is the audit itself" if path == DISCLOSURE
                else "the capsule does not hold"), rel)
            continue
        recorded = entry.get("sha256")
        if path == "manifest.json":
            if recorded is not None:
                check.error("artifacts gives manifest.json a sha256: the "
                            "manifest is written after the audit and records "
                            "it", rel)
        elif not (isinstance(recorded, str) and SHA256_HEX.match(recorded)):
            check.error("artifacts gives %s no sha256 of 64 lowercase hex "
                        "digits" % path, rel)
        elif not hash_matches(os.path.join(root, *path.split("/")), recorded):
            check.error("%s is not the file that was audited: its sha256 is "
                        "not the one recorded" % path, rel)
        exposes = entry.get("exposes")
        if not isinstance(exposes, dict):
            check.error("artifacts: %s has no exposes object" % path, rel)
            continue
        for kind in sorted(exposes):
            if kind not in EXPOSURES:
                check.error("artifacts: %s exposes %r, not one of %s"
                            % (path, kind, ", ".join(EXPOSURES)), rel)
            elif exposes[kind] not in EXPOSED_HOW:
                check.error("artifacts: %s exposes %s as %r, not stated or "
                            "inferable" % (path, kind, exposes[kind]), rel)
    for path in sorted(names - listed - {DISCLOSURE}):
        check.error("%s is in the capsule and artifacts does not list it"
                    % path, rel)

    findings = audit.get("findings")
    if not isinstance(findings, list):
        check.error("findings is not a list; an audit that found nothing "
                    "writes an empty one", rel)
        findings = []
    still_open = 0
    for i, entry in enumerate(findings):
        where = "findings[%d]" % i
        if not isinstance(entry, dict):
            check.error("%s is not an object" % where, rel)
            continue
        path, resolution = entry.get("file"), entry.get("resolution")
        if entry.get("kind") not in EXPOSURES:
            check.error("%s/kind is %r, not one of %s"
                        % (where, entry.get("kind"), ", ".join(EXPOSURES)), rel)
        if not sentence(entry.get("what")):
            check.error("%s does not say what was found" % where, rel)
        if resolution not in RESOLUTIONS:
            check.error("%s/resolution is %r, not one of %s"
                        % (where, resolution, ", ".join(RESOLUTIONS)), rel)
        still_open += resolution == "open"
        if resolution == "accepted" and not sentence(entry.get("reason")):
            check.error("%s is accepted without a reason" % where, rel)
        if not isinstance(path, str):
            check.error("%s names no file" % where, rel)
            continue
        # A layer is its folder with the slash, and holds where a file
        # of the capsule starts with it.
        if path.endswith("/"):
            held = any(n.startswith(path) for n in names)
        else:
            held = path in names
        if resolution == "withheld" and held:
            check.error("%s withholds %s, which is in the capsule"
                        % (where, path), rel)
        elif resolution != "withheld" and not held:
            check.error("%s names %s, which the capsule does not hold"
                        % (where, path), rel)
    if cleared is True:
        if still_open:
            check.error("cleared is true with %d finding%s open"
                        % (still_open, "" if still_open == 1 else "s"), rel)
        if not sentence(audit.get("cleared_by")):
            check.error("cleared without cleared_by, an alias or a role", rel)
        if not (isinstance(audit.get("cleared_on"), str)
                and ISO_DATE.match(audit["cleared_on"])):
            check.error("cleared_on is %r, not a date as 2026-12-27"
                        % (audit.get("cleared_on"),), rel)
    return check


CHECKS = [
    check_root,
    check_required_files,
    check_declared_files,
    check_not_empty,
    check_encoding,
    check_setup_notation,
    check_json_parses,
    check_manifest_integrity,
    check_environment,
    check_summary_blocks,
    check_plane_pairs,
    check_csv_header,
    check_png_geometry,
    check_png_metadata,
    check_view_field,
    check_signed_range,
    check_colorbar_field,
    check_image_layout,
    check_card_source,
    check_published_card,
    check_plane_formation,
    check_plane_rows,
    check_formation_agrees,
    check_line_tables,
    check_point_values,
    check_window_consistency,
    check_period_drift,
    check_time_step,
    check_instants,
    check_expected_values,
    check_spectra,
    check_energy_block,
    check_numerics_cost,
    check_candidates,
    check_transient_layers,
    check_mode_wavelength,
    check_convergence_residuals,
    check_window_gate,
    check_layers_recorded,
    check_reference_block,
    check_dimensional_flags,
    check_extensions,
    check_no_instrument_dir,
    check_diff_manifest,
    check_diff_view_hashes,
    check_publication_residue,
    check_punctuation,
    check_wall_topology,
    check_disclosure,
]


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def validate(root):
    entries = walk_capsule(root)
    return [check(root, entries) for check in CHECKS]


def report_text(root, checks, strict, verbose):
    lines = []
    name = os.path.basename(os.path.normpath(root))
    lines.append("capsule: %s" % name)
    failed = []
    for check in checks:
        status = check.status(strict)
        if status == "FAIL":
            failed.append(check.id)
        if status == "PASS" and not verbose:
            continue
        if status == "SKIP" and not verbose:
            continue
        lines.append("  [%-4s] %-21s %s" % (status, check.id, check.title))
        if status == "SKIP":
            lines.append("           %s" % check.skip_reason)
        for finding in check.findings:
            where = finding["path"] or name
            lines.append("           %-5s %s" % (finding["severity"], where))
            lines.append("                 %s" % finding["message"])
    later = [f for c in checks if c.later for f in c.findings
             if f["severity"] == INFO]
    if later:
        built = built_to(root)
        lines.append("  [NOTE] built to SPEC %s: %d finding(s) of later "
                     "versions reported, not counted; --verbose lists them"
                     % ("%d.%d" % built if built else "before 0.15, no "
                        "spec_version in manifest.json", len(later)))
    total = len([c for c in checks if not c.skipped])
    if failed:
        lines.append("  RESULT: failed %d of %d checks in %d place(s): %s"
                     % (len(failed), total, len(failed), ", ".join(failed)))
    else:
        warned = [c.id for c in checks if c.status(strict) == "WARN"]
        suffix = " with warnings in %s" % ", ".join(warned) if warned else ""
        lines.append("  RESULT: passed %d of %d checks%s"
                     % (total - len(warned), total, suffix))
    return "\n".join(lines), failed


def report_json(root, checks, strict):
    return {
        "capsule": os.path.basename(os.path.normpath(root)),
        "spec_version": SPEC_VERSION,
        "tool_version": TOOL_VERSION,
        "strict": strict,
        "checks": [
            {
                "id": check.id,
                "title": check.title,
                "spec": check.spec_ref,
                "status": check.status(strict),
                "skip_reason": check.skip_reason or None,
                "findings": check.findings,
            }
            for check in checks
        ],
        "failed": [c.id for c in checks if c.status(strict) == "FAIL"],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate one or more Simulation Capsules against the "
                    "SPEC.")
    parser.add_argument("capsules", nargs="+",
                        help="capsule directories to validate")
    parser.add_argument("--strict", action="store_true",
                        help="treat warnings as failures")
    parser.add_argument("--json", action="store_true", dest="as_json",
                        help="emit a machine readable report")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="list passing and skipped checks too")
    args = parser.parse_args(argv)

    reports, any_failure = [], False
    for root in args.capsules:
        if not os.path.isdir(root):
            sys.stderr.write("not a directory: %s\n" % root)
            return 2
        checks = validate(root)
        if args.as_json:
            payload = report_json(root, checks, args.strict)
            reports.append(payload)
            if payload["failed"]:
                any_failure = True
        else:
            text, failed = report_text(root, checks, args.strict, args.verbose)
            reports.append(text)
            if failed:
                any_failure = True

    if args.as_json:
        print(json.dumps(reports if len(reports) > 1 else reports[0],
                         indent=2))
    else:
        print("\n\n".join(reports))
    return 1 if any_failure else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:  # piping into head is normal usage
        os._exit(0)
