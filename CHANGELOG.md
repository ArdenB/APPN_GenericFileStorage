# Changelog

All notable changes to this repository are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions use
[CalVer](https://calver.org/) `vYYYY.MM.MICRO`.

The release tag is the source of truth. [`VERSION`](VERSION) mirrors the
latest tag for tooling that cannot call `git describe --tags`. Individual
scripts keep their own `__version__` for the per-script cache/contract
floors (see `Code/functions/qc_report/reader.py`); those are
unrelated to the repository version.

## [Unreleased]

## [2026.12.1] - 2026-12-08

### Fixed

- `QA01_FlightComparison.py` v2.4 did not compile: a newline was lost on
  the `fl = pd.read_csv(...)` line during the `run_decision` port
  (`80558ac`), joining it onto the previous statement. Whole-file re-copy
  from the development-master repo; no behaviour change.

## [2026.12.0] - 2026-12-08

First tagged release. Locks in the state of the generic repository before the
remaining node-side QC-review work (QV02, `qc_review`) is ported across.

### Included

- **ProjectBuilder.py** v1.0 with the duplicate-run system (`DupOf` /
  `BestRun`), plus `DM01_StructureAdopter` and `DM02_NewProject`.
- **DS01** `PS00_ProcessingStatus` v1.2 and the `reference/sensor_pipelines`
  registry.
- **DS02** QC scripts (`QC00` v2.4, `QC01` v3.2, `QC02` v3.7, `QC03` v2.6)
  and QA scripts (`QA00` v1.3, `QA01` v2.4, `QA02` v1.9), including the QC
  findings loop (`issue_yaml.ensure_finding_tickets`, `run_decision`,
  `finding_groups` / `finding_exclusions`) and the client-facing
  `QC_report.md` v1.4 wording.
- **DS03** plot extraction (`PE00` v2.3 with raster CHM metrics, `PE01` v1.2,
  `PE02` v1.2).
- **DS05** spectral indices (`SI00` v1.1, `SI01` v1.0 MAXAR/JILIN).
- Shared `Code/functions` packages (`core_functions`, `gcp_qc`, `issue_yaml`,
  `plot_extracts`, `plot_layout`, `qc_report`, `spectral_indices`,
  `spectral_qc`) byte-synced with the development-master repository.
- Task guides under `docs/guides/`; 18 test modules.

[Unreleased]: https://github.com/ArdenB/APPN_GenericFileStorage/compare/v2026.12.1...HEAD
[2026.12.1]: https://github.com/ArdenB/APPN_GenericFileStorage/compare/v2026.12.0...v2026.12.1
[2026.12.0]: https://github.com/ArdenB/APPN_GenericFileStorage/releases/tag/v2026.12.0
