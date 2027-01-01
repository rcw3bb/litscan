# Contract: Command Line

`litscan <path> [options]`

## New options

| Option | Value | Behaviour |
|--------|-------|-----------|
| `--write-baseline` | file | Record findings per literal per file; also write the normal report. |
| `--baseline` | file | Report and fail only on what exceeds the recorded counts. |

The two are mutually exclusive.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | Completed: no findings, or none above the baseline; also `--version` and `--help`. |
| 1 | Completed: findings, or findings above the baseline. |
| 2 | Invalid parameters. Nothing scanned or written. |
| 3 | The run failed, including when a selected file cannot be read or parsed (files are named) or configuration cannot be loaded (the source is named). |
| 130 | Interrupted. |

## Validation

Errors go to stderr in click's format and name the parameter:

```text
Error: Invalid value for --workers: must be 1 or greater.
```

The rejection rules are FR-016 in [spec.md](../spec.md).

## File selection

- Only supported extensions are read. `--ext` must be a subset of them.
- A directly named unsupported file prints a warning and is skipped.

## Terminal summary (stderr)

```text
✓ 4 literals (3 unique) → reports\litscan-output.json
✓ 2 literals (1 unique) above baseline litscan-baseline.json → reports\litscan-output.json
```

With `--write-baseline`, a further line says `Baseline written: <file>`, or `Baseline not written.`
when a file could not be scanned. A `--baseline` run with no supported files says
`Compared with baseline <file>: nothing to report.`
