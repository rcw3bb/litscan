# Quickstart: Validate Literal Findings Baseline

Run from the repository root in PowerShell. See [contracts/cli.md](./contracts/cli.md) for exit
codes and [contracts/files.md](./contracts/files.md) for file formats.

## Setup

```powershell
$demo = Join-Path $env:TEMP "litscan-demo"
New-Item -ItemType Directory -Force "$demo\src" | Out-Null
Set-Content "$demo\src\a.py" 'x = "abc"'
Set-Content "$demo\src\notes.txt" '"ignored"'
$base = "$demo\baseline.json"
$out = "$demo\reports"
```

## Scenarios

| # | Command | Expected |
|---|---------|----------|
| 1 | `poetry run litscan $demo\src --output-dir $out` | 1 file scanned, exit 1 |
| 2 | `poetry run litscan $demo\src --output-dir $out --write-baseline $base` | baseline lists `src/a.py: 1`, exit 1 |
| 3 | `poetry run litscan $demo\src --output-dir $out --baseline $base --format all` | 0 findings, both reports say a baseline was used, exit 0 |
| 4 | `Add-Content "$demo\src\a.py" 'y = "abc"'`, then repeat 3 | `"abc"`: count 1, baseline 1, current 2, 2 locations, exit 1 |
| 5 | `poetry run litscan $demo\src --baseline $base --write-baseline $base` | mutual-exclusion error, exit 2 |
| 6 | `poetry run litscan $demo\missing` | error naming the path, exit 2 |
| 7 | `poetry run litscan $demo\src --workers 0` | error naming `--workers`, exit 2 |
| 8 | `poetry run litscan $demo\src --write-baseline $demo\src\a.py` | refused, `a.py` unchanged, exit 2 |

Check each exit code with `$LASTEXITCODE`.

## Portability

Copy `$demo` to another folder and repeat scenario 3 on the copy after scenario 2: no findings.

## Quality gates

```powershell
poetry run pytest --cov=litscan tests --cov-report html
poetry run black litscan; poetry run pylint litscan
```

## Cleanup

```powershell
Remove-Item -Recurse -Force $demo
```
