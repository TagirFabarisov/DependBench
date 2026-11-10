# RiskCPS

A configurable, executable **mine-pump cyber-physical system** for research on dependable CPS: a water sump,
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

RiskCPS is independent of any optimisation, learning or verification method. You construct an architecture,
choose conditions, inject FIBlock faults, run nominal and faulty executions, and read signals, fault evidence
and physical metrics. What you do with them (testing, verification, design-space exploration, reinforcement
learning) is yours; thin adapters are provided for two common shapes.

> **RiskCPS provides a configurable executable benchmark and finite simulation evidence. It does not establish
> certification, regulatory compliance, or universal dependability guarantees.**
>
> **Every physical number is illustrative.** The model's equations are standard mass balances and are verified
> against their closed forms; its parameters (station volume, air flow, methane emission and release law, pump
> head curve, time constants, timeouts) are benchmark choices approved as such (`SCIENTIFIC_DECISIONS_APPROVED: v1.0`,
> 10 November 2026). None is measured mine data and nothing has been validated against an experiment. The 1.0 %
> methane level used by the examples is the benchmark's chosen threshold, not a claim about any regulation.

## Install

RiskCPS needs Python ≥ 3.9 (tested on 3.9), NumPy and FIBlock-Python ≥ 0.2. FIBlock is not on PyPI yet, so install
it first, from its repository or a local clone:

```bash
pip install git+https://github.com/TagirFabarisov/FIBlock-Py      # or: pip install /path/to/FIBlock-Py
pip install /path/to/RiskCPS                                      # this repository
pip install "/path/to/RiskCPS[gym]"                               # optional: the Gymnasium adapter
```

Other optional extras: `test` (pytest), `study` (NetworkX, for the SEAMS study package), `viewer`, `desktop`.
`import riskcps` imports none of them.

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

# optional: Gymnasium design selection (pip install "riskcps[gym]")
from riskcps.adapters.gym import DesignEnv
env = DesignEnv(objective=lambda results, info: results[0].metrics["water_removed_m3"])     # the reward is yours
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

## What is in the box

| Part | What it is | Import |
|---|---|---|
| Core | `Architecture`, `Conditions`, `simulate`, `simulate_pair`, `simulate_many`, `Result`, `injection_points`, `design_space`, `signal_registry`, `graph` | `riskcps` |
| Fault connection | typed injection points, checks before the run, fresh campaign per execution, configured / activated / effective | `riskcps.faults` (FIBlock does the faults) |
| Optional monitors | example requirement sets (P1–P5 of the SEAMS 2027 study; the original five), evaluated after a simulation | `riskcps.requirements` |
| Optional adapters | plain-data DSE interface; Gymnasium design selection | `riskcps.adapters.dse`, `riskcps.adapters.gym` |
| Study package | campaign, reward and records of the SEAMS 2027 study (legacy physics by default) | `riskcps.studies.seams2027` |
| Viewers | notebook and desktop viewers of the first slice (legacy physics) | `riskcps.viewer`, `riskcps.viewer_app` |

`simulate` never evaluates a requirement and never computes a reward. Two model profiles exist:
`minepump_v2_illustrative` (the default) and `legacy_2026` (the physics before the consolidation, kept only so that
earlier results can be reproduced).

## Examples

| File | Shows |
|---|---|
| `examples/01_nominal.py` | architecture, conditions, simulation, signals, metrics, model version |
| `examples/02_fiblock_fault.py` | injection points, a FIBlock sensor bias, configured / activated / effective, fault flag, refused faults |
| `examples/03_ventilation_fault.py` | degraded air flow: same methane source, different concentration |
| `examples/04_matched_pair.py` | nominal against faulty over seeds, two expiry policies, exact environmental matching |
| `examples/05_external_dse.py` | a random search through the plain-data interface with a user-defined objective |
| `examples/06_gym_design.py` | Gymnasium `DesignEnv` with random actions |
| `examples/07_properties_optional.py` | requirements evaluated after the simulation; `not_exercised` and `undefined` are not a pass |
| `examples/08_batch_and_save.py` | serial and parallel batches with identical results; save, load, provenance |

Each accepts `--quick`.

## Documentation

- [docs/PHYSICAL_MODEL.md](docs/PHYSICAL_MODEL.md): equations, timing, assumptions.
- [docs/REFERENCE_TABLES.md](docs/REFERENCE_TABLES.md): every parameter with unit and status, scenarios, design decisions, injection points, signals, metrics (generated from the code).
- [docs/API.md](docs/API.md): the public interface, results, recording, errors, reproducibility.
- [docs/FIBLOCK_QUICKSTART.md](docs/FIBLOCK_QUICKSTART.md): injecting faults.
- [docs/SCENARIOS_AND_FAULTS.md](docs/SCENARIOS_AND_FAULTS.md): operating scenarios and sample fault configurations.
- [docs/LIMITATIONS.md](docs/LIMITATIONS.md): what the model is not.
- [docs/MIGRATION.md](docs/MIGRATION.md): from the interfaces before 10 November 2026.
- [CHANGELOG.md](CHANGELOG.md), [CONTRIBUTING.md](CONTRIBUTING.md), [CITATION.cff](CITATION.cff).
- [IMPLEMENTATION_COMPLIANCE_REPORT.md](IMPLEMENTATION_COMPLIANCE_REPORT.md): what was implemented against the specification in `docs/spec/`, with evidence.

## Licence

No licence has been chosen by the owner yet, and none is granted by this repository at present.
