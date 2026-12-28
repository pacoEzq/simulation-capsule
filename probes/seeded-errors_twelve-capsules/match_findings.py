#!/usr/bin/env python3
"""match_findings.py: apply matching_rules.md to the answers of the readers.

    match_findings.py --out O

Reads raw/readings and raw/votes, writes working/outcomes.json and
working/pairs.json (the pairs the judges still have to decide). Run it again
after the judges: what they gave as "no hit" passes to the table of
known_clean.md, and may leave new pairs. Standard library only.

How an entry of `where` becomes a place, beyond the letter of the rules:
- a list names its elements, and an element names its list;
- one entry may quote several keys or lines, and then names all of them;
- in setup.txt a quote may run over several lines; of the lines it is on, those
  that also hold the quoted value are taken if there are any;
- a CSV row without a column names a cell when the value given is that cell.
An item of known_clean.md with a single place in the files has one side only.
"""

import argparse
import collections
import hashlib
import json
import os
import re
import sys

import seed_errors as seeding

READERS = "ABCD"
MAX_FINDINGS = 12
ANSWERS = ("hit", "no hit", "known before")


# ---------------------------------------------------------------------------
# Answers
# ---------------------------------------------------------------------------

def bare_json(text):
    """The object of an answer; one code fence around it is let through."""
    text = text.strip()
    m = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n?```", text, re.S)
    value = json.loads(m.group(1) if m else text)
    if not isinstance(value, dict):
        raise ValueError("not an object")
    return value


def parse_answer(text):
    """The findings of a reader, or None if the answer is not valid."""
    try:
        findings = bare_json(text)["findings"]
    except (ValueError, KeyError):
        return None
    if not isinstance(findings, list) or not all(
            isinstance(f, dict) for f in findings):
        return None
    return findings[:MAX_FINDINGS]


def parse_vote(text):
    try:
        answer = bare_json(text)["answer"]
    except (ValueError, KeyError):
        return None
    return answer if answer in ANSWERS else None


def message_of(record):
    """The text of a stored result that is an answer, else None. A refusal
    and an answer cut by the output limit are answers that are not valid."""
    if record["result"]["type"] != "succeeded":
        return None
    message = record["result"]["message"]
    if message.get("stop_reason") != "end_turn":
        return ""
    return "".join(b["text"] for b in message["content"]
                   if b.get("type") == "text")


def attempts(folder, name):
    """The stored results of one call and its retries, in order."""
    found, k = [], 1
    while os.path.exists(os.path.join(folder, "%s-a%d.json" % (name, k))):
        with open(os.path.join(folder, "%s-a%d.json" % (name, k)),
                  encoding="utf-8") as handle:
            found.append(json.load(handle))
        k += 1
    return found


def settle(folder, name, parse):
    """(state, value, answers): state is valid, retry, missing or failed."""
    texts = [t for t in map(message_of, attempts(folder, name))
             if t is not None]
    for text in texts[:2]:
        value = parse(text)
        if value is not None:
            return "valid", value, len(texts)
    return (("missing", "retry", "failed")[min(len(texts), 2)], None,
            len(texts))


# ---------------------------------------------------------------------------
# Places
# ---------------------------------------------------------------------------

NUMBER = r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?"


def squeeze(text):
    return " ".join(str(text).split())


def numbers(text):
    return {float(x) for x in re.findall(NUMBER, str(text))}


class Places:
    """Resolves entries against the files of one copy."""

    def __init__(self, capsule):
        self.capsule, self.keys = capsule, {}

    def json_keys(self, rel):
        if rel not in self.keys:
            self.keys[rel] = [seeding.dotted(p) for p in
                              seeding.json_spans(self.capsule.text[rel]) if p]
        return self.keys[rel]

    def file(self, name):
        name = str(name).strip().strip("`\"'").replace("\\", "/")
        name = re.sub(r"^(\./)?(capsule_[^/]+/)?", "", name)
        known = list(self.capsule.text) + self.capsule.binary
        return name if name in known else None

    def resolve(self, entry):
        """The set of places one entry of `where` names."""
        if not isinstance(entry, dict):
            return set()
        rel = self.file(entry.get("file", ""))
        at, value = str(entry.get("at", "")), entry.get("value", "")
        if rel is None:
            return set()
        if rel in self.capsule.binary:
            return {("image", rel)}
        if rel.endswith(".json"):
            return {("json", rel, k) for k in self.in_json(rel, at)}
        if rel.endswith(".csv"):
            return self.in_csv(rel, at, value)
        return {("line", rel, n) for n in self.in_text(rel, at, value)}

    def in_json(self, rel, at):
        keys = self.json_keys(rel)

        def one(token):
            token = re.sub(r"\[[\"']?([^\]\"']+)[\"']?\]", r".\1", token)
            token = token.strip().strip("`\"'.,").removeprefix("$.")
            for t in (token, token.replace("/", ".")):
                if t in keys:
                    return {t}
                ends = [k for k in keys if t and k.endswith("." + t)]
                if len(ends) == 1:
                    return set(ends)
            return set()

        found = one(at)
        if found:
            return found
        for part in re.split(r"[,;\n]| and | vs\.? | with ", at):
            head = re.split(r"\s*(?:=|: |:$|\()", part.strip())[0]
            if head and not re.search(r"\s", head):
                found |= one(head)
        for token in re.findall(r"[A-Za-z_][\w]*(?:[./]\w+|\[\w+\])*", at):
            if re.search(r"[._\[/]", token):
                found |= one(token)
        for token in re.findall(r'"([^"]+)"\s*:', at):
            found |= one(token)
        return found

    def in_text(self, rel, at, value):
        lines = [squeeze(l) for l in self.capsule.text[rel].split("\n")]
        parts = [at] + re.findall(r"[`\"]([^`\"]+)[`\"]", at)
        parts += re.split(r"\n| > | \| |;", at)
        whole, owner = "", []  # the text on one line, and whose each letter is
        for n, line in enumerate(lines, 1):
            if line:
                whole += line + " "
                owner += [n] * (len(line) + 1)
        found = set()
        parts = [squeeze(p).strip("`\"'") for p in parts]
        for part in parts:
            if len(part) >= 4 and re.search(r"[A-Za-z]", part):
                hits = {owner[i] for m in re.finditer(re.escape(part), whole)
                        for i in range(m.start(), m.end())}
                narrow = {n for n in hits
                          if squeeze(value) and squeeze(value) in lines[n - 1]}
                if part is parts[0] or narrow or len(hits) == 1:
                    found |= narrow or hits
            if found and part is parts[0]:
                break  # the quote as a whole is in the file
        return found

    def in_csv(self, rel, at, value):
        """Places are ("csv", file, kind, coordinates, column, numbers)."""
        rows = self.capsule.table(rel)
        names = list(rows[0])
        heads = [squeeze(l) for l in self.capsule.text[rel].split("\n")
                 if l.startswith("#")]
        text = squeeze(at).strip("`\"'")
        given = frozenset(numbers(value))
        column_only = re.fullmatch(r"(?:the )?(?:column )?(\S+)(?: column)?",
                                   text, re.I)
        if not (column_only and column_only.group(1) in names) and (
                re.search(r"\bheader\b|\bfirst line\b|\bcomment\b", text, re.I)
                or len(text) >= 6 and any(text in h for h in heads)):
            return {("csv", rel, "header", (), None, given)}
        coords = {}
        for name in names:
            m = re.search(r"(?<!\w)%s\s*(?:=|:)\s*(%s)"
                          % (re.escape(name), NUMBER), text)
            if m:
                coords[name] = float(m.group(1))
        for row in rows:  # a row quoted whole
            if ",".join(row.values()) in text.replace(" ", ""):
                coords = {n: float(row[n]) for n in names[:2]}
        coords = {n: v for n, v in coords.items() if n in names[:2]}
        columns = [n for n in names if n not in coords
                   and re.search(r"(?<!\w)%s(?!\w)" % re.escape(n), text)]
        if columns or coords:
            return {("csv", rel, "cells", tuple(sorted(coords.items())),
                     column, given) for column in columns or [None]}
        if re.search(r"\b(rows|nodes|lines)\b", text, re.I):
            return {("csv", rel, "rows", (), None, given)}
        return set()

    def names(self, place, target):
        """Whether a place is the one a manifest record or an item gives.
        target: file, key and, for an edit, its line."""
        kind, rel = place[:2]
        if rel != target["file"] or kind == "image":
            return False
        key = target["key"]
        if kind == "json":
            mine = place[2]
            return (mine == key or mine.startswith(key + ".")
                    or key.startswith(mine + ".")
                    and key[len(mine) + 1:].isdigit())
        if kind == "line":
            if key.startswith("text "):
                line = self.capsule.text[rel].split("\n")[place[2] - 1]
                return key[5:] in line
            m = re.fullmatch(r"line (\d+)", key)
            return place[2] == (int(m.group(1)) if m else target["line"])
        return self.names_cells(place, key)

    def names_cells(self, place, key):
        _, rel, kind, coords, column, given = place
        if key.startswith("header"):
            return kind == "header"
        if key == "rows":
            return kind == "rows"
        if kind != "cells":
            return False
        coords, rows = dict(coords), self.capsule.table(rel)
        wanted = re.search(r"column (\S+)$", key)
        wanted = wanted.group(1) if wanted else None
        if key.startswith("column "):
            return column == wanted
        if wanted is None:  # an axis or a point of the velocity along it
            wanted = seeding.u_column(rows)
        limits = {n: {float(x) for x in re.findall(NUMBER, v)}
                  for n, v in re.findall(
                      r"(\w+) = (%s(?: and %s)?)" % (NUMBER, NUMBER), key)}
        first = next(iter(limits))
        if key.startswith("row "):
            if any(coords.get(n) not in v for n, v in limits.items()):
                return False
        elif (coords.get(first) not in limits[first]
              or any(n in coords and coords[n] not in v
                     for n, v in limits.items())):
            return False
        if column is not None:
            return column == wanted
        if key.startswith("axis "):
            return True
        row = next(r for r in rows
                   if all(float(r[n]) in v for n, v in limits.items()))
        return float(row[wanted]) in given


