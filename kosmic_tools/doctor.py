from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from .config import (
    find_project_root,
    global_config_path,
    load_global_config,
    load_project_config,
    resolve_repos,
)


def _check_hdf5_c() -> tuple[bool, str]:
    pc = shutil.which("pkg-config")
    if pc:
        for pkg in ("hdf5", "hdf5-serial"):
            r = subprocess.run([pc, "--modversion", pkg], capture_output=True, text=True)
            if r.returncode == 0:
                return True, f"{pkg} {r.stdout.strip()}"
    for hdr in ("/usr/include/hdf5.h", "/usr/include/hdf5/serial/hdf5.h", "/usr/local/include/hdf5.h"):
        if Path(hdr).is_file():
            return True, hdr
    return False, "not found (install libhdf5-dev / hdf5 for C++ .kodat persistence)"


def run_doctor(cli_overrides: dict[str, str | None] | None = None) -> dict[str, Any]:
    project_root = find_project_root()
    pcfg = load_project_config(project_root) if project_root else {}
    gcfg = load_global_config()
    repos = resolve_repos(cli_overrides=cli_overrides, project_cfg=pcfg, global_cfg=gcfg)

    report: dict[str, Any] = {
        "global_config": str(global_config_path()),
        "project_root": str(project_root) if project_root else None,
        "tools": {},
        "repos": {},
    }

    print("=== Kosmic Ecosystem Doctor ===")
    print(f"Global config : {report['global_config']}")
    print(f"Project root  : {report['project_root'] or '(none in current directory)'}\n")

    print("Toolchain:")
    for tool in ("g++", "clang++", "cmake", "ninja", "python3", "uv", "git"):
        path = shutil.which(tool)
        report["tools"][tool] = path
        status = "OK" if path else "MISSING"
        print(f"  [{status:7s}] {tool:10s} {path or ''}")

    h5_ok, h5_detail = _check_hdf5_c()
    report["tools"]["hdf5_c"] = h5_detail if h5_ok else None
    print(f"  [{'OK' if h5_ok else 'WARN':7s}] {'hdf5 (C)':10s} {h5_detail}")

    print("\nEcosystem Repositories:")
    for key, path in repos.items():
        exists = bool(path and path.is_dir())
        report["repos"][key] = str(path) if exists else None
        status = "OK" if exists else "MISSING"
        hint = "" if exists else f"  (set via: kosmic config set repos.{key} <path>)"
        print(f"  [{status:7s}] {key:14s} {path or ''}{hint}")

    return report
