# Register a new project

## Goal

A new `<node>/<YYYY>_<ProjectName>/` folder with `ProjectSummary.yaml`, a row
in `<node>_ProjectsSummary.csv` and `<node>_SyncSummary.csv`, an empty
`FieldLog.csv`, and one `<YYYY><SiteName>/` folder per site — committed and
pushed.

## Prerequisites

- Clean working tree (`git status`) — ProjectBuilder commits and pushes.
- Project name is `YYYY_ProjectName` (4-digit year, underscore, letters/digits,
  no spaces). Site names are CamelCase, no spaces.
- Sensor names must be in `SensorPlatforms` in
  [NodeSummary.yaml](../../NodeSummary.yaml).

## Steps

1. Write a spec yaml with only the fields you know (keys mirror
   `ProjectSummary.yaml`; anything omitted gets the template default):

   ```yaml
   # /tmp/newproject_ProjectName.yaml
   project:
     FullName: Cotton nitrogen trial
     funding_source: GRDC
     researchers:
       - FirstName: Jane
         LastName: Doe
         email: jane.doe@sydney.edu.au
         institution: The University of Sydney
     sites:
       - name: Llara
         season: Winter
       - name: Narrabri
         year: 2027        # only when it differs from the project year
   ```

   Leave out `ControlledEnvironment` (all node sites are field sites) and
   per-site `sensors` (rebuilt from `FieldLog.csv`).

2. Dry run, read the printed CSV row / yaml / site list, then write:

   ```bash
   conda run --live-stream -n datastorage python Code/DS00_DataManagement/DM02_NewProject.py \
       --project 2026_ProjectName --sensors GOBI CALVIS \
       --spec /tmp/newproject_ProjectName.yaml --dry-run
   # same command without --dry-run
   ```

3. Build the folders (one run; pulls, commits, pushes):

   ```bash
   conda run --live-stream -n datastorage python ProjectBuilder.py
   ```

## Verify

- `ls <node>/2026_ProjectName` shows `Documentation/`, `Code/`,
  `FieldLog.csv`, `ProjectSummary.yaml` and a `<YYYY><SiteName>/` per site.
- `<node>_SyncSummary.csv` has the project row.
- `git log -1 --stat` is the ProjectBuilder commit; `git status` is clean.

Next: [add-field-day.md](add-field-day.md) — nothing under the site folder
exists until `FieldLog.csv` has rows.

## Common failures

| Symptom | Fix |
| --- | --- |
| DM02 rejects name / unknown sensor / duplicate project | Fix the input and re-run. Don't hand-edit the CSV or yaml. |
| Push fails in ProjectBuilder | Credentials. Fix and `git push`; do not re-run with `--no-git` or force. |
| Unrelated staged changes get swept into the commit | Stash or commit them first; ProjectBuilder stages the whole tree. |
