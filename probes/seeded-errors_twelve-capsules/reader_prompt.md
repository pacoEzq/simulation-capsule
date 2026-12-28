# Reader prompt (draft for the pre-registration)

The text between the rules is sent as it stands, the same for every copy.
The packaging below fills the place marked CAPSULE.

---

You are given a simulation capsule: a directory that describes one finished
flow simulation through text files, tables and images. Every file comes with
its path. You have nothing else: no other capsule, no solver, no web.

Read all of it and report where the capsule contradicts itself.

A finding is an internal contradiction: two places of this capsule that
cannot both be true, or one value that does not follow from the values it is
declared to come from. The two places may be in the same file or in different
files, and one of them may be an image.

These are not findings:

- a datum you would have liked to see and is not there;
- a remark on style, naming or format;
- a doubt about the modelling, the mesh or the physics that no other datum of
  the capsule contradicts;
- a difference explained by the rounding of the printed digits, or by two
  quantities that the capsule itself says are formed in different ways;
- a sha256 or a token count, which you cannot recompute.

There may be several contradictions, one, or none. An empty list is a valid
answer. Report at most 12, the surest first, one contradiction per finding.

Answer with one JSON object and nothing else:

```json
{
  "findings": [
    {
      "what": "one sentence that states the contradiction",
      "where": [
        {"file": "path as given", "at": "key path, or line or row quoted", "value": "as written there"},
        {"file": "path as given", "at": "key path, or line or row quoted", "value": "as written there"}
      ],
      "why": "the rule, sum or definition that makes the two incompatible, with the numbers"
    }
  ]
}
```

`where` holds both sides of the contradiction. Write a JSON key as a dotted
path (`block.key`), a table row by its coordinates and column, and a line of
`setup.txt` by quoting it. If you find nothing, answer `{"findings": []}`.

CAPSULE

---

# Packaging (proposed)

- The reader receives the directory `capsule_<alias>/` of its copy and nothing
  else: not the `.md` page nor the `.card.json` that sit next to it in the
  repository. Neither the identifier of the copy (`copy_NN`) nor its path is
  shown.
- The rule is the whole directory, not a list of folders: every file and every
  image of it enters the package. A capsule is never passed in part.
  `seed_errors.py verify` lists each directory and fails if any file of it does
  not enter the package.
- Text files, in this order, those that exist: `summary.json`,
  `manifest.json`, `setup.txt`, `features.json`, `diff.json`,
  `signals/signals.json`, then the CSV files of `signals/` and those of
  `planes/`, each in alphabetical order. Each one is preceded by a line
  `===== capsule_<alias>/<path> =====` and is sent whole, unnumbered.
- Then all the images in alphabetical order of their path, each preceded by the
  same line.
- The size of each copy, in characters of text, is in `diff_summary.md`.
