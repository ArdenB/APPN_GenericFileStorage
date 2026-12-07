"""Register a new APPN project so a single ProjectBuilder run builds it.

Writes the two inputs ProjectBuilder consumes for a new project:

1. A row in ``<node>/<node>_ProjectsSummary.csv`` (TRUE/FALSE per sensor,
   exact header order).
2. ``<node>/<project>/ProjectSummary.yaml`` -- the ProjectBuilder template
   merged with an optional partial ``--spec`` yaml (project metadata,
   researchers, sites).

Because the yaml exists before ProjectBuilder runs, one run creates the
project skeleton *and* the site folders (no second pass). This script never
runs ProjectBuilder or touches git; run ``python ProjectBuilder.py`` after
it (see ``.github/skills/new-nas-project/SKILL.md``).

Year rule: sites missing ``year`` inherit the ``YYYY`` prefix of the project
name. ``ControlledEnvironment`` defaults to ``null`` (no ``_C``/``_F`` folder
suffix) unless the spec sets it explicitly.

Command-line Arguments
----------------------
--project : str
    Project name, ``YYYY_ProjectName`` (4-digit year, underscore, alnum).
--sensors : list of str
    Sensor platforms used, validated against NodeSummary.yaml.
--spec : str, optional
    Partial ProjectSummary.yaml with the fields to fill. Keys mirror the
    ProjectBuilder template; anything omitted keeps the template default.
--node : str, optional
    Node name (default: first node in NodeSummary.yaml).
--projectsYAML : str
    Node yaml with the sensors (default ./NodeSummary.yaml).
--dry-run : bool
    Print the CSV row and yaml that would be written; write nothing.
"""

# ==============================================================================

__title__ = "DM02 New Project"
__author__ = "Arden Burrell"
__version__ = "v1.0(18.09.2026)"
__email__ = "arden.burrell@sydney.edu.au"

# ==============================================================================
# ========== Import core packages ==========
import os
import re
import sys
import argparse
import pathlib
from typing import Any, Dict, List, Optional

# ========== Import other packages ==========
import git
from git import exc as git_exc
import pandas as pd
import yaml
import warnings as warn

# ========== Resolve git root (must happen before importing ProjectBuilder) ==========
try:
    _git_root = git.Repo(os.getcwd(), search_parent_directories=True
                         ).git.rev_parse("--show-toplevel")
except git_exc.InvalidGitRepositoryError as err:
    raise git_exc.InvalidGitRepositoryError(
        f"Script must be run from inside a git repo (cwd={os.getcwd()})."
    ) from err
if _git_root not in sys.path:
    sys.path.insert(0, _git_root)

# ========== Import custom packages ==========
import ProjectBuilder as pb  # pyright: ignore[reportMissingImports]


# ==================================================================================
def main(args: argparse.Namespace) -> None:
    """Top-level orchestration. Reads like pseudocode.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed CLI arguments.

    Returns
    -------
    None
    """
    # ========== Step 1: node context ==========
    node = load_node(pathlib.Path(args.projectsYAML), args.node)
    node_dir = pathlib.Path(node["name"])

    # ========== Step 2: validate inputs ==========
    year = validate_project_name(args.project)
    sensors = validate_sensors(args.sensors, node["SensorPlatforms"])
    spec = load_spec(pathlib.Path(args.spec) if args.spec else None)
    check_not_existing(node_dir, args.project)

    # ========== Step 3: build the outputs ==========
    csv_path = node_dir / f"{node['name']}_ProjectsSummary.csv"
    df_proj = build_csv_row(csv_path, args.project, sensors)
    project_yaml = build_project_yaml(args.project, year, spec)

    # ========== Step 4: write or preview ==========
    yaml_path = node_dir / args.project / "ProjectSummary.yaml"
    if args.dry_run:
        preview(csv_path, df_proj, yaml_path, project_yaml)
        return
    write_outputs(csv_path, df_proj, yaml_path, project_yaml)
    print(f"Registered {args.project}. Now run: python ProjectBuilder.py")


