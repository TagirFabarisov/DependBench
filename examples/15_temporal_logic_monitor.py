"""15 - A signal-temporal-logic monitoring library (RTAMT) evaluating a requirement written in this example.

    python examples/15_temporal_logic_monitor.py [--quick]

What this example shows: the signals of an execution are put on one time grid with ``dbench.aligned`` and handed to an
established monitoring library, which returns the robustness of a requirement (a signed margin: positive when the
requirement holds on that trace, negative when it does not) for a fault-free execution and for an execution with a
fault on the same environment.

What it does not show: a verdict about the system. The requirement, its threshold, its time bound and the reading
of its robustness are defined in this file; DependBench defines no requirement. Replace them with your own. The numbers
describe the listed executions only and are illustrative.

Needs the optional package RTAMT:
    pip install rtamt
"""
import argparse
import platform

try:
    import rtamt
except ImportError:
    print("This example needs the optional package RTAMT: pip install rtamt")
    raise SystemExit(0)

from importlib.metadata import version

import numpy as np
from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

import dependbench as dbench

# ----------------------------------------------- defined in this file; replace it with your own (not part of DependBench)
METHANE_LIMIT_PCT = 1.0         # this example's choice of threshold
RESPONSE_S = 5                  # this example's choice of time bound, in seconds
# "Whenever the methane concentration is at or above METHANE_LIMIT_PCT, the motor is not energized at some instant
#  within the next RESPONSE_S seconds."  The motor state is a Boolean, coded 0 / 1 by dbench.aligned, so "not energized"
#  is written as "energized <= 0.5".
MY_REQUIREMENT = f"always((methane >= {METHANE_LIMIT_PCT}) implies (eventually[0:{RESPONSE_S}s](energized <= 0.5)))"
# Reading of the robustness of this formula: it is the smallest value, over the whole trace, of
#     max( METHANE_LIMIT_PCT - methane ,  0.5 - energized at the most favourable instant of the next RESPONSE_S seconds ).
# Positive: the requirement holds on this trace. Negative: it does not. Its size mixes "% methane" with the 0 / 1
# coding of the motor state (the second term is either +0.5 or -0.5); that scale is a consequence of this example's
# coding, not a physical margin.
# ---------------------------------------------------------------------------------------------------------------------

# The signals asked from DependBench, and how each one is recorded (result.registry[name].sampling):
#   methane.concentration_pct     per step ("step_end"): the concentration at the end of each physics step;
#   pump.energized                per step ("step_interval"): whether the motor was energized during that step;
#   controller.methane_input_pct  event-sampled: one value each time a methane reading reaches the controller, at
#                                 irregular instants that differ between executions.
# dbench.aligned puts all three on the per-step grid dt, 2 dt, ..., horizon. Row k then holds: the concentration at the
# time (k + 1) dt, the motor state during the step that ends at that time, and, for the event-sampled signal, the
# value last recorded at or before that time (a held value). With status=True the held value comes with three
# companion columns: .has_value (False before the first reading exists; the value is then NaN), .new (a reading
# arrived within this grid interval) and .age_s (how old the held reading is).
# The requirement above uses the two per-step signals only. A requirement on an event-sampled signal must first
# decide what a held value and a missing value (NaN) mean for it; a monitor cannot take NaN as a number.
SIGNALS = ["methane.concentration_pct", "pump.energized", "controller.methane_input_pct"]


def make_monitor(physics_dt_s: float):
    """The monitor of the example's requirement, for traces sampled every ``physics_dt_s`` seconds."""
    spec = rtamt.StlDiscreteTimeSpecification()
    spec.name = "requirement of example 15"
    spec.declare_var("methane", "float")
    spec.declare_var("energized", "float")
    spec.declare_var("out", "float")
    spec.set_sampling_period(int(round(physics_dt_s * 1000)), "ms", 0.1)
    spec.spec = "out = " + MY_REQUIREMENT
    spec.parse()
    return spec


def robustness(spec, result) -> float:
    """Robustness of the requirement over the whole execution (its value at the first instant of the trace)."""
    columns = dbench.aligned(result, ["methane.concentration_pct", "pump.energized"])       # per-step grid, Booleans as 0 / 1
    trace = {"time": columns["time_s"].tolist(), "methane": columns["methane.concentration_pct"].tolist(),
             "energized": columns["pump.energized"].tolist()}
    return float(spec.evaluate(trace)[0][1])


def describe_alignment(result) -> None:
    columns = dbench.aligned(result, SIGNALS, status=True)
    n = len(columns["time_s"])
    print(f"signals of the execution with the fault on the per-step grid ({n} times, every {result.times['physics_dt_s']:g} s):")
    for name in SIGNALS:
        own = len(result.signal(name)[0])
        sampling = result.registry[name].sampling
        if sampling == "event":
            has, new, age = columns[name + ".has_value"], columns[name + ".new"], columns[name + ".age_s"]
            print(f"  {name:30s} event-sampled: {own} samples at their own instants, held on the grid; a new sample at {int(new.sum())} grid times, "
                  f"no value yet at {int((~has).sum())}, oldest held value {np.nanmax(age):.0f} s old")
        else:
            print(f"  {name:30s} per step ({sampling}): {own} samples, one per grid time")


def main(quick: bool = False):
    print(f"versions: rtamt {version('rtamt')}, Python {platform.python_version()}")
    horizon = 1200.0 if quick else 1800.0
    seeds = [1] if quick else [1, 2, 3]
    conditions = dbench.Conditions(scenario="high_methane", horizon_s=horizon)
    architecture = dbench.Architecture(methane_stale_policy="hold_last")
    # the fault: no methane reading reaches the controller from 300 s to the end of the execution
    faults = {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(300.0), ConstantTime(horizon), name="readings lost")}
    spec = make_monitor(conditions.physics_dt_s)
    print(f"requirement of this example, in signal temporal logic: {MY_REQUIREMENT}")
    print(f"  (threshold {METHANE_LIMIT_PCT} % and time bound {RESPONSE_S} s are choices of this example)\n")

    rows = []
    for seed in seeds:
        nominal, faulty = dbench.simulate_pair(architecture, faults, conditions, seed=seed, record=SIGNALS)
        if seed == seeds[0]:
            describe_alignment(faulty)
            print("\nrobustness of the requirement (positive: holds on this trace; negative: does not), same environment per seed:")
            print(f"  {'seed':>4s} {'fault-free execution':>22s} {'execution with the fault':>26s}   run identifiers")
        rows.append((seed, robustness(spec, nominal), robustness(spec, faulty)))
        print(f"  {seed:4d} {rows[-1][1]:22.3f} {rows[-1][2]:26.3f}   {nominal.run_id}, {faulty.run_id}")

    print("\nThe robustness values describe these executions only (illustrative parameters, a short horizon).")
    print("The requirement, its threshold and time bound, and the reading of its robustness are defined in this file; "
          "replace them with your own. DependBench defines none.")
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="one seed and a short horizon, for tests")
    main(p.parse_args().quick)
