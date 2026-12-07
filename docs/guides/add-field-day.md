# Add a field day (build sensor/date/run folders)

## Goal

Create `<node>/<project>/<YYYY><Site>/<Sensor>/<YYYYMMDD>/run_XX/{T0_raw,T1_proc,T2_traits}`
plus the day's `RunOverview.csv` for a collection event. Folders are **only**
ever created from rows in the project's `FieldLog.csv` — never `mkdir` them
by hand.

## Prerequisites

- Project already registered ([new-project.md](new-project.md)).
- The sensor is `TRUE` for this project in `<node>_ProjectsSummary.csv`
  (or pass `--enable-sensors`, see below).
- Clean working tree — ProjectBuilder commits and pushes.

## Steps

1. Append one row per sensor per day to `<node>/<project>/FieldLog.csv`.
   Columns, in order:

   ```text
   Year,Month,Day,Sensor,Technician,Runs,Site,MakeNotesFile,MakeTableFile,DuplicateRuns,CheckSum
   2026,3,14,GOBI,Arden,2,Llara,True,True,False,
   ```

   - `Year/Month/Day` as plain integers (no leading zeros needed).
   - `Sensor` exactly as in `SensorPlatforms` in `NodeSummary.yaml`.
   - `Technician` cannot be blank. `Runs` is the number of `run_XX` folders.
   - `Site` is the bare site name (`Llara`), not the `<YYYY>Llara` folder.
   - `DuplicateRuns` is `False` unless a run is a deliberate reprocess of
     another run's raw data — see [duplicate-runs.md](duplicate-runs.md).
   - Leave `CheckSum` **empty**. ProjectBuilder fills it on registration.

2. Run ProjectBuilder:

   ```bash
   conda run --live-stream -n datastorage python ProjectBuilder.py
   # date more than 14 days ago:
   conda run --live-stream -n datastorage python ProjectBuilder.py --historical
   ```

## Verify

- `ls <node>/<project>/<YYYY><Site>/<Sensor>/<YYYYMMDD>/` shows `run_01…run_NN`
  and `RunOverview.csv`.
- The row in `FieldLog.csv` now has a numeric `CheckSum`.
- `git status` clean, push succeeded.

## Common failures

| Symptom | Fix |
| --- | --- |
| Row silently skipped / error about date | Date is older than 14 days → `--historical`. |
| `CheckSum mismatch` prompt or error | You edited a row that was already registered. Interactive: answer `y`. Non-interactive (cron/agent): add `--update-checksums`. If the edit was a mistake, revert the row instead. |
| Sensor is FALSE in `<node>_ProjectsSummary.csv` | Add `--enable-sensors` to flip it to TRUE automatically (the column must already exist), or edit the CSV first. |
| Sensor not recognised | Name must match `SensorPlatforms` in `NodeSummary.yaml`; new sensors need an entry there **and** a pipeline JSON in `reference/sensor_pipelines/`. |
| Duplicate-run columns appear/disappear in `RunOverview.csv` | Governed by the FieldLog `DuplicateRuns` flag; set it `True` to keep them. |