# ---------------------------------------------------------------------------
# known_clean.md: the sides of each item, in the order of the file
# ---------------------------------------------------------------------------

def side(rel, *keys):
    return [{"file": rel, "key": k} for k in keys]


S, M, T = "summary.json", "manifest.json", "setup.txt"
STAG = (side(S, "pressure.cp_stagnation"), [])
MASS = (side(S, "mass.mass_imbalance"),
        side(S, "mass.mdot_in_over_rhoUD2", "mass.mdot_out_over_rhoUD2"))
AXIS = side("planes/plane_y0.csv", "axis z_D = 0")
LENGTH = side(S, "wake.x_reattach_D", "wake.recirculation_length_D")
KNOWN = {
    "cube_re0300_spec018": [
        (side(S, "convergence.quantities.cy.pass",
              "convergence.quantities.cy.drift_over_se"),
         side(S, "convergence.stop_reason")), STAG, MASS],
    "cube_re0600": [STAG, MASS],
    "cube_re1000": [STAG, MASS, (AXIS, side(S, "wake.x_reattach_D"))],
    "cube_re3000": [
        (AXIS, side(S, "wake.x_reattach_D")),
        (side(S, "probes.LLM_u_over_U_axis_x2D.value"), LENGTH), STAG, MASS],
    "cube_re200": [(side(S, "surface.cp_stagnation"),
                    side(S, "surface.note"))],
    "cube_re0100_acu": [
        (side(S, "convergence.stop_reason",
              "convergence.convergence_tolerance"),
         side(S, "convergence.sol_ratio_pressure_final",
              "convergence.sol_ratio_velocity_final")),
        MASS, STAG,
        (side(S, "pressure.cp_stagnation"),
         side(S, "plane_extremes.y0.cp.1"))],
    "cube_re0300_acu": [
        MASS, STAG, (side(M, "body.formation.scalars"), "STATISTICS")],
    "cylinder_re0100": [
        (side(M, "body.formation.scalars", "body.formation.fields",
              "planes.0.formation", "views.0.formation")
         + side("planes/plane_z0.csv", "header"),
         side(S, "window.t_start", "window.t_end",
              "temporal.st_window_tU_over_L")),
        (side(T, "text Maximum Steps: 1000"),
         side(T, "text Time Level: 15000", "text Continuum Iteration: 150000",
              "text Time-Step: 0.02 s", "text Solution Time: 300.0",
              "text Continuum Physical Time: 300.0")),
        (side("planes/plane_z0.csv", "column cp_mean"), [])],
    "delta65_a13p3_re1e6": [
        (side(S, "scalars.cp_min_x06"),
         side("planes/plane_x06.csv", "column cp")),
        (side(S, "case.solver.version"), side(S, "environment.version")),
        (side(S, "scalars.gamma_full_x06"),
         side(S, "scalars.gamma_starboard_x06", "scalars.gamma_port_x06")),
        (side(S, "scalars.cp_max_wing"), side(S, "flags.cp_max_wing"))],
    "naca0012_aoa5_xtr": [
        (side(M, "body.group.definition"),
         side(T, "text Value: [15.0, 0.0] m/s",
              "text Direction: [1.0, 0.0, 0.0]")),
        (side(S, "case"), side(M, "capsule"))],
    "naca0012_aoa7": [
        (side(S, "surface.cp_stagnation"),
         side(S, "surface.cp_stagnation_note")
         + side("diff.json", "known_differences.2"))],
    "ahmed25_re1e6": [
        (side(T, "text Continuum Iteration: 0"),
         side(S, "convergence.iterations")),
        (side(S, "scalars.mass_imbalance"),
         side(S, "scalars.mdot_inlet", "scalars.mdot_outlet")),
        (side(S, "quality_checks.cd_component_closure"),
         side(S, "scalars.cd_pressure", "scalars.cd_friction",
              "scalars.cd_total"))],
}
# A side that is all the keys of the summary with this ending.
BY_PATTERN = {"STATISTICS": r"(?:.*[._])?statistic"}


