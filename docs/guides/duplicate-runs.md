# Reprocess a run as a duplicate run

## Goal

Re-run processing on an existing run's raw data (e.g. a BaseStation GNSS
re-run, a new `.gpro` with different settings) **without** overwriting the
original products, and tell every downstream tool which version is the
"best" one. The raw stays with the original run; the duplicate only gets
its own `T1_proc`/`T2_traits`.

Full semantics are in the module docstring of
[ProjectBuilder.py](../../ProjectBuilder.py) and
`Code.functions.issue_yaml.run_disposition`.

## Prerequisites

- The original run already exists under
  `<project>/<YYYY><Site>/<Sensor>/<YYYYMMDD>/run_NN/`.
- Clean working tree — ProjectBuilder commits and pushes.

## Steps

1. **Get a new run number.** In the project `FieldLog.csv`, on that date's
   row for that sensor, increase `Runs` by one and set `DuplicateRuns=True`.

   ```text
   Year,Month,Day,Sensor,Technician,Runs,Site,MakeNotesFile,MakeTableFile,DuplicateRuns,CheckSum
   2026,3,9,CALVIS,Arden,2,Area1_East,True,True,True,13224366
   ```

   Editing a registered row changes its checksum, so run with
   `--update-checksums` (and `--historical` if the date is >14 days old):

   ```bash
   conda run --live-stream -n datastorage python ProjectBuilder.py --historical --update-checksums
   ```

   This creates `run_01/` (next number) and adds `DuplicateRun`, `DupOf`,
   `BestRun` columns to the day's `RunOverview.csv`. Existing rows are
   untouched.

2. **Curate `RunOverview.csv`** in the date folder:

   ```text
   Run,Deviations,Issues,RunFailed,DuplicateRun,DupOf,BestRun
   run_00,False,False,False,False,,False
   run_01,False,False,False,True,0,False
   ```

   - `DuplicateRun=True` on the new row; `DupOf` = the original (`0` or
     `run_00`). Chains (`run_02 → run_01 → run_00`) collapse to the root.
   - Leave `BestRun` empty/False everywhere until you've compared the
     outputs — with no `BestRun` the **original** wins by default.

3. **Process** into `run_01/T1_proc/` as normal. Don't copy raw into
   `run_01/T0_raw/` — it belongs to `run_00`.

4. **Pick the winner.** Once you've decided, set `BestRun=True` on exactly
   one row in the group. Commit `RunOverview.csv` (it's git-tracked and rides
   the sync).

## What downstream does with it

| Tool | Behaviour |
| --- | --- |
| `PS00_ProcessingStatus` | Rules marked `primary_only` in the sensor JSON (raw-side: `download`, `bundle`, `raw_cleanup`, ELM coefficients) are `not_applicable` for duplicates — never `failed_check`. |
| `QA0x` cross-run comparisons | Only each group's winner is included. `--include-duplicates` adds the rest. |
| `QC0x` per-run checks | Run on every row as normal; ignore duplicate status. |

## Verify

- `RunOverview.csv` has the three duplicate columns and `DupOf` resolves to
  a real run.
- PS00 `--dryrun` shows the duplicate with raw-side stages `not_applicable`
  and no `primary_only` failures.
- `FieldLog.csv` row has a fresh numeric `CheckSum`.

## Common failures

| Symptom | Fix |
| --- | --- |
| `ValueError` from `run_disposition`: two `BestRun` rows | Exactly one `BestRun=True` per group. Unset the other. |
| Warning: `DupOf` cyclic / self / names no run | Row degrades to a *flat* duplicate (no group, never a winner). Fix `DupOf`. |
| Warning: `DupOf` set but `DuplicateRun` False | Treated as a duplicate anyway; set `DuplicateRun=True` to silence it. |
| Duplicate columns vanish on next ProjectBuilder run | FieldLog `DuplicateRuns` was not `True`. Columns with real curation are kept (with a warning); all-default ones are stripped. |
| Duplicate shows `failed_check` on `bundle`/`raw_cleanup` | `DuplicateRun` not set on the RunOverview row, so PS00 treated it as primary. |
