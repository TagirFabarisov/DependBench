"""12 - Pictures of executions and of the architecture (optional; needs matplotlib).

One fault is injected with an ordinary FIBlock object, the matched pair is run with ``dbench.simulate_pair``, and the
pictures of ``dependbench.viz`` are written as PNG files: one execution, the pair, the schematic of the architecture as
built at two times, the timeline of the comparison, one signal over several seeds, and a small sweep. The pictures
show what was recorded and where two executions differ; none of them states a cause, a verdict or a measure of dependability.

    python examples/12_plots_and_schematic.py [--quick] [--out DIR]
"""
import argparse
import sys
import tempfile
from pathlib import Path

from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

import dependbench as dbench


def main(quick: bool = False, out=None):
    try:
        import matplotlib
        matplotlib.use("Agg")                                 # write files; no window is opened
        from dependbench import viz
    except ImportError as e:
        print(f"This example needs the optional package matplotlib ({e}).\nInstall it with: pip install matplotlib")
        return []
    folder = Path(out) if out else Path(tempfile.mkdtemp(prefix="dependbench_pictures_"))
    folder.mkdir(parents=True, exist_ok=True)

    horizon = 3600.0 if quick else 7200.0
    onset, duration = 2400.0, 600.0
    architecture = dbench.Architecture(methane_interlock="local", methane_stale_policy="hold_last")
    conditions = dbench.Conditions(scenario="high_methane", horizon_s=horizon)
    # the controller receives no methane readings for ten minutes
    faults = {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(onset), ConstantTime(duration), name="loss")}
    nominal, faulty = dbench.simulate_pair(architecture, faults, conditions, seed=23, record="all")
    comparison = dbench.compare(nominal, faulty)

    written = []

    def save(figure, name, look_at):
        path = folder / name
        figure.savefig(path, dpi=110 if quick else 150)
        written.append(path)
        print(f"{name:28s} {look_at}")

    print(f"pictures are written to {folder}\n")
    save(viz.plot_execution(faulty, panels=["faults", "physical", "controller", "switching", "age_methane", "messages"]),
         "01_one_execution.png", "the execution with the fault: the shaded window is the time the fault was active")
    save(viz.plot_pair(nominal, faulty, comparison, panels=["faults", "water", "methane", "controller", "switching", "discharge"],
                       t_start=onset - 900.0, t_end=min(horizon, onset + 2700.0)),
         "02_matched_pair.png", "grey = fault-free, blue = with the fault; dark bars mark where the two differ")
    save(viz.draw_schematic(architecture, number_points=True),
         "03_architecture.png", "the architecture as built, with its injection points numbered")
    save(viz.draw_schematic(comparison=comparison, fault="loss", time_s=onset - 200.0, result=faulty),
         "04_schematic_before.png", "before the fault is active: no component differs")
    save(viz.draw_schematic(comparison=comparison, fault="loss", time_s=onset + 200.0, result=faulty),
         "05_schematic_during.png", "200 s into the fault: which components differ, which are only reachable")
    save(viz.plot_timeline(comparison),
         "06_timeline.png", "fault active, values directly modified, first observed difference per component")

    seeds = range(1, 4) if quick else range(1, 9)
    pairs = [dbench.simulate_pair(architecture, faults, conditions, seed=s, record=["sump.level_m"]) for s in seeds]
    save(viz.plot_across_seeds({"fault-free": [n for n, _ in pairs], "with the fault": [f for _, f in pairs]}, "sump.level_m", reference="fault-free"),
         "07_across_seeds.png", f"the water level over {len(pairs)} seeds: every execution, the median and the range, without and with the fault")

    sweep = dbench.run_sweep(architectures=dbench.architecture_grid(methane_stale_policy=["fail_safe_on_timeout", "hold_last"], methane_interlock=["none", "local"]),
                         conditions=conditions, faults={"methane readings lost": faults}, seeds=list(seeds), pairs=True)
    save(viz.plot_sweep(sweep, "peak_water_level_m"),
         "08_sweep.png", f"{len(sweep)} executions of a sweep, one mark each; no line is a limit")

    status = viz.status_at(comparison, "loss", onset + 200.0)
    differing = [node for node, info in status["nodes"].items() if info["status"] == "differs"]
    print(f"\nat t = {onset + 200.0:.0f} s the recorded behaviour of {len(differing)} component(s) differs from the fault-free execution: {differing}")
    print("An observed difference is not an attribution of cause; what it means is for the user to decide.")
    return written


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="a shorter horizon and fewer seeds, for tests")
    p.add_argument("--out", default=None, help="folder for the PNG files (default: a new temporary folder)")
    args = p.parse_args()
    sys.exit(0 if main(args.quick, args.out) is not None else 1)