def known_items(out, alias, places):
    """[(text, side, side)] of one capsule, in the order of the file."""
    with open(os.path.join(out, "known_clean.md"), encoding="utf-8") as handle:
        sections = re.split(r"^## ", handle.read(), flags=re.M)
    body = next(s for s in sections if s.split("\n")[0] == alias)
    texts = [squeeze(t) for t in re.split(r"^- ", body, flags=re.M)[1:]]
    if len(texts) != len(KNOWN[alias]):
        raise ValueError("known_clean.md and KNOWN differ in " + alias)
    items = []
    for text, sides in zip(texts, KNOWN[alias]):
        sides = [side(S, *[k for k in places.json_keys(S)
                           if re.fullmatch(BY_PATTERN[x], k)])
                 if isinstance(x, str) else x for x in sides]
        items.append((text, sides[0], sides[1]))
    return items


# ---------------------------------------------------------------------------
# Votes
# ---------------------------------------------------------------------------

def decide(votes):
    """(answer, tie) of four votes."""
    answer, n = collections.Counter(votes).most_common(1)[0]
    return (answer, False) if n >= 3 else ("no hit", True)


def decisions(out):
    """{pair: (answer, tie)} of the pairs whose four judges have answered."""
    folder, found = os.path.join(out, "raw", "votes"), {}
    if not os.path.isdir(folder):
        return found
    for pair in sorted({n.split("-")[0] for n in os.listdir(folder)}):
        votes = []
        for judge in READERS:
            state, value, _ = settle(folder, "%s-%s" % (pair, judge),
                                     parse_vote)
            if state in ("missing", "retry"):
                break
            votes.append(value or "no hit")
        else:
            found[pair] = decide(votes)
    return found