# ==================================================================================
def load_node(node_yaml: pathlib.Path, node_name: Optional[str]) -> Dict[str, Any]:
    """Load the node entry from NodeSummary.yaml.

    Parameters
    ----------
    node_yaml : pathlib.Path
        Path to NodeSummary.yaml.
    node_name : str or None
        Node to select; ``None`` picks the first node.

    Returns
    -------
    dict
        The node mapping (``name``, ``SensorPlatforms`` ...).

    Raises
    ------
    ValueError
        If ``node_name`` is not in the file.
    """
    print(f"Loading {node_yaml} ...")
    nodes = pb._loadYAML(str(node_yaml))["nodes"]
    if node_name is None:
        return nodes[0]
    for node in nodes:
        if node["name"] == node_name:
            return node
    raise ValueError(f"Node {node_name!r} not in {node_yaml}; "
                     f"known: {[n['name'] for n in nodes]}")


# ==================================================================================
def validate_project_name(project: str) -> int:
    """Check the ``YYYY_ProjectName`` format and return the year.

    Parameters
    ----------
    project : str
        Project name.

    Returns
    -------
    int
        The 4-digit year prefix.

    Raises
    ------
    ValueError
        If the name does not match ``^\\d{4}_[A-Za-z0-9]+$``.
    """
    match = re.fullmatch(r"(\d{4})_[A-Za-z0-9]+", project)
    if match is None:
        raise ValueError(f"Project name {project!r} must be YYYY_ProjectName "
                         "(4-digit year, underscore, letters/digits, no spaces).")
    return int(match.group(1))


# ==================================================================================
def validate_sensors(sensors: List[str], platforms: List[str]) -> List[str]:
    """Check every sensor is a known node platform.

    Parameters
    ----------
    sensors : list of str
        Sensors from the CLI.
    platforms : list of str
        ``SensorPlatforms`` from NodeSummary.yaml.

    Returns
    -------
    list of str
        De-duplicated sensors, in platform order.

    Raises
    ------
    ValueError
        If any sensor is unknown.
    """
    unknown = sorted(set(sensors) - set(platforms))
    if unknown:
        raise ValueError(f"Unknown sensors {unknown}; node platforms: {platforms}")
    return [s for s in platforms if s in set(sensors)]


# ==================================================================================
def load_spec(spec_path: Optional[pathlib.Path]) -> Dict[str, Any]:
    """Load the optional partial project spec.

    Parameters
    ----------
    spec_path : pathlib.Path or None
        Spec yaml; may be wrapped in a top-level ``project:`` key or not.

    Returns
    -------
    dict
        The ``project`` mapping (empty if no spec).

    Raises
    ------
    ValueError
        If the spec is not a mapping.
    """
    if spec_path is None:
        return {}
    print(f"Loading {spec_path} ...")
    data = pb._loadYAML(str(spec_path)) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{spec_path} must be a yaml mapping, got {type(data).__name__}")
    return data.get("project", data)


# ==================================================================================
def check_not_existing(node_dir: pathlib.Path, project: str) -> None:
    """Refuse to register a project that already exists.

    Parameters
    ----------
    node_dir : pathlib.Path
        Node folder.
    project : str
        Project name.

    Returns
    -------
    None

    Raises
    ------
    FileExistsError
        If the project folder or CSV row already exists.
    """
    if (node_dir / project).exists():
        raise FileExistsError(f"{node_dir / project} already exists.")
    csv_path = node_dir / f"{node_dir.name}_ProjectsSummary.csv"
    if csv_path.is_file():
        existing = pd.read_csv(csv_path, usecols=["Project"])["Project"]
        if project in set(existing):
            raise FileExistsError(f"{project} is already a row in {csv_path}.")


# ==================================================================================
def build_csv_row(csv_path: pathlib.Path, project: str,
                  sensors: List[str]) -> pd.DataFrame:
    """Append the project's TRUE/FALSE sensor row to the ProjectsSummary table.

    Parameters
    ----------
    csv_path : pathlib.Path
        ``<node>_ProjectsSummary.csv``.
    project : str
        Project name.
    sensors : list of str
        Sensors set TRUE; all other header columns FALSE.

    Returns
    -------
    pd.DataFrame
        Full table (existing rows + new row) as ``TRUE``/``FALSE`` strings,
        indexed by ``Project``.
    """
    df = pd.read_csv(csv_path, index_col="Project", dtype=str)
    row = {col: ("TRUE" if col in sensors else "FALSE") for col in df.columns}
    df.loc[project] = row
    return df


