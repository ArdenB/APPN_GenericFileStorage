"""Tests for DM02_NewProject.

Synthetic ``tmp_path`` node only -- machine-independent.

Run with:
    pytest Code/DS00_DataManagement/tests/test_dm02_newproject.py -v
"""

import importlib.util
import pathlib
import sys

import pandas as pd
import pytest
import yaml

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


# ==================================================================================
@pytest.fixture(scope="module")
def dm02():
    """Import DM02_NewProject by file path (script, not a package)."""
    path = _REPO_ROOT / "Code" / "DS00_DataManagement" / "DM02_NewProject.py"
    spec = importlib.util.spec_from_file_location("dm02", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ==================================================================================
@pytest.fixture()
def node(tmp_path):
    """Synthetic node folder with NodeSummary.yaml + one existing project row."""
    platforms = ["GOBI", "CALVIS", "M3M"]
    node_dir = tmp_path / "TEST_Node"
    node_dir.mkdir()
    (tmp_path / "NodeSummary.yaml").write_text(yaml.dump(
        {"nodes": [{"name": "TEST_Node", "SensorPlatforms": platforms}]}))
    csv_path = node_dir / "TEST_Node_ProjectsSummary.csv"
    csv_path.write_text("Project,GOBI,CALVIS,M3M\n2025_Old,TRUE,FALSE,FALSE\n")
    return {"root": tmp_path, "dir": node_dir, "csv": csv_path,
            "platforms": platforms}


def _args(dm02, root, **kw):
    """Build a Namespace like the CLI would."""
    defaults = dict(project="2026_Foo", sensors=["GOBI"], spec=None, node=None,
                    projectsYAML=str(root / "NodeSummary.yaml"), dry_run=False)
    defaults.update(kw)
    return dm02.argparse.Namespace(**defaults)


# ==================================================================================
def test_project_name_validation(dm02):
    assert dm02.validate_project_name("2026_Foo") == 2026
    for bad in ("Foo", "26_Foo", "2026-Foo", "2026_Foo Bar", "2026_"):
        with pytest.raises(ValueError):
            dm02.validate_project_name(bad)


def test_sensor_validation_orders_and_rejects(dm02):
    assert dm02.validate_sensors(["M3M", "GOBI"], ["GOBI", "CALVIS", "M3M"]) == ["GOBI", "M3M"]
    with pytest.raises(ValueError):
        dm02.validate_sensors(["NOPE"], ["GOBI"])


def test_csv_row_matches_header_order(dm02, node):
    df = dm02.build_csv_row(node["csv"], "2026_Foo", ["M3M", "GOBI"])
    assert list(df.columns) == ["GOBI", "CALVIS", "M3M"]
    assert df.loc["2026_Foo"].tolist() == ["TRUE", "FALSE", "TRUE"]
    assert df.loc["2025_Old"].tolist() == ["TRUE", "FALSE", "FALSE"]


def test_site_year_defaults_to_project_year(dm02):
    doc = dm02.build_project_yaml("2026_Foo", 2026,
                                  {"sites": [{"name": "Llara"}]})
    site = doc["project"]["sites"][0]
    assert site["year"] == 2026
    assert site["ControlledEnvironment"] is None
    assert site["sensors"] == []
    assert dm02.pb._sitenamemaker(site) == "2026Llara"


def test_explicit_site_year_warns_but_kept(dm02):
    with pytest.warns(UserWarning):
        doc = dm02.build_project_yaml("2026_Foo", 2026,
                                      {"sites": [{"name": "Llara", "year": 2027}]})
    assert doc["project"]["sites"][0]["year"] == 2027


def test_template_keys_and_order_preserved(dm02):
    doc = dm02.build_project_yaml("2026_Foo", 2026, {
        "FullName": "Foo trial",
        "researchers": [{"FirstName": "A", "LastName": "B"}],
        "sites": [{"name": "Llara", "season": "Winter"}],
    })
    proj = doc["project"]
    template = dm02.pb._defaultProjectYAML("2026_Foo")["project"]
    assert list(proj.keys()) == list(template.keys())
    assert list(proj["sites"][0].keys()) == list(template["sites"][0].keys())
    assert proj["ShortName"] == "2026_Foo"
    assert proj["FullName"] == "Foo trial"
    assert proj["RDS"] == {"FullCopy": [], "Deliverables": []}
    assert proj["researchers"][0]["role"] == "Principal Investigator"
    assert proj["researchers"][0]["FirstName"] == "A"


def test_bad_controlled_environment_raises(dm02):
    with pytest.raises(ValueError):
        dm02.build_project_yaml("2026_Foo", 2026,
                                {"sites": [{"name": "X", "ControlledEnvironment": "yes"}]})


def test_site_without_name_raises(dm02):
    with pytest.raises(ValueError):
        dm02.build_project_yaml("2026_Foo", 2026, {"sites": [{"year": 2026}]})


def test_refuses_existing_project(dm02, node):
    with pytest.raises(FileExistsError):
        dm02.check_not_existing(node["dir"], "2025_Old")
    (node["dir"] / "2026_Foo").mkdir()
    with pytest.raises(FileExistsError):
        dm02.check_not_existing(node["dir"], "2026_Foo")


def test_dry_run_writes_nothing(dm02, node, monkeypatch, capsys):
    monkeypatch.chdir(node["root"])
    before = node["csv"].read_text()
    dm02.main(_args(dm02, node["root"], dry_run=True))
    assert node["csv"].read_text() == before
    assert not (node["dir"] / "2026_Foo").exists()
    assert "2026_Foo,TRUE,FALSE,FALSE" in capsys.readouterr().out


def test_main_writes_csv_and_yaml(dm02, node, monkeypatch):
    monkeypatch.chdir(node["root"])
    spec_path = node["root"] / "spec.yaml"
    spec_path.write_text(yaml.dump({"project": {
        "FullName": "Foo", "sites": [{"name": "Llara"}]}}))
    dm02.main(_args(dm02, node["root"], sensors=["CALVIS", "GOBI"],
                    spec=str(spec_path)))

    df = pd.read_csv(node["csv"], index_col="Project", dtype=str)
    assert df.loc["2026_Foo"].tolist() == ["TRUE", "TRUE", "FALSE"]
    assert "2025_Old" in df.index

    doc = yaml.safe_load((node["dir"] / "2026_Foo" / "ProjectSummary.yaml").read_text())
    assert doc["project"]["FullName"] == "Foo"
    assert doc["project"]["sites"][0]["year"] == 2026
    assert doc["project"]["sites"][0]["ControlledEnvironment"] is None
