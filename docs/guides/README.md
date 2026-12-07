# Guides — "I want to…"

Task-oriented runbooks. Each guide is one task, one screen: goal → prereqs →
commands → verify → common failures. They do **not** explain how the scripts
work internally; for that follow the links to the per-folder READMEs in
`Code/`.

Conventions used in every guide:

- Run from the **repo root** (`git rev-parse --show-toplevel`).
- Python is the repo conda env: `conda run --live-stream -n datastorage python …`
  (or `conda activate datastorage` once). Create/sync it with
  `conda env update -n datastorage -f environment.yml --prune`.
- Scripts are run with live output. Don't pipe them through `grep`/`head`.

| I want to… | Guide | Underlying tool |
| --- | --- | --- |
| Register a new project and its sites | [new-project.md](new-project.md) | `DM02_NewProject.py` + `ProjectBuilder.py` |
| Add a field day so the sensor/date/run folders get built | [add-field-day.md](add-field-day.md) | `FieldLog.csv` + `ProjectBuilder.py` |
| Reprocess a run without clobbering the original (duplicate runs) | [duplicate-runs.md](duplicate-runs.md) | `FieldLog.csv` + `RunOverview.csv` |
| Record a deviation, issue or failed run | [run-issues.md](run-issues.md) | `RunOverview.csv` bools → `run_XX_Issues.yaml` |
| See where every run is up to / what has stalled | [processing-status.md](processing-status.md) | `PS00_ProcessingStatus.py` |

Reference (not how-to): [AGENTS.md](../../AGENTS.md) for coding rules,
[FolderStructureInfo.txt](../../FolderStructureInfo.txt) for the folder
contract, [reference/sensor_pipelines](../../reference/sensor_pipelines/README.md)
for per-sensor pipeline definitions.

## Adding a guide

Copy an existing one. Keep the headings (`Goal`, `Prerequisites`, `Steps`,
`Verify`, `Common failures`), keep it under ~80 lines, add a row to the table
above. Guides are kept in step with the node-side APPN-42 repo: edit there
first, then copy across.
