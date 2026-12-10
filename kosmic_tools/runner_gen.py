from __future__ import annotations

from pathlib import Path
from typing import Any


def generate_runner_cpp(
    manifest: dict[str, Any],
    *,
    use_hdf5: bool,
    project_name: str,
    author: str,
    git_commit: str,
    manifest_sha256: str,
) -> str:
    plugin = manifest["plugin_name"]
    dim = int(manifest["spacetime"]["dim"])
    stages = list(manifest.get("stages", ["evolve"]))

    lines = [
        f'#include "{plugin}/Simulation.h"',
        "#include <Kosmic/Execution/Serial.h>",
        "#include <Kosmic/Stage/Logger.h>",
        "#include <Kosmic/Stage/Recorder.h>",
    ]
    if use_hdf5:
        lines.append("#include <Kodat/Adapters/KosmicRecorder.h>")
        lines.append("#include <Kosmic/Serialization/CheckpointPayload.h>")

    lines += [
        "#include <cstdint>",
        "#include <cstdlib>",
        "#include <iostream>",
        "#include <string>",
        "#include <tuple>",
        "",
        "namespace {",
        "struct CliArgs {",
        '  std::string outPath = "run.kodat";',
        '  std::string expId = "exp01";',
        f'  std::string simId = "{plugin}";',
        "  std::uint64_t snapshotEvery = 10;",
        "  int compressionLevel = 4;",
        "};",
        "",
        "CliArgs parseArgs(int argc, char** argv) {",
        "  CliArgs a;",
        "  for (int i = 1; i < argc; ++i) {",
        "    const std::string arg = argv[i];",
        '    if (arg == "--out" && i + 1 < argc) a.outPath = argv[++i];',
        '    else if (arg == "--exp" && i + 1 < argc) a.expId = argv[++i];',
        '    else if (arg == "--sim" && i + 1 < argc) a.simId = argv[++i];',
        '    else if (arg == "--snapshot-every" && i + 1 < argc) a.snapshotEvery = std::stoull(argv[++i]);',
        '    else if (arg == "--compression" && i + 1 < argc) a.compressionLevel = std::stoi(argv[++i]);',
        "  }",
        "  return a;",
        "}",
        "} // namespace",
        "",
        "int main(int argc, char** argv) {",
        "  const CliArgs args = parseArgs(argc, argv);",
        "  (void)args;",
        f"  using namespace kosmic::plugins::{plugin};",
        "  using Backend = kosmic::core::execution::SerialBackend;",
        "",
        "  auto spec = makeSimulationSpec<Backend>();",
        "  auto req = makeSetupRequest<Backend>(Backend{});",
        f"  kosmic::core::context::SingleProcessContext<Backend, {dim}> ctx(Backend{{}}, makeBoundaryPolicies());",
        "  auto inits = makeInitializers<Stage0Config<Backend>>();",
        "  auto setupRes = kosmic::core::setup::initialize<Spec<Backend>>(req, inits, ctx);",
        "  kosmic::core::simulation::Simulator sim(spec);",
        "  kosmic::core::stage::NullLogger logger;",
    ]

    if use_hdf5:
        lines += [
            "  auto kf = kodat::hdf5::KodatFile::create(args.outPath);",
            '  const std::string simPath = "experiments/" + args.expId + "/simulations/" + args.simId;',
            "  kodat::schema::MetadataTree simMeta;",
            f'  simMeta.set("kosmic.cli/project", "{project_name}");',
            f'  simMeta.set("kosmic.cli/author", "{author}");',
            f'  simMeta.set("kosmic.cli/git_commit", "{git_commit}");',
            f'  simMeta.set("kosmic.cli/manifest_sha256", "{manifest_sha256}");',
            "  const auto decompMeta = setupRes.decomposition.metadata(setupRes.rank);",
            "  simMeta.merge(kodat::adapters::kosmic_core::toKodatMetadata(",
            '      kosmic::core::serialization::decompositionMetadata(decompMeta)), "kosmic.core/decomposition");',
            '  kf.writeMetadata(simPath + "/metadata", simMeta);',
        ]
        rec_exprs = []
        for idx, st_name in enumerate(stages):
            rec_exprs.append(
                f'kodat::adapters::kosmic_core::KodatRecorder<{dim}>('
                f'kf, simPath + "/stages/{idx:02d}_{st_name}", {idx}u, "{st_name}", '
                f"decompMeta, args.snapshotEvery, args.compressionLevel)"
            )
        lines.append("  auto recorders = std::tuple{" + ", ".join(rec_exprs) + "};")
    else:
        nulls = ", ".join("kosmic::core::stage::NullRecorder{}" for _ in stages)
        lines.append(f"  auto recorders = std::tuple{{{nulls}}};")

    lines += [
        "  const auto res = sim.run(ctx, setupRes.configuration, recorders, logger);",
        '  const char* outcome = (res.outcome == kosmic::core::simulation::SimulationOutcome::COMPLETED) ? "COMPLETED" : "ABORTED";',
        "  const auto& lastStage = std::get<" + str(len(stages) - 1) + ">(res.stages);",
        '  std::cout << "outcome=" << outcome',
        '            << " steps=" << (lastStage ? lastStage->steps : 0)',
        '            << " t=" << (lastStage ? lastStage->finalClock.t : 0.0)',
        '            << " a=" << (lastStage ? lastStage->finalClock.a : 1.0)',
        '            << " H=" << (lastStage ? lastStage->finalClock.hubble() : 0.0) << "\\n";',
        "  return (res.outcome == kosmic::core::simulation::SimulationOutcome::COMPLETED) ? 0 : 1;",
        "}",
        "",
    ]
    return "\n".join(lines)