# ---------------------------------------------------------------------------
# The rules
# ---------------------------------------------------------------------------

class Copy:
    def __init__(self, out, entry):
        self.entry = entry
        self.alias = entry["capsule"][len("capsule_"):]
        self.places = Places(seeding.Capsule(os.path.join(
            out, "copies", entry["id"], entry["capsule"])))
        self.items = [i for i in known_items(out, self.alias, self.places)
                      if not self.replaced(i)]

    def replaced(self, item):
        """A seeded error changes one of the sides of the item."""
        for record in self.entry["errors"]:
            for edit in record["edits"]:
                for target in item[1] + item[2]:
                    if edit["file"] == target["file"] and (
                            edit["key"] == target["key"]):
                        return True
        return False

    def named(self, places, targets):
        return any(self.places.names(p, t) for p in places for t in targets)

    def candidacy(self, record, places):
        """"hit", "judges" or None, for one finding and one error."""
        seeded = {p for p in places
                  if self.named([p], record["edits"])}
        witness = self.named(places - seeded, record["witnesses"])
        if record["template"] == "S5":
            if self.alias == "cube_re0100_acu" and not seeded:
                return None
            if self.only_cy(places):
                return None
        if seeded and witness:
            return "hit"
        return "judges" if seeded or witness else None

    def only_cy(self, places):
        block = "convergence.quantities."
        return (self.alias == "cube_re0300_spec018"
                and any(r["template"] == "S5" for r in self.entry["errors"])
                and self.named(places, side(S, block + "cy"))
                and not self.named(places, side(S, block + "cl")))

    def touched(self, places):
        """[(item, both sides)] of the items the places name."""
        found = []
        for item in self.items:
            a, b = (self.named(places, x) for x in item[1:])
            if a or b:
                found.append((item, a and b))
        return found


