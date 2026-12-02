# DependBench documentation

Everything a user of DependBench needs is in this folder. The documents are ordered from first use to reference.

## 1. Getting started

| Document | What it is |
|---|---|
| [INSTALLATION.md](INSTALLATION.md) | requirements, installation, a check that it worked, optional packages, the platforms and versions actually tested, common problems |
| [HOW_TO_USE.md](HOW_TO_USE.md) | **the guide**: architecture, conditions, executions, fault injection, results and signals, your own evaluation, connecting a method, reproducibility, errors, a complete example. Every code block is executed by the tests. |
| [FIBLOCK_QUICKSTART.md](FIBLOCK_QUICKSTART.md) | fault injection with FIBlock-Python in two pages |

## 2. Research workflows

| Document | What it is |
|---|---|
| [RESEARCH_WORKFLOWS.md](RESEARCH_WORKFLOWS.md) | the structure graph and the one vocabulary of component names, fault scenarios as plain data, sweeps with your own quantities, comparison of two executions, tables and files, a controller of your own. Every code block is executed by the tests. |
| [SCENARIOS_AND_FAULTS.md](SCENARIOS_AND_FAULTS.md) | the operating scenarios and sample fault configurations to copy |
| [VISUALISATION.md](VISUALISATION.md) | optional: plots, the schematic of the built architecture, the notebook panel |
| [INTEGRATIONS.md](INTEGRATIONS.md) | optional: reinforcement-learning, optimisation and temporal-logic monitoring libraries, pandas and NetworkX; one evaluation procedure for several methods |
| [SIMULINK_PYTHON_CORRESPONDENCE.md](SIMULINK_PYTHON_CORRESPONDENCE.md) | the MATLAB/Simulink implementation (`../simulink/`): what the two implementations share, where they differ, how architectures are taken from Python to Simulink |

## 3. Reference

| Document | What it is |
|---|---|
| [API.md](API.md) | the public interface in compact form |
| [REFERENCE_TABLES.md](REFERENCE_TABLES.md) | every model parameter with unit, the scenarios, the architecture decisions, the 27 injection points, all signals and metrics. Generated from the code. |
| [PHYSICAL_MODEL.md](PHYSICAL_MODEL.md) | the equations, the timing of events and samples, the assumptions |
| [LIMITATIONS.md](LIMITATIONS.md) | what the model and the software are not |

## Words used in these documents

| Word | Meaning here |
|---|---|
| execution | one run of the simulation: one architecture, one set of conditions, one fault configuration, one seed |
| seed | the whole number that fixes every random draw of an execution; the same arguments with the same seed give the same execution |
| metric | a physical quantity summarising one execution (water removed, peak methane, ...). Not a score and not a verdict. `time_above_flood_level_s` is the time the water level spent above the flood level of the model (3 m by default) |
| registry | the table that lists every signal (or metric) with its unit and meaning |
| provenance (`result.provenance`) | the record of what produced a result: versions of the software and of the model, the architecture, the conditions, the seed, the platform |
| identifier, digest | a short text computed from content: two results with the same `result.digest` have the same recorded values; two architectures with the same `architecture_id` are the same architecture |
| `source_sha`, `dirty_state` | which state of the source repository the package was run from, when it runs from a repository; both are `None` for an installed package |
| schema | the name and version of a file layout written by DependBench (for example `dependbench-graph-2`), so that a file says how it is to be read |
| plain data | numbers, texts, lists and tables of these: what can be written to a JSON file |
| extra | an optional group of packages named in the install command, as in `pip install ".[gym]"` |
| wheel, source distribution | the two standard file forms in which a Python package is installed |
| "can be sent to worker processes" | defined at the top level of a file (not inside another function), so that Python can hand it to the processes started by `workers=` |

**Component names.** Signals, events and injection points use short component names (`controller`, `methane_zone`,
...); the structure graph and the comparison of executions use the names of its nodes (`supervisory_controller`, ...).
The correspondence is given by `dbench.COMPONENT_NODES` and explained in [RESEARCH_WORKFLOWS.md](RESEARCH_WORKFLOWS.md), section 1.

**What is public.** The names importable from `dependbench` (listed in [API.md](API.md)) and from `dependbench.adapters.*` and
`dependbench.viz` are the public interface. The modules `dependbench.build`, `dependbench.components`, `dependbench.core`,
`dependbench.recording` and names starting with an underscore are internal and may change without notice.

Runnable programs are in [`../examples/`](../examples/README.md). The entry point for the experiments of the paper is
[`../paper/`](../paper/README.md).
