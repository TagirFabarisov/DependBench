# Connecting external libraries

DependBench runs the mine-pump CPS and reports what happened. Methods that search, learn, monitor or analyse come from
elsewhere. This document shows, for four kinds of established library, what DependBench provides, what the library
provides, the few lines that connect the two, and the limits of the connection. Each connection has a runnable
example (`examples/13` … `16`) and tests (`tests/test_integrations.py`).

One principle holds throughout. DependBench contains no requirement, no objective, no reward, no dependability measure and no
verdict. Every objective, reward and requirement below is written by the user, in the user's file; the ones in the
examples are illustrative choices of those examples and are labelled as such. The examples demonstrate that a
connection works. They are not experiments: their budgets are tiny, their numbers are illustrative, and nothing in
them says which design or policy is better.

| Purpose | Library | DependBench side | Example |
|---|---|---|---|
| learning to select a design | Stable-Baselines3 (on Gymnasium) | `dependbench.adapters.gym.DesignEnv` | `examples/13_reinforcement_learning_library.py` |
| optimisation, design-space exploration | Optuna | `dependbench.adapters.dse.DesignEncoding`, `evaluate` | `examples/14_optimisation_library.py` |
| monitoring a requirement in signal temporal logic | RTAMT | `dbench.aligned` | `examples/15_temporal_logic_monitor.py` |
| tables and graphs | pandas, NetworkX | `dbench.run_sweep`, `dbench.to_frame`, `dbench.to_networkx`, `dbench.compare` | `examples/16_pandas_and_networkx.py` |

Every example takes `--quick`, uses public imports only, and, when its library is not installed, prints one line
naming the package to install and ends normally.

## Versions that were run

The examples and tests of this document were run on 1 December 2026 with the two sets of versions below (macOS,
Apple silicon), and with no others; other versions may work but were not tried.

| | Development environment | A new environment with the newest versions |
|---|---|---|
| Python | 3.9.6 | 3.12.16 |
| DependBench / FIBlock-Python / NumPy | 0.5.0 / 0.3.1 / 2.0.2 | 0.5.0 / 0.3.0 / 2.5.5 |
| Gymnasium | 1.1.1 | 1.4.0 |
| Stable-Baselines3 (with PyTorch) | 2.7.1 (torch 2.8.0) | 2.9.2 (torch 2.15.0) |
| Optuna | 5.0.0 | 5.1.0 |
| RTAMT (with antlr4-python3-runtime) | 0.4.10 (4.7) | 0.4.10 |
| pandas / NetworkX | 2.3.3 / 3.2.1 | 3.1.2 / 3.7 |

RTAMT 0.4.10 cannot be installed with Python 3.13 or later (it declares that it needs an earlier Python); the examples
of Stable-Baselines3 and Optuna were also run with Python 3.13 and 3.14.

```
pip install gymnasium stable-baselines3     # example 13 (brings PyTorch)
pip install optuna                          # example 14
pip install rtamt                           # example 15
pip install pandas networkx                 # example 16
```

All four installed without difficulty on the platform above. In the output of `pip list` Stable-Baselines3 appears
under the name `stable_baselines3` (with underscores).

## 1. A reinforcement-learning library: Stable-Baselines3

**What DependBench provides.** `DesignEnv`, a Gymnasium environment for *design selection*: one action chooses an
architecture, one step runs its executions, the reward is the value of the function you pass as `objective`.
`action_form="flat"` gives the action as a box over the unit cube (one coordinate per free decision), the form
accepted by libraries that support only flat action spaces; `metric_bounds` confines the observed quantities to
declared intervals, so that the observation is bounded. `info` carries the run identifiers, the seeds, the
architecture and the `Result` objects of every step.

**What the library provides.** The learning algorithm (here PPO), its networks, its training loop and its handling of
episodes.

**The lines that connect them.**

