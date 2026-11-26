# RiskCPS

A standalone, configurable, executable **mine-pump cyber-physical system** benchmark: a water sump,
a methane-bearing ventilated atmosphere, sensors, communication links, a supervisory controller, an optional
independent methane interlock, a pump whose command, electrical state, rotor speed and discharge are four
different things, and a ventilation component, all on one deterministic clock, with fault injection through
[FIBlock-Python](https://github.com/TagirFabarisov/FIBlock-Py) at typed injection points.

```
water inflow ─► sump ─► water sensor ───link──►╮
                 ▲                              supervisory controller ──link──► pump motor ─► pump hydraulics ─► sump
methane source ─► methane volume ─► methane sensor ─link─►╯                          ▲
ventilation ────►      │                                                             │ gate
                       └─► interlock sensor ─► interlock (optional) ─────────────────╯
```

You configure the system, run it under operating conditions of your choice, inject FIBlock faults, and get back
signals, events, fault evidence, physical metrics and provenance. That is all RiskCPS does.

**What you do with the results is yours.** RiskCPS contains no requirements, no monitors, no reward, no objective
and no qualification procedure, and prescribes none. Define your own temporal-logic requirements, statistics,
objectives or verdicts on the returned signals (see `examples/07_user_defined_evaluation.py`), or none at all.
RiskCPS is independent of any optimisation, learning or verification method; two thin, generic adapters are
provided for methods that want plain data or a Gymnasium environment.

> **RiskCPS provides a configurable executable benchmark and finite simulation evidence. It does not establish
> certification, regulatory compliance, or universal dependability guarantees.**
>
> **Every physical number is illustrative.** The model's equations are simple mass balances, verified against
> their closed forms; its parameters (station volume, air flow, methane emission and release law, pump head
> curve, time constants, timeouts) are benchmark choices. None is measured mine data and nothing has been
> validated against an experiment. No methane level used in the examples is a claim about any regulation.

## Install

RiskCPS needs Python ≥ 3.9 (tested on 3.9), NumPy and FIBlock-Python ≥ 0.3. FIBlock is not on PyPI yet, so install
it first, from its repository or a local clone:

```bash
pip install git+https://github.com/TagirFabarisov/FIBlock-Py      # or: pip install /path/to/FIBlock-Py
pip install /path/to/RiskCPS                                      # this repository
pip install "/path/to/RiskCPS[gym]"                               # optional: the Gymnasium adapter
pip install "/path/to/RiskCPS[viz]"                               # optional: plots, schematic, notebook panel
pip install "/path/to/RiskCPS[tables]"                            # optional: pandas and NetworkX conversions
```

The other extra is `test` (pytest). `import riskcps` needs NumPy and FIBlock only; nothing optional is imported by the
simulator.

## One command each

```python
import riskcps as rc
from fiblock import Bias, Deterministic, ConstantTime, FaultInjector

# run a nominal execution: default architecture, nominal conditions, 7,200 s
result = rc.simulate(seed=1)
result.metrics["water_removed_m3"], result.metric_units["water_removed_m3"]

# inject a fault: a FIBlock injector at a typed injection point
faults = {"methane_sensor.reading_pct": FaultInjector(Bias(-0.3), Deterministic(1800.0), ConstantTime(600.0), name="bias")}
result = rc.simulate(rc.Architecture(methane_interlock="local"), rc.Conditions(), faults, seed=1, record="all")

# inspect the fault flag and a signal
t, active = result.faults.flag("bias")              # active state on the injection clock
result.faults.summary()                             # configured / activated / effective, with times
t, level = result.signal("sump.level_m")            # read-only arrays; units in result.registry

# a matched nominal / faulty pair (same environment, only the fault differs)
nominal, faulty = rc.simulate_pair(rc.Architecture(), faults, seed=1)

# connect an external design-space exploration method: plain data in, plain data out
from riskcps.adapters import dse
observation = dse.evaluate({"methane_interlock": "local"}, {"scenario": "nominal"}, seeds=[1, 2]).to_dict()

# a sweep over architectures, conditions, fault scenarios and seeds, as matched pairs
sweep = rc.run_sweep(rc.architecture_grid(pump=["standard", "large"]), {"gassy": {"scenario": "high_methane"}},
                     {"bias": faults}, seeds=[1, 2, 3], pairs=True)
rows = sweep.table()                                # one row per execution

# compare a matched pair: activation, direct modification, observed difference, structural connectivity (kept apart)
comparison = rc.compare(*rc.simulate_pair(rc.Architecture(), faults, seed=1, record="all"))
comparison.by_node()

# your own controller logic in place of the built-in decision (everything else unchanged)
class Mine:
    def decide(self, obs):                          # what the controller has received -> True (ON), False (OFF), None
        return obs.water_level_m is not None and obs.methane_pct is not None and obs.water_level_m > 2.0 and obs.methane_pct < 0.8
result = rc.simulate(controller=Mine(), seed=1)

# optional: Gymnasium design selection (needs the extra "gym")
from riskcps.adapters.gym import DesignEnv
env = DesignEnv(objective=lambda results, info: results[0].metrics["water_removed_m3"])     # you supply the objective
```

```bash
python examples/01_nominal.py                 # and 02 .. 08, see below
python -m pytest                              # the test suite, against the installed packages
python scripts/benchmark.py                   # performance on your machine
```

## A number you can check by hand

With the illustrative profile (station volume `V = 300 m³`, fresh-air flow `Q = 0.9 m³/s`, background methane
`q = 0.0045 m³/s`), no release events and an initial concentration of zero, the methane concentration follows
`V dc/dt = q − (Q + q) c`, hence `c(t) = q/(Q+q) · (1 − exp(−(Q+q) t / V))`. At `t = 600 s` this is **0.41601 %**
by volume; the equilibrium is 0.49751 %.

```python
r = rc.simulate(conditions=rc.Conditions(horizon_s=600.0, stochastic_releases=False, initial_methane_pct=0.0),
                seed=1, record=["methane.concentration_pct"])
r.signal("methane.concentration_pct")[1][-1]        # 0.41601...
```

The simulator reproduces the closed form to rounding for physics steps of 0.5, 1 and 2 s (`tests/test_physics.py`).

## What is in the package

| Part | Modules | What it is |
|---|---|---|
| CPS components | `riskcps.components` (`plant.py`: sump, methane volume, ventilation, pump; `cyber.py`: sensors, links, controller, interlock) | the physical and control behaviour |
| Configuration | `riskcps.architecture`, `riskcps.conditions`, `riskcps.profiles` | `Architecture`, `design_space`, `random_architecture`; `Conditions`, `generate_exogenous`; the model profile with every parameter |
| Execution | `riskcps.api`, `riskcps.build`, `riskcps.core` | `simulate`, `simulate_pair`, `simulate_many`, `Experiment`; system assembly; clock and random streams |
| FIBlock connection | `riskcps.faults` | `injection_points`, typed checks before the run, a fresh campaign per execution, configured / activated / effective |
| Results | `riskcps.recording`, `riskcps.result` | `Result`: signals, events, metrics, fault evidence, provenance, `save` / `load`; `signal_registry` |
| Research workflows | `riskcps.sweep`, `riskcps.compare`, `riskcps.export`, `riskcps.names`, `riskcps.control` | sweeps (`run_sweep`, `architecture_grid`); comparison of two executions (`compare`); signals on one grid, tables, CSV, pandas and NetworkX conversions; the one vocabulary of component names; a controller of your own |
| Generic adapters (optional) | `riskcps.adapters.dse`, `riskcps.adapters.gym` | plain data in and out, design-space encoding for search libraries; Gymnasium design selection with your objective |
| Visualisation (optional) | `riskcps.viz` | plots, a schematic of the built architecture with observed differences, a notebook panel |

There is one execution path (`simulate`) and one physical model, the profile `minepump_v2_illustrative`.

## Examples

| File | Shows |
|---|---|
| `examples/01_nominal.py` | architecture, conditions, simulation, signals, metrics, model version |
| `examples/02_fiblock_fault.py` | injection points, a FIBlock sensor bias, configured / activated / effective, fault flag, refused faults |
| `examples/03_ventilation_fault.py` | degraded air flow: same methane source, different concentration |
| `examples/04_matched_pair.py` | nominal against faulty over seeds, two expiry policies, exact environmental matching |
| `examples/05_external_dse.py` | a random search through the plain-data interface with an objective defined in the example |
| `examples/06_gym_design.py` | Gymnasium `DesignEnv` with random actions and an objective defined in the example |
| `examples/07_user_defined_evaluation.py` | signal extraction and an evaluation written by the user: own quantities, own thresholds, own requirements |
| `examples/08_batch_and_save.py` | serial and parallel batches with identical results; save, load, provenance |
| `examples/09_custom_controller.py` | decision logic written in the example in place of the built-in controller logic |
| `examples/10_sweep_and_export.py` | a sweep over architectures, conditions, fault scenarios and seeds as matched pairs; tables and files |
| `examples/11_compare_executions.py` | fault activation, direct modification, observed difference and structural connectivity, kept apart |
| `examples/12_plots_and_schematic.py` | optional (Matplotlib): plots of executions and pairs, the schematic, a timeline |
| `examples/13_reinforcement_learning_library.py` | optional: `DesignEnv` checked by Gymnasium and trained on with an established learning library |
| `examples/14_optimisation_library.py` | optional: the design space declared to an established optimisation library |
| `examples/15_temporal_logic_monitor.py` | optional: a requirement written in the example, evaluated by an established monitoring library |
| `examples/16_pandas_and_networkx.py` | optional: sweep tables as data frames, the structure graph in NetworkX |
| `examples/viewer.ipynb` | optional: the notebook panel |

Each script accepts `--quick`. Every objective, reward and requirement in these examples is defined in the example.

## Documentation

All user documentation is in the folder [`docs/`](docs/README.md):

- **[docs/HOW_TO_USE.md](docs/HOW_TO_USE.md): the developer guide. Start here** if you connect your own method:
  architecture, conditions, simulations, fault injection, results and signals, your own evaluation, search methods,
  reproducibility, errors, and a complete example. Every code block in it is executed by the tests.
- [docs/RESEARCH_WORKFLOWS.md](docs/RESEARCH_WORKFLOWS.md): the structure graph, fault scenarios as plain data, sweeps,
  comparison of executions, tables and files, a controller of your own.
- [docs/VISUALISATION.md](docs/VISUALISATION.md), [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md): optional plots and notebook
  panel; connections to learning, optimisation and monitoring libraries.
- [docs/SIMULINK_PYTHON_CORRESPONDENCE.md](docs/SIMULINK_PYTHON_CORRESPONDENCE.md): the MATLAB/Simulink implementation of
  the same exemplar in [`simulink/`](simulink/), and how the two correspond.
- [docs/API.md](docs/API.md): the public interface in compact form.
- [docs/REFERENCE_TABLES.md](docs/REFERENCE_TABLES.md): every parameter with unit and status, scenarios, design decisions, injection points, signals, metrics (generated from the code).
- [docs/PHYSICAL_MODEL.md](docs/PHYSICAL_MODEL.md): equations, timing, assumptions.
- [docs/FIBLOCK_QUICKSTART.md](docs/FIBLOCK_QUICKSTART.md): injecting faults.
- [docs/SCENARIOS_AND_FAULTS.md](docs/SCENARIOS_AND_FAULTS.md): operating scenarios and sample fault configurations.
- [docs/LIMITATIONS.md](docs/LIMITATIONS.md): what the model is not.

Elsewhere: [CHANGELOG.md](CHANGELOG.md), [CONTRIBUTING.md](CONTRIBUTING.md), [CITATION.cff](CITATION.cff). The folder
[`records/`](records/README.md) holds development records (the historical version 1.0 specification, an audit of an
earlier state, earlier reports) and measured evidence; it is not a description of the current software.

## Licence

No licence has been chosen by the owner yet, and none is granted by this repository at present.