def pair_id(*parts):
    return "p" + hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:20]


def shown(record):
    """What a judge sees of a record of the seeding manifest."""
    return {k: record[k] for k in ("template", "edits", "witnesses")}


def judge_finding(copy, reader, index, finding, decided):
    """(outcome, pending pairs, candidate pairs) of one finding."""
    where = finding.get("where")
    where = where if isinstance(where, list) else []
    resolved = [copy.places.resolve(e) for e in where]
    places = set().union(*resolved)
    touched = copy.touched(places)
    base = {"copy": copy.entry["id"], "reader": reader, "finding": index}
    text = {k: finding.get(k) for k in ("what", "where", "why")}
    pending, pairs, hits, answers = [], [], [], []
    for record in copy.entry["errors"]:
        kind = copy.candidacy(record, places) if places else "judges"
        if kind is None:
            continue
        name = pair_id(copy.entry["id"], reader, index, record["template"])
        pair = dict(base, id=name, kind="error", template=record["template"],
                    shown=text, entry=shown(record),
                    items=[i[0] for i, _ in touched])
        if kind == "hit":
            answer, by = "hit", "script"
        elif name in decided:
            answer, by = decided[name][0], "judges"
        else:
            answer, by = None, "judges"
            pending.append(pair)
        pairs.append(dict(pair, answer=answer, by=by))
        answers.append(answer)
        if answer == "hit":
            order = next((n for n, p in enumerate(resolved)
                          if copy.named(p, record["edits"])), len(resolved))
            hits.append((order, len(hits), record["template"]))
    result = dict(base, places=sorted(map(repr, places)))
    if pending:
        return dict(result, outcome="pending"), pending, pairs
    if hits:
        return dict(result, outcome="hit", template=min(hits)[2]), [], pairs
    if "known before" in answers or any(both for _, both in touched) or (
            copy.only_cy(places)):
        return dict(result, outcome="known before"), [], pairs
    verdicts = []
    for item, _ in touched:
        name = pair_id(copy.entry["id"], reader, index, item[0])
        if name in decided:
            verdicts.append(decided[name][0])
        else:
            pending.append(dict(base, id=name, kind="item", shown=text,
                                entry=item[0], items=[]))
    if pending:
        return dict(result, outcome="pending"), pending, pairs
    known = any(v != "no hit" for v in verdicts)
    return (dict(result, outcome="known before" if known else "false alarm"),
            [], pairs)


def match(out, copies=None):
    """Everything the rules say with the answers and votes there are."""
    manifest = seeding.load_manifest(out)
    decided = decisions(out)
    folder = os.path.join(out, "raw", "readings")
    readings, outcomes, pending, pairs = [], [], [], []
    for entry in manifest["copies"]:
        if copies is not None and entry["id"] not in copies:
            continue
        copy = Copy(out, entry)
        for reader in READERS:
            state, findings, answers = settle(
                folder, "%s-%s" % (entry["id"], reader), parse_answer)
            readings.append({"copy": entry["id"], "reader": reader,
                             "state": state, "answers": answers,
                             "findings": findings or []})
            for index, finding in enumerate(findings or []):
                outcome, wait, all_pairs = judge_finding(
                    copy, reader, index, finding, decided)
                outcomes.append(outcome)
                pending += wait
                pairs += all_pairs
    return {"readings": readings, "outcomes": outcomes, "pending": pending,
            "pairs": pairs, "decided": decided}


def write_json(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, indent=1, ensure_ascii=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(path + ".part", path)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    found = match(args.out)
    working = os.path.join(args.out, "working")
    write_json(os.path.join(working, "outcomes.json"), {
        "readings": [{k: v for k, v in r.items() if k != "findings"}
                     for r in found["readings"]],
        "outcomes": found["outcomes"]})
    write_json(os.path.join(working, "pairs.json"), found["pending"])
    states = collections.Counter(r["state"] for r in found["readings"])
    print("readings: %s" % dict(states))
    print("pairs waiting for the judges: %d" % len(found["pending"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
