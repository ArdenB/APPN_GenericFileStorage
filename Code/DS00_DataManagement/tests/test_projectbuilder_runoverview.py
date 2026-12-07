"""Tests for ProjectBuilder._runOverviewTable (RunOverview.csv spec columns).

Covers new-table creation, the FieldLog ``DuplicateRuns`` gate on the
duplicate-tracking columns (added when set, stripped when unset and
all-default, kept when they hold real curation), migration of legacy
tables, row appends, canonical column ordering and preservation of
user-added columns/values. Synthetic ``tmp_path`` folders only --
machine-independent.

Run with:
    pytest Code/DS00_DataManagement/tests/test_projectbuilder_runoverview.py -v
"""

import argparse
import importlib.util
import os
import pathlib
import sys

import pandas as pd
import pytest

# ---------------------------------------------------------------------------
# Ensure repo root is importable (ProjectBuilder imports Code.functions.*)
# ---------------------------------------------------------------------------
_REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


# ==================================================================================
@pytest.fixture(scope="module")
def pb():
    """Import ProjectBuilder by file path (script, not a package).

    Returns
    -------
    module
        The loaded ProjectBuilder module.
    """
    path = _REPO_ROOT / "ProjectBuilder.py"
    spec = importlib.util.spec_from_file_location("pb_runoverview", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ==================================================================================
@pytest.fixture()
def args():
    """Namespace with git disabled (repo is None in every test)."""
    return argparse.Namespace(no_git=True)


# ==================================================================================
def _status_cols():
    """Canonical status-only specced column order for RunOverview.csv."""
    return ["Deviations", "Issues", "RunFailed"]


def _spec_cols():
    """Full specced column order when DuplicateRuns is set in FieldLog."""
    return _status_cols() + ["DuplicateRun", "DupOf", "BestRun"]


# ==================================================================================
class TestNewTable:
    """Fresh RunOverview.csv creation."""

    def test_columns_and_defaults_no_duplicates(self, pb, args, tmp_path):
        runs = ["run_00", "run_01"]
        df, gitmod = pb._runOverviewTable(str(tmp_path), runs, "CALVIS",
                                          False, args, None, False)
        assert gitmod is False
        assert list(df.columns) == _status_cols()
        assert list(df.index) == runs
        for col in _status_cols():
            assert not df[col].any()

    def test_duplicates_flag_adds_columns(self, pb, args, tmp_path):
        runs = ["run_00", "run_01"]
        df, _ = pb._runOverviewTable(str(tmp_path), runs, "CALVIS",
                                     True, args, None, False)
        assert list(df.columns) == _spec_cols()
        for col in ["Deviations", "Issues", "RunFailed",
                    "DuplicateRun", "BestRun"]:
            assert not df[col].any()
        # DupOf writes as empty cells (reads back NaN)
        written = pd.read_csv(tmp_path / "RunOverview.csv", index_col="Run")
        assert written["DupOf"].isna().all()

    def test_fieldobs_gets_fielddatatype(self, pb, args, tmp_path):
        df, _ = pb._runOverviewTable(str(tmp_path), ["run_00"], "FIELDOBS",
                                     False, args, None, False)
        assert list(df.columns) == _status_cols() + ["FieldDataType"]


# ==================================================================================
class TestMigration:
    """Back-filling specced columns into existing tables."""

    def test_legacy_status_only_table_gains_duplicate_cols(
            self, pb, args, tmp_path):
        pd.DataFrame({"Run": ["run_00"], "Deviations": [True],
                      "Issues": [False], "RunFailed": [False]}).to_csv(
            tmp_path / "RunOverview.csv", index=False)
        df, _ = pb._runOverviewTable(str(tmp_path), ["run_00"], "CALVIS",
                                     True, args, None, False)
        assert list(df.columns) == _spec_cols()
        assert df.loc["run_00", "Deviations"] == True  # value untouched
        assert df.loc["run_00", "DuplicateRun"] == False
        assert df.loc["run_00", "BestRun"] == False

    def test_status_only_table_stays_lean_without_flag(
            self, pb, args, tmp_path):
        pd.DataFrame({"Run": ["run_00"], "Deviations": [True],
                      "Issues": [False], "RunFailed": [False]}).to_csv(
            tmp_path / "RunOverview.csv", index=False)
        fpath = tmp_path / "RunOverview.csv"
        os.utime(fpath, (1_000_000_000, 1_000_000_000))
        df, _ = pb._runOverviewTable(str(tmp_path), ["run_00"], "CALVIS",
                                     False, args, None, False)
        assert list(df.columns) == _status_cols()
        assert fpath.stat().st_mtime == 1_000_000_000  # not rewritten

    def test_all_default_duplicate_cols_stripped_without_flag(
            self, pb, args, tmp_path):
        # A table back-filled while the flag was set (or by the old
        # unconditional migration) loses the unused columns again.
        pb._runOverviewTable(str(tmp_path), ["run_00", "run_01"], "CALVIS",
                             True, args, None, False)
        df, _ = pb._runOverviewTable(str(tmp_path), ["run_00", "run_01"],
                                     "CALVIS", False, args, None, False)
        assert list(df.columns) == _status_cols()
        written = pd.read_csv(tmp_path / "RunOverview.csv", index_col="Run")
        assert list(written.columns) == _status_cols()

    def test_real_duplicate_values_kept_without_flag(self, pb, args, tmp_path):
        # Curated duplicate data survives an unset FieldLog flag, and a
        # partially migrated table still gains the missing BestRun column.
        pd.DataFrame({
            "Run": ["run_00", "run_22"],
            "Deviations": [True, True], "Issues": [False, False],
            "RunFailed": [False, False], "Sensor": ["AU", "AU"],
            "TakeoffTime": ["10:57", "10:57"],
            "DuplicateRun": [False, True],
            "GNSSmethod": ["PPRTX", "BaseStation"],
            "DupOf": [None, 0.0],
        }).to_csv(tmp_path / "RunOverview.csv", index=False)
        df, _ = pb._runOverviewTable(str(tmp_path), ["run_00", "run_22"],
                                     "CALVIS", False, args, None, False)
        # Specced columns first (BestRun inserted), user columns after
        assert list(df.columns) == _spec_cols() + [
            "Sensor", "TakeoffTime", "GNSSmethod"]
        # Existing values preserved
        assert df.loc["run_22", "DuplicateRun"] == True
        assert df.loc["run_22", "DupOf"] == 0.0
        assert df.loc["run_22", "GNSSmethod"] == "BaseStation"
        assert df.loc["run_22", "BestRun"] == False

    def test_caliweek_style_table_gains_only_bestrun(self, pb, args, tmp_path):
        # Mimics the Roseworthy layout: DuplicateRun/GNSSmethod/DupOf were
        # hand-added as user columns before BestRun was specced.
        pd.DataFrame({
            "Run": ["run_00", "run_22"],
            "Deviations": [True, True], "Issues": [False, False],
            "RunFailed": [False, False], "Sensor": ["AU", "AU"],
            "TakeoffTime": ["10:57", "10:57"],
            "DuplicateRun": [False, True],
            "GNSSmethod": ["PPRTX", "BaseStation"],
            "DupOf": [None, 0.0],
        }).to_csv(tmp_path / "RunOverview.csv", index=False)
        df, _ = pb._runOverviewTable(str(tmp_path), ["run_00", "run_22"],
                                     "CALVIS", True, args, None, False)
        # Specced columns first (BestRun inserted), user columns after
        assert list(df.columns) == _spec_cols() + [
            "Sensor", "TakeoffTime", "GNSSmethod"]
        # Existing values preserved
        assert df.loc["run_22", "DuplicateRun"] == True
        assert df.loc["run_22", "DupOf"] == 0.0
        assert df.loc["run_22", "GNSSmethod"] == "BaseStation"
        assert df.loc["run_22", "BestRun"] == False

    def test_missing_runs_appended_with_defaults(self, pb, args, tmp_path):
        pb._runOverviewTable(str(tmp_path), ["run_00"], "CALVIS",
                             True, args, None, False)
        df, _ = pb._runOverviewTable(str(tmp_path), ["run_00", "run_01"],
                                     "CALVIS", True, args, None, False)
        assert list(df.index) == ["run_00", "run_01"]
        assert df.loc["run_01", "DuplicateRun"] == False
        assert df.loc["run_01", "BestRun"] == False

    def test_up_to_date_table_not_rewritten(self, pb, args, tmp_path):
        pb._runOverviewTable(str(tmp_path), ["run_00"], "CALVIS",
                             True, args, None, False)
        fpath = tmp_path / "RunOverview.csv"
        os.utime(fpath, (1_000_000_000, 1_000_000_000))
        pb._runOverviewTable(str(tmp_path), ["run_00"], "CALVIS",
                             True, args, None, False)
        assert fpath.stat().st_mtime == 1_000_000_000


# ==================================================================================
class TestFieldLogColumnMigration:
    """_df_col_check keeps registered FieldLog rows registered.

    Back-filling a new specced column (e.g. DuplicateRuns) changes the row
    hash; verified rows must get a fresh CheckSum over the new column set,
    not a blanked one -- a NaN checksum re-runs Rowchecker's date gates and
    hard-fails historical rows without --historical.
    """

    def _fieldlog(self, tmp_path, cols, rows):
        fname = tmp_path / "FieldLog.csv"
        pd.DataFrame(rows, columns=cols).to_csv(fname, index=False)
        return str(fname)

    def _row_hash(self, row):
        return float(pd.util.hash_pandas_object(row.drop("CheckSum")).sum()
                     % 100000000)

    def test_registered_row_rechecksummed(self, pb, args, tmp_path):
        old_cols = ["Year", "Month", "Day", "Sensor", "Technician", "Runs",
                    "Site", "MakeNotesFile", "MakeTableFile", "CheckSum"]
        new_cols = old_cols[:-1] + ["DuplicateRuns", "CheckSum"]
        fname = self._fieldlog(tmp_path, old_cols, [
            [2025, 6, 20, "MOLE", "Bryn", 1, "IAWatson", True, True, None]])
        # Register the row: stored checksum matches the old-column hash
        dfx = pd.read_csv(fname)
        dfx.loc[0, "CheckSum"] = self._row_hash(dfx.loc[0])
        dfx.to_csv(fname, index=False)
        dfx = pd.read_csv(fname)

        out, _ = pb._df_col_check(dfx, fname, new_cols, args, None, False)
        ondisk = pd.read_csv(fname)
        assert list(ondisk.columns) == new_cols
        # Still registered: checksum verifies over the NEW column set
        assert not pd.isna(ondisk.loc[0, "CheckSum"])
        assert ondisk.loc[0, "CheckSum"] == self._row_hash(ondisk.loc[0])

    def test_unregistered_and_edited_rows_untouched(self, pb, args, tmp_path):
        old_cols = ["Year", "Month", "Day", "Sensor", "Technician", "Runs",
                    "Site", "MakeNotesFile", "MakeTableFile", "CheckSum"]
        new_cols = old_cols[:-1] + ["DuplicateRuns", "CheckSum"]
        fname = self._fieldlog(tmp_path, old_cols, [
            [2026, 9, 1, "CALVIS", "Connor", 2, "Llara", True, True, None],
            [2026, 9, 2, "CALVIS", "Connor", 3, "Llara", True, True, 12345.0]])

        dfx = pd.read_csv(fname)
        out, _ = pb._df_col_check(dfx, fname, new_cols, args, None, False)
        ondisk = pd.read_csv(fname)
        # Never-registered row stays NaN (Rowchecker registers it next pass)
        assert pd.isna(ondisk.loc[0, "CheckSum"])
        # Edited row (stale stored value) keeps it: mismatch still surfaces
        assert ondisk.loc[1, "CheckSum"] == 12345.0
