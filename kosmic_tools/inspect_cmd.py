from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

from .config import (
    find_project_root,
    load_global_config,
    load_project_config,
    resolve_project_python,
    resolve_repos,
)

_INSPECT_HELPER = """\
import json, sys
from pathlib import Path
import kodat

path = Path(sys.argv[1])
do_gc = sys.argv[2] == "1"
mode = "r+" if do_gc else "r"

summary = {"file": str(path), "size_bytes": path.stat().st_size, "experiments": {}}

with kodat.KodatFile.open(path, mode=mode) as kf:
    summary["schema_version"] = kf.schema_version
    for exp_id in kf.list_experiments():
        exp = kf.experiment(exp_id)
        exp_obj = {"metadata": exp.metadata.to_dict(), "simulations": {}}
        for sim_id in exp.list_simulations():
            sim = exp.simulation(sim_id)
            lin = sim.lineage
            sim_obj = {
                "metadata": sim.metadata.to_dict(),
                "lineage": (
                    {
                        "parent_experiment": lin.parent_experiment,
                        "parent_simulation": lin.parent_simulation,
                        "parent_checkpoint": lin.parent_checkpoint,
                        "branch_step": lin.branch_step,
                    }
                    if lin
                    else None
                ),
                "stages": {},
            }
            for st_key in sim.list_stages():
                st = sim.stage(st_key)
                reclaimed = st.gc_uncommitted() if do_gc else 0
                steps = st.list_steps()
                fields_info = []
                time_range = None
                if steps:
                    first = st.snapshot(steps[0])
                    last = st.snapshot(steps[-1])
                    time_range = {
                        "t_start": first.clock.get("t"),
                        "t_end": last.clock.get("t"),
                        "a_start": first.clock.get("a"),
                        "a_end": last.clock.get("a"),
                    }
                    for sec, fld in first.list_fields():
                        ds = first.dataset(sec, fld)
                        fields_info.append({
                            "sector": sec,
                            "field": fld,
                            "shape": list(ds.shape),
                            "dtype": str(ds.dtype),
                            "fletcher32": bool(ds.fletcher32),
                            "compression": ds.compression,
                        })
                sim_obj["stages"][st_key] = {
                    "snapshot_count": len(steps),
                    "steps": steps,
                    "time_range": time_range,
                    "fields": fields_info,
                    "checkpoints": st.list_checkpoints(),
                    "reclaimed_uncommitted": reclaimed,
                }
            exp_obj["simulations"][sim_id] = sim_obj
        summary["experiments"][exp_id] = exp_obj

print(json.dumps(summary))
"""


def inspect_kodat(
    file_path: str | Path,
    *,
    show_metadata: bool = False,
    as_json: bool = False,
    gc: bool = False,
    cli_overrides: dict[str, str | None] | None = None,
) -> dict[str, Any]:
    path = Path(file_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Kodat file not found: {path}")

    project_root = find_project_root()
    pcfg = load_project_config(project_root) if project_root else {}
    gcfg = load_global_config()
    repos = resolve_repos(cli_overrides=cli_overrides, project_cfg=pcfg, global_cfg=gcfg)
    py_bin = resolve_project_python(project_root, pcfg)

    env = os.environ.copy()
    kodat_dir = repos.get("kodat")
    if kodat_dir and (kodat_dir / "python").is_dir():
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = str(kodat_dir / "python") + (os.pathsep + existing if existing else "")

    res = subprocess.run(
        [str(py_bin), "-c", _INSPECT_HELPER, str(path), "1" if gc else "0"],
        env=env,
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Failed to inspect {path}:\n{res.stderr}")

    data: dict[str, Any] = json.loads(res.stdout.strip())

    if as_json:
        print(json.dumps(data, indent=2))
        return data

    print(f"Kodat Container: {data['file']} ({data['size_bytes']} bytes, schema v{data['schema_version']})")
    for exp_id, exp in data["experiments"].items():
        print(f"\nExperiment: {exp_id}")
        if show_metadata and exp["metadata"]:
            for k, v in exp["metadata"].items():
                print(f"  [meta] {k} = {v}")
        for sim_id, sim in exp["simulations"].items():
            print(f"  Simulation: {sim_id}")
            if sim["lineage"]:
                lin = sim["lineage"]
                print(
                    f"    Lineage: branched from {lin['parent_experiment']}/{lin['parent_simulation']} "
                    f"@ {lin['parent_checkpoint']} (step {lin['branch_step']})"
                )
            if show_metadata and sim["metadata"]:
                for k, v in sim["metadata"].items():
                    print(f"    [meta] {k} = {v}")
            for st_key, st in sim["stages"].items():
                print(f"    Stage: {st_key}")
                print(f"      Snapshots  : {st['snapshot_count']} (steps: {st['steps']})")
                if st["time_range"]:
                    tr = st["time_range"]
                    print(f"      Clock range: t=[{tr['t_start']}, {tr['t_end']}], a=[{tr['a_start']}, {tr['a_end']}]")
                if st["fields"]:
                    print("      Fields     :")
                    for f in st["fields"]:
                        print(
                            f"        - {f['sector']}.{f['field']} shape={tuple(f['shape'])} "
                            f"dtype={f['dtype']} fletcher32={f['fletcher32']} comp={f['compression']}"
                        )
                print(f"      Checkpoints: {st['checkpoints']}")
                if gc:
                    print(f"      Reclaimed  : {st['reclaimed_uncommitted']} uncommitted staging group(s)")
    return data
