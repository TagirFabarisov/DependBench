"""Taking architectures from Python to the MATLAB/Simulink implementation of the exemplar (``simulink/``).

    from dependbench.adapters.simulink import export_transfer
    export_transfer("selected.json", {"A": arch_a, "B": arch_b}, conditions={"scenario": "high_methane"}, seeds=[1, 2, 3])

and in MATLAB, from the folder ``simulink/``::

    results = run_dependbench_transfer('selected.json');          % every architecture in every exported environment
    t = dependbench_transfer('selected.json');  t.architectures   % or only read them, to open and study the model

The file carries the architecture decisions (and component overrides), optionally the operating conditions with the
complete environment of each seed (initial state, inflow of every step, surges, methane releases) so that both
implementations run in identical environments, optionally a fault scenario of the kinds that mean the same in both
fault libraries (:mod:`dependbench.adapters.common_faults`), and optionally what the Python implementation obtained, for
reading the two side by side.

The two implementations are not numerically equivalent. Each draws its own sensor noise, so single executions can
differ markedly near a threshold; they agree closely when the sensors are made noise-free. Compare behaviour over
several realisations, not single traces (``docs/SIMULINK_PYTHON_CORRESPONDENCE.md``).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Union

from .. import api
from ..architecture import Architecture
from ..conditions import Conditions, generate_exogenous
from ..errors import InvalidConditions
from ..version import __version__, same_format
from .common_faults import faults_from_common

TRANSFER_SCHEMA = "dependbench-simulink-transfer-1"
RESULTS_SCHEMA = "dependbench-simulink-results-1"


def environment_for_simulink(conditions, seed: int) -> Dict[str, Any]:
    """The complete environment of one execution as plain data, in the form ``simulink/dependbench_load_exogenous.m`` reads."""
    cond = api._conditions(conditions)
    exo = generate_exogenous(cond, api._seed(seed))
    return {"source": "dependbench.generate_exogenous", "dependbench_version": __version__,
            "model_profile": {"id": cond.model_profile.id, "version": cond.model_profile.version},
            "conditions": cond.settings(), "seed": exo.seed, "dt": exo.dt, "n_steps": exo.n_steps,
            "initial_level_m": exo.initial_level_m, "initial_methane_pct": exo.initial_methane_pct,
            "inflow_m3_s": exo.inflow_m3_s.tolist(), "surge_m3": exo.surge_m3.tolist(), "surges": [list(s) for s in exo.surges],
            "releases": [{"event_id": e.event_id, "onset_s": e.onset_s, "duration_s": e.duration_s, "total_volume_m3": e.total_volume_m3}
                         for e in exo.releases],
            "ventilation_schedule": [list(v) for v in exo.ventilation_schedule], "exogenous_scenario_id": exo.exogenous_scenario_id}


def _conditions_for_matlab(cond: Conditions) -> Dict[str, Any]:
    s = cond.settings()
    out = {k: v for k, v in s.items() if k != "overrides" and v is not None}
    out["release_events"] = [list(e) for e in s.get("release_events") or []]
    out["ventilation_schedule"] = [list(e) for e in s.get("ventilation_schedule") or []]
    out["overrides"] = [[k, v] for k, v in sorted((s.get("overrides") or {}).items())]
    return out


def export_transfer(path, architectures: Union[Mapping[str, Any], Sequence[Any], Architecture], conditions=None,
                    seeds: Iterable[int] = (), faults: Optional[Mapping[str, Any]] = None, reference: bool = False) -> Path:
    """Write the file that ``simulink/run_dependbench_transfer.m`` and ``simulink/dependbench_transfer.m`` read.

    ``architectures``  ``{label: architecture}``, a list (labelled ``a0, a1, ...``) or one architecture; each an
                       :class:`dependbench.Architecture` or a mapping of decisions.
    ``conditions``     the operating conditions under which they are to be run (default: none in the file; the
                       MATLAB side then uses its own defaults).
    ``seeds``          for each seed the complete environment is written, so that Simulink runs exactly the environment
                       Python generates for that seed. Needs ``conditions`` (or uses the nominal ones).
    ``faults``         a common fault scenario (``{"schema": "dependbench-common-faults-1", "faults": [...]}``), or None.
    ``reference``      also run each architecture in Python on each seed (with the fault scenario, if any) and store
                       the metrics, to be read beside the Simulink results. These are ordinary executions.

    Returns the path. Nothing but this file is written."""
    if isinstance(architectures, Architecture) or (isinstance(architectures, Mapping) and architectures and
                                                   all(k in Architecture.__dataclass_fields__ for k in architectures)):
        items = [("a0", api._architecture(architectures))]
    elif isinstance(architectures, Mapping):
        items = [(str(k), api._architecture(v)) for k, v in architectures.items()]
    else:
        items = [(f"a{i}", api._architecture(a)) for i, a in enumerate(architectures)]
    if not items:
        raise InvalidConditions("export_transfer needs at least one architecture")
    seeds = [api._seed(s) for s in seeds]
    cond = api._conditions(conditions) if (conditions is not None or seeds) else None
    if faults is not None:
        faults_from_common(faults)                                   # refuse here what the MATLAB side could not read
    entries = []
    for label, arch in items:
        choices = arch.choices()
        overrides = choices.pop("overrides", {}) or {}
        entries.append({"label": label, "architecture_id": arch.architecture_id, "decisions": choices,
                        "overrides": [[k, v] for k, v in sorted(overrides.items())]})
    data: Dict[str, Any] = {"schema": TRANSFER_SCHEMA, "dependbench_version": __version__,
                            "model_profile": None if cond is None else {"id": cond.model_profile.id, "version": cond.model_profile.version},
                            "architectures": entries, "conditions": None if cond is None else _conditions_for_matlab(cond),
                            "environments": [environment_for_simulink(cond, s) for s in seeds], "faults": faults, "reference": []}
    if reference:
        if not seeds:
            raise InvalidConditions("reference=True needs seeds: the reference is one Python execution per architecture and seed")
        for label, arch in items:
            for seed in seeds:
                scenario = faults_from_common(faults) if faults is not None else None
                r = api.simulate(arch, cond, scenario, seed=seed)
                data["reference"].append({"label": label, "architecture_id": arch.architecture_id, "seed": seed, "run_id": r.run_id,
                                          "metrics": dict(r.metrics), "faults": r.faults.summary()})
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return path


def load_simulink_results(path) -> List[Dict[str, Any]]:
    """The rows written by ``run_dependbench_transfer(file, 'out', results_file)``: one per architecture and seed, with the
    label, the seed, whether a fault scenario was applied, and the Simulink metrics under Python's metric names."""
    data = json.loads(Path(path).read_text())
    if not same_format(data.get("schema"), RESULTS_SCHEMA):    # also files written under the former name
        raise InvalidConditions(f"{path} is not a results file of run_dependbench_transfer (schema {RESULTS_SCHEMA!r})")
    rows = data["rows"]
    return [rows] if isinstance(rows, Mapping) else list(rows)