```python
import numpy as np
from gymnasium.wrappers import RescaleAction
from stable_baselines3 import PPO
from dependbench.adapters.gym import DesignEnv


def my_reward(results, info):                    # defined by you; DependBench defines none
    return sum(r.metrics["water_removed_m3"] for r in results) / len(results)


my_bounds = {"water_removed_m3": (0.0, 100.0), "peak_methane_pct": (0.0, 5.0)}      # your choice as well
design_env = DesignEnv(objective=my_reward, conditions={"scenario": "high_methane", "horizon_s": 600.0}, budget=8,
                       action_form="flat", observed_metrics=tuple(my_bounds), metric_bounds=my_bounds)
env = RescaleAction(design_env, min_action=np.float32(-1.0), max_action=np.float32(1.0))
model = PPO("MlpPolicy", env, n_steps=8, batch_size=4, n_epochs=1, seed=0, verbose=0, device="cpu")
model.learn(total_timesteps=16)
observation, info = env.reset(seed=1)
action, _ = model.predict(observation, deterministic=True)
observation, reward, terminated, truncated, info = env.step(action)
print(info["run_ids"], info["invalid_action"])
```

`gymnasium.utils.env_checker.check_env` accepts `DesignEnv` in both action forms (the example runs it and prints the
outcome).

**Limits.**

- This is design-time selection, not run-time control of the pump: the agent never sees the plant during an
  execution and never commands the pump. For run-time control see section 5.
- An episode is a sequence of `budget` design evaluations. Whether design selection is usefully posed as a sequential
  problem is a question for the method, not something the environment answers.
- The flat action is the box `[0, 1]^n`. Stable-Baselines3 recommends a box symmetric around zero; Gymnasium's
  `RescaleAction` wrapper provides it, as above. With the `"dict"` form Gymnasium's checker prints a recommendation
  about the numerical decisions, which are in physical units there; it is a recommendation, not a failure.
- A combination of decisions that violates a constraint of the design space is not executed; the step returns
  `invalid_reward` (default 0.0) and `info["invalid_action"]` gives the reason. The value of `invalid_reward` is part
  of *your* reward definition.
- A fault given to the environment should be attached to an injection point that exists in every architecture the
  agent can select. A point that exists only for some choices (`methane_link.message` is absent when
  `comm_topology="shared"`) makes the fault scenario inapplicable to the other architectures; selecting one of them
  is then treated like an invalid action (nothing is simulated, `invalid_reward`, the reason in
  `info["invalid_action"]`; with `invalid_action="raise"` it raises `UnavailableInjectionPoint`). To have the fault in
  every step, use a point common to the whole space (`controller.methane_input_pct`, for instance) or pin the decision
  with `fixed={...}`.
- Without `metric_bounds` the observed quantities are unbounded and are passed in their physical units; scaling them
  for a learning method is left to you.
- `info["results"]` holds the full `Result` objects. Stable-Baselines3 copies `info` at every step, so keep
  `record="minimal"` (the default) or a short list of signals during training, or leave the objects out with
  `DesignEnv(..., results_in_info=False)`.
- No claim about learning quality is made anywhere: the example trains for a few hundred steps at most.

## 2. An optimisation library: Optuna

**What DependBench provides.** `DesignEncoding` lists the free decisions (`variables`: name, kind, options or range,
unit, and `applicable_when` for a decision that exists only under a condition), checks a candidate against the
constraints of the design space before anything is executed (`violations`), and converts between decisions and a
point of the unit cube (`decode`, `encode`). `evaluate` runs one candidate on the given seeds and returns plain data
(`Observation`: identities, metrics with units, fault evidence, cost in executions).

**What the library provides.** The search: samplers, the bookkeeping of trials, studies with one or several
objectives.

**The lines that connect them.**

