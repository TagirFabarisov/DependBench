"""16 - pandas and NetworkX on the outcome of a small sweep.

    python examples/16_pandas_and_networkx.py [--quick] [--out DIR]

What this example shows: the table of a sweep becomes a ``pandas.DataFrame`` that is grouped by the sweep's labels
and described; the signals of one execution become a time-indexed DataFrame; both are written as CSV; the structure
of an architecture becomes a NetworkX graph, on which the components reachable from an injection point are listed
next to the components whose behaviour was observed to differ between the two executions of a matched pair.

What it does not show: a verdict or a causal analysis. Reachability is what the wiring makes possible; an observed
difference is an observation about two traces and is not proof of cause. The quantity described and the grouping
are choices of this example; DependBench defines no objective, no requirement and no dependability measure. The numbers are
illustrative.

Needs the optional packages pandas and NetworkX:
    pip install pandas networkx
"""
import argparse
import platform
import tempfile
from pathlib import Path

try:
    import networkx as nx
    import pandas as pd
except ImportError:
    print("This example needs the optional packages pandas and NetworkX: pip install pandas networkx")
    raise SystemExit(0)

from fiblock import Bias, ConstantTime, Deterministic, FaultInjector, PacketLoss

import dependbench as dbench

# ----------------------------------------------- defined in this file; replace it with your own (not part of DependBench)
MY_QUANTITY = "motor_energized_above_1pct_s"       # the metric this example chooses to describe
MY_GROUPS = ["architecture_label", "faults_label", "pair_role"]
# ---------------------------------------------------------------------------------------------------------------------
SIGNALS = ["sump.level_m", "methane.concentration_pct", "pump.energized", "controller.methane_input_pct"]
POINT = "methane_link.message"                     # the injection point looked at in the last part


