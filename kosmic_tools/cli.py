from __future__ import annotations

import argparse
import json

from . import __version__
from .build_run import build_target, run_target
from .config import get_dotted, load_global_config, save_global_config, set_dotted
from .doctor import run_doctor
from .env_cmd import env_status, init_env
from .init_cmd import run_init
from .inspect_cmd import inspect_kodat


def _repo_overrides(args: argparse.Namespace) -> dict[str, str | None]:
    return {
        "kosmic_core": getattr(args, "core_dir", None),
        "kosmic_stdlib": getattr(args, "stdlib_dir", None),
        "kodat": getattr(args, "kodat_dir", None),
        "kosmic_python": getattr(args, "python_dir", None),
    }


def _add_repo_flags(p: argparse.ArgumentParser) -> None:
    p.add_argument("--core-dir", help="Override kosmic-core repository path")
    p.add_argument("--stdlib-dir", help="Override kosmic-stdlib repository path")
    p.add_argument("--kodat-dir", help="Override kodat repository path")
    p.add_argument("--python-dir", help="Override kosmic-python repository path")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kosmic",
        description="Kosmic Collaboration CLI — research scaffolding, Python env, C++20 build/run, and Kodat inspection.",
    )
    parser.add_argument("--version", action="version", version=f"kosmic-tools {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Step-by-step research repository initializer")
    p_init.add_argument("directory", nargs="?", default=None, help="Target directory (default: current directory)")
    p_init.add_argument("--non-interactive", action="store_true", help="Skip interactive prompts")
    p_init.add_argument("--name", help="Project name")
    p_init.add_argument("--author", help="Author name")
    p_init.add_argument("--description", help="Short project description")
    p_init.add_argument("--exp-id", help="Default experiment ID")
    p_init.add_argument("--template", choices=["scalar-3d", "flrw-1d", "empty"], help="Starter model template")
    p_init.add_argument("--dim", type=int, help="Spatial dimension")
    p_init.add_argument("--backend", default=None, help="Execution backend (default: serial)")
    p_init.add_argument("--snapshot-every", type=int, help="Snapshot interval in steps")
    p_init.add_argument("--no-git", action="store_true", help="Do not initialize a git repository")
    p_init.add_argument("--with-env", action="store_true", help="Also run `kosmic env init`")

    p_env = sub.add_parser("env", help="Manage the project's Kosmic Python environment (.venv)")
    env_sub = p_env.add_subparsers(dest="env_cmd", required=True)
    p_env_init = env_sub.add_parser("init", help="Create .venv and install kosmic_dsl, kodat, and numerical stack")
    p_env_init.add_argument("--venv-path", help="Relative or absolute path for the venv (default: .venv)")
    p_env_init.add_argument("--extras", nargs="*", choices=["jupyter"], default=[], help="Optional package groups")
    p_env_init.add_argument("--no-editable", action="store_true", help="Install local repos non-editably")
    p_env_init.add_argument("--skip-packages", action="store_true", help="Create venv only without pip installs")
    _add_repo_flags(p_env_init)
    env_sub.add_parser("status", help="Show active Python interpreter and installed Kosmic packages")

    p_build = sub.add_parser("build", help="Lower Python DSL (if needed) and compile native C++20 simulation")
    p_build.add_argument("target", nargs="?", default=None, help=".py DSL file or plugin dir (default: kosmic.json entry)")
    p_build.add_argument("--force", action="store_true", help="Force rebuild ignoring SHA-256 cache")
    p_build.add_argument("--no-hdf5", action="store_true", help="Build dry-run binary with NullRecorder (no HDF5)")
    p_build.add_argument("--debug", action="store_true", help="Compile with -g -O0")
    p_build.add_argument("--direct", action="store_true", help="Compile directly with g++/clang++ instead of CMake")
    _add_repo_flags(p_build)

    p_run = sub.add_parser("run", help="Build (if stale) and execute a simulation")
    p_run.add_argument("target", nargs="?", default=None, help=".py DSL file or plugin dir")
    p_run.add_argument("--out", help="Output .kodat HDF5 path")
    p_run.add_argument("--exp", help="Experiment ID inside .kodat")
    p_run.add_argument("--sim", help="Simulation ID inside .kodat")
    p_run.add_argument("--snapshot-every", type=int, help="Snapshot cadence in steps")
    p_run.add_argument("--no-build", action="store_true", help="Skip build step and run cached binary")
    p_run.add_argument("--no-hdf5", action="store_true", help="Dry-run without HDF5 persistence")
    p_run.add_argument("--direct", action="store_true", help="Compile directly with g++/clang++ instead of CMake")
    _add_repo_flags(p_run)

    p_insp = sub.add_parser("inspect", help="Inspect a .kodat HDF5 container")
    p_insp.add_argument("file", help="Path to .kodat file")
    p_insp.add_argument("--metadata", action="store_true", help="Display full MetadataTree attributes")
    p_insp.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON summary")
    p_insp.add_argument("--gc", action="store_true", help="Reclaim uncommitted staging checkpoints")
    _add_repo_flags(p_insp)

    p_cfg = sub.add_parser("config", help="View or edit global ~/.config/kosmic/config.json")
    cfg_sub = p_cfg.add_subparsers(dest="cfg_cmd", required=True)
    cfg_sub.add_parser("show", help="Print global configuration")
    p_cfg_get = cfg_sub.add_parser("get", help="Get a dotted config key")
    p_cfg_get.add_argument("key")
    p_cfg_set = cfg_sub.add_parser("set", help="Set a dotted config key")
    p_cfg_set.add_argument("key")
    p_cfg_set.add_argument("value")

    p_doc = sub.add_parser("doctor", help="Check toolchain, HDF5, and ecosystem repository paths")
    _add_repo_flags(p_doc)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "init":
        run_init(
            args.directory,
            non_interactive=args.non_interactive,
            name=args.name,
            author=args.author,
            description=args.description,
            experiment_id=args.exp_id,
            template=args.template,
            dim=args.dim,
            backend=args.backend,
            snapshot_every=args.snapshot_every,
            init_git=False if args.no_git else None,
            with_env=True if args.with_env else None,
        )
        return 0

    if args.command == "env":
        if args.env_cmd == "init":
            init_env(
                venv_path=args.venv_path,
                extras=args.extras,
                editable=not args.no_editable,
                skip_packages=args.skip_packages,
                cli_overrides=_repo_overrides(args),
            )
        elif args.env_cmd == "status":
            print(json.dumps(env_status(), indent=2))
        return 0

    if args.command == "build":
        br = build_target(
            args.target,
            force=args.force,
            no_hdf5=args.no_hdf5,
            debug=args.debug,
            direct=args.direct,
            cli_overrides=_repo_overrides(args),
        )
        print(f"[build] {br.plugin_name} ({'cached' if br.cached else 'compiled'}) -> {br.binary_path}")
        return 0

    if args.command == "run":
        run_target(
            args.target,
            out=args.out,
            exp=args.exp,
            sim=args.sim,
            snapshot_every=args.snapshot_every,
            no_build=args.no_build,
            no_hdf5=args.no_hdf5,
            direct=args.direct,
            cli_overrides=_repo_overrides(args),
        )
        return 0

    if args.command == "inspect":
        inspect_kodat(
            args.file,
            show_metadata=args.metadata,
            as_json=args.as_json,
            gc=args.gc,
            cli_overrides=_repo_overrides(args),
        )
        return 0

    if args.command == "config":
        cfg = load_global_config()
        if args.cfg_cmd == "show":
            print(json.dumps(cfg, indent=2))
        elif args.cfg_cmd == "get":
            print(get_dotted(cfg, args.key))
        elif args.cfg_cmd == "set":
            set_dotted(cfg, args.key, args.value)
            path = save_global_config(cfg)
            print(f"Updated {args.key} in {path}")
        return 0

    if args.command == "doctor":
        run_doctor(cli_overrides=_repo_overrides(args))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
