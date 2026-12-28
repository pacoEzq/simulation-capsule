#!/usr/bin/env python3
"""run_readers.py: read each copy once with each of the four readers.

    PROBE_KEYFILE=... run_readers.py --out O --stage check
    PROBE_KEYFILE=... run_readers.py --out O --cap 55 --stage gate
    PROBE_KEYFILE=... run_readers.py --out O --cap 55 --stage rest
    run_readers.py --out O --package-sums

check one request for the list of models, which costs nothing: the key is good,
      the API version is accepted and the four IDs exist; sends no reading
gate  the 16 readings of the four copies of cube_re0600; prints the measured
      cost and the projection for the 172 plus the reserve for the judges
rest  the other 156; refused if that projection is over the cap

The key is read from the file named by PROBE_KEYFILE, which holds the key alone
or one line NAME=key. Neither the path nor the
key is written, printed or passed in argv.

Requests go through the Message Batches API. A batch is noted in
raw/batches.json before it is sent, so a run that is cut goes on where it was
and nothing is paid twice. The usage of each answer is written in
raw/usage.jsonl before the answer is looked at. Nothing is sent if what is
spent, plus the worst case of what is in flight, plus the worst case of what is
to be sent goes over the cap. The worst case takes one token per byte of text,
the documented size of each image and the whole output limit.

Standard library only.
"""

import argparse
import base64
import collections
import hashlib
import json
import math
import os
import re
import struct
import sys
import time
import urllib.error
import urllib.request

import match_findings as matching
import seed_errors as seeding

MODELS = {"A": "claude-haiku-5-5", "B": "claude-sonnet-5-5",
          "C": "claude-opus-5-5", "D": "claude-fable-5-2"}
EFFORT = "medium"
READER_MAX_TOKENS = 20000
JUDGE_MAX_TOKENS = 4000
CAP_LIMIT = 55.0
GATE_CAPSULE = "capsule_cube_re0600"

# Only for the reserve of the projection; the first real figures replace
# nothing here, and the cap does not depend on them.
JUDGE_OUTPUT_EXPECTED = 1000
BYTES_PER_TOKEN_EXPECTED = 2.0

OVERHEAD_TOKENS = 1000      # wrapping of the request, in the worst case
API = "https://api.anthropic.com/v1/messages/batches"
MODELS_API = "https://api.anthropic.com/v1/models?limit=1000"
API_VERSION = "2026-10-21"
POLL_SECONDS = 60


class Refused(Exception):
    """Nothing was sent, and why."""


# ---------------------------------------------------------------------------
# The package of a copy
# ---------------------------------------------------------------------------

def package(root):
    """[(path with its directory, bytes)] in the order they are sent."""
    left = seeding.left_out(root)
    if left:
        raise Refused("files outside the package: %s" % left)
    folder, parts = os.path.basename(root), []
    for rel in seeding.package_order(seeding.files_of(root)):
        with open(os.path.join(root, *rel.split("/")), "rb") as handle:
            parts.append((folder + "/" + rel, handle.read()))
    return parts


def package_sum(parts):
    """sha256 of the package: each header line, then the bytes of the file."""
    digest = hashlib.sha256()
    for path, data in parts:
        digest.update(header(path).encode("utf-8"))
        digest.update(b"%d\n" % len(data))
        digest.update(data)
    return digest.hexdigest()


def header(path):
    return "===== %s =====\n" % path


def reader_text(out):
    """The text of reader_prompt.md between its rules, up to CAPSULE."""
    with open(os.path.join(out, "reader_prompt.md"), encoding="utf-8") as f:
        text = f.read().split("\n---\n")[1].strip("\n")
    if not text.endswith("\nCAPSULE"):
        raise Refused("reader_prompt.md has no CAPSULE at its end")
    return text[:-len("CAPSULE")]


def reader_params(prompt, parts, model):
    content = [{"type": "text", "text": prompt}]
    for path, data in parts:
        if path.lower().endswith(".png"):
            content.append({"type": "text", "text": header(path)})
            content.append({"type": "image", "source": {
                "type": "base64", "media_type": "image/png",
                "data": base64.b64encode(data).decode("ascii")}})
        else:
            content.append({"type": "text",
                            "text": header(path) + data.decode("utf-8")})
    return params(model, READER_MAX_TOKENS, content)


