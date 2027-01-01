# Data Model: Literal Findings Baseline

## Finding (existing `LiteralGroup`, extended)

| Field | Type | Notes |
|-------|------|-------|
| `count` | int | Occurrences. Against a baseline: the excess. |
| `literal` | str | Source text including quotes. |
| `files` | list of str | `path:line:column`. Against a baseline: only files that exceeded. |
| `baseline-count` | int, optional | Only against a baseline. Total over the listed files. |
| `current-count` | int, optional | Only against a baseline. Total over the listed files. |

Rule against a baseline: `count == current-count - baseline-count` and `count >= 1`.

## Baseline (in memory)

| Field | Type | Notes |
|-------|------|-------|
| `path` | path | The file it was read from; its folder anchors relative file keys. |
| `counts` | literal key → file key → int | Read-only after loading. |

- **Literal key**: finding literal with `CRLF` replaced by `LF`.
- **File key**: path relative to the baseline folder with `/` separators; absolute if no relative
  path exists.

Persisted format: [contracts/files.md](./contracts/files.md).

## Comparison

1. Group all current findings by literal key, then count locations per file key.
2. A file exceeds when `current > counts.get(literal, {}).get(file, 0)`.
3. A literal with no exceeding file is dropped.
4. Otherwise emit one finding with totals over the exceeding files and their locations. Where
   literals were merged because only their line endings differ, report the text that sorts first.
5. Order by `count` descending, then `literal` ascending.

Baseline entries with no current match are ignored.

## Run outcome

| Outcome | Exit code | Reports | Baseline written |
|---------|-----------|---------|------------------|
| No findings (or none above baseline) | 0 | yes | with `--write-baseline` (empty) |
| Findings (or above baseline) | 1 | yes | with `--write-baseline` |
| No supported files | 0 | no | with `--write-baseline` (empty) |
| Invalid parameters | 2 | no | no |
| Failed run, including a file that cannot be read or parsed | 3 | may be partial | no new or partial file |
| Interrupted | 130 | may be partial | no new or partial file |
