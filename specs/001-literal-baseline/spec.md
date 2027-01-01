# Feature Specification: Literal Findings Baseline

**Feature Branch**: `001-literal-baseline`

**Created**: 2027-01-01

**Status**: Draft

**Input**: User description: [intent.md](intent.md) - record existing findings in a
baseline, report and fail only on what exceeds it, reject invalid or conflicting parameters,
read only supported file types, and release as a new major version.

## Clarifications

### Session 2027-01-01

- Q: When a literal's count in a file exceeds the baseline, what does the report show? → A:
  The excess as the count, with the baseline and current counts beside it, and every current
  location of that literal in that file.

### Session 2027-01-02

- Q: What happens when a selected file cannot be read or parsed? → A: The run fails: the files
  are named, the exit code is 3 and no baseline is written.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Fail a run that has findings (Priority: P1)

A developer runs litscan in an automated check and needs the exit code to say whether any
hard-coded literals were found, without reading the report.

**Why this priority**: It turns litscan from a report generator into a check that can stop a
build. The baseline stories build on it.

**Independent Test**: Scan a folder that contains literals and one that contains none, and
compare the exit codes.

**Acceptance Scenarios**:

1. **Given** supported files containing literals, **When** the user runs a scan, **Then** the
   report is written and the run exits with the findings code.
2. **Given** supported files with no literals, **When** the user runs a scan, **Then** the run
   exits with the success code.
3. **Given** literals that are all removed by the user's filters, **When** the user runs a scan,
   **Then** the run exits with the success code.
4. **Given** a selected file that cannot be read or parsed, **When** the user runs a scan,
   **Then** the file is named on the terminal and the run exits with code 3.

---

### User Story 2 - Accept existing findings with a baseline (Priority: P1)

A developer adopting litscan on an existing codebase records today's findings once with
`--write-baseline <file>`, then scans with `--baseline <file>` so that only findings added
since then are reported and fail the run.

**Why this priority**: Without it, any real codebase fails on every run, which makes the exit
code unusable.

**Independent Test**: Write a baseline, scan again unchanged, then add one occurrence of a
literal and scan a third time.

**Acceptance Scenarios**:

1. **Given** a codebase with findings, **When** the user runs with `--write-baseline`, **Then** a
   JSON baseline records the count of each literal in each file, the normal report is written,
   and the run exits with the findings code.
2. **Given** a baseline and an unchanged codebase, **When** the user runs with `--baseline`,
   **Then** the report has no findings and the run exits with the success code.
3. **Given** a baseline with `"abc"` 3 times in `a.py`, and `a.py` now has it 5 times, **When**
   the user runs with `--baseline`, **Then** the report shows `"abc"` with count 2, baseline 3,
   current 5 and all 5 locations, and the run exits with the findings code.
4. **Given** a baseline, **When** a literal appears in a file that did not have it, **Then** all
   of its occurrences in that file are reported.
5. **Given** a baseline, **When** lines move but no literal counts rise, **Then** nothing is
   reported.
6. **Given** a baseline, **When** a literal is removed from one file and added to another,
   **Then** the addition is reported; the removal does not offset it.
7. **Given** both `--write-baseline` and `--baseline`, **When** the user runs litscan, **Then**
   the run is rejected with an explanation, and nothing is scanned or written.

---

### User Story 3 - See that a baseline was used (Priority: P2)

A reviewer opening a report can tell immediately whether a baseline was applied, so a short or
empty report is not mistaken for a codebase without literals.

**Why this priority**: A filtered report that looks like a full one misleads its reader.

**Independent Test**: Produce reports of the same code with and without `--baseline` and
compare them.

**Acceptance Scenarios**:

1. **Given** a run with `--baseline`, **When** the HTML report is opened, **Then** a prominent
   notice near the top states that a baseline was used, names the baseline file, and says that
   only findings above the baseline are shown.
2. **Given** a run with `--baseline`, **When** the JSON report is read, **Then** it identifies
   the baseline used, and each finding carries its baseline and current counts.
3. **Given** a run with `--baseline` and nothing above it, **When** either report is opened,
   **Then** it still states that a baseline was used.
4. **Given** a run with `--baseline`, **When** it finishes, **Then** the terminal summary also
   says a baseline was applied.