def params(model, max_tokens, content):
    """`thinking` is left out: the four models then think adaptively."""
    return {"model": model, "max_tokens": max_tokens,
            "output_config": {"effort": EFFORT},
            "messages": [{"role": "user", "content": content}]}


# ---------------------------------------------------------------------------
# Money
# ---------------------------------------------------------------------------

def load_prices(out):
    with open(os.path.join(out, "prices.json"), encoding="utf-8") as handle:
        return json.load(handle)["models"]


def dollars(prices, model, prompt_tokens, output_tokens):
    tier = next(t for t in prices[model]
                if t["up_to_prompt_tokens"] is None
                or prompt_tokens <= t["up_to_prompt_tokens"])
    return (prompt_tokens * tier["input"]
            + output_tokens * tier["output"]) / 1e6


def cost_of(prices, model, usage):
    """No request asks for the cache; if it were used, a write is taken at
    twice the price and a read at the full one."""
    if not usage:
        return 0.0
    write = usage.get("cache_creation_input_tokens") or 0
    prompt = (usage["input_tokens"] + write
              + (usage.get("cache_read_input_tokens") or 0))
    return (dollars(prices, model, prompt, usage["output_tokens"])
            + dollars(prices, model, prompt + write, 0)
            - dollars(prices, model, prompt, 0))


def request_size(request):
    """(bytes of text, visual tokens) of a request."""
    text, visual = 0, 0
    for block in request["messages"][0]["content"]:
        if block["type"] == "text":
            text += len(block["text"].encode("utf-8"))
        else:
            head = base64.b64decode(block["source"]["data"][:44])
            width, height = struct.unpack(">II", head[16:24])
            visual += math.ceil(width / 28) * math.ceil(height / 28)
    return text, visual


def worst_of(prices, request):
    text, visual = request_size(request)
    return dollars(prices, request["model"], text + visual + OVERHEAD_TOKENS,
                   request["max_tokens"])


# ---------------------------------------------------------------------------
# The service
# ---------------------------------------------------------------------------

def read_key():
    """The key, or an error that tells neither the key nor its path."""
    try:
        with open(os.environ["PROBE_KEYFILE"], encoding="ascii") as handle:
            key = handle.read().strip()
    except KeyError:
        raise Refused("PROBE_KEYFILE is not set") from None
    except (OSError, ValueError):
        raise Refused("the key file cannot be read") from None
    if re.match(r"[A-Za-z_][A-Za-z0-9_]*=", key):
        key = key.split("=", 1)[1]
    if not re.fullmatch(r"[\x21-\x7e]+", key):
        raise Refused("the key file does not hold one key") from None
    return key


