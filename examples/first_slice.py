"""First runnable slice: nominal execution, then injected faults whose errors
propagate sensor -> communication -> controller -> actuator -> physical state.

Writes everything into one timestamped folder (default: test_runs/first_slice_<UTC>/):
analysis/REPORT.md and analysis/figures/ for reading, machine/ for data.

    python examples/first_slice.py [--seed 1] [--hours 2] [--out DIR]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "FIBlock-Py", "src"))

from fiblock import Campaign, ConstantTime, Deterministic, FaultInjector, Gain, PacketLoss, StuckAt  # noqa: E402

from riskcps import StationConfig, run_station  # noqa: E402


def campaigns(cfg, seed, nominal_trace):
    """Three fault campaigns, placed where they bite: the methane fault covers a real excursion."""
    t_high = next((t for t, m in nominal_trace.series("methane", "concentration") if m > cfg.methane_critical and t > 600), 1800.0)
    on_start, t_on = None, 600.0                       # start of the first interval with the pump running >= 400 s
    for t, q in nominal_trace.series("pump", "outflow"):
        if q > 0 and on_start is None:
            on_start = t
        elif q <= 0 and on_start is not None:
            if t - on_start >= 400.0:
                t_on = on_start
                break
            on_start = None
    return {
        "methane_sensor_stuck_low": Campaign({"methane_sensor.reading": FaultInjector(
            StuckAt(0.2), Deterministic(t_high - 300.0), ConstantTime(900.0), name="methane_stuck_low")}, seed=seed),
        "water_sensor_stuck_low": Campaign({"water_sensor.reading": FaultInjector(
            StuckAt(0.5), Deterministic(600.0), ConstantTime(5400.0), name="water_stuck_low")}, seed=seed),
        "command_link_loss": Campaign({"link.controller->pump": FaultInjector(
            PacketLoss(1.0), Deterministic(t_on + 30.0), ConstantTime(600.0), name="command_loss")}, seed=seed),
        "command_dropped_to_zero": Campaign({"controller.command": FaultInjector(
            PacketLoss(1.0, substitute=0), Deterministic(t_on + 30.0), ConstantTime(600.0), name="command_zero")}, seed=seed),
        "pump_seized": Campaign({"pump.capacity": FaultInjector(
            Gain(0.0), Deterministic(1000.0), ConstantTime(3000.0), name="pump_seized")}, seed=seed),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--hours", type=float, default=2.0)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = args.out or os.path.join(os.path.dirname(__file__), "..", "test_runs", f"first_slice_{stamp}")
    fig_dir, machine = os.path.join(out, "analysis", "figures"), os.path.join(out, "machine")
    os.makedirs(fig_dir, exist_ok=True)
    os.makedirs(machine, exist_ok=True)

    cfg = StationConfig()
    until = args.hours * 3600.0
    runs = {}
    sim, trace, verdicts = run_station(cfg, args.seed, until)
    runs["nominal"] = (sim, trace, verdicts, None)
    for name, camp in campaigns(cfg, args.seed, trace).items():
        runs[name] = run_station(cfg, args.seed, until, injector=camp) + (camp,)

    # ---- machine outputs
    summary = {}
    for name, (sim, trace, verdicts, camp) in runs.items():
        trace.to_csv(os.path.join(machine, f"trace_{name}.csv"))
        summary[name] = {"verdicts": [v.to_dict() for v in verdicts],
                         "energy_kWh": sim.components["pump"].energy,
                         "pump_running_s": sim.components["pump"].running_time,
                         "fault_log": [r.to_dict() for r in camp.log] if camp else [],
                         "campaign": camp.spec() if camp else None}
    with open(os.path.join(machine, "summary.json"), "w") as f:
        json.dump({"seed": args.seed, "hours": args.hours, "config": {k: (v.parameters() if hasattr(v, "parameters") else v)
                   for k, v in vars(cfg).items()}, "runs": summary}, f, indent=1, default=str)

    # ---- figure
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    names = list(runs)
    fig, axes = plt.subplots(len(names), 1, figsize=(11, 2.6 * len(names)), sharex=True)
    for ax, name in zip(axes, names):
        sim, trace, verdicts, camp = runs[name]
        t, h = zip(*trace.series("sump", "level"))
        _, m = zip(*trace.series("methane", "concentration"))
        on = trace.series("pump", "outflow")
        ax.plot([x / 60 for x in t], h, color="tab:blue", lw=1, label="water level [m]")
        ax.plot([x / 60 for x in t], m, color="tab:red", lw=1, label="methane [%]")
        ax.fill_between([x / 60 for x, _ in on], 0, [0.25 if q > 0 else 0 for _, q in on], color="tab:green", alpha=0.5, label="pump on", step="post")
        ax.axhline(cfg.flood_level, color="tab:blue", ls=":", lw=0.8)
        ax.axhline(cfg.methane_critical, color="tab:red", ls=":", lw=0.8)
        if camp:
            for r in camp.log.faults():
                if r.kind == "activation":
                    ax.axvline(r.time / 60, color="k", ls="--", lw=0.8)
                    ax.text(r.time / 60, ax.get_ylim()[1] * 0.92, f" {r.injector}", fontsize=7)
                else:
                    ax.axvline(r.time / 60, color="k", ls="--", lw=0.8)
        ax.set_ylabel(name, fontsize=8)
        ax.set_ylim(0, max(cfg.flood_level + 0.5, max(h) + 0.2, max(m) + 0.2))
        ax.grid(alpha=0.3)
    axes[0].legend(loc="upper right", fontsize=7, ncol=3)
    axes[-1].set_xlabel("time [min]")
    fig.suptitle(f"RiskCPS first slice, seed {args.seed}: nominal run and five injected faults", fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(fig_dir, "first_slice.png"), dpi=130)

    # ---- report
    lines = [f"# RiskCPS first slice, seed {args.seed}, {args.hours:g} h\n",
             "One pump station: sump and methane zone (physical), water and methane sensors (sensing), "
             "links (communication), supervisory controller with methane inhibition (control), pump (actuation). "
             "Nominal run first, then one fault per run, injected through FIBlock at a named injection point. "
             "Properties are evaluated on the true physical state at the physics step.\n",
             "![](figures/first_slice.png)\n", "## Verdicts\n",
             "| run | fault | methane safety | flood protection | pump reactivity | fail-safe shutdown | non-stuck | pump energy [kWh] |", "|---|---|---|---|---|---|---|---|"]
    for name, (sim, trace, verdicts, camp) in runs.items():
        fault = "-" if not camp else "; ".join(f"{i.name}: {type(i.fault).__name__}({i.fault.value}) on {i.point} at t={i.event.time:g}s for {i.effect.value:g}s" for i in camp.injectors)
        cells = []
        for v in verdicts:
            cells.append("ok" + (f" (margin {v.margin:+.2f})" if v.margin is not None else "") if v.satisfied
                         else f"**violated** from t={v.first_violation:.0f}s" + (f", {v.violation_duration:.0f}s" if v.violation_duration else "") + (f", margin {v.margin:+.2f}" if v.margin is not None else ""))
        lines.append(f"| {name} | {fault} | " + " | ".join(cells) + f" | {sim.components['pump'].energy:.2f} |")
    lines += ["", "Controller states visited per run: " + "; ".join(
        f"{name}: " + ", ".join(sorted(set(v for _, v in trace.series("controller", "state")))) for name, (sim, trace, _, _) in runs.items()), "",
              "## Propagation chains\n",
              "For each fault, the first record of every component that carries the fault's tag, in time order: "
              "the path the error took from the injection point to the physical state.\n"]
    for name, (sim, trace, verdicts, camp) in runs.items():
        if not camp:
            continue
        lines.append(f"### {name}\n")
        for inj in camp.injectors:
            chain = trace.first_tagged(inj.name)
            lines.append(f"Fault `{inj.name}` injected at `{inj.point}`:\n")
            lines.append("| t [s] | component | record | value |"); lines.append("|---|---|---|---|")
            for comp, r in chain.items():
                lines.append(f"| {r.t:.1f} | {comp} | {r.variable} | {r.value if not isinstance(r.value, float) else round(r.value, 3)} |")
            lines.append("")
    lines += ["## Files\n", "- `machine/trace_<run>.csv`: every recorded value with its time, component, domain and fault tags",
              "- `machine/summary.json`: configuration, verdicts, pump energy, fault logs and campaign specs",
              "- `analysis/figures/first_slice.png`: water level, methane and pump activity per run, fault windows dashed\n",
              "Caveat: the physical parameters are illustrative values chosen for this slice, not calibrated to a real mine."]
    with open(os.path.join(out, "analysis", "REPORT.md"), "w") as f:
        f.write("\n".join(lines))
    with open(os.path.join(out, "README.md"), "w") as f:
        f.write(f"First-slice run of {stamp}, seed {args.seed}. Read analysis/REPORT.md; data in machine/. Produced by examples/first_slice.py.\n")
    print("wrote", os.path.abspath(out))
    for name, (sim, trace, verdicts, camp) in runs.items():
        print(f"{name:26s} " + " | ".join(str(v) for v in verdicts))


if __name__ == "__main__":
    main()