```python
import optuna
from dependbench.adapters.dse import DesignEncoding, evaluate

encoding = DesignEncoding(fixed={"methane_interlock": "none"})
conditions = {"scenario": "high_methane", "horizon_s": 600.0}


def objective(trial):
    decisions = {}
    for v in encoding.variables:
        chosen = dict(encoding.fixed, **decisions)
        if any(chosen[k] != x for k, x in (v["applicable_when"] or {}).items() if k in chosen):
            continue                                         # the decision does not apply; its default is kept
        if v["kind"] == "categorical":
            decisions[v["name"]] = trial.suggest_categorical(v["name"], v["options"])
        else:
            decisions[v["name"]] = trial.suggest_float(v["name"], v["low"], v["high"])
    if encoding.violations(decisions):                       # rejected before anything is executed
        raise optuna.TrialPruned()
    observation = evaluate(dict(encoding.fixed, **decisions), conditions, seeds=[1, 2])
    trial.set_user_attr("run_ids", [run["run_id"] for run in observation.runs])
    return sum(run["metrics"]["peak_water_level_m"] for run in observation.runs) / len(observation.runs)   # your objective


optuna.logging.set_verbosity(optuna.logging.WARNING)
study = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=0))
study.optimize(objective, n_trials=3)
```

For several objectives the function returns several values and the study is created with
`directions=["minimize", "minimize"]`; nothing else changes (the example runs both).

**Limits.**

- A rejected combination is recorded by Optuna as a pruned trial and counts towards `n_trials`. Returning a penalty
  value instead is equally possible; that value would then be part of your objective.
- As in section 1, a fault scenario must use injection points that exist in every architecture that can be proposed,
  or the corresponding decision must be pinned; otherwise `evaluate` raises `UnavailableInjectionPoint`.
- Processes: `evaluate(..., workers=n)` runs the seeds of one candidate in worker processes and gives the same
  observation for any `n`; a script that uses it must do so under `if __name__ == "__main__":`, and a controller of
  your own passed to the executions must be importable by the workers. Optuna's own `n_jobs` (threads within one
  process) was not tried.
- For libraries that want a point in a box instead of named variables, `encoding.decode(x)` maps `[0, 1]^n` to
  decisions; a categorical decision then occupies one coordinate cut into equal intervals, which imposes an order on
  its options that has no meaning.
- The values a study reports are means over the few seeds given. How many seeds a comparison needs is a statistical
  question for the user.

## 3. A temporal-logic monitoring library: RTAMT

**What DependBench provides.** The recorded signals of an execution on one time grid: `dbench.aligned(result, names)` returns
columns of equal length on the per-step grid `dt, 2 dt, …, horizon`, with Booleans as 0 / 1.

**What the library provides.** The language (signal temporal logic), its parser, and the computation of robustness:
a signed margin that is positive when the requirement holds on a trace and negative when it does not.

**The lines that connect them.**

```python
import rtamt
import dependbench as dbench

result = dbench.simulate(conditions={"scenario": "high_methane", "horizon_s": 1200.0}, seed=1,
                     record=["methane.concentration_pct", "pump.energized"])
columns = dbench.aligned(result, ["methane.concentration_pct", "pump.energized"])

spec = rtamt.StlDiscreteTimeSpecification()
for name in ("methane", "energized", "out"):
    spec.declare_var(name, "float")
spec.set_sampling_period(int(round(result.times["physics_dt_s"] * 1000)), "ms", 0.1)
spec.spec = "out = always((methane >= 1.0) implies (eventually[0:5s](energized <= 0.5)))"     # your requirement
spec.parse()
trace = {"time": columns["time_s"].tolist(), "methane": columns["methane.concentration_pct"].tolist(),
         "energized": columns["pump.energized"].tolist()}
robustness = spec.evaluate(trace)[0][1]              # the value at the first instant covers the whole trace
print(robustness)
```

**Limits.**

- The requirement, its threshold and its time bound are yours. The example's requirement ("whenever the methane
  concentration is at or above 1.0 %, the motor is not energized at some instant within 5 s") is an illustration.
- Signals are recorded in three ways (`result.registry[name].sampling`). Per-step signals are either `step_end` (the
  state at the end of a step, such as `methane.concentration_pct`) or `step_interval` (what held during the step, such
  as `pump.energized`); on the grid, row *k* holds the state at `(k + 1) dt` and what held during the step ending
  then. A requirement that is sensitive to one step of offset between the two must take this into account.
