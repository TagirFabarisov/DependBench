"""A Gymnasium environment for *design selection*: one action chooses an architecture, one step runs its
prescribed finite experiment. It is an episodic design evaluator, not runtime control of the pump.

    import gymnasium
    from riskcps.adapters.gym import DesignEnv
    env = DesignEnv(objective=lambda results, info: sum(r.metrics["water_removed_m3"] for r in results) / len(results))
    obs, info = env.reset(seed=0)
    obs, reward, terminated, truncated, info = env.step(env.action_space.sample())

The reward is whatever ``objective`` returns; RiskCPS supplies none. Requires ``pip install riskcps[gym]``.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from .. import api
from ..architecture import Architecture, design_space
from ..conditions import Conditions
from ..errors import InvalidArchitecture, MissingOptionalDependency
from ..profiles import DEFAULT_PROFILE

try:
    import gymnasium
    from gymnasium import spaces
except ImportError as e:        # pragma: no cover - exercised only without the optional package
    raise MissingOptionalDependency("riskcps.adapters.gym needs the optional package Gymnasium: pip install riskcps[gym]") from e

OBSERVED_METRICS = ("water_removed_m3", "pump_electrical_energy_kwh", "motor_energized_s", "peak_water_level_m",
                    "time_above_flood_level_s", "peak_methane_pct", "methane_time_above_1pct_s", "motor_energized_above_1pct_s")


def water_removed_objective(results, info) -> float:
    """An **illustrative** objective for runnable examples only: mean water removed per execution, in m3.
    It is not a dependability objective and not the reward of any earlier study."""
    return float(np.mean([r.metrics["water_removed_m3"] for r in results]))


class DesignEnv(gymnasium.Env):
    """Episodic design evaluation.

    **Action** (``gymnasium.spaces.Dict``): one ``Discrete`` entry per categorical decision with more than one
    option and one ``Box(shape=(1,))`` entry per numerical decision that has a range; decisions listed in
    ``fixed`` are pinned and absent from the action. ``decode_action`` / ``encode_architecture`` convert both ways.

    **Invalid actions** (a combination that violates a constraint, e.g. ``methane_release_pct >=
    methane_inhibit_pct``): with ``invalid_action="raise"`` (default) ``step`` raises
    :class:`riskcps.InvalidArchitecture`; with ``"penalty"`` nothing is simulated, the reward is
    ``invalid_reward`` and ``info["invalid_action"]`` gives the reason. An action is never repaired.

    **Observation** (``Box``, float32, fixed length, no NaN), see :meth:`observation_schema`:
    ``has_design`` (0 before the first valid step), the encoding of the last valid architecture (categorical
    decisions as option index, numerical ones scaled to [0, 1] over their range), the mean over the step's
    executions of each metric in ``observed_metrics``, a 0/1 mask per metric, and the remaining share of the budget.

    **Reward**: ``objective(results, info)`` supplied by the user.

    **Episode**: ``reset`` clears the history and starts a new stream of execution seeds from the reset seed
    (or uses ``run_seeds`` for every step). ``terminated`` is ``terminate_when(results, info)`` if given, else
    always False. ``truncated`` becomes True when ``budget`` steps have been taken.

    ``info`` carries the run identifiers, the :class:`riskcps.Result` objects, their summaries (metrics, fault
    evidence), the architecture and the number of executions.
    """
    metadata = {"render_modes": []}

    def __init__(self, objective: Callable[[List[Any], Dict[str, Any]], float], conditions=None, faults=None,
                 executions_per_step: int = 1, budget: int = 20, fixed: Optional[Mapping[str, Any]] = None,
                 ranges: Optional[Mapping[str, Sequence[float]]] = None, profile: Optional[str] = None,
                 run_seeds: Optional[Sequence[int]] = None, invalid_action: str = "raise", invalid_reward: float = 0.0,
                 terminate_when: Optional[Callable[[List[Any], Dict[str, Any]], bool]] = None,
                 observed_metrics: Sequence[str] = OBSERVED_METRICS, record="minimal"):
        super().__init__()
        if not callable(objective):
            raise TypeError("objective must be a callable (results, info) -> float; RiskCPS defines no reward")
        if invalid_action not in ("raise", "penalty"):
            raise ValueError("invalid_action must be 'raise' or 'penalty'")
        self.objective, self.terminate_when = objective, terminate_when
        self.conditions = conditions if isinstance(conditions, Conditions) else Conditions.from_dict(dict(conditions or {}))
        if profile is not None and profile != self.conditions.profile:
            self.conditions = self.conditions.replace(profile=profile)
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
        self.action_space = spaces.Dict(entries)
        self._schema = (["has_design"] + [f"design.{n}" for n, _ in self._categorical] + [f"design.{n}" for n, _, _ in self._numerical]
                        + [f"metric.{m}" for m in self.observed_metrics] + [f"mask.{m}" for m in self.observed_metrics]
                        + ["budget_remaining"])
        self.observation_space = spaces.Box(low=-np.inf, high=np.inf, shape=(len(self._schema),), dtype=np.float32)
        self._steps = 0
        self._executions = 0
        self._last: Optional[Tuple[Architecture, List[Any]]] = None
        self._seed_rng = np.random.default_rng(0)

    # --------------------------------------------------------------------- encoding
    def observation_schema(self) -> List[str]:
        """The name of every entry of the observation vector, in order."""
        return list(self._schema)

    def decode_action(self, action: Mapping[str, Any]) -> Architecture:
        """The architecture an action stands for. Raises :class:`riskcps.InvalidArchitecture` if it is not valid."""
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
                    obs[k + j] = float(np.mean(values))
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
        results = api.simulate_many(arch, seeds, self.conditions, self.faults, 1, self.record)
        self._executions += len(results)
        self._last = (arch, results)
        info = {"invalid_action": None, "executions": len(results), "total_executions": self._executions,
                "run_ids": [r.run_id for r in results], "seeds": list(seeds), "results": results,
                "summaries": [r.summary() for r in results], "architecture": arch.to_dict()}
        reward = float(self.objective(results, info))
        terminated = bool(self.terminate_when(results, info)) if self.terminate_when is not None else False
        return self._observation(), reward, terminated, truncated, info