def generate_cmakelists(
    manifest: dict[str, Any],
    *,
    plugin_include_dir: Path,
    core_dir: Path,
    kodat_dir: Path | None,
    stdlib_dir: Path | None,
    use_hdf5: bool,
) -> str:
    plugin = manifest["plugin_name"]
    lines = [
        "cmake_minimum_required(VERSION 3.24)",
        f"project(kosmic_runner_{plugin} LANGUAGES CXX)",
        "set(CMAKE_CXX_STANDARD 20)",
        "set(CMAKE_CXX_STANDARD_REQUIRED ON)",
        "set(CMAKE_CXX_EXTENSIONS OFF)",
        "",
        'set(KOSMIC_BUILD_TESTS OFF CACHE BOOL "" FORCE)',
        f'add_subdirectory("{core_dir.as_posix()}" kosmic_core_build)',
    ]
    if stdlib_dir and (stdlib_dir / "CMakeLists.txt").is_file():
        lines.append(f'add_subdirectory("{stdlib_dir.as_posix()}" kosmic_stdlib_build)')
    if use_hdf5 and kodat_dir:
        lines.append('set(KODAT_BUILD_TESTS OFF CACHE BOOL "" FORCE)')
        lines.append(f'add_subdirectory("{kodat_dir.as_posix()}" kodat_build)')

    lines += [
        "",
        f"add_executable({plugin} main.cc)",
        f'target_include_directories({plugin} PRIVATE "{plugin_include_dir.as_posix()}")',
        f"target_link_libraries({plugin} PRIVATE Kosmic::Core)",
        f"target_compile_options({plugin} PRIVATE -O2 -fno-fast-math -ffp-contract=off -Wall -Wextra)",
    ]
    for mod in (manifest.get("required_modules") or {}).get("stdlib", []):
        lines.append(f"target_link_libraries({plugin} PRIVATE {mod})")
    if use_hdf5:
        lines.append(f"target_link_libraries({plugin} PRIVATE kodat::kosmic_adapter kodat::hdf5)")
    lines.append("")
    return "\n".join(lines)
