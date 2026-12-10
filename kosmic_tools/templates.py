from __future__ import annotations

SCALAR_3D_TEMPLATE = """\
import kosmic_dsl as kd


def build_simulation() -> kd.Simulation:
    return (
        kd.Simulation("{plugin_name}")
        .spacetime(dim=3, signature="mostly_plus")
        .periodic_box(length=16.0, extents=(16, 16, 16))
        .add_sector(
            kd.Sector("scalar")
            .add_field("phi", placement="SITE")
            .add_field("pi", placement="SITE")
            .add_conjugate("phi", "pi")
            .add_param("mass", 0.5)
            .add_param("lam", 0.25)
        )
        .add_background(kd.MinkowskiBackground())
        .add_initializer(kd.InitialClock(t=0.0, a=1.0, a_dot=0.0))
        .add_initializer(
            kd.FieldInitializer("gaussian_seed")
            .set("scalar", "phi", lambda ctx: 1.0 + 1e-4 * ctx.rng.normal(seed=42, stream="phi"))
            .set("scalar", "pi", 0.0)
        )
        .add_stage(
            kd.Stage("evolve")
            .evolver(
                kd.LeapfrogEvolver(
                    kd.HamiltonianLaw()
                    .add_drift("scalar", "phi", lambda ctx: ctx.field("scalar", "pi").at(ctx.site))
                    .add_kick(
                        "scalar",
                        "pi",
                        lambda ctx: (
                            ctx.field("scalar", "phi").laplacian(ctx.site)
                            - (ctx.param("scalar", "mass") ** 2) * ctx.field("scalar", "phi").at(ctx.site)
                            - ctx.param("scalar", "lam") * (ctx.field("scalar", "phi").at(ctx.site) ** 3)
                        ),
                    )
                )
            )
            .timestep(kd.FixedTimestep(0.01))
            .limit(kd.StepLimit(20))
        )
    )
"""

FLRW_1D_TEMPLATE = """\
import kosmic_dsl as kd


def build_simulation() -> kd.Simulation:
    return (
        kd.Simulation("{plugin_name}")
        .spacetime(dim=1, signature="mostly_plus")
        .periodic_box(length=4.0, extents=(8,))
        .add_sector(
            kd.Sector("bg")
            .add_homogeneous("a")
            .add_homogeneous("aDot")
            .add_param("H0", 1.0)
        )
        .add_background(kd.SelfConsistentBackground("bg", "a", "aDot"))
        .add_initializer(kd.InitialClock(t=0.0, a=1.0, a_dot=1.0))
        .add_initializer(
            kd.FieldInitializer("bg_init")
            .set("bg", "a", 1.0)
            .set("bg", "aDot", 1.0)
        )
        .add_stage(
            kd.Stage("radiation_expansion")
            .evolver(
                kd.RK4Evolver(
                    kd.RateLaw()
                    .add_rate("bg", "a", lambda ctx: ctx.field("bg", "aDot").value())
                    .add_rate(
                        "bg",
                        "aDot",
                        lambda ctx: -(ctx.param("bg", "H0") ** 2) / (ctx.field("bg", "a").value() ** 3),
                    )
                )
            )
            .timestep(kd.FixedTimestep(0.01))
            .limit(kd.StepLimit(100))
        )
    )
"""

EMPTY_TEMPLATE = """\
import kosmic_dsl as kd


def build_simulation() -> kd.Simulation:
    return (
        kd.Simulation("{plugin_name}")
        .spacetime(dim={dim}, signature="mostly_plus")
        .periodic_box(length=8.0, extents=({extents}))
        .add_sector(kd.Sector("fields").add_field("u", placement="SITE"))
        .add_background(kd.MinkowskiBackground())
        .add_initializer(kd.InitialClock(t=0.0, a=1.0, a_dot=0.0))
        .add_initializer(kd.FieldInitializer("zero_init").set("fields", "u", 0.0))
        .add_stage(
            kd.Stage("main")
            .evolver(kd.RK4Evolver(kd.RateLaw().add_rate("fields", "u", lambda ctx: 0.0)))
            .timestep(kd.FixedTimestep(0.01))
            .limit(kd.StepLimit(10))
        )
    )
"""

MEASUREMENTS_TEMPLATE = """\
# Starter post-hoc analysis script using KodatGateway and kosmic_dsl.

from __future__ import annotations

import sys
import kodat
import kosmic_dsl as kd

kd.register_gateway("kodat")(kodat.KodatGateway)


@kd.measurement(name="field_summary", stride=1)
def field_summary(frame: kd.MeasurementFrame) -> dict:
    return {
        "step": frame.step,
        "t": frame.clock.get("t", 0.0),
        "a": frame.clock.get("a", 1.0),
    }


def main(path: str) -> None:
    with kd.open_data(path) as ds:
        results = kd.run_measurements(ds, [field_summary])
    for row in results["field_summary"]:
        print(row)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python analysis/measurements.py <run.kodat>")
    main(sys.argv[1])
"""

PROJECT_GITIGNORE = """\
# Kosmic build cache and generated C++ headers
.kosmic/
build/

# Python virtual environment
.venv/
__pycache__/
*.py[cod]

# Large HDF5 simulation outputs
data/*.kodat
data/*.h5
"""

PROJECT_README = """\
# {name}

{description}

- **Author:** {author}
- **Experiment ID:** `{experiment_id}`
- **Template:** `{template}`

## Workflow
```bash
# Set up the local Python environment (kosmic-python, kodat, numerical stack)
kosmic env init

# Build and execute the simulation
kosmic build
kosmic run --out data/run01.kodat

# Inspect persisted snapshots and checkpoints
kosmic inspect data/run01.kodat
```
"""


def render_model_template(template: str, plugin_name: str, dim: int) -> str:
    if template == "scalar-3d":
        return SCALAR_3D_TEMPLATE.format(plugin_name=plugin_name)
    if template == "flrw-1d":
        return FLRW_1D_TEMPLATE.format(plugin_name=plugin_name)
    if template == "empty":
        extents = ", ".join(["8"] * dim) + ("," if dim == 1 else "")
        return EMPTY_TEMPLATE.format(plugin_name=plugin_name, dim=dim, extents=extents)
    raise ValueError(f"Unknown template: {template!r} (expected scalar-3d, flrw-1d, or empty)")
