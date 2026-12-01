# RiskCPS

A configurable, executable **mine-pump cyber-physical system** for research on dependability and risk: water collects
in a sump and is pumped out; methane is released into the mine atmosphere and diluted by ventilation; the pump must
not run while methane is high. Sensors, communication links, a supervisory controller, an optional independent methane
interlock, the pump and the ventilation are separate components, and faults can be injected at 27 named points with
[FIBlock-Python](https://github.com/TagirFabarisov/FIBlock-Py).

![The mine-pump CPS as built for one architecture](docs/img/architecture.png)

You choose an architecture, operating conditions and faults, run executions, and get signals, events, fault evidence
and physical quantities. **RiskCPS evaluates nothing**: it contains no requirement, objective, reward or verdict.
Those belong to the method you bring.

> Every physical number is an illustrative benchmark value; nothing has been validated against measurements. RiskCPS
> provides finite simulation evidence and does not establish certification, regulatory compliance or dependability
> guarantees. See [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## Quick start

Python 3.9 or later. Get a copy of this repository (`git clone`, or the ZIP file from its web page), and in its
folder install FIBlock-Python and then RiskCPS; about half a minute (more in [docs/INSTALLATION.md](docs/INSTALLATION.md)):

```bash
python3 -m venv .venv && source .venv/bin/activate      # recommended; Windows: py -m venv .venv, then .venv\Scripts\activate
python -m pip install "fiblock @ git+https://github.com/TagirFabarisov/FIBlock-Py"
python -m pip install .
python scripts/check_installation.py                    # ends with "installation check: passed"
```

A first execution, a fault, and what happened:

```python
import riskcps as rc
from fiblock import Bias, ConstantTime, Deterministic, FaultInjector

result = rc.simulate(seed=1)                                   # default architecture, nominal conditions, 2 h
print(round(result.metrics["water_removed_m3"], 2), result.metric_units["water_removed_m3"])      # 48.57 m3

# the methane sensor reads 0.3 % too low from 1800 s for 600 s; compare with the same execution without the fault
faults = {"methane_sensor.reading_pct": FaultInjector(Bias(-0.3), Deterministic(1800.0), ConstantTime(600.0), name="reads low")}
nominal, faulty = rc.simulate_pair(rc.Architecture(), faults, seed=1, record="all")
print(faulty.faults.summary()[0]["activated_s"], faulty.faults.summary()[0]["modified_count"])   # 1800.0 60
print(list(rc.compare(nominal, faulty).by_node()))             # the components whose recorded behaviour differs
```

The three printed lines are `48.57 m3`, `1800.0 60` and `['methane_sensor', 'supervisory_controller']`.
`python examples/01_nominal.py` prints a first execution in full. The same package runs the tests
(`python -m pip install ".[test]"`, then `python -m pytest`).

## Where to go next

| You want to | Read | Run |
|---|---|---|
| install, and check the installation | [docs/INSTALLATION.md](docs/INSTALLATION.md) | `examples/01_nominal.py` |
| learn the interface step by step: architecture, conditions, executions, faults, results | [docs/HOW_TO_USE.md](docs/HOW_TO_USE.md) | `examples/01` – `04`, `07`, `08` |
| inject faults | [docs/FIBLOCK_QUICKSTART.md](docs/FIBLOCK_QUICKSTART.md), [docs/SCENARIOS_AND_FAULTS.md](docs/SCENARIOS_AND_FAULTS.md) | `examples/02`, `03` |
| run campaigns, compare executions, export tables, bring your own controller | [docs/RESEARCH_WORKFLOWS.md](docs/RESEARCH_WORKFLOWS.md) | `examples/09` – `11` |
| connect a search, learning or monitoring library | [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md) | `examples/05`, `06`, `13` – `16` |
| see an execution | [docs/VISUALISATION.md](docs/VISUALISATION.md) | `examples/12`, `examples/viewer.ipynb` |
| look something up: every parameter, decision, injection point, signal, metric | [docs/REFERENCE_TABLES.md](docs/REFERENCE_TABLES.md), [docs/API.md](docs/API.md) | |
| know what is modelled, and what is not | [docs/PHYSICAL_MODEL.md](docs/PHYSICAL_MODEL.md), [docs/LIMITATIONS.md](docs/LIMITATIONS.md) | |
| use the MATLAB/Simulink implementation | [simulink/README.md](simulink/README.md), [docs/SIMULINK_PYTHON_CORRESPONDENCE.md](docs/SIMULINK_PYTHON_CORRESPONDENCE.md) | |
| reproduce the experiments of the paper (being specified: the environment and the conventions are there, the experiments are not yet) | [experiments/README.md](experiments/README.md) | |

The examples and the order in which to read them are listed in [examples/README.md](examples/README.md).

## What is in this repository

| Folder | Content |
|---|---|
| `src/riskcps/` | the Python package: components, configuration, execution, fault connection, results, sweeps, comparison, export, adapters, optional visualisation |
| `examples/` | runnable programs, from a first execution to complete research workflows |
| `docs/` | all documentation for users |
| `simulink/` | the same exemplar as a MATLAB/Simulink model. It needs MATLAB R2024b and the MATLAB FIBlock toolbox, which is a separate download (see `simulink/README.md`) |
| `experiments/` | the entry point for reproducing the experiments of the paper: at present the recorded software environment and the conventions; the experiments are being specified |
| `tests/`, `scripts/` | the test suite; scripts that generate the reference tables and measure performance |

Two executable implementations of one exemplar are provided: this Python package, for programmatic experiments at
scale, and the Simulink model, for model-based engineering. They share components, decisions, injection points and
signal names, and are not numerically identical.

## Requirements and tested platforms

Python ≥ 3.9 with NumPy and FIBlock-Python ≥ 0.3. Everything else is optional: `gym` (Gymnasium), `viz` (Matplotlib,
ipywidgets), `tables` (pandas, NetworkX), and the libraries of the integration examples. What has actually been tested,
on which operating systems and Python versions, is stated in [docs/INSTALLATION.md](docs/INSTALLATION.md).

## Citing, licence, changes

- Citation: [CITATION.cff](CITATION.cff). State the package version and the model profile with its version, and that
  the parameters are illustrative.
- Changes: [CHANGELOG.md](CHANGELOG.md). Contributing: [CONTRIBUTING.md](CONTRIBUTING.md).
- Licence: **none has been chosen yet by the owner**, and none is granted by this repository at present.
  FIBlock-Python is under Apache-2.0.