# ==================================================================================
def build_project_yaml(project: str, year: int,
                       spec: Dict[str, Any]) -> Dict[str, Any]:
    """Merge the spec onto the ProjectBuilder template.

    Parameters
    ----------
    project : str
        Project name (becomes ``ShortName``).
    year : int
        Project year; default for sites missing ``year``.
    spec : dict
        Partial ``project`` mapping.

    Returns
    -------
    dict
        Complete ``{"project": {...}}`` document in template key order.

    Raises
    ------
    ValueError
        If a site has no ``name`` or an invalid ``ControlledEnvironment``.
    """
    template = pb._defaultProjectYAML(project)["project"]
    merged = dict(spec)
    merged["ShortName"] = project

    # List entries are merged item-by-item; update_yaml_structure only orders dicts.
    merged["researchers"] = [pb.update_yaml_structure(r, template["researchers"][0])
                             for r in spec.get("researchers", [])] or template["researchers"]

    sites = []
    for site in spec.get("sites", []):
        site = dict(site)
        if not site.get("name"):
            raise ValueError(f"Every site needs a non-empty 'name': {site}")
        site.setdefault("year", year)
        if int(site["year"]) != year:
            warn.warn(f"Site {site['name']} year {site['year']} differs from "
                      f"project year {year}.")
        site["sensors"] = []  # rebuilt from FieldLog.csv by ProjectBuilder
        site = pb.update_yaml_structure(site, template["sites"][0])
        pb._sitenamemaker(site)  # raises on bad ControlledEnvironment
        sites.append(site)
    merged["sites"] = sites or template["sites"]

    return {"project": pb.update_yaml_structure(merged, template)}


# ==================================================================================
def preview(csv_path: pathlib.Path, df_proj: pd.DataFrame,
            yaml_path: pathlib.Path, project_yaml: Dict[str, Any]) -> None:
    """Print what would be written.

    Parameters
    ----------
    csv_path : pathlib.Path
        Target CSV.
    df_proj : pd.DataFrame
        Table whose last row is the new project.
    yaml_path : pathlib.Path
        Target yaml.
    project_yaml : dict
        Yaml document.

    Returns
    -------
    None
    """
    print(f"\n--dry-run: nothing written.\n\nWould append to {csv_path}:")
    print(df_proj.tail(1).to_csv(header=True).strip())
    print(f"\nWould write {yaml_path}:\n")
    print(yaml.dump(project_yaml, sort_keys=False))
    site_names = [pb._sitenamemaker(s) for s in project_yaml["project"]["sites"]
                  if s["name"]]
    print(f"Site folders ProjectBuilder would create: {site_names}")


# ==================================================================================
def write_outputs(csv_path: pathlib.Path, df_proj: pd.DataFrame,
                  yaml_path: pathlib.Path, project_yaml: Dict[str, Any]) -> None:
    """Write the CSV table and project yaml.

    Parameters
    ----------
    csv_path : pathlib.Path
        Target CSV.
    df_proj : pd.DataFrame
        Full ProjectsSummary table.
    yaml_path : pathlib.Path
        Target yaml (parent folder is created).
    project_yaml : dict
        Yaml document.

    Returns
    -------
    None
    """
    print(f"Writing {csv_path} ...")
    df_proj.to_csv(csv_path)
    print(f"Writing {yaml_path} ...")
    pb.pymkdir(str(yaml_path.parent))
    with open(yaml_path, "w") as f:
        yaml.dump(project_yaml, f, sort_keys=False)


# ==================================================================================
if __name__ == "__main__":
    # ========== chdir to git root (resolved at module top) ==========
    os.chdir(_git_root)

    # ========== Parse args ==========
    parser = argparse.ArgumentParser(
        description="Register a new APPN project (CSV row + ProjectSummary.yaml) "
                    "so one ProjectBuilder run builds it.")
    parser.add_argument("--project", type=str, required=True,
                        help="Project name, YYYY_ProjectName.")
    parser.add_argument("--sensors", type=str, nargs="+", required=True,
                        help="Sensor platforms used (from NodeSummary.yaml).")
    parser.add_argument("--spec", type=str, default=None,
                        help="Partial ProjectSummary.yaml with fields to fill.")
    parser.add_argument("--node", type=str, default=None,
                        help="Node name (default: first node in --projectsYAML).")
    parser.add_argument("--projectsYAML", type=str, default="./NodeSummary.yaml",
                        help="The node yaml file with the sensors.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print what would be written; write nothing.")
    args = parser.parse_args()

    main(args)
