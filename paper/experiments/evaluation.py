"""The one architecture-evaluation procedure of the paper's experiments.

evaluate(decisions, ...) runs one architecture under every operating condition, every fault scenario and every seed of
a panel, computes the temporal properties where each execution runs (in the worker processes), stores one compact
file per architecture, and returns the scalar objective with its parts. Optuna, the Gymnasium environment for
Stable-Baselines3, the re-evaluation and the controlled comparisons all call this function and nothing else.

Resumption: an architecture whose file exists for the same panel is not simulated again. A campaign that was
interrupted is continued by running the same command again.
"""
import gzip
import hashlib
import json
import os
import platform
import subprocess
import time
from pathlib import Path

import numpy as np

import dependbench as dbench
from fiblock import Bias, ConstantTime, Deterministic, FailureRate, FaultInjector, Gain, MeanTimeToRepair, PacketLoss, StuckAt
from dependbench.adapters.dse import DesignEncoding

import monitors

PAPER = Path(__file__).resolve().parents[1]
ENCODING = DesignEncoding()
FAULT_TYPES = {"PacketLoss": PacketLoss, "Gain": Gain, "Bias": Bias, "StuckAt": StuckAt}
EVENTS = {"FailureRate": FailureRate}
EFFECTS = {"MeanTimeToRepair": MeanTimeToRepair}
METRICS = ["time_above_flood_level_s", "peak_water_level_m", "motor_energized_above_1pct_s", "pump_electrical_energy_kwh",
           "water_removed_m3", "motor_energized_s", "motor_energization_changes", "methane_time_above_1pct_s", "peak_methane_pct",
           "water_incoming_m3", "pump_discharging_s", "controller_transitions", "messages_sent", "messages_delivered",
           "messages_dropped", "faults_configured", "faults_activated", "faults_effective"]
IDENT = ["conditions_label", "faults_label", "seed", "run_id", "exogenous_scenario_id", "status", "faults"]


def load_config(smoke=False):
    cfg = json.loads((PAPER / "configs" / "campaign.json").read_text())
    cfg["smoke_run"] = bool(smoke)
    if smoke:
        s = cfg["smoke"]
        cfg["conditions"] = s["conditions"]
        cfg["exploration"]["seeds"]["count"] = s["exploration_seeds"]
        cfg["exploration"]["budget_per_method"] = s["budget_per_method"]
        cfg["exploration"]["ppo"].update(n_steps=s["ppo_n_steps"], batch_size=s["ppo_batch_size"])
        cfg["reevaluation"]["seeds"]["count"] = s["reevaluation_seeds"]
    return cfg


def data_dir(cfg, name):
    d = PAPER / "data" / ("smoke" if cfg["smoke_run"] else "") / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def seeds_of(spec):
    return list(range(spec["first"], spec["first"] + spec["count"]))


# ------------------------------------------------------------------------------------------- architectures
def canonical(decisions):
    """The 16 decisions in the order of the design space, with a decision that does not apply to the architecture
    (the interlock's sensor, policy and threshold when there is no interlock) set to its default, so that one
    architecture has one description and one identifier."""
    out = {}
    for v in ENCODING.variables:
        name = v["name"]
        value = decisions.get(name, v["default"])
        if not ENCODING.applicable(name, {**decisions, **out}):
            value = v["default"]
        out[name] = float(value) if v["kind"] == "numerical" else str(value)
    return out


def architecture(decisions, cfg):
    return dbench.Architecture(**canonical(decisions), **cfg["design_space"]["fixed"])