- Event-sampled signals (readings, delivered messages, the controller's decisions and state) have irregular instants
  and must be aligned before monitoring. `aligned` holds the last value recorded at or before each grid time; before
  the first sample the value is NaN, which a monitor cannot take as a number. With `status=True` the companion columns
  `<name>.has_value`, `<name>.new` and `<name>.age_s` say whether a value exists, whether it is newly delivered, and
  how old it is. What a held or a missing value means for a requirement is for the requirement's author to decide.
- A Boolean is coded 0 / 1, so "not energized" is written `energized <= 0.5`, and the robustness of such a term is
  ±0.5. The robustness of a formula that mixes it with a physical quantity is therefore on a mixed scale; its sign is
  meaningful, its size is a consequence of the coding.
- A text-valued signal (`controller.state`) needs a numeric coding. By default `aligned` numbers the built-in
  controller's states 0 to 4 in the fixed order Stopped, Ready, Running, WaterLowStopped, MethaneHighStopped, the same
  in every execution (other text values, such as the states of a controller of your own, follow in alphabetical
  order). To choose the coding yourself: `dbench.aligned(result, ["controller.state"], states={"controller.state":
  {"Ready": 0.0, "Running": 1.0, ...}})`; a text value absent from your mapping is refused with an error.
- A bounded future operator near the end of the trace is evaluated on what remains of the trace. On the executions
  of the test, RTAMT's value equals the formula written out directly with NumPy.
- A robustness value describes one execution. It is not a probability and not a verdict about the system.

## 4. pandas and NetworkX

**What DependBench provides.** Tables as plain rows (`Sweep.table()`, `dbench.metrics_table`, `dbench.fault_table`,
`dbench.events_table`), signals as columns (`dbench.aligned`), the structure graph as plain data (`dbench.graph`), and the two
conversions `dbench.to_frame` and `dbench.to_networkx`. `dbench.write_csv` writes rows or columns without pandas.

**What the libraries provide.** Grouping, statistics, time indexing and file formats (pandas); graph algorithms such
as reachability and shortest paths (NetworkX).

**The lines that connect them.**

```python
import networkx as nx
import dependbench as dbench
from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

architecture = dbench.Architecture(methane_stale_policy="hold_last")
conditions = {"scenario": "high_methane", "horizon_s": 900.0}
lost = {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(300.0), ConstantTime(600.0), name="readings lost")}

sweep = dbench.run_sweep({"hold last": architecture}, {"gassy": conditions}, {"readings lost": lost}, seeds=[1, 2], pairs=True)
frame = dbench.to_frame(sweep.table())                                   # one row per execution
print(frame.groupby("pair_role")["water_removed_m3"].describe())     # a description, not a verdict

nominal, faulty = dbench.simulate_pair(architecture, lost, conditions, seed=1, record="all")
signals = dbench.to_frame(dbench.aligned(faulty, ["sump.level_m", "pump.energized"]), index="time_s")
print(signals.shape)                                                 # signals.to_csv(...) or any other pandas output

graph = dbench.to_networkx(dbench.graph(architecture))                       # a networkx.MultiDiGraph
point = next(p for p in dbench.injection_points(architecture) if p.id == "methane_link.message")
reachable = {point.source} | nx.descendants(graph, point.source)     # what the wiring makes possible
observed = set(dbench.compare(nominal, faulty).by_node())                # components with a recorded signal that differs
print(sorted(reachable & observed), sorted(reachable - observed))
```

**Limits.**

- Reachability is structural possibility: what the wiring allows. An observed difference is an observation about two
  traces. Neither is proof of cause, and a difference at a reachable component does not say by which path it arrived.
- A component that owns no recorded signal (the links) cannot appear among the components observed to differ.
- A sweep run with `record="minimal"` keeps no signals. Running one of its cases again with the same arguments and
  `record="all"` gives the same execution, with the same run identifier, and its signals.
- The graph is a `MultiDiGraph` because two components can be connected by more than one signal; node and edge
  attributes are those of `dbench.graph`.
- The grid of `aligned` starts at `dt`, not at 0: the sample at `(k + 1) dt` describes the step that ends then. Keep
  this in mind when resampling in pandas.

## 5. One evaluation procedure for several methods

A study that uses several libraries on one problem needs every candidate architecture to be evaluated in the same
way, whichever method proposed it. That procedure is one call:

```python
import dependbench as dbench
from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

CONDITIONS = {"nominal": {"horizon_s": 900.0}, "gassy": {"scenario": "high_methane", "horizon_s": 900.0}}
SCENARIOS = {"none": None,
             "readings lost": {"controller.methane_input_pct": FaultInjector(PacketLoss(1.0), Deterministic(300.0), ConstantTime(300.0), name="lost")}}
SEEDS = [1, 2]


def my_quantities(result):                       # defined by the study, not by DependBench; e.g. a temporal-logic robustness
    t, level = result.signal("sump.level_m")
    return {"my_peak_level_m": float(level.max())}


def evaluate(decisions):
    """Every condition x fault scenario x seed for one candidate; one row per execution."""
    return dbench.run_sweep({"candidate": decisions}, CONDITIONS, SCENARIOS, seeds=SEEDS, record=["sump.level_m"],
                        compute=my_quantities).table()


rows = evaluate({"methane_interlock": "local"})
print(len(rows), sorted({(r["conditions_label"], r["faults_label"]) for r in rows}))        # 8 executions, 4 settings
```

- An optimisation library calls `evaluate(decisions)` in its objective (section 2) and reduces the rows to the values
  it optimises.
- The Gymnasium environment runs the same sweep itself when it is given the same labelled conditions and fault
  scenarios, and passes the rows to your objective as `info["table"]`:
  `DesignEnv(objective, conditions=CONDITIONS, faults=SCENARIOS, run_seeds=SEEDS, record=["sump.level_m"],
  compute=my_quantities, action_form="flat")`. Nothing is simulated twice, and with `run_seeds` every candidate sees
  the same environments as under the other method.
- `workers=n` evaluates the executions of one candidate in parallel, including `compute`; for worker processes the
  function must be defined at the top level of a module.
- A fault scenario must use injection points that exist in every architecture a method can propose
  (`controller.methane_input_pct` does; `methane_link.message` does not exist with the shared link), otherwise that
  candidate is treated as invalid.
- What to keep for later analysis is the rows (labels, identifiers, every decision, metrics, your columns); any
  execution can be repeated exactly from its row.

## 6. Run-time control

DependBench has no step-by-step interface, by design: an execution runs from the start to the horizon on one deterministic
clock, and nothing outside it can pause it between steps. Run-time decision logic is connected from the inside
instead. A controller of your own is any object with a method `decide(observation)` that returns `True` (command ON),
`False` (command OFF) or `None` (no command); it is called at every decision instant of the supervisory controller
and sees what that controller sees: the readings last delivered to it and their ages, never the true state of the
plant.

```python
import dependbench as dbench


class MyController:
    def decide(self, observation):
        if observation.water_level_m is None or observation.methane_pct is None:
            return None
        return observation.water_level_m > 2.0 and observation.methane_pct < 0.8      # your logic


result = dbench.simulate(controller=MyController(), conditions={"horizon_s": 600.0}, seed=1)
print(result.provenance["controller"])
```

The interface is described in `src/dependbench/control.py` and in section 6 of
[RESEARCH_WORKFLOWS.md](RESEARCH_WORKFLOWS.md); `examples/09_custom_controller.py` is a complete example.

Learning a run-time policy is therefore done by the researcher's own loop around `dbench.simulate`: the policy is the
controller object, one execution is one episode, and the learning signal is computed by the researcher from the
returned `Result` (signals, events, metrics) with a reward of the researcher's own definition. DependBench contains no
such loop, no reward and no adaptation algorithm. `DesignEnv` (section 1) is not a substitute: it selects
architectures and does not control the pump.

## 7. Tests

`tests/test_integrations.py` runs each example with `--quick` in a separate process, checks that it ends normally and
prints what it is meant to show (phrases, not numbers), checks the one-line message when the library is absent, runs
one direct check per library, and executes the code blocks of this document. A test is skipped when its library is not
installed.
