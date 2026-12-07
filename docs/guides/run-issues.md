# Record issues, deviations and failed runs

## Goal

Document what happened on a run so that status reports and QA crawls treat
it correctly. Three bools in the date folder's `RunOverview.csv` are the
only trigger; everything else is generated for you as a
`run_XX_Issues.yaml` ticket you fill in. **Never create the yaml by hand.**

| I'm recording… | Set in `RunOverview.csv` | Effect |
| --- | --- | --- |
| A deliberate design choice (flew outside solar window, altered pattern or sensor config) | `Deviations=True` | Run stays `clean`; excluded from QA cross-run baselines by default; QC01 annotates covered checks instead of failing them. |
| Something went wrong but there's (some) data | `Issues=True` | Run is `untriaged` until every payload ticket is closed. |
| Total loss, no usable data | `RunFailed=True` | Run is `failed`; one `run_failure` block to fill, tickets can stay TODO. |

Combine freely (`Issues` + `RunFailed`, `Deviations` + `Issues`).
Severity ladder and generator contract: `Code.functions.issue_yaml`
(`classify_run` docstring) and
[DS01 README](../../Code/DS01_StorageReporting/README.md#status-vocabulary).

## Steps

1. **Flip the bool(s)** on the run's row in
   `<project>/<YYYY><Site>/<Sensor>/<YYYYMMDD>/RunOverview.csv`:

   ```text
   Run,Deviations,Issues,RunFailed
   run_00,True,False,False
   run_01,False,True,False
   ```

2. **Generate the template** by re-running ProjectBuilder (same as any
   FieldLog change; add `--historical` for dates >14 days old):

   ```bash
   conda run --live-stream -n datastorage python ProjectBuilder.py --historical
   ```

   A `run_XX_Issues.yaml` appears next to `RunOverview.csv`. If one already
   exists it is patched additively (new blocks appended, nothing you wrote
   is touched). Scheduled PS00 scans (if you run them) also create/patch
   templates, so a bool flipped and left alone will still get its yaml —
   just not immediately.

3. **Fill it in.** The file is "delete-down" on the intent axis and
   "close each ticket" on the outcome axis:

   ```yaml
   triggers: [Deviations, Issues]        # generator keeps this in sync — don't edit

   # intent axis — DELETE what doesn't apply, never add
   intended_payloads: [vnir, swir, lidar]          # delete a payload you didn't intend to fly
   deployables_placed: [gcps, elm_panels, val_panels]   # delete what wasn't put out
   flight_compliance: [solar_window, flight_pattern, sensor_config]
   design_note: ''                       # REQUIRED when anything above was deleted

   # outcome axis — one ticket per payload, close every one
   payload_outcomes:
     - payload: vnir
       state: TODO            # ok | fixed | caution | failed  (wip/TODO = still open)
       detected_stage: TODO   # field | download | bundle | process | qc_testing | qc_report | raw_cleanup
       reason: TODO           # gnss | sensor_fault | weather | power | operator | hazard | design_flaw | other
       note: ""               # required when reason is 'other'
   ```

   - **Deviation:** delete the `flight_compliance` entry you broke
     (`solar_window` → time-to-noon checks; `flight_pattern` → sidelap;
     `sensor_config` → GSD/frame-rate/oversampling) and write `design_note`.
   - **Issues:** set every ticket's `state`. `ok` = nothing wrong with that
     payload; `fixed` = reworked, fully usable; `caution` = usable with
     caveats (explain in `note`); `failed` = no usable data. For anything
     but `ok` also fill `detected_stage` and `reason`.
   - **RunFailed:** fill the `run_failure` block (`detected_stage`, `reason`,
     `note`). Payload tickets may stay TODO.

4. **Commit** `RunOverview.csv` + the yaml (`git add` both; PS00 will also
   auto-commit them on its next run unless `--no-gitsync`).

## QC findings (machine-authored, same file)

PS00 also backfills a `qc_findings` section from `QC0*_detail.json` reports.
Those entries open as `TODO` regardless of the `Issues` bool. You close them
with `accepted` (note required), `caution` or `failed`; `fixed` is written
only by a QC re-run that measures the check good. Never set `ok` on a
finding — if the threshold was wrong, fix the spec yaml and re-run QC.

## What downstream does with it

| Severity (`classify_run`) | When | QA crawl default |
| --- | --- | --- |
| `clean` | no bools, or `Deviations` only, or all tickets/findings `ok`/`fixed` | included (deviation runs excluded; `--include-flight-deviations` re-adds) |
| `accepted` | all resolved, ≥1 finding `accepted` | included, annotated |
| `untriaged` | any `TODO`/`wip`, or `Issues` set with no yaml yet | excluded |
| `degraded` | any `caution`/`failed` ticket or finding, or unparseable yaml | excluded |
| `failed` | `RunFailed` set | excluded |

## Common failures

| Symptom | Fix |
| --- | --- |
| Run stuck `untriaged` after I closed everything | A ticket still says `TODO`/`wip`, or a `qc_findings` entry is open. `grep -n "TODO\|wip" run_XX_Issues.yaml`. |
| `*_undocumented` run_status in PS00 | Bool is set but the yaml is missing or unparseable. Re-run ProjectBuilder (step 2) or fix the YAML syntax — the generator never "repairs" files. |
| My edits were overwritten | They weren't — the generator only appends. Check `git log -p` on the file; if content changed, someone else edited it. |
| I set `Issues` by mistake | Flip it back to False and delete the untouched template. The `triggers` line re-syncs on the next scan. |
| Deviation still shows as QC01 failure | The matching `flight_compliance` entry wasn't deleted, or `design_note` is empty. |