---

### User Story 4 - Be told about invalid input before scanning (Priority: P2)

A user who mistypes a path or gives a value that makes no sense gets a clear message at once,
instead of an empty report, a silent success, or an internal error.

**Why this priority**: With exit codes in use, silently accepting bad input can let a check
pass when it scanned nothing.

**Independent Test**: Run each invalid value listed under FR-016 and check the message, the
exit code, and that no file was written.

**Acceptance Scenarios**:

1. **Given** a target path that does not exist, **When** the user runs a scan, **Then** the run
   is rejected and the message names the path.
2. **Given** `--workers 0` or a negative `--min`, **When** the user runs a scan, **Then** the run
   is rejected and the message names the parameter and the allowed values.
3. **Given** a `--baseline` file that is missing or is not a litscan baseline, **When** the user
   runs a scan, **Then** the run is rejected before scanning.

---

### User Story 5 - Read only supported files (Priority: P3)

A user scanning a repository with many unrelated files has litscan select only supported file
types from the start, so it neither reads nor counts the rest.

**Why this priority**: It saves time and makes the file count meaningful, but does not change
which literals are found.

**Independent Test**: Scan a folder mixing supported and unsupported files and check the
reported file count.

**Acceptance Scenarios**:

1. **Given** a folder with 2 supported and 10 unsupported files, **When** the user runs a scan,
   **Then** only 2 files are counted and read.
2. **Given** a folder with no supported files, **When** the user runs a scan, **Then** litscan
   reports that no files were found and exits with the success code.

### Edge Cases

- A `--write-baseline` run with no findings, or no supported files, writes an empty baseline and
  exits with the success code.
- A scan that is interrupted or fails leaves no partial baseline; an existing one is unchanged.
- `--write-baseline` naming an existing file that is not a litscan baseline is rejected, so a
  source file or report cannot be overwritten by mistake.
- `--write-baseline` naming the same file as a report output is rejected.
- Files listed in the baseline that no longer exist, or are not part of this scan, are ignored.
- A renamed or moved file counts as new, so its literals are reported.
- The same baseline works from another current directory, another checkout location, and another
  supported platform, including literals that span several lines.
- Recording and comparing with different filters (for example `--mode string`, then `both`) is
  allowed; anything not recorded is reported as above the baseline.
- A file named directly, in the path or a target list, that has an unsupported type is skipped
  with a warning and is not an error.
- A file reached through different spellings of a path (for example relative and absolute) is
  scanned once.
- Syntax errors in a file do not count as a failure to parse it.

## Requirements *(mandatory)*

### Functional Requirements

**Baseline**

- **FR-001**: `--write-baseline <file>` MUST write a JSON baseline recording, for each reported
  literal and each file, the number of occurrences. It MUST still write the normal report with
  all findings.
- **FR-002**: A baseline MUST identify itself as a litscan baseline and its format, and MUST
  identify files relative to the baseline file's own folder so it can be shared between
  checkouts and platforms. An absolute path is used only when no relative path exists, such as
  for a file on another Windows drive.
- **FR-003**: `--baseline <file>` MUST accept a file produced by `--write-baseline` and compare
  counts per literal per file. Line and column positions MUST NOT affect the comparison.
- **FR-004**: Only literal-and-file pairs whose current count is greater than the baseline count
  (zero if absent) MUST be reported.
- **FR-005**: Each finding reported against a baseline MUST show the excess as its count, the
  baseline and current counts, and all current locations in the files that exceeded. For a
  literal exceeding in several files, the three numbers are totals over those files.
- **FR-006**: All existing filters (file types, ignore lists, literal category, functions only,
  target literals, minimum count) MUST be applied before a baseline is recorded or compared.
- **FR-007**: `--write-baseline` and `--baseline` MUST NOT be accepted together.
- **FR-008**: litscan MUST NOT edit or merge baselines; `--write-baseline` replaces a previous
  baseline in full.

**Exit codes**

- **FR-009**: A completed run with no findings, or with `--baseline` and nothing above it, MUST
  exit with code 0.
- **FR-010**: A completed run with findings, or with `--baseline` and at least one finding above
  it, MUST exit with code 1. This includes `--write-baseline` runs with findings.
