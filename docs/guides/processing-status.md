# Check processing status (what's done, what's stalled)

## Goal

Know, for every `project/site/sensor/date/run_XX`, which pipeline stage it is
at (`download → bundle → process → qc_testing → qc_report → raw_cleanup` for
GOBI/CALVIS) and whether it is `complete`, `pending`, `stalled`, `blocked` or
`failed`. Reference for the internals and the status vocabulary:
[Code/DS01_StorageReporting/README.md](../../Code/DS01_StorageReporting/README.md).

## Prerequisites

- Defaults: dataroot = repo root, node = the single node in
  `NodeSummary.yaml`, system = `WS`, human reports always written. Override
  with `--dataroot <path> --node <node> --system WS|NAS` (required if
  `NodeSummary.yaml` declares more than one node).

## Steps

The scanner is read-only on data. It *does* write issue-yaml templates and
`RunOverview.csv` metadata and auto-commits those unless told not to.

```bash
# look, write nothing
conda run --live-stream -n datastorage python Code/DS01_StorageReporting/PS00_ProcessingStatus.py --dryrun

# one project, full run
conda run --live-stream -n datastorage python Code/DS01_StorageReporting/PS00_ProcessingStatus.py --projects 2026_APEx

# full run but don't commit/push metadata
conda run --live-stream -n datastorage python Code/DS01_StorageReporting/PS00_ProcessingStatus.py --no-gitsync
```

## Reading the result

| Where | What |
| --- | --- |
| `<node>/Documents/StorageReports/ProcessingStatus/Node_Status.csv` | whole node, one row per run, one column per stage |
| `…/ProcessingStatus/Sensor/<SENSOR>_Status.csv` | same, per sensor |
| `<project>/Documentation/ProcessingStatus/<project>_Status.csv` | per project |

Quick questions on the node csv:

```python
import pandas as pd
df = pd.read_csv("<node>/Documents/StorageReports/ProcessingStatus/Node_Status.csv")
df[df.completion == "stalled"][["project", "site", "sensor", "run_date", "run"]]
df.groupby("project").completion.value_counts().unstack(fill_value=0)
```

`completion` ("is there work left") and `run_status` ("did the operator
declare issues") are independent — `ok` + `stalled` is normal.

## Common failures

| Symptom | Fix |
| --- | --- |
| `NodeSummary.yaml declares N nodes` | Pass `--node`. |
| A run shows `no_pipeline` | Sensor has no `reference/sensor_pipelines/<SENSOR>.json`. Add one (see that folder's README). |
| Stage is `failed_check` but the files look fine | Read the `done_when` rule in the sensor JSON — usually a count/size limit or a `requires` payload the run doesn't satisfy. |
| Script committed `*_Issues.yaml` you didn't expect | Expected: it writes templates for runs whose `Deviations/Issues/RunFailed` bools are set. Use `--no-gitsync` to review first. |