class NotSent(Exception):
    """The service answered that it did not take the request."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None  # the key goes to one host only


class Service:
    """The three calls of the Message Batches API that are needed."""

    def __init__(self, key):
        self._key = key
        self._open = urllib.request.build_opener(NoRedirect()).open

    def _call(self, url, body=None):
        request = urllib.request.Request(url, data=body, headers={
            "x-api-key": self._key, "anthropic-version": API_VERSION,
            "content-type": "application/json"})
        return self._open(request, timeout=600)

    def create(self, requests):
        body = json.dumps({"requests": requests}).encode("utf-8")
        try:
            with self._call(API, body) as answer:
                return json.load(answer)["id"]
        except urllib.error.HTTPError as error:
            if 400 <= error.code < 500:
                raise NotSent("HTTP %d: %s" % (
                    error.code, error.read(2000).decode("utf-8", "replace"))
                ) from None
            raise

    def models(self):
        with self._call(MODELS_API) as answer:
            return {m["id"] for m in json.load(answer)["data"]}

    def ended(self, batch):
        with self._call("%s/%s" % (API, batch)) as answer:
            return json.load(answer)["processing_status"] == "ended"

    def results(self, batch):
        with self._call("%s/%s/results" % (API, batch)) as answer:
            for line in answer:
                if line.strip():
                    yield json.loads(line)


# ---------------------------------------------------------------------------
# Sending, with the log and the cap
# ---------------------------------------------------------------------------

class Ledger:
    """What has been sent and what it has cost, on disk."""

    def __init__(self, out, cap, service, wait=time.sleep, say=print):
        if not 0 < cap <= CAP_LIMIT:
            raise Refused("the cap is at most %g dollars" % CAP_LIMIT)
        self.out, self.cap, self.service = out, cap, service
        self.wait, self.say = wait, say
        self.raw = os.path.join(out, "raw")
        self.prices = load_prices(out)
        self.batches, self.usage = [], []
        os.makedirs(self.raw, exist_ok=True)
        path = os.path.join(self.raw, "batches.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                self.batches = json.load(handle)
        path = os.path.join(self.raw, "usage.jsonl")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                self.usage = [json.loads(l) for l in handle if l.strip()]
        self.logged = {(u["batch"], u["custom_id"]) for u in self.usage}

    def save(self):
        matching.write_json(os.path.join(self.raw, "batches.json"),
                            self.batches)

    def spent(self, kind=None):
        return sum(cost_of(self.prices, u["model"], u["usage"])
                   for u in self.usage if kind in (None, u["kind"]))

    def in_flight(self):
        return sum(w for b in self.batches if b["status"] in ("sending", "sent")
                   for name, w in b["worst"].items()
                   if (b["id"], name) not in self.logged)

    def check(self, jobs):
        worst = sum(j["worst"] for j in jobs)
        total = self.spent() + self.in_flight() + worst
        if total > self.cap:
            raise Refused(
                "nothing sent: spent %.2f, in flight %.2f, worst case of the "
                "%d to send %.2f, over the cap of %.2f" % (
                    self.spent(), self.in_flight(), len(jobs), worst,
                    self.cap))

    def send(self, kind, jobs):
        """All the jobs, one batch per model, after one check for them all."""
        self.check(jobs)
        by_model = collections.defaultdict(list)
        for job in jobs:
            by_model[job["params"]["model"]].append(job)
        for model, mine in by_model.items():
            batch = {"kind": kind, "model": model, "status": "sending",
                     "id": None, "worst": {j["name"]: j["worst"] for j in mine}}
            self.batches.append(batch)
            self.save()
            try:
                batch["id"] = self.service.create(
                    [{"custom_id": j["name"], "params": j["params"]}
                     for j in mine])
            except NotSent:
                batch["status"] = "not sent"
                self.save()
                raise
            batch["status"] = "sent"
            self.save()
            self.say("sent %d %s to %s" % (len(mine), kind, model))

    def collect(self):
        """Wait for what is in flight and store it."""
        for batch in self.batches:
            if batch["status"] == "sending":
                raise Refused(
                    "a batch was being sent when a run was cut. See in the "
                    "console whether it exists; then, in raw/batches.json, "
                    "write its id and status \"sent\", or status \"not sent\"")
        for batch in self.batches:
            if batch["status"] != "sent":
                continue
            while not self.service.ended(batch["id"]):
                self.wait(POLL_SECONDS)
            for record in self.service.results(batch["id"]):
                self.store(batch, record)
            batch["status"] = "done"
            self.save()
            self.say("%s, %s: spent so far %.4f dollars" % (
                batch["kind"], batch["model"], self.spent()))

    def store(self, batch, record):
        """The usage first, then the answer as it came."""
        name, result = record["custom_id"], record["result"]
        if (batch["id"], name) not in self.logged:
            usage = None
            if result["type"] == "succeeded":
                usage = result["message"]["usage"]
            line = {"batch": batch["id"], "custom_id": name,
                    "kind": batch["kind"], "model": batch["model"],
                    "result": result["type"], "usage": usage}
            line["dollars"] = round(
                cost_of(self.prices, batch["model"], usage), 6)
            with open(os.path.join(self.raw, "usage.jsonl"), "a",
                      encoding="utf-8", newline="\n") as handle:
                handle.write(json.dumps(line) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            self.usage.append(line)
            self.logged.add((batch["id"], name))
        matching.write_json(
            os.path.join(self.raw, batch["kind"], name + ".json"), record)

    def run(self, kind, jobs, parse):
        """Send each job until it has an answer, with one retry for one that
        is not valid. A request the service did not process (errored, expired,
        canceled) has no answer and no cost: it is sent once more here, and
        after that only by a new run. Returns the names left without one."""
        folder = os.path.join(self.raw, kind)
        self.collect()
        resent = collections.Counter()
        while True:
            wanted = []
            for job in jobs:
                name = job["name"]
                if matching.settle(folder, name, parse)[0] in ("valid",
                                                               "failed"):
                    continue
                stored = matching.attempts(folder, name)
                if stored and stored[-1]["result"]["type"] != "succeeded":
                    resent[name] += 1
                    if resent[name] > 1:
                        continue
                wanted.append(dict(job, name="%s-a%d" % (name,
                                                         len(stored) + 1)))
            if not wanted:
                break
            before = len(self.usage)
            self.send(kind, wanted)
            self.collect()
            if all(u["result"] != "succeeded" for u in self.usage[before:]):
                raise Refused("the service processed none of the last %d "
                              "requests; see raw/%s" % (len(wanted), kind))
        return [j["name"] for j in jobs if matching.settle(
            folder, j["name"], parse)[0] in ("missing", "retry")]


# ---------------------------------------------------------------------------
# Readings
# ---------------------------------------------------------------------------

def packages(out):
    """{copy: (capsule, parts)}, checked against copies.sha256."""
    sums = {}
    with open(os.path.join(out, "copies.sha256"), encoding="utf-8") as handle:
        for line in handle:
            digest, name = line.split()
            sums[name] = digest
    found = {}
    for entry in seeding.load_manifest(out)["copies"]:
        parts = package(os.path.join(out, "copies", entry["id"],
                                     entry["capsule"]))
        if sums.get(entry["id"]) != package_sum(parts):
            raise Refused("%s is not the copy that was frozen" % entry["id"])
        found[entry["id"]] = (entry["capsule"], parts)
    return found


def reading_jobs(out, prices, wanted):
    """The jobs of the copies whose capsule passes the test `wanted`."""
    prompt, jobs = reader_text(out), []
    for name, (capsule, parts) in packages(out).items():
        if wanted(capsule):
            for reader, model in MODELS.items():
                request = reader_params(prompt, parts, model)
                jobs.append({"name": "%s-%s" % (name, reader),
                             "params": request,
                             "worst": worst_of(prices, request)})
    return jobs


def projection(ledger, jobs):
    """Expected cost of the whole test from the readings of the gate.

    Input grows with the size of the package, output is the mean of the gate,
    retries included. The reserve for the judges takes the pairs per reading
    of the gate, one more round for those that may pass to known_clean.md, and
    JUDGE_OUTPUT_EXPECTED tokens a vote."""
    out, prices = ledger.out, ledger.prices
    gate_copies = {e["id"] for e in seeding.load_manifest(out)["copies"]
                   if e["capsule"] == GATE_CAPSULE}
    lines = {"rest": 0.0, "gate": 0.0}
    for reader, model in MODELS.items():
        mine = [j for j in jobs if j["name"].endswith("-" + reader)]
        gate = {j["name"]: sum(request_size(j["params"])) for j in mine
                if j["name"].rsplit("-", 1)[0] in gate_copies}
        used = [u for u in ledger.usage if u["kind"] == "readings" and u["usage"]
                and u["custom_id"].rsplit("-", 1)[0] in gate]
        if {u["custom_id"].rsplit("-", 1)[0] for u in used} != set(gate):
            raise Refused("the gate is not complete")
        sent = sum(gate[u["custom_id"].rsplit("-", 1)[0]] for u in used)
        ratio = sum(u["usage"]["input_tokens"] for u in used) / sent
        output = sum(u["usage"]["output_tokens"] for u in used) / len(used)
        calls = len(used) / len(gate)
        lines["gate"] += sum(cost_of(prices, model, u["usage"]) for u in used)
        lines["rest"] += calls * sum(
            dollars(prices, model, sum(request_size(j["params"])) * ratio,
                    output) for j in mine if j["name"] not in gate)
    found = matching.match(out, gate_copies)
    pairs = [p for p in found["pairs"] if p["by"] == "judges"]
    second = [p for p in found["pending"] if p["kind"] == "item"]
    second += [p for p in pairs if p["items"]]
    per_reading = (len(pairs) + len(second)) / (len(gate_copies) * len(MODELS))
    import run_judges
    sizes = [len(run_judges.judge_text(out, p).encode("utf-8"))
             for p in pairs + [p for p in found["pending"]
                               if p["kind"] == "item"]]
    size = sum(sizes) / len(sizes) if sizes else 0
    lines["judges"] = per_reading * len(jobs) * sum(
        dollars(prices, m, size / BYTES_PER_TOKEN_EXPECTED,
                JUDGE_OUTPUT_EXPECTED) for m in MODELS.values())
    lines["pairs"] = per_reading * len(jobs)
    lines["total"] = lines["gate"] + lines["rest"] + lines["judges"]
    return lines


def run_stage(ledger, stage):
    out, say = ledger.out, ledger.say
    jobs = reading_jobs(out, ledger.prices, lambda c: True)
    gate_names = {j["name"] for j in reading_jobs(
        out, ledger.prices, lambda c: c == GATE_CAPSULE)}
    if stage == "gate":
        mine = [j for j in jobs if j["name"] in gate_names]
    else:
        expected = projection(ledger, jobs)
        if expected["total"] > ledger.cap:
            raise Refused("nothing sent: the projection of the gate, %.2f, is "
                          "over the cap of %.2f" % (expected["total"],
                                                    ledger.cap))
        mine = [j for j in jobs if j["name"] not in gate_names]
    left = ledger.run("readings", mine, matching.parse_answer)
    say("readings of this stage: %d, without an answer: %d %s" % (
        len(mine), len(left), " ".join(left)))
    say("spent: %.4f dollars" % ledger.spent())
    if stage == "gate" and not left:
        expected = projection(ledger, jobs)
        say("measured, %d readings of the gate: %.4f" % (
            len(mine), expected["gate"]))
        say("projected, the other %d readings: %.2f" % (
            len(jobs) - len(mine), expected["rest"]))
        say("reserve for the judges, about %d pairs: %.2f" % (
            round(expected["pairs"]), expected["judges"]))
        say("projection for the whole test: %.2f, cap %.2f" % (
            expected["total"], ledger.cap))
    return 1 if left else 0


def check_service(service, say=print):
    """Whether the service takes the key, the version and the four IDs."""
    try:
        there = service.models()
    except urllib.error.HTTPError as error:
        raise Refused("the list of models gave HTTP %d: %s" % (
            error.code, error.read(2000).decode("utf-8", "replace"))) from None
    for reader, model in MODELS.items():
        say("%s %s: %s" % (reader, model,
                           "there" if model in there else "NOT THERE"))
    return 0 if set(MODELS.values()) <= there else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True)
    parser.add_argument("--cap", type=float)
    parser.add_argument("--stage", choices=("check", "gate", "rest"))
    parser.add_argument("--package-sums", action="store_true",
                        help="write copies.sha256 and send nothing")
    args = parser.parse_args()
    if args.package_sums:
        with open(os.path.join(args.out, "copies.sha256"), "w",
                  encoding="utf-8", newline="\n") as handle:
            for entry in seeding.load_manifest(args.out)["copies"]:
                parts = package(os.path.join(args.out, "copies", entry["id"],
                                             entry["capsule"]))
                handle.write("%s  %s\n" % (package_sum(parts), entry["id"]))
        return 0
    if args.stage is None or args.cap is None and args.stage != "check":
        parser.error("--stage and --cap are needed")
    try:
        if args.stage == "check":
            return check_service(Service(read_key()))
        ledger = Ledger(args.out, args.cap, Service(read_key()))
        return run_stage(ledger, args.stage)
    except (Refused, NotSent) as reason:
        print("stopped: %s" % reason)
        return 2


if __name__ == "__main__":
    sys.exit(main())
