# Contract: Baseline and Report Files

## Baseline file (UTF-8 JSON)

```json
{
  "application": "litscan",
  "type": "baseline",
  "format-version": 1,
  "version": "3.0.0",
  "run-date": "2027-01-01 22:00:00",
  "findings": {
    "\"abc\"": {
      "../src/a.py": 3
    }
  }
}
```

- `findings`: literal key → file key → count (an integer of 1 or more). Keys are sorted, so
  re-recording gives small diffs. See [data-model.md](../data-model.md) for the keys.
- A file is accepted as a baseline only if `application`, `type` and `format-version` match and
  `findings` has this shape. A litscan report is not a baseline.
- `version` and `run-date` are informational.
- For `--write-baseline` to overwrite an existing file, `application` and `type` must match.

## JSON report

Without `--baseline`: unchanged.

With `--baseline`, two kinds of keys are added:

```json
{
  "baseline": { "file": "litscan-baseline.json" },
  "findings": [
    {
      "count": 2,
      "literal": "\"abc\"",
      "files": ["C:\\repo\\src\\a.py:1:4"],
      "baseline-count": 3,
      "current-count": 5
    }
  ]
}
```

`files` lists every current location in the exceeding files (five in this example; one shown).
`baseline.file` is the `--baseline` value as given.

## HTML report

Without `--baseline`: unchanged.

With `--baseline`:

- A highlighted notice in the header: "Compared with baseline: `<file>`. Only findings above the
  baseline are shown."
- The summary line says the literals are above the baseline.
- Two extra columns, "Baseline" and "Current", after "Count".
- The notice also appears when there are no findings.
- Sorting and filtering behave as before.
