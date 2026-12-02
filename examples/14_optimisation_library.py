"""14 - An optimisation / design-space-exploration library (Optuna) connected through the plain-data interface.

    python examples/14_optimisation_library.py [--quick]

What this example shows: the free decisions of the design space are declared to Optuna from
``DesignEncoding.variables``; a combination that violates a constraint of the design space is rejected *before*
anything is executed; every accepted candidate is evaluated with ``dependbench.adapters.dse.evaluate`` on a few seeds;
and the same connection serves a study with one objective and a study with two.

What it does not show: a result about the designs. The number of trials is tiny and the numbers are illustrative;
no conclusion is drawn about which architecture is better. The objectives are defined in this file; DependBench
defines none. Replace them with your own.

Needs the optional package Optuna:
    pip install optuna
"""
import argparse
import platform

try:
    import optuna
except ImportError:
    print("This example needs the optional package Optuna: pip install optuna")
    raise SystemExit(0)

from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

from dependbench.adapters.dse import DesignEncoding, evaluate

HORIZON_S = 1200.0
CONDITIONS = {"scenario": "high_methane", "horizon_s": HORIZON_S}
# The architectures are evaluated while the methane readings stop reaching the controller from 300 s on. The fault is
# placed at a point that exists in every architecture of the design space (methane_link.message, for instance, is
# absent when comm_topology="shared", and evaluating such an architecture with it raises UnavailableInjectionPoint).
FAULTS = {"controller.methane_input_pct": FaultInjector(PacketLoss(1.0), Deterministic(300.0), ConstantTime(HORIZON_S), name="readings lost")}


# ----------------------------------------------- defined in this file; replace it with your own (not part of DependBench)
WEIGHT_M_PER_S = 0.01           # this example's choice: how one second at >= 1 % methane with the motor energized is weighed against 1 m of water


def my_two_quantities(observation):
    """ILLUSTRATIVE quantities of this example only, each a mean over the executions of one candidate:
    the peak water level [m] and the time the motor was energized at or above 1 % methane [s]."""
    runs = observation.runs
    level = sum(run["metrics"]["peak_water_level_m"] for run in runs) / len(runs)
    exposed = sum(run["metrics"]["motor_energized_above_1pct_s"] for run in runs) / len(runs)
    return level, exposed


def my_single_objective(observation) -> float:
    """ILLUSTRATIVE objective of this example only (to be minimised): the two quantities above in one weighted sum."""
    level, exposed = my_two_quantities(observation)
    return level + WEIGHT_M_PER_S * exposed
# ---------------------------------------------------------------------------------------------------------------------


def suggest_decisions(trial, encoding: DesignEncoding) -> dict:
    """Declare the free decisions to Optuna, one by one, from the list DependBench provides. A decision that applies only
    under a condition (the interlock's sensor exists only with an interlock) is asked for only when it applies."""
    decisions = {}
    for v in encoding.variables:
        chosen = dict(encoding.fixed, **decisions)
        condition = v["applicable_when"] or {}
        if any(chosen[name] != value for name, value in condition.items() if name in chosen):
            continue                                                  # not applicable here: the default is kept
        if v["kind"] == "categorical":
            decisions[v["name"]] = trial.suggest_categorical(v["name"], v["options"])
        else:
            decisions[v["name"]] = trial.suggest_float(v["name"], v["low"], v["high"])
    return decisions


def make_objective(encoding: DesignEncoding, seeds, values_of):
    """The function Optuna calls for every trial; ``values_of(observation)`` is one of the user's definitions above."""
    def objective(trial):
        decisions = suggest_decisions(trial, encoding)
        problems = encoding.violations(decisions)              # checked before anything is executed
        if problems:
            trial.set_user_attr("rejected", problems[0])
            raise optuna.TrialPruned()                         # Optuna's way of abandoning a trial without a value
        observation = evaluate(dict(encoding.fixed, **decisions), CONDITIONS, seeds, FAULTS)
        trial.set_user_attr("architecture_id", observation.design["architecture_id"])
        trial.set_user_attr("run_ids", [run["run_id"] for run in observation.runs])
        return values_of(observation)
    return objective