def main(quick: bool = False, out=None):
    print(f"versions: pandas {pd.__version__}, networkx {nx.__version__}, Python {platform.python_version()}")
    horizon = 1200.0
    seeds = [1, 2] if quick else [1, 2, 3, 4]
    conditions = {"gassy": {"scenario": "high_methane", "horizon_s": horizon}}
    architectures = {"fail-safe on time-out": dbench.Architecture(),
                     "hold last reading": dbench.Architecture(methane_stale_policy="hold_last"),
                     "hold last reading, interlock": dbench.Architecture(methane_stale_policy="hold_last", methane_interlock="local")}
    window = dict(event=Deterministic(300.0), effect=ConstantTime(horizon))
    faults = {"readings lost": {POINT: FaultInjector(PacketLoss(1.0), name="readings lost", **window)},
              "sensor reads low": {"methane_sensor.reading_pct": FaultInjector(Bias(-1.0), name="reads low", **window)}}

    # ---- 1. a sweep of matched pairs, and its table as a DataFrame
    sweep = dbench.run_sweep(architectures, conditions, faults, seeds=seeds, pairs=True)
    frame = dbench.to_frame(sweep.table())                         # one row per execution
    print(f"\n1. {sweep}: {len(architectures)} architectures x {len(faults)} fault scenarios x {len(seeds)} seeds, each as a matched pair")
    print(f"   DataFrame of the sweep: {frame.shape[0]} rows x {frame.shape[1]} columns (labels, identity, architecture choices, metrics)")
    described = frame.groupby(MY_GROUPS)[MY_QUANTITY].describe()[["count", "mean", "min", "max"]]
    print(f"\n   {MY_QUANTITY} [s] grouped by {MY_GROUPS} (a description over {len(seeds)} seeds, not a verdict):")
    print("   " + described.to_string().replace("\n", "\n   "))

    # ---- 2. the signals of one execution as a time-indexed DataFrame
    row = frame[(frame["architecture_label"] == "hold last reading") & (frame["faults_label"] == "readings lost")
                & (frame["pair_role"] == "faulty")].iloc[0]
    architecture = architectures[row["architecture_label"]]
    # the sweep kept no signals (record="minimal"); the same arguments give the same execution again, now with signals
    nominal, faulty = dbench.simulate_pair(architecture, faults[row["faults_label"]], conditions["gassy"], seed=int(row["seed"]), record="all")
    signals = dbench.to_frame(dbench.aligned(faulty, SIGNALS, status=True), index="time_s")
    signals.index = pd.to_timedelta(signals.index, unit="s")
    print(f"\n2. one execution of the sweep run again with its signals: same run identifier {faulty.run_id == row['run_id']} ({faulty.run_id})")
    print(f"   time-indexed DataFrame: {signals.shape[0]} rows x {signals.shape[1]} columns; mean over the 5 minutes ending at each time, for three of them:")
    print("   " + signals[SIGNALS[:3]].groupby(signals.index.ceil("5min")).mean().round(3).to_string().replace("\n", "\n   "))

    # ---- 3. CSV files
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(out) if out else Path(tmp)
        files = [dbench.write_csv(sweep.table(), folder / "sweep_executions.csv")]         # without pandas
        signals.to_csv(folder / "one_execution_signals.csv")                              # with pandas
        files.append(folder / "one_execution_signals.csv")
        back = pd.read_csv(files[0])
        print(f"\n3. CSV files written: {[f.name for f in files]}; sweep_executions.csv read back with pandas: {back.shape[0]} rows x {back.shape[1]} columns")

    # ---- 4. the structure as a NetworkX graph: reachable from an injection point, next to what was observed to differ
    graph = dbench.to_networkx(dbench.graph(architecture))
    point = next(p for p in dbench.injection_points(architecture) if p.id == POINT)
    connections = nx.single_source_shortest_path_length(graph, point.source)           # directed connections from the point's source
    comparison = dbench.compare(nominal, faulty)
    observed = comparison.by_node()                            # components with at least one recorded signal that differs
    compared = {node: sum(d.node == node for d in comparison.signals.values()) for node in graph.nodes}
    side_by_side = pd.DataFrame({"reachable from the point": [node in connections for node in graph.nodes],
                                 "connections": [connections.get(node) for node in graph.nodes],
                                 "signals compared": [compared[node] for node in graph.nodes],
                                 "difference observed": [node in observed for node in graph.nodes],
                                 "first difference [s]": [observed.get(node, {}).get("first_time_s") for node in graph.nodes]},
                                index=pd.Index(list(graph.nodes), name="component")).sort_values("connections", kind="stable")
    print(f"\n4. NetworkX graph of the architecture: {graph.number_of_nodes()} components, {graph.number_of_edges()} directed connections")
    print(f"   injection point {point.id} ({point.source} -> {point.destination}); matched pair {nominal.run_id} / {faulty.run_id}")
    print("   " + side_by_side.to_string(na_rep="-", formatters={"connections": lambda v: "-" if pd.isna(v) else str(int(v))}).replace("\n", "\n   "))
    reach, seen = set(connections), set(observed)
    print(f"   reachable and observed to differ: {sorted(reach & seen)}")
    print(f"   reachable, no difference observed in the recorded signals: {sorted(reach - seen)}")
    print(f"   (a component with no recorded signal of its own, here {sorted(n for n in graph.nodes if not compared[n])}, cannot show a difference)")
    print(f"   not reachable, difference observed: {sorted(seen - reach)}")
    print("   Reachability is structural possibility: what the wiring allows. An observed difference is an observation about")
    print("   two traces: it is not proof of cause, and it does not say by which path a difference arrived.")

    print("\nThe sweep returned what happened in each execution; the numbers are illustrative and no architecture is judged here.")
    print(f"The quantity described ({MY_QUANTITY}) and the grouping are defined in this file; replace them with your own. "
          "DependBench defines no objective, requirement or dependability measure.")
    return frame, signals, graph, side_by_side


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="fewer seeds, for tests")
    p.add_argument("--out", default=None, help="folder for the CSV files (default: a temporary folder, removed afterwards)")
    a = p.parse_args()
    main(a.quick, a.out)