- **FR-011**: Invalid parameters MUST exit with code 2. Interrupted or failed runs MUST exit
  with a non-zero code other than 1 and 2. A run in which any selected file cannot be read or
  parsed is a failed run: it MUST name those files on the terminal, exit with code 3 and write
  no baseline. Reports are still written for the files that were scanned.

**Report**

- **FR-012**: Reports from a `--baseline` run MUST state prominently that a baseline was used and
  which file, including when there are no findings above it. The terminal summary MUST say so
  too.
- **FR-013**: Existing report formats MUST stay compatible: existing fields keep their names, and
  baseline information is only added. Without `--baseline`, report content is as before.

**Validation**

- **FR-014**: All parameters MUST be validated before any file is scanned or written.
- **FR-015**: A rejected run MUST name the parameter and the reason, without internal error
  traces or file contents.
- **FR-016**: The following MUST be rejected:

| Parameter | Rejected when |
|-----------|---------------|
| path | empty, or any entry does not exist |
| `--target-list` | path is not a single readable file, it lists no targets, or any listed target does not exist |
| `--ext` | empty, or includes an unsupported file type |
| `--output` | empty, contains folder parts, or is not a legal file name |
| `--output-dir` | is an existing file, its nearest existing parent is not a folder, or a folder to be created has an illegal name |
| `--workers` | less than 1 |
| `--db` | is a folder, its parent folder does not exist, has an illegal name, or is an existing file unusable as the scratch database |
| `--min` | less than 0 |
| `--literals` | contains no literal value |
| `--baseline` | missing, unreadable, not a valid litscan baseline, or is a report output or the scratch database |
| `--write-baseline` | is a folder, its nearest existing parent is not a folder, has an illegal name, is an existing non-baseline file, or is a report output or the scratch database |

`--format` and `--mode` are already validated and keep their accepted values. The remaining
parameters take no value.

- **FR-017**: Parameter values not rejected under FR-016 MUST keep their current meaning.

**File selection and release**

- **FR-018**: Only supported file types MUST be selected and read; `--ext` narrows that set.
- **FR-019**: The feature MUST be released as version 3.0.0, with user documentation for the new
  parameters and exit codes, and a changelog entry listing the breaking changes.

### Key Entities

- **Finding**: a literal with its occurrence count and locations, after all filters.
- **Baseline**: a JSON record of accepted findings, identified as a litscan baseline.
- **Baseline entry**: one literal in one file with its accepted count.
- **Report**: the JSON or HTML result of a run, optionally marked as compared with a baseline.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Comparing unchanged code with a baseline just recorded from it gives 0 findings and
  a success exit code every time, including from a different checkout location.
- **SC-002**: With the same filters and no `--min`, adding N occurrences after recording gives
  excess counts that total exactly N.
- **SC-003**: 100% of the invalid inputs in FR-016 are rejected before scanning, with a message
  naming the parameter and no internal error trace.
- **SC-004**: A reader can tell from the top of a report, within 5 seconds, whether a baseline was
  used.
- **SC-005**: The number of files scanned equals the number of supported, non-ignored files.
- **SC-006**: Existing consumers of reports produced without a baseline need no changes.

## Assumptions

- Findings means what the report lists after all filters, so the exit code matches the report.
- A literal is matched by its source text as reported, including quotes; `'a'` and `"a"` differ.
- The minimum count applies to a literal's current total across files, not to the excess.
- With `--min`, a literal below the minimum when recorded is not in the baseline, so all its
  occurrences are reported once it reaches the minimum.
- A baseline stores literal text as it appears in source, which may include hard-coded secrets,
  exactly as reports already do. Users decide whether to commit it.
- Moving the baseline file changes what its relative file paths point to.
- Tightening validation and adding exit codes are intended breaking changes covered by the major
  version, including rejecting values that were previously accepted and silently ignored.
- Permission errors when writing reports or a baseline are a failed run, not an invalid
  parameter.
- A run that finds no supported files writes no report, as today.
- Reports from a run that fails because a file could not be scanned are not marked as
  incomplete. The exit code and terminal message show it.
- Out of scope: new languages, report redesign beyond showing baseline use, and editing or
  merging baselines.
- litscan continues to run on its currently supported Python and platforms, and the project's
  quality gates apply.