def describe(trial) -> str:
    shown = ("methane_interlock", "pump", "methane_stale_policy", "water_high_m", "methane_inhibit_pct")
    return ", ".join(f"{k}={trial.params[k]:.3g}" if isinstance(trial.params[k], float) else f"{k}={trial.params[k]}" for k in shown if k in trial.params)


def report_rejected(study) -> None:
    pruned = [t for t in study.trials if t.state == optuna.trial.TrialState.PRUNED]
    complete = [t for t in study.trials if t.state == optuna.trial.TrialState.COMPLETE]
    print(f"  trials: {len(study.trials)}; evaluated: {len(complete)} ({sum(len(t.user_attrs['run_ids']) for t in complete)} executions); "
          f"rejected before any execution: {len(pruned)}")
    for t in pruned:
        print(f"    trial {t.number} rejected: {t.user_attrs['rejected'][:100]}")


def main(quick: bool = False):
    print(f"versions: optuna {optuna.__version__}, Python {platform.python_version()}")
    optuna.logging.set_verbosity(optuna.logging.WARNING)       # keep Optuna's own progress messages out of the output
    encoding = DesignEncoding()                                # every free decision; pin some with DesignEncoding(fixed={...})
    kinds = [v["kind"] for v in encoding.variables]
    print(f"decisions declared to Optuna: {len(encoding)} ({kinds.count('categorical')} categorical, {kinds.count('numerical')} numerical); "
          f"constraints of the design space: {encoding.constraints}")
    seeds = [1, 2] if quick else [1, 2, 3]
    trials = 5 if quick else 14                                # deliberately tiny
    # one deliberately inconsistent candidate (release threshold above the inhibit threshold) is put first in each
    # study, to show that it is rejected before any execution; Optuna chooses its remaining decisions
    inconsistent = {"methane_release_pct": 0.74, "methane_inhibit_pct": 0.62}

    # ---- a study with one objective
    study = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=0))
    study.enqueue_trial(inconsistent)
    study.optimize(make_objective(encoding, seeds, my_single_objective), n_trials=trials)
    print("\nstudy with one objective (my_single_objective, minimised):")
    report_rejected(study)
    best = study.best_trial
    print(f"  lowest value among these trials: {best.value:.3f} (trial {best.number}, architecture {best.user_attrs['architecture_id']})")
    print(f"    decisions  : {describe(best)}, ... ({len(best.params)} decisions suggested in this trial)")
    print(f"    run ids    : {best.user_attrs['run_ids']}")

    # ---- a study with two objectives: the same connection, another number of returned values
    study2 = optuna.create_study(directions=["minimize", "minimize"], sampler=optuna.samplers.NSGAIISampler(seed=0))
    study2.enqueue_trial(inconsistent)
    study2.optimize(make_objective(encoding, seeds, my_two_quantities), n_trials=trials)
    print("\nstudy with two objectives (peak water level [m], motor energized at >= 1 % methane [s]; both minimised):")
    report_rejected(study2)
    print(f"  trials not dominated by another of these trials (Optuna's best_trials): {len(study2.best_trials)}")
    for t in study2.best_trials:
        print(f"    trial {t.number:2d}: {t.values[0]:.3f} m, {t.values[1]:6.1f} s | {describe(t)} | run ids {t.user_attrs['run_ids']}")

    print("\nWith this number of trials the values above say nothing about which architecture is better; they show that the")
    print("connection works. The run identifiers lead back to the executions behind every value.")
    print("Both objectives (my_single_objective, my_two_quantities) are defined in this file; replace them with your own. DependBench defines none.")
    return study, study2


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="a handful of trials, for tests")
    main(p.parse_args().quick)
