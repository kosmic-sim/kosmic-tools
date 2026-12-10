from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .config import save_project_config
from .env_cmd import init_env
from .templates import (
    MEASUREMENTS_TEMPLATE,
    PROJECT_GITIGNORE,
    PROJECT_README,
    render_model_template,
)


def _slug(name: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_]+", "_", name.strip()).strip("_").lower()
    if not s or not s[0].isalpha():
        s = "sim_" + s
    return s


def _prompt(label: str, default: str) -> str:
    raw = input(f"{label} [{default}]: ").strip()
    return raw if raw else default


def _prompt_bool(label: str, default: bool) -> bool:
    hint = "Y/n" if default else "y/N"
    raw = input(f"{label} [{hint}]: ").strip().lower()
    if not raw:
        return default
    return raw in ("y", "yes", "1", "true")


def run_init(
    directory: str | None = None,
    *,
    non_interactive: bool = False,
    name: str | None = None,
    author: str | None = None,
    description: str | None = None,
    experiment_id: str | None = None,
    template: str | None = None,
    dim: int | None = None,
    backend: str | None = None,
    snapshot_every: int | None = None,
    init_git: bool | None = None,
    with_env: bool | None = None,
) -> Path:
    target = Path(directory).expanduser().resolve() if directory else Path.cwd().resolve()
    default_name = name or target.name or "kosmic-study"

    if not non_interactive:
        print("=== Kosmic Research Repository Initializer ===")
        print("\n[Step 1/4] Project Metadata")
        proj_name = _prompt("Project name", default_name)
        proj_author = _prompt("Author", author or "")
        proj_desc = _prompt("Short description", description or "Kosmic computational physics study")
        exp_id = _prompt("Default experiment ID", experiment_id or "exp01")

        print("\n[Step 2/4] Starter Model Template")
        print("  1. scalar-3d  (3D quartic Klein-Gordon scalar field, Leapfrog)")
        print("  2. flrw-1d    (1D self-consistent radiation FLRW, RK4)")
        print("  3. empty      (minimal simulation skeleton)")
        tpl_choice = _prompt("Template (scalar-3d / flrw-1d / empty)", template or "scalar-3d")
        tpl_map = {"1": "scalar-3d", "2": "flrw-1d", "3": "empty"}
        proj_template = tpl_map.get(tpl_choice, tpl_choice)

        print("\n[Step 3/4] Numerics & Persistence")
        default_dim = 1 if proj_template == "flrw-1d" else 3
        proj_dim = int(_prompt("Spatial dimension", str(dim or default_dim)))
        proj_backend = _prompt("Execution backend", backend or "serial")
        snap_every = int(_prompt("Snapshot interval (steps)", str(snapshot_every or 10)))

        print("\n[Step 4/4] Repository & Environment")
        do_git = _prompt_bool("Initialize git repository?", True if init_git is None else init_git)
        do_env = _prompt_bool("Initialize Python environment (.venv) now?", False if with_env is None else with_env)
    else:
        proj_name = default_name
        proj_author = author or ""
        proj_desc = description or "Kosmic computational physics study"
        exp_id = experiment_id or "exp01"
        proj_template = template or "scalar-3d"
        proj_dim = dim if dim is not None else (1 if proj_template == "flrw-1d" else 3)
        proj_backend = backend or "serial"
        snap_every = snapshot_every if snapshot_every is not None else 10
        do_git = False if init_git is None else init_git
        do_env = False if with_env is None else with_env

    target.mkdir(parents=True, exist_ok=True)
    for sub in ("simulations", "analysis", "data", "notebooks"):
        (target / sub).mkdir(exist_ok=True)

    plugin_name = _slug(proj_name)
    cfg: dict[str, Any] = {
        "schema_version": "1.0",
        "project": {
            "name": proj_name,
            "author": proj_author,
            "description": proj_desc,
            "experiment_id": exp_id,
        },
        "simulation": {
            "entry": "simulations/model.py",
            "backend": proj_backend,
            "dimension": proj_dim,
        },
        "persistence": {
            "output_dir": "data",
            "snapshot_every": snap_every,
            "compression_level": 4,
        },
        "env": {
            "path": ".venv",
            "packages": ["numpy", "scipy", "matplotlib", "h5py"],
        },
    }
    save_project_config(target, cfg)

    (target / ".gitignore").write_text(PROJECT_GITIGNORE, encoding="utf-8")
    (target / "README.md").write_text(
        PROJECT_README.format(
            name=proj_name,
            description=proj_desc,
            author=proj_author or "Unknown",
            experiment_id=exp_id,
            template=proj_template,
        ),
        encoding="utf-8",
    )
    (target / "simulations" / "model.py").write_text(
        render_model_template(proj_template, plugin_name, proj_dim),
        encoding="utf-8",
    )
    (target / "analysis" / "measurements.py").write_text(
        MEASUREMENTS_TEMPLATE,
        encoding="utf-8",
    )

    if do_git:
        git_bin = shutil.which("git")
        if git_bin and not (target / ".git").exists():
            subprocess.run([git_bin, "init", str(target)], check=False)
        elif not git_bin:
            print("[WARN] git not found on PATH; skipping git init.")

    print(f"\nInitialized Kosmic research repository at: {target}")
    print("  - kosmic.json")
    print(f"  - simulations/model.py (template: {proj_template})")
    print("  - analysis/measurements.py")

    if do_env:
        init_env(project_root=target)

    return target
