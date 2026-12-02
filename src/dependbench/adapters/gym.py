"""A Gymnasium environment for *design selection*: one action chooses an architecture, one step runs its
prescribed finite experiment. It is an episodic design evaluator, not runtime control of the pump.

    from dependbench.adapters.gym import DesignEnv
    env = DesignEnv(objective=my_objective)          # my_objective(results, info) -> float, defined by you
    obs, info = env.reset(seed=0)
    obs, reward, terminated, truncated, info = env.step(env.action_space.sample())

The reward is whatever your ``objective`` returns; DependBench defines none. Requires ``pip install dependbench[gym]``.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from .. import api
from ..architecture import Architecture, design_space
from ..conditions import Conditions
from ..errors import InvalidArchitecture, MissingOptionalDependency, UnavailableInjectionPoint, UnsupportedFaultAtPoint
from ..sweep import _fault_scenarios, _labelled, run_sweep
from .dse import DesignEncoding

try:
    import gymnasium
    from gymnasium import spaces
except ImportError as e:        # pragma: no cover - exercised only without the optional package
    raise MissingOptionalDependency("dependbench.adapters.gym needs the optional package Gymnasium: pip install gymnasium "
                                    '(or install DependBench with the extra: pip install "/path/to/DependBench[gym]")') from e

OBSERVED_METRICS = ("water_removed_m3", "pump_electrical_energy_kwh", "motor_energized_s", "peak_water_level_m",
                    "time_above_flood_level_s", "peak_methane_pct", "methane_time_above_1pct_s", "motor_energized_above_1pct_s")


class DesignEnv(gymnasium.Env):
    """Episodic design evaluation.

    **Action**, in one of two forms (``action_form``):

    - ``"dict"`` (default; ``gymnasium.spaces.Dict``): one ``Discrete`` entry per categorical decision with more than
      one option and one ``Box(shape=(1,))`` entry per numerical decision that has a range;
    - ``"flat"`` (``gymnasium.spaces.Box`` over the unit cube, one coordinate per free decision, as in
      :class:`dependbench.adapters.dse.DesignEncoding`): the form accepted by reinforcement-learning libraries that
      support only flat action spaces.

    Decisions listed in ``fixed`` are pinned and absent from the action. ``decode_action`` / ``encode_architecture``
    convert both ways.

    **Invalid actions** (a combination that violates a constraint, e.g. ``methane_release_pct >=
    methane_inhibit_pct``): with ``invalid_action="penalty"`` (default) nothing is simulated, the reward is
    ``invalid_reward`` and ``info["invalid_action"]`` gives the reason, so that randomly sampled actions, as used
    by Gymnasium's own checker and by learning libraries, never stop the environment. With ``"raise"`` ``step``
    raises :class:`dependbench.InvalidArchitecture`. An action is never repaired.

    **Observation** (``Box``, float32, fixed length, no NaN), see :meth:`observation_schema`:
    ``has_design`` (0 before the first valid step), the encoding of the last valid architecture (categorical
    decisions as option index, numerical ones scaled to [0, 1] over their range), the mean over the step's
    executions of each metric in ``observed_metrics``, a 0/1 mask per metric, and the remaining share of the budget.
    The design, mask and budget entries have finite bounds. A metric entry is unbounded unless ``metric_bounds``
    gives ``{metric: (low, high)}``, in which case it is confined to that interval and the bound is declared.

    **Reward**: ``objective(results, info)`` supplied by the user.

    **Episode**: ``reset`` clears the history and starts a new stream of execution seeds from the reset seed
    (or uses ``run_seeds`` for every step). ``terminated`` is ``terminate_when(results, info)`` if given, else
    always False. ``truncated`` becomes True when ``budget`` steps have been taken.

    ``info`` carries the run identifiers, the :class:`dependbench.Result` objects, their summaries (metrics, fault
    evidence), the architecture and the number of executions. ``results_in_info=False`` leaves the result objects
    out (some learning libraries copy ``info`` at every step, which is costly when signals are recorded).

    **Several operating conditions and fault scenarios per step.** ``conditions`` may be one setting or a labelled
    mapping ``{label: conditions}``, and ``faults`` one scenario or ``{label: scenario}``, exactly as in
    :func:`dependbench.run_sweep`. One step then runs the selected architecture under every combination, on the same
    seeds (``pairs=True`` adds the fault-free execution on the same environment for every fault scenario), and
    ``compute`` / ``compute_pair`` apply functions of yours to each execution or pair where it runs (``workers``
    processes). ``info["table"]`` has one row per execution with its labels, metrics and computed columns, and the
    objective receives all results; nothing is simulated twice. The same call, ``dependbench.run_sweep({"candidate":
    decisions}, conditions, faults, seeds, ...)``, evaluates a candidate for any other search library, so one
    evaluation procedure can serve several methods.

    **A fault scenario that does not apply to the selected architecture** (``faults`` names an injection point the
    architecture does not have, e.g. a link of the other communication topology) is treated like an invalid action:
    nothing is simulated and ``info["invalid_action"]`` says why. A scenario meant for every architecture should
    use points that exist in all of them (see ``dependbench.injection_points``).
    """
    metadata = {"render_modes": []}

    def __init__(self, objective: Callable[[List[Any], Dict[str, Any]], float], conditions=None, faults=None,
                 executions_per_step: int = 1, budget: int = 20, fixed: Optional[Mapping[str, Any]] = None,
                 ranges: Optional[Mapping[str, Sequence[float]]] = None, profile: Optional[str] = None,
                 run_seeds: Optional[Sequence[int]] = None, invalid_action: str = "penalty", invalid_reward: float = 0.0,
                 terminate_when: Optional[Callable[[List[Any], Dict[str, Any]], bool]] = None,
                 observed_metrics: Sequence[str] = OBSERVED_METRICS, record="minimal", action_form: str = "dict",
                 metric_bounds: Optional[Mapping[str, Sequence[float]]] = None, results_in_info: bool = True,
                 pairs: bool = False, compute=None, compute_pair=None, workers: int = 1):
        super().__init__()
        if not callable(objective):
            raise TypeError("objective must be a callable (results, info) -> float; DependBench defines no reward")
        if invalid_action not in ("raise", "penalty"):
            raise ValueError("invalid_action must be 'raise' or 'penalty'")
        if action_form not in ("dict", "flat"):
            raise ValueError("action_form must be 'dict' or 'flat'")
        self.action_form = action_form
        self.results_in_info = bool(results_in_info)
        self.metric_bounds = {k: (float(v[0]), float(v[1])) for k, v in dict(metric_bounds or {}).items()}
        self.objective, self.terminate_when = objective, terminate_when
        # one setting, or several: ``conditions`` and ``faults`` may each be a labelled mapping (or a list) as in run_sweep
        labelled = _labelled(conditions, "c", api._conditions, Conditions())
        if profile is not None:
            labelled = [(label, c.replace(profile=profile) if c.profile != profile else c) for label, c in labelled]
        if len({c.profile for _, c in labelled}) != 1:
            raise ValueError("all conditions of one environment must use the same model profile")
        self._conditions = dict(labelled)
        self.conditions = labelled[0][1]                           # the profile and the design space are read from it
        self._scenarios = dict(_fault_scenarios(faults))
        self.pairs, self.compute, self.compute_pair, self.workers = bool(pairs), compute, compute_pair, int(workers)
        self.faults, self.record = faults, record
        self.executions_per_step, self.budget = int(executions_per_step), int(budget)
        self.fixed = dict(fixed or {})
        self.run_seeds = None if run_seeds is None else [int(s) for s in run_seeds]
        self.invalid_action, self.invalid_reward = invalid_action, float(invalid_reward)
        self.observed_metrics = tuple(observed_metrics)
        self.space = design_space(self.conditions.profile, ranges)
        Architecture.from_dict(self.fixed)                         # the pinned decisions must be valid on their own
        self._categorical: List[Tuple[str, List[str]]] = []
        self._numerical: List[Tuple[str, float, float]] = []
        entries: Dict[str, Any] = {}
        for d in self.space["decisions"]:
            if d["name"] in self.fixed:
                continue
            if d["kind"] == "categorical" and len(d["options"]) > 1:
                self._categorical.append((d["name"], list(d["options"])))
                entries[d["name"]] = spaces.Discrete(len(d["options"]))
            elif d["kind"] == "numerical" and d["range"] is not None:
                lo, hi = float(d["range"][0]), float(d["range"][1])
                self._numerical.append((d["name"], lo, hi))
                entries[d["name"]] = spaces.Box(low=lo, high=hi, shape=(1,), dtype=np.float64)
        self.encoding = DesignEncoding(self.fixed, ranges, self.conditions.profile)
        if action_form == "flat":
            self.action_space = spaces.Box(low=0.0, high=1.0, shape=(len(self.encoding),), dtype=np.float32)
        else:
            self.action_space = spaces.Dict(entries)
        self._schema = (["has_design"] + [f"design.{n}" for n, _ in self._categorical] + [f"design.{n}" for n, _, _ in self._numerical]
                        + [f"metric.{m}" for m in self.observed_metrics] + [f"mask.{m}" for m in self.observed_metrics]
                        + ["budget_remaining"])
        low = [0.0] + [0.0] * (len(self._categorical) + len(self._numerical))
        high = [1.0] + [float(len(o) - 1) for _, o in self._categorical] + [1.0] * len(self._numerical)
        for m in self.observed_metrics:
            lo, hi = self.metric_bounds.get(m, (-np.inf, np.inf))
            low.append(lo)
            high.append(hi)
        low += [0.0] * len(self.observed_metrics) + [0.0]
        high += [1.0] * len(self.observed_metrics) + [1.0]
        self.observation_space = spaces.Box(low=np.array(low, dtype=np.float32), high=np.array(high, dtype=np.float32), dtype=np.float32)
        self._steps = 0
        self._executions = 0
        self._last: Optional[Tuple[Architecture, List[Any]]] = None
        self._seed_rng = np.random.default_rng(0)

    # --------------------------------------------------------------------- encoding
    def observation_schema(self) -> List[str]:
        """The name of every entry of the observation vector, in order."""
        return list(self._schema)

    def decode_action(self, action: Mapping[str, Any]) -> Architecture:
        """The architecture an action stands for. Raises :class:`dependbench.InvalidArchitecture` if it is not valid."""
        if self.action_form == "flat":
            arch = Architecture.from_dict(self.encoding.decode(np.asarray(action, dtype=float).reshape(-1)))
            arch.component_values(self.conditions.model_profile)
            return arch
        choices = dict(self.fixed)
        for name, options in self._categorical:
            i = int(np.asarray(action[name]).reshape(-1)[0])
            if not 0 <= i < len(options):
                raise InvalidArchitecture(f"action[{name!r}] = {i} is not an option index (0..{len(options) - 1})")
            choices[name] = options[i]
        for name, lo, hi in self._numerical:
            x = float(np.asarray(action[name]).reshape(-1)[0])
            if not lo <= x <= hi:
                raise InvalidArchitecture(f"action[{name!r}] = {x:g} is outside its range [{lo:g}, {hi:g}]")
            choices[name] = x
        arch = Architecture.from_dict(choices)
        arch.component_values(self.conditions.model_profile)
        return arch

    def encode_architecture(self, architecture: Architecture) -> Dict[str, Any]:
        """The action that selects ``architecture`` (which must agree with the pinned decisions)."""
        for name, value in self.fixed.items():
            if getattr(architecture, name) != value:
                raise InvalidArchitecture(f"{name}={getattr(architecture, name)!r} differs from the pinned value {value!r}")
        if self.action_form == "flat":
            return np.asarray(self.encoding.encode(architecture), dtype=np.float32)
        action: Dict[str, Any] = {}
        for name, options in self._categorical:
            action[name] = np.int64(options.index(getattr(architecture, name)))
        for name, lo, hi in self._numerical:
            x = float(getattr(architecture, name))
            if not lo <= x <= hi:
                raise InvalidArchitecture(f"{name}={x:g} is outside the range [{lo:g}, {hi:g}] of this environment")
            action[name] = np.array([x], dtype=np.float64)
        return action

    def _observation(self) -> np.ndarray:
        obs = np.zeros(len(self._schema), dtype=np.float32)
        k = 1
        if self._last is not None:
            arch, results = self._last
            obs[0] = 1.0
            for name, options in self._categorical:
                obs[k] = options.index(getattr(arch, name))
                k += 1
            for name, lo, hi in self._numerical:
                obs[k] = (getattr(arch, name) - lo) / (hi - lo)
                k += 1
            n = len(self.observed_metrics)
            for j, m in enumerate(self.observed_metrics):
                values = [r.metrics[m] for r in results if m in r.metrics]
                if values and np.all(np.isfinite(values)):
                    x = float(np.mean(values))
                    if m in self.metric_bounds:
                        x = min(self.metric_bounds[m][1], max(self.metric_bounds[m][0], x))
                    obs[k + j] = x
                    obs[k + n + j] = 1.0
        obs[-1] = max(0.0, 1.0 - self._steps / self.budget) if self.budget > 0 else 0.0
        return obs

    # ---------------------------------------------------------------------- episode
    def reset(self, *, seed: Optional[int] = None, options: Optional[dict] = None):
        super().reset(seed=seed)
        self._steps = 0
        self._executions = 0
        self._last = None
        self._seed_rng = np.random.default_rng(int(self.np_random.integers(0, 2**31 - 1)))
        return self._observation(), {"executions": 0, "total_executions": 0, "observation_schema": self.observation_schema()}

    def step(self, action):
        self._steps += 1
        truncated = self._steps >= self.budget
        try:
            arch = self.decode_action(action)
        except InvalidArchitecture as e:
            if self.invalid_action == "raise":
                self._steps -= 1
                raise
            info = {"invalid_action": str(e), "executions": 0, "total_executions": self._executions, "run_ids": [], "results": [],
                    "summaries": [], "architecture": None}
            return self._observation(), self.invalid_reward, False, truncated, info
        seeds = self.run_seeds if self.run_seeds is not None else [int(s) for s in self._seed_rng.integers(0, 2**31 - 1, size=self.executions_per_step)]
        try:
            sweep = run_sweep({"candidate": arch}, self._conditions, self._scenarios, seeds, self.record, self.workers, self.pairs,
                              compute=self.compute, compute_pair=self.compute_pair)
            results = sweep.results
        except (UnavailableInjectionPoint, UnsupportedFaultAtPoint) as e:
            # the fault scenario of this environment cannot be applied to the selected architecture (for example a fault
            # on a link that this architecture does not have): the combination cannot be executed, like an invalid action
            if self.invalid_action == "raise":
                self._steps -= 1
                raise
            info = {"invalid_action": f"the fault scenario does not apply to this architecture: {e}", "executions": 0,
                    "total_executions": self._executions, "run_ids": [], "results": [], "summaries": [], "architecture": arch.to_dict()}
            return self._observation(), self.invalid_reward, False, truncated, info
        self._executions += len(results)
        self._last = (arch, results)
        info = {"invalid_action": None, "executions": len(results), "total_executions": self._executions,
                "run_ids": [r.run_id for r in results], "seeds": list(seeds), "results": results if self.results_in_info else [],
                "table": sweep.table(),
                "summaries": [r.summary() for r in results], "architecture": arch.to_dict()}
        reward = float(self.objective(results, info))
        terminated = bool(self.terminate_when(results, info)) if self.terminate_when is not None else False
        return self._observation(), reward, terminated, truncated, info
