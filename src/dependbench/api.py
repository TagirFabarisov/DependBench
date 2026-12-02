"""The public simulation functions. There is one execution path: :func:`simulate`."""
from __future__ import annotations

import hashlib
import json
import math
import platform
import subprocess
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np

from . import version as _version
from .architecture import Architecture
from .build import System, export_graph, point_catalogue, signal_catalogue
from .conditions import Conditions, Exogenous, generate_exogenous
from .control import controller_name
from .core import RNG_SCHEMA
from .core import fault_seed as _derive_fault_seed
from .errors import (InvalidArchitecture, InvalidConditions, InvalidControllerLogic, InvalidFaultConfiguration, DependBenchError,
                     SimulationError)
from .faults import FIBLOCK_VERSION, FaultBinding, PointInfo, prepare_campaign
from .profiles import DEFAULT_PROFILE, get_profile
from .recording import Recorder, SignalInfo
from .result import RESULT_SCHEMA, Result, make_events, make_signals

RecordSpec = Union[str, Sequence[str]]


# ----------------------------------------------------------------------------------- provenance
@lru_cache(maxsize=1)
def source_state() -> Dict[str, Any]:
    """Commit and cleanliness of the source tree the package runs from (``None`` when it is not a git checkout)."""
    here = Path(__file__).resolve().parent
    try:
        sha = subprocess.run(["git", "-C", str(here), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
        if sha.returncode != 0:
            return {"source_sha": None, "dirty_state": None}
        top = subprocess.run(["git", "-C", str(here), "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=10).stdout.strip()
        if not str(here).startswith(top):
            return {"source_sha": None, "dirty_state": None}
        dirty = subprocess.run(["git", "-C", str(here), "status", "--porcelain", "--untracked-files=no"], capture_output=True, text=True, timeout=10)
        return {"source_sha": sha.stdout.strip(), "dirty_state": bool(dirty.stdout.strip())}
    except (OSError, subprocess.SubprocessError):
        return {"source_sha": None, "dirty_state": None}


def _seed(seed, name="seed") -> int:
    if isinstance(seed, bool) or not isinstance(seed, (int, np.integer)) or int(seed) < 0:
        raise InvalidConditions(f"{name} must be a non-negative integer, got {seed!r}")
    return int(seed)


def _architecture(architecture) -> Architecture:
    if architecture is None:
        return Architecture()
    if isinstance(architecture, Architecture):
        return architecture
    if isinstance(architecture, Mapping):
        return Architecture.from_dict(architecture)
    raise InvalidArchitecture(f"architecture must be a dependbench.Architecture or a mapping of choices, got {type(architecture).__name__}")


def _conditions(conditions) -> Conditions:
    if conditions is None:
        return Conditions()
    if isinstance(conditions, Conditions):
        return conditions
    if isinstance(conditions, Mapping):
        return Conditions.from_dict(conditions)
    raise InvalidConditions(f"conditions must be a dependbench.Conditions or a mapping of settings, got {type(conditions).__name__}")


def _controller(controller):
    """The decision logic for one execution: ``None`` (built-in), an object with ``decide``, or a class / zero-argument
    callable that makes one."""
    if controller is None:
        return None
    if not callable(getattr(controller, "decide", None)) or isinstance(controller, type):
        if not callable(controller):
            raise InvalidControllerLogic("controller must be None, an object with a decide(observation) method, or a class / "
                                         f"zero-argument callable that makes one; got {type(controller).__name__}")
        controller = controller()
        if not callable(getattr(controller, "decide", None)):
            raise InvalidControllerLogic(f"the object made by the controller factory has no decide(observation) method "
                                         f"({type(controller).__name__})")
    return controller


def _controller_record(logic) -> Dict[str, Any]:
    if logic is None:
        return {"logic": "built-in"}
    describe = getattr(logic, "describe", None)
    return {"logic": "user-supplied", "name": controller_name(logic), "description": describe() if callable(describe) else None}


def _run_id(arch: Architecture, cond: Conditions, seed: int, fseed: int, spec, controller=None) -> Tuple[str, str]:
    prof = cond.model_profile
    campaign = json.dumps(spec, sort_keys=True, default=str) if spec is not None else "none"
    campaign_digest = "f_" + hashlib.sha256(campaign.encode()).hexdigest()[:12] if spec is not None else None
    key = [_version.__version__, prof.id, prof.version, arch.canonical_json(), cond.canonical_json(), seed,
           fseed if spec is not None else None, campaign]
    if controller is not None:          # executions with the built-in controller keep the identifiers they always had
        key.append(json.dumps(_controller_record(controller), sort_keys=True, default=str))
    return "run_" + hashlib.sha256(json.dumps(key).encode()).hexdigest()[:16], campaign_digest


def _execute(arch: Architecture, cond: Conditions, seed: int, faults, record: RecordSpec, fseed: Optional[int],
             exo: Optional[Exogenous] = None, pair: Optional[Dict[str, Any]] = None, controller=None) -> Result:
    prof = cond.model_profile
    controller = _controller(controller)
    arch.component_values(prof)                                   # validate against the profile before anything runs
    fseed = _derive_fault_seed(seed) if fseed is None else _seed(fseed, "fault_seed")
    campaign, configured = prepare_campaign(faults, point_catalogue(arch, prof.id), fseed)
    if isinstance(record, str) and record not in ("minimal", "all"):
        raise InvalidConditions(f"record must be 'minimal', 'all' or a list of signal names, got {record!r}")
    recorder = Recorder(record)
    binding = FaultBinding(campaign, configured)
    if exo is None:
        exo = generate_exogenous(cond, seed)
    system = System(arch, cond, exo, recorder, binding, controller)
    try:
        system.run()
    except DependBenchError:
        raise
    except Exception as e:      # an error inside a component or inside a fault type
        raise SimulationError(f"execution failed at t = {system.sim.t:g} s (seed {seed}): {type(e).__name__}: {e}", seed=seed) from e
    metrics, units = system.metrics()
    fault_results = binding.results(system.dt, system.n_steps, recorder._reach)
    metrics["faults_configured"] = len(fault_results)
    metrics["faults_activated"] = sum(a.activated for a in fault_results.activations)
    metrics["faults_effective"] = sum(a.observed_effect for a in fault_results.activations)
    units.update({"faults_configured": "count", "faults_activated": "count", "faults_effective": "count"})
    for name, value in metrics.items():
        if isinstance(value, float) and not math.isfinite(value):
            raise SimulationError(f"metric {name} is not finite ({value!r}) (seed {seed})", seed=seed)
    run_id, campaign_digest = _run_id(arch, cond, seed, fseed, binding.spec, controller)
    architecture = dict(arch.to_dict(), components=system.values)
    conditions = dict(cond.to_dict(), exogenous_scenario_id=exo.exogenous_scenario_id, source_event_digest=exo.source_event_digest)
    times = {"physics_dt_s": system.dt, "horizon_s": cond.horizon_s, "n_steps": system.n_steps, "timing": "commit_then_sense",
             "grid": "sample k of a per-step signal carries the time (k + 1) * physics_dt_s",
             "injection_clock_period_s": system.dt, "injection_clock_first_tick_s": 0.0}
    provenance = dict(source_state(), dependbench_version=_version.__version__, fiblock_version=FIBLOCK_VERSION,
                      python_version=platform.python_version(), numpy_version=np.__version__, platform=platform.platform(),
                      architecture_id=arch.architecture_id,
                      model_profile={"id": prof.id, "version": prof.version, "equations_version": prof.equations_version,
                                     "provenance_status": prof.provenance_status},
                      conditions_digest=cond.conditions_digest, exogenous_scenario_id=exo.exogenous_scenario_id,
                      source_event_digest=exo.source_event_digest, seed=seed, fault_seed=fseed if campaign is not None else None,
                      campaign_spec_digest=campaign_digest, rng_schema=RNG_SCHEMA, recording_schema_version=RESULT_SCHEMA,
                      record=record if isinstance(record, str) else list(record), pair=pair, controller=_controller_record(controller),
                      note="illustrative benchmark parameters; finite simulation evidence, not validation or certification")
    return Result(run_id, architecture, conditions, times, recorder.registry, make_signals(recorder, system.n_steps),
                  make_events(recorder), fault_results, metrics, units, system.details(), provenance)


# ------------------------------------------------------------------------------------ public API
def simulate(architecture=None, conditions=None, faults=None, seed: int = 0, record: RecordSpec = "minimal",
             fault_seed: Optional[int] = None, controller=None) -> Result:
    """Run one execution of the mine-pump CPS and return its :class:`Result`.

    ``architecture``  an :class:`Architecture` (default: ``Architecture()``).
    ``conditions``    a :class:`Conditions` (default: ``Conditions()``: nominal scenario, illustrative profile, 7,200 s).
    ``faults``        ``None``, a ``fiblock.Campaign``, ``{injection point: FaultInjector or list of them}``, or FIBlock's
                      plain-data campaign specification (``Campaign.spec()``; also ``result.faults.campaign_spec``).
                      The objects are copied and re-seeded for this execution; yours are left untouched.
    ``seed``          a non-negative integer: the environmental realisation and all component noise.
    ``record``        ``"minimal"`` (metrics, fault evidence, infrequent events), ``"all"`` (every signal and
                      event), or a list of signal names.
    ``fault_seed``    root seed of the fault injector's random streams; derived from ``seed`` when omitted.
    ``controller``    ``None`` for the built-in supervisory controller, or your own decision logic: an object with
                      ``decide(observation)``, or a class / zero-argument callable that makes one (see
                      :mod:`dependbench.control`). An object is used as it is and its ``reset`` is called first.

    The result states what happened; nothing is evaluated."""
    return _execute(_architecture(architecture), _conditions(conditions), _seed(seed), faults, record, fault_seed,
                    controller=controller)


def simulate_pair(architecture=None, faults=None, conditions=None, seed: int = 0, record: RecordSpec = "minimal",
                  fault_seed: Optional[int] = None, controller=None) -> Tuple[Result, Result]:
    """Two executions that differ only by the fault configuration: ``(nominal, faulty)``.

    Both use the same architecture, conditions, seed and the *same exogenous scenario object* (initial state,
    water inflow, surges, methane release events). Endogenous quantities (water level, methane concentration,
    readings, motor state) are free to differ. The matching is recorded in ``provenance['pair']`` and can be
    checked on ``provenance['exogenous_scenario_id']`` and ``provenance['source_event_digest']``."""
    if faults is None:
        raise InvalidFaultConfiguration("simulate_pair needs a fault configuration for the second execution")
    arch, cond, seed = _architecture(architecture), _conditions(conditions), _seed(seed)
    exo = generate_exogenous(cond, seed)
    matched = {"matched_on": ["architecture", "conditions", "seed", "exogenous scenario (initial state, inflow, surges, methane releases)",
                              "component noise streams"], "varied": "fault configuration only"}
    nominal = _execute(arch, cond, seed, None, record, None, exo, dict(matched, role="nominal"), controller)
    faulty = _execute(arch, cond, seed, faults, record, fault_seed, exo, dict(matched, role="faulty", partner_run_id=nominal.run_id),
                      controller)
    return nominal, faulty


def _worker(job):
    arch, cond, seed, faults, record, controller = job
    return _execute(arch, cond, seed, faults, record, None, controller=controller)      # a failure is a SimulationError carrying the seed


def simulate_many(architecture=None, seeds: Sequence[int] = (), conditions=None, faults=None, workers: int = 1,
                  record: RecordSpec = "minimal", controller=None) -> List[Result]:
    """One execution per seed, returned in the order of ``seeds`` whatever ``workers`` is.

    With ``workers > 1`` the executions run in separate processes; each result is the same as with
    ``workers=1`` (compare ``Result.digest()``). A failing execution raises :class:`SimulationError` carrying
    its seed. On platforms that start worker processes afresh (macOS, Windows), call this from under
    ``if __name__ == "__main__":``."""
    arch, cond = _architecture(architecture), _conditions(conditions)
    seeds = [_seed(s) for s in seeds]
    if isinstance(workers, bool) or not isinstance(workers, (int, np.integer)) or workers < 1:
        raise InvalidConditions(f"workers must be a positive integer, got {workers!r}")
    jobs = [(arch, cond, s, faults, record, controller) for s in seeds]
    if workers == 1 or len(jobs) <= 1:
        return [_worker(j) for j in jobs]
    check_picklable(faults, controller)
    with ProcessPoolExecutor(max_workers=int(workers)) as pool:
        return list(pool.map(_worker, jobs, chunksize=max(1, len(jobs) // (4 * int(workers)))))


def check_picklable(faults, controller=None) -> None:
    """Worker processes receive the fault configuration and the controller by pickling; say so clearly if they cannot."""
    import pickle
    try:
        pickle.dumps(faults)
    except Exception as e:
        raise InvalidFaultConfiguration(f"this fault configuration cannot be sent to worker processes ({e}); use workers=1") from e
    try:
        pickle.dumps(controller)
    except Exception as e:
        raise InvalidControllerLogic(f"this controller cannot be sent to worker processes ({e}); define its class at the top "
                                     "level of a module, or use workers=1") from e


def injection_points(architecture=None, profile: str = DEFAULT_PROFILE) -> Tuple[PointInfo, ...]:
    """All injection points of the model in a stable order; ``active_in_architecture`` says which exist in
    ``architecture``. Read off the wiring of a built system."""
    get_profile(profile)
    return tuple(point_catalogue(_architecture(architecture), profile).values())


def signal_registry(architecture=None, profile: str = DEFAULT_PROFILE) -> Dict[str, SignalInfo]:
    """Name, unit, type, owner, sampling meaning and nature (physical / measured / ...) of every signal of an architecture."""
    get_profile(profile)
    return signal_catalogue(_architecture(architecture), profile)


def graph(architecture=None, profile: str = DEFAULT_PROFILE, conditions=None) -> Dict[str, Any]:
    """The structure of an architecture as plain data: nodes (with their parameters, decisions, signals and injection
    points) and typed directed edges (with the injection points lying on them and the signals that show what travels
    along them). ``conditions`` only affects the environment values listed under the nodes' parameters."""
    get_profile(profile)
    return export_graph(_architecture(architecture), profile, None if conditions is None else _conditions(conditions))


@dataclass(frozen=True)
class Experiment:
    """A complete description of a set of executions: what is built, under which conditions, with which faults,
    for which seeds, and what is kept. ``run()`` is :func:`simulate_many` on it."""
    architecture: Architecture = field(default_factory=Architecture)
    conditions: Conditions = field(default_factory=Conditions)
    faults: Any = None
    seeds: Tuple[int, ...] = (0,)
    record: Any = "minimal"
    controller: Any = None

    def run(self, workers: int = 1) -> List[Result]:
        return simulate_many(self.architecture, self.seeds, self.conditions, self.faults, workers, self.record, self.controller)
