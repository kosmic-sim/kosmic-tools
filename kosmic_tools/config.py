from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path
from typing import Any

DEFAULT_GLOBAL_CONFIG: dict[str, Any] = {
    "repos": {
        "kosmic_core": "",
        "kosmic_stdlib": "",
        "kodat": "",
        "kosmic_python": "",
    },
    "toolchain": {
        "cxx": "g++",
        "generator": "Ninja",
        "python_installer": "auto",
    },
}

ENV_REPO_MAP: dict[str, str] = {
    "kosmic_core": "KOSMIC_CORE_DIR",
    "kosmic_stdlib": "KOSMIC_STDLIB_DIR",
    "kodat": "KODAT_DIR",
    "kosmic_python": "KOSMIC_PYTHON_DIR",
}


def global_config_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
    return base / "kosmic" / "config.json"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_global_config() -> dict[str, Any]:
    path = global_config_path()
    if not path.is_file():
        return copy.deepcopy(DEFAULT_GLOBAL_CONFIG)
    data = json.loads(path.read_text(encoding="utf-8"))
    return _deep_merge(DEFAULT_GLOBAL_CONFIG, data)


def save_global_config(cfg: dict[str, Any]) -> Path:
    path = global_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return path


def find_project_root(start: Path | None = None) -> Path | None:
    cur = (start or Path.cwd()).resolve()
    for candidate in (cur, *cur.parents):
        if (candidate / "kosmic.json").is_file():
            return candidate
    return None


def load_project_config(project_root: Path) -> dict[str, Any]:
    return json.loads((project_root / "kosmic.json").read_text(encoding="utf-8"))


def save_project_config(project_root: Path, cfg: dict[str, Any]) -> Path:
    path = project_root / "kosmic.json"
    path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return path


def set_dotted(cfg: dict[str, Any], dotted_key: str, value: Any) -> None:
    parts = [p for p in dotted_key.split(".") if p]
    if not parts:
        raise ValueError("Config key must not be empty")
    cur: dict[str, Any] = cfg
    for part in parts[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    cur[parts[-1]] = value


def get_dotted(cfg: dict[str, Any], dotted_key: str) -> Any:
    cur: Any = cfg
    for part in dotted_key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            raise KeyError(f"Unknown config key: {dotted_key}")
        cur = cur[part]
    return cur


def resolve_repos(
    cli_overrides: dict[str, str | None] | None = None,
    project_cfg: dict[str, Any] | None = None,
    global_cfg: dict[str, Any] | None = None,
) -> dict[str, Path | None]:
    """Resolve repo paths: CLI flags > env vars > kosmic.json > global config."""
    gcfg = global_cfg if global_cfg is not None else load_global_config()
    pcfg = project_cfg or {}
    cli = cli_overrides or {}

    resolved: dict[str, Path | None] = {}
    for key, env_var in ENV_REPO_MAP.items():
        raw = (
            cli.get(key)
            or os.environ.get(env_var)
            or (pcfg.get("repos") or {}).get(key)
            or (gcfg.get("repos") or {}).get(key)
            or ""
        )
        resolved[key] = Path(raw).expanduser().resolve() if raw else None
    return resolved


def resolve_project_python(
    project_root: Path | None = None,
    project_cfg: dict[str, Any] | None = None,
) -> Path:
    """Return the project's .venv Python if present, else the current interpreter."""
    if project_root is not None:
        env_rel = ((project_cfg or {}).get("env") or {}).get("path", ".venv")
        venv_dir = (project_root / env_rel).resolve()
        for rel in ("bin/python", "Scripts/python.exe"):
            cand = venv_dir / rel
            if cand.is_file():
                return cand
    return Path(sys.executable)