def fault_scenarios(arch, cfg, only=None):
    """The fault scenarios as native FIBlock injectors, with the injection point resolved from the architecture.
    A point that the architecture does not have is an error, never a silently skipped fault."""
    points = {p.id for p in dbench.injection_points(arch) if p.active_in_architecture}
    w = cfg["fault_window"]
    scenarios = {}
    for label, spec in cfg["fault_scenarios"].items():
        if only is not None and label not in only:
            continue
        injectors = {}
        for i, f in enumerate(spec["faults"]):
            point = f["point"] if isinstance(f["point"], str) else f["point"][arch.comm_topology]
            if point not in points:
                raise ValueError(f"fault scenario {label}: the architecture has no injection point {point!r}")
            if point in injectors:
                raise ValueError(f"fault scenario {label}: two faults at {point!r}")
            # every fault gets event and effect objects of its own; by default the deterministic window of the campaign
            event = EVENTS[f["event"]["kind"]](f["event"]["value"]) if "event" in f else Deterministic(f.get("start_s", w["start_s"]))
            effect = EFFECTS[f["effect"]["kind"]](f["effect"]["value"]) if "effect" in f else ConstantTime(f.get("duration_s", w["duration_s"]))
            injectors[point] = FaultInjector(FAULT_TYPES[f["type"]](f["value"]), event, effect, name=f"{label}_{i}" if len(spec["faults"]) > 1 else label)
        scenarios[label] = injectors or None
    return scenarios


# ----------------------------------------------------------------------- computed in the worker processes
def quantities(result):
    """Applied to every execution where it runs: the four temporal properties and the fault evidence."""
    started = time.perf_counter()
    h, c, u = (result.signal(s)[1].astype(float) for s in monitors.SIGNALS)
    out = monitors.evaluate(h, c, u, dt=result.times["physics_dt_s"])
    out["monitor_s"] = time.perf_counter() - started
    horizon = result.times["horizon_s"]      # a fault still active at the end has no end time: its interval is closed at the horizon
    intervals = {a.name: [[i[0], horizon if i[1] is None else i[1]] for i in a.intervals] for a in result.faults.activations}
    evidence = [{**{k: f.get(k) for k in ("name", "point", "fault_type", "activated", "effective", "scheduled_s", "activated_s", "deactivated_s",
                                          "first_modified_s", "modified_count")}, "intervals": intervals.get(f.get("name"))}
                for f in result.faults.summary()]
    out["fault_evidence"] = json.dumps(evidence)
    out["fault_active_s"] = float(sum(b - a for ivs in intervals.values() for a, b in ivs))
    out["fault_activations"] = int(sum(len(ivs) for ivs in intervals.values()))
    return out


# ------------------------------------------------------------------------------------------------ objective
def objective_parts(table, cfg):
    """z_m, z_f, z_e averaged over the panel, and J. ``table`` maps a column to its list of values."""
    T = cfg["horizon_s"]
    z_m = np.asarray(table["motor_energized_above_1pct_s"], float) / T
    z_f = np.asarray(table["time_above_flood_level_s"], float) / T
    z_e = np.asarray(table["pump_electrical_energy_kwh"], float) / (cfg["objective"]["p_max_kw"] * T / 3600.0)
    w = cfg["objective"]["weights"]
    parts = {"z_m": float(z_m.mean()), "z_f": float(z_f.mean()), "z_e": float(z_e.mean())}
    parts["J"] = w["z_m"] * parts["z_m"] + w["z_f"] * parts["z_f"] + w["z_e"] * parts["z_e"]
    return parts


def summarise(table, cfg):
    s = objective_parts(table, cfg)
    n = len(table["seed"])
    s.update(executions=n,
             mean_hazardous_energization_s=float(np.mean(table["motor_energized_above_1pct_s"])),
             mean_flooding_s=float(np.mean(table["time_above_flood_level_s"])),
             mean_energy_kwh=float(np.mean(table["pump_electrical_energy_kwh"])),
             executions_with_hazardous_energization=int(np.count_nonzero(np.asarray(table["motor_energized_above_1pct_s"]) > 0)),
             executions_with_flooding=int(np.count_nonzero(np.asarray(table["time_above_flood_level_s"]) > 0)))
    for p in ("p1", "p2", "p3", "p4"):
        s[f"{p}_satisfied"] = int(np.count_nonzero(table[f"{p}_sat"]))
        s[f"{p}_verdicts_disagree"] = int(np.count_nonzero(np.asarray(table[f"{p}_sat"]) != np.asarray(table[f"{p}_sat_direct"])))
    return s


