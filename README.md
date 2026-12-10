# Kosmic Tools (`kosmic-sim/kosmic-tools`)

System-installable command-line interface (`kosmic`) for the **Kosmic Collaboration** ecosystem. Uses only the Python standard library so it can be installed globally without polluting system Python, while delegating DSL lowering and HDF5 inspection to each research project's `.venv`.

## Installation
```bash
# Recommended (isolated global CLI)
pipx install .
# or with uv
uv tool install .
# or user install
pip install --user .
```

## Quickstart
```bash
# 1. Point kosmic to your local ecosystem checkouts (one-time global setup)
kosmic config set repos.kosmic_core /path/to/kosmic-core
kosmic config set repos.kodat /path/to/kodat
kosmic config set repos.kosmic_python /path/to/kosmic-python
kosmic doctor

# 2. Initialize a new research repository step-by-step
kosmic init my-study
cd my-study

# 3. Create the project's Python environment (kosmic_dsl + kodat + numpy/scipy/h5py)
kosmic env init

# 4. Build, run, and inspect
kosmic build
kosmic run --out data/run01.kodat
kosmic inspect data/run01.kodat
```
