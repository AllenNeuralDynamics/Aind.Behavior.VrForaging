# aind-vr-foraging

![CI](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/actions/workflows/vr-foraging-cicd.yml/badge.svg)
[![PyPI - Version](https://img.shields.io/pypi/v/aind-behavior-vr-foraging)](https://pypi.org/project/aind-behavior-vr-foraging/)
[![License](https://img.shields.io/badge/license-MIT-brightgreen)](LICENSE)
[![ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)

A repository for the VR Foraging task.

---

## 📋 General instructions

This repository follows the project structure laid out in the [Aind.Behavior.Services repository](https://github.com/AllenNeuralDynamics/Aind.Behavior.Services).

---

## 🔧 Prerequisites

[Pre-requisites for running the project can be found here](https://allenneuraldynamics.github.io/Aind.Behavior.Services/articles/requirements.html).

---

## 🚀 Deployment

For convenience, once third-party dependencies are installed, `Bonsai` and `python` virtual environments can be bootstrapped by running:

```powershell
./scripts/deploy.ps1
```

from the root of the repository.

## ⚙️ Generating settings files

The VR Foraging tasks is instantiated by a set of three settings files that strictly follow a DSL schema. These files are:

- `task.json`
- `rig.json`
- `session.json`

Examples on how to generate these files can be found in the `./Examples` directory of the repository. Once generated, these are the the only required inputs to run the Bonsai workflow in `./src/main.bonsai`.

The workflow can thus be executed using the [Bonsai CLI](https://bonsai-rx.org/docs/articles/cli.html):

```powershell
"./.bonsai/bonsai.exe" "./src/main.bonsai" -p SessionPath=<path-to-session.json> -p RigPath=<path-to-rig.json> -p TaskPath=<path-to-task.json>
```

## 📡 Starting and stopping over sprig

The workflow serves `Start` and `Stop` over the [sprig](https://github.com/bruno-f-cruz/sprig) protocol, doing what the Start and Stop buttons do.
It listens on ports 5600, 5601 and 5602 (`zmq://localhost`).
Protocol messages are recorded next to the behavior logs, in `{session}/behavior/VrForaging/`.
To try it, open the workflow and run `uv run scripts/protocol_check.py` from the repository root; it asks before sending each request.

## 🔄 Regenerating schemas

To regenerate all schemas (task logic, rig, and curricula), run the following from the repository root:

```powershell
uv run scripts/regenerate.py
```

This runs both `vr-foraging regenerate` and the curricula schema generation in sequence.

## 📚 Documentation

The documentation site is built with [Zensical](https://zensical.org). Generated pages (schemas, curricula, API diagrams) are written by a script first:

```powershell
uv sync --group docs
uv run python docs/generate.py
uv run zensical serve   # or: uv run zensical build --clean
```

## 🧪 Tests

This repository includes both Python and .NET tests.

Run Python tests:

```powershell
uv run pytest
```

Run .NET extension tests:

```powershell
dotnet test ./tests/Extensions.Tests/Extensions.Tests.csproj
```

The .NET test project references `./src/Extensions.csproj` directly and targets `net480`.

## [> ] CLI tools

The platform exposes a few CLI tools to facilitate various tasks. Tools are available via:

```powershell
uv run vr-foraging <subcommand>
```

for a list of all sub commands available:

```powershell
uv run vr-foraging -h
```

You may need to install optional dependencies depending on the sub-commands you run.

## 🔍 Primary data quality-control

Once an experiment is collected, the primary data quality-control script can be run to check the data for issues. This script can be launched using:

```powershell
uv run vr-foraging data-qc <path-to-data-dir>
```

## 🌉 Mapping to aind-data-schema

Data mapping is provided by the internal `aind-behavior-vr-foraging-data-mappers` workspace package. Once an experiment is collected, run:

```powershell
uv run vr-foraging-data-mapper --help
```

See the [data mapper package README](https://github.com/AllenNeuralDynamics/Aind.Behavior.VrForaging/blob/main/src/packages/aind_behavior_vr_foraging_data_mappers/README.md) for installation details.

## 📖 Curricula

The VrForaging platform supports a curricula structure that allows for the organization and management of different learning paths and experiences. The implementation relies on the a common definition of "curriculum" progression provided by [`aind-behavior-curriculum`](https://github.com/AllenNeuralDynamics/aind-behavior-curriculum).

Curricula are expected to be defined in `aind_behavior_vr_foraging_curricula` package.