# ------------------------------------------------------------------------------------------------ provenance
def provenance():
    import importlib.metadata as md
    versions = {name: md.version(name) for name in ("dependbench", "fiblock", "numpy", "rtamt", "optuna", "gymnasium", "stable_baselines3", "torch")}
    def git(*args):
        try:
            return subprocess.run(["git", *args], cwd=PAPER.parent, capture_output=True, text=True, timeout=20).stdout.strip()
        except Exception:
            return None
    code = hashlib.sha256()
    for f in sorted((PAPER / "experiments").glob("*.py")) + [PAPER / "configs" / "campaign.json"]:
        code.update(f.read_bytes())
    return {"python": platform.python_version(), "platform": platform.platform(), "machine": platform.machine(), "cpu_count": os.cpu_count(),
            "versions": versions, "source_commit": git("rev-parse", "HEAD"),
            "package_source_unchanged_since_commit": git("status", "--porcelain", "--", "src") == "",
            "paper_code_sha256": code.hexdigest()}


# ------------------------------------------------------------------------------------------------ evaluation
def panel_key(cfg, seeds, scenario_labels):
    spec = {"conditions": cfg["conditions"], "horizon_s": cfg["horizon_s"], "seeds": list(seeds), "window": cfg["fault_window"],
            "scenarios": {k: cfg["fault_scenarios"][k] for k in scenario_labels}, "fixed": cfg["design_space"]["fixed"],
            "formulas": monitors.FORMULAS}
    return hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]


def read_store(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


def evaluate(decisions, cfg, seeds, store, workers=1, by="", scenario_labels=None):
    """Evaluate one architecture on the panel conditions x fault scenarios x seeds.

    Returns {"valid", "violations", "architecture_id", "decisions", "source" ("simulated" | "store" | "not simulated"),
    "summary" {J, z_m, z_f, z_e, ...}, "seconds"}. An invalid proposal is not simulated."""
    started = time.perf_counter()
    decisions = canonical(decisions)
    violations = ENCODING.violations(decisions)
    if violations:
        return {"valid": False, "violations": violations, "architecture_id": None, "decisions": decisions, "source": "not simulated",
                "summary": {"J": cfg["objective"]["invalid_proposal_value"]}, "seconds": 0.0}
    arch = architecture(decisions, cfg)
    labels = list(scenario_labels or cfg["fault_scenarios"])
    key = panel_key(cfg, seeds, labels)
    path = Path(store) / f"{arch.architecture_id}.json.gz"
    if path.exists():
        stored = read_store(path)
        if stored["panel_key"] == key:
            return {"valid": True, "violations": [], "architecture_id": arch.architecture_id, "decisions": decisions, "source": "store",
                    "summary": summarise(stored["table"], cfg), "seconds": time.perf_counter() - started}
    conditions = {name: {"scenario": name, "horizon_s": cfg["horizon_s"]} for name in cfg["conditions"]}
    sweep = dbench.run_sweep({"x": arch}, conditions, fault_scenarios(arch, cfg, labels), seeds=seeds, record=monitors.SIGNALS, workers=workers,
                         compute=quantities, on_error="raise")
    rows = sweep.table()
    if any(r["status"] != "done" for r in rows):
        raise RuntimeError(f"{arch.architecture_id}: executions did not finish: {[r['error'] for r in rows if r['status'] != 'done'][:3]}")
    columns = IDENT + METRICS + [k for k in rows[0] if k.startswith(("p1_", "p2_", "p3_", "p4_"))] + ["monitor_s", "fault_evidence", "fault_active_s", "fault_activations"]
    table = {c: [r[c] for r in rows] for c in columns}
    seconds = time.perf_counter() - started
    record = {"schema": "dependbench-paper-evaluation-1", "architecture_id": arch.architecture_id, "decisions": decisions,
              "fixed": cfg["design_space"]["fixed"], "panel_key": key, "conditions": cfg["conditions"], "fault_scenarios": labels,
              "seeds": {"first": seeds[0], "count": len(seeds)}, "horizon_s": cfg["horizon_s"], "evaluated_by": by,
              "evaluated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "workers": workers, "seconds": seconds, "provenance": provenance(), "table": table}
    tmp = path.with_suffix(f".tmp{os.getpid()}")
    with gzip.open(tmp, "wt") as f:
        json.dump(record, f)
    os.replace(tmp, path)
    return {"valid": True, "violations": [], "architecture_id": arch.architecture_id, "decisions": decisions, "source": "simulated",
            "summary": summarise(table, cfg), "seconds": seconds}
