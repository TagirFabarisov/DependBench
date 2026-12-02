"""The figures of the paper from stored data and tables (vector PDF). Simulates nothing.

    python paper/analysis/build_tables.py && python paper/figures/scripts/make_figures.py

Conventions used in every figure: architectures A1..A5 keep one colour each; circles = no local methane interlock,
squares = with interlock; fault scenarios F0..F4 always in this order; error bars are 95 % intervals.
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PAPER = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PAPER / "experiments"))
OUT = PAPER / "figures" / "generated"
OUT.mkdir(parents=True, exist_ok=True)
COLOURS = {"A1": "#4d4d4d", "A2": "#0072b2", "A3": "#d55e00", "A4": "#009e73", "A5": "#cc79a7"}
FAULTS = ["F0", "F1", "F2", "F3", "F4"]
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42, "legend.frameon": False,
                     "axes.grid": True, "grid.alpha": 0.25, "grid.linewidth": 0.5, "savefig.bbox": "tight"})


def save(fig, name):
    fig.savefig(OUT / f"{name}.pdf")
    plt.close(fig)
    print("wrote", OUT / f"{name}.pdf")


def exploration():
    a = pd.read_csv(PAPER / "data" / "exploration" / "architectures.csv")
    sel = json.loads((PAPER / "data" / "reevaluation" / "selection.json").read_text())["selected"]
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.9))
    for ax, (x, xl) in zip(axes, (("mean_hazardous_energization_s", "mean hazardous motor energization [s]"), ("mean_energy_kwh", "mean electrical energy [kWh]"))):
        for value, marker, label in (("none", "o", "no interlock"), ("local", "s", "local methane interlock")):
            g = a[a.methane_interlock == value]
            ax.scatter(g[x], g["mean_flooding_s"], s=9, marker=marker, facecolors="none", edgecolors="#9a9a9a", linewidths=0.6, label=f"{label} ({len(g)})")
        for e in sel:
            ex = e["exploration"]
            ax.scatter(ex[x], ex["mean_flooding_s"], s=42, marker="s" if e["decisions"]["methane_interlock"] == "local" else "o",
                       color=COLOURS[e["label"]], edgecolors="black", linewidths=0.6, zorder=5, label=e["label"])
        ax.set_xlabel(xl)
        ax.set_yscale("symlog", linthresh=10)
        if x == "mean_hazardous_energization_s":
            ax.set_xscale("symlog", linthresh=0.1)
    axes[0].set_ylabel("mean flooding duration [s]")
    axes[1].legend(fontsize=6.5, loc="center left", bbox_to_anchor=(1.02, 0.5))
    fig.suptitle(f"{len(a)} explored architectures, each on 4 conditions x 5 fault scenarios x 16 seeds", fontsize=8)
    save(fig, "exploration_scatter")

    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    src = PAPER / "data" / "exploration" / "first_run_logs"
    for method, colour in (("optuna", "#0072b2"), ("ppo", "#d55e00")):
        lines = [json.loads(x) for x in (src / f"{method}_proposals.jsonl").read_text().splitlines()]
        j = np.array([x["J"] if x["valid"] else np.nan for x in lines])
        n = np.arange(1, len(j) + 1)
        ax.plot(n, j, ".", ms=2.5, color=colour, alpha=0.45)
        ax.plot(n, np.fmin.accumulate(np.where(np.isnan(j), np.inf, j)), "-", lw=1.2, color=colour,
                label=f"{'Optuna (TPE)' if method == 'optuna' else 'Stable-Baselines3 (PPO)'}: lowest so far")
        invalid = [i + 1 for i, x in enumerate(lines) if not x["valid"]]
        if invalid:
            ax.plot(invalid, np.full(len(invalid), 0.6), "|", ms=4, color=colour, label=f"invalid proposals ({len(invalid)}, not simulated)")
    ax.set_yscale("log")
    ax.set_xlabel("proposal")
    ax.set_ylabel("objective J")
    ax.legend(fontsize=6)
    save(fig, "search_trajectories")


def variability():
    ex = pd.read_csv(PAPER / "data" / "reevaluation" / "executions.csv.gz")
    ex = ex[ex.label.notna() & (ex.label != "")]
    labels = sorted(ex.label.unique())
    fig, axes = plt.subplots(2, len(FAULTS), figsize=(7.2, 3.7), sharey="row")
    fig.subplots_adjust(hspace=0.62, wspace=0.12)
    for row, (col, name) in enumerate((("time_above_flood_level_s", "flooding duration [s]"), ("motor_energized_above_1pct_s", "hazardous energization [s]"))):
        for k, fault in enumerate(FAULTS):
            ax = axes[row, k]
            for lab in labels:
                v = np.sort(ex[(ex.label == lab) & (ex.faults_label == fault)][col].to_numpy())
                ax.step(v, 1.0 - np.arange(len(v)) / len(v), where="post", lw=1.0, color=COLOURS[lab], label=lab)
            ax.set_xscale("symlog", linthresh=10 if row == 0 else 1)
            ax.set_yscale("log")
            ax.set_ylim(8e-4, 1.2)
            if row == 0:
                ax.set_title(fault, fontsize=8)
            if k == 2:
                ax.set_xlabel(name)
        axes[row, 0].set_ylabel("proportion of executions\nwith at least this much")
    axes[0, -1].legend(fontsize=6, loc="center left", bbox_to_anchor=(1.02, 0.5))
    fig.suptitle("Re-evaluation: 1,024 executions per architecture and fault scenario (4 conditions x 256 seeds)", fontsize=8)
    save(fig, "variability_distributions")

    t = pd.read_csv(PAPER / "tables" / "reevaluation_by_scenario.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.5), sharey=True)
    for ax, key, title in zip(axes, ("hazardous_energization", "flooding"), ("hazardous motor energization", "flooding")):
        width = 0.8 / len(labels)
        for i, lab in enumerate(labels):
            k = np.array([t[(t.label == lab) & (t.fault_scenario == f)][f"executions_with_{key}"].sum() for f in FAULTS])
            n = np.array([t[(t.label == lab) & (t.fault_scenario == f)]["executions"].sum() for f in FAULTS])
            p = k / n
            z = 1.959964
            centre, half = (p + z * z / (2 * n)) / (1 + z * z / n), z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
            x = np.arange(len(FAULTS)) + (i - (len(labels) - 1) / 2) * width
            ax.bar(x, p, width, color=COLOURS[lab], label=lab, yerr=[np.clip(p - (centre - half), 0, None), np.clip(centre + half - p, 0, None)],
                   error_kw={"lw": 0.6, "capsize": 1.2})
        ax.set_xticks(range(len(FAULTS)), FAULTS)
        ax.set_title(f"executions with {title}", fontsize=8)
        ax.set_yscale("symlog", linthresh=0.01)
    axes[0].set_ylabel("proportion of executions")
    axes[1].legend(fontsize=6, ncol=5)
    save(fig, "event_frequencies")

    v = pd.read_csv(PAPER / "tables" / "exploration_vs_reevaluation.csv")
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.3))
    for ax, key, name in zip(axes, ("mean_hazardous_energization_s", "mean_flooding_s", "mean_energy_kwh"), ("hazardous energization [s]", "flooding [s]", "energy [kWh]")):
        for _, r in v.iterrows():
            ax.scatter(r[f"{key}_exploration"], r[f"{key}_reevaluation"], color=COLOURS[r.label], s=28, edgecolors="black", linewidths=0.5, label=r.label, zorder=3)
        lim = [0, max(v[f"{key}_exploration"].max(), v[f"{key}_reevaluation"].max()) * 1.08]
        ax.plot(lim, lim, "-", color="#bbbbbb", lw=0.8, zorder=1)
        ax.set_xlabel(f"exploration (16 seeds)\nmean {name}")
        ax.set_ylabel("re-evaluation (256 seeds)")
    axes[0].legend(fontsize=6)
    fig.tight_layout()
    save(fig, "exploration_vs_reevaluation")


def comparisons():
    path = PAPER / "tables" / "controlled_comparisons.csv"
    if not path.exists():
        print("controlled comparisons: no data yet")
        return
    t = pd.read_csv(path)
    groups = list(dict.fromkeys(t.group))
    fig, axes = plt.subplots(len(groups), 3, figsize=(7.2, 1.7 * len(groups)), squeeze=False)
    cols = (("motor_energized_above_1pct_s_mean", "hazardous energization [s]"), ("time_above_flood_level_s_mean", "flooding [s]"), ("pump_electrical_energy_kwh_mean", "energy [kWh]"))
    for r, group in enumerate(groups):
        g = t[t.group == group]
        variants, faults = list(dict.fromkeys(g.variant)), list(dict.fromkeys(g.fault_scenario))
        width = 0.8 / len(variants)
        for c, (col, name) in enumerate(cols):
            ax = axes[r, c]
            for i, v in enumerate(variants):
                y = [g[(g.variant == v) & (g.fault_scenario == f)][col].mean() for f in faults]
                ax.bar(np.arange(len(faults)) + (i - (len(variants) - 1) / 2) * width, y, width, label=v, color=plt.cm.viridis(i / max(1, len(variants) - 1)))
            ax.set_xticks(range(len(faults)), faults)
            if r == 0:
                ax.set_title(f"mean {name}", fontsize=8)
            if c == 0:
                ax.set_ylabel(group, fontsize=6.5)
        axes[r, 2].legend(fontsize=5, loc="center left", bbox_to_anchor=(1.0, 0.5))
    save(fig, "controlled_comparisons")


POSITION = {"water_environment": (0, 0), "sump": (1, 0), "water_sensor": (2, 0), "water_link": (3, 0), "sensor_link": (3, 0.8),
            "methane_source": (0, 1.6), "methane_zone": (1, 1.6), "methane_sensor": (2, 1.6), "methane_link": (3, 1.6), "ventilation": (0, 3.2),
            "supervisory_controller": (4, 0.8), "command_link": (4, -1.6), "pump_motor": (2.5, -1.6), "pump_hydraulics": (1, -1.6),
            "methane_interlock_sensor": (2, 3.2), "methane_interlock_gate": (5.0, 3.2)}
KIND_COLOUR = {"environment": "#e8e8e8", "physical": "#cfe3f3", "sensor": "#fde9c9", "link": "#e3d5ee", "control": "#d5ecd4", "actuator": "#f6d5d5",
               "protection": "#fff3a8", "ventilation": "#e8e8e8"}


def draw_graph(ax, graph, title, highlight=()):
    """One structure graph as exported by dependbench.graph(architecture); ``highlight`` names nodes to outline."""
    for e in graph["edges"]:
        (x0, y0), (x1, y1) = POSITION[e["source_id"]], POSITION[e["target_id"]]
        curved = e["source_id"] == "methane_interlock_gate"
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle="-|>", lw=0.7, color="#555555", shrinkA=11, shrinkB=11,
                                                                      connectionstyle="arc3,rad=-0.85" if curved else "arc3,rad=0"))
    for n in graph["nodes"]:
        x, y = POSITION[n["id"]]
        text = n["id"].replace("methane_interlock_", "interlock\n").replace("supervisory_", "").replace("_", "\n")
        if n.get("variant"):
            text += f"\n({n['variant']})"
        ax.text(x, y, text, ha="center", va="center", fontsize=4.6,
                bbox=dict(boxstyle="round,pad=0.25", fc=KIND_COLOUR.get(n["kind"], "white"), ec="#c0392b" if n["id"] in highlight else "#555555",
                          lw=1.4 if n["id"] in highlight else 0.5))
    ax.set_xlim(-0.6, 6.3)
    ax.set_ylim(-3.6, 4.0)
    ax.set_title(title, fontsize=7)
    ax.axis("off")


def matched():
    folder = PAPER / "data" / "matched_executions"
    if not (folder / "matched_executions.json").exists():
        print("matched executions: no data yet")
        return
    manifest = json.loads((folder / "matched_executions.json").read_text())
    start, duration = 2400.0, 1800.0
    for case, c in manifest["cases"].items():
        labels = c["architectures"]
        fig = plt.figure(figsize=(7.2, 6.2))
        grid = fig.add_gridspec(5, 2, height_ratios=[2.2, 1, 1, 0.7, 0.7], hspace=0.55, wspace=0.16)
        for k, label in enumerate(labels):
            e = c["executions"][label]
            graph = json.loads((folder / e["files"][2]).read_text())
            faulty, clean = np.load(folder / e["files"][1]), np.load(folder / e["files"][0])
            points = {f["point"].split(".")[0] for f in e["fault_evidence"]}
            comp_of = graph["component_nodes"] if isinstance(graph.get("component_nodes"), dict) else {}
            draw_graph(fig.add_subplot(grid[0, k]), graph, f"{label}\n{e['architecture_id']}", highlight={comp_of.get(p, p) for p in points})
            t = faulty["time_s"]
            win = (t >= start - 600) & (t <= start + duration + 900)

            def panel(row, ylabel):
                ax = fig.add_subplot(grid[row, k])
                ax.axvspan(start, start + duration, color="#c0392b", alpha=0.08, lw=0)
                if k == 0:
                    ax.set_ylabel(ylabel, fontsize=6.5)
                ax.tick_params(labelsize=6)
                return ax
            ax = panel(1, "methane [%]")
            ax.plot(t[win], clean["methane__concentration_pct"][win], color="#999999", lw=0.8, label="true, fault-free")
            ax.plot(t[win], faulty["methane__concentration_pct"][win], color="#0072b2", lw=0.9, label="true, with the fault")
            ax.plot(t[win], faulty["controller__methane_input_pct"][win], color="#d55e00", lw=0.7, ls="--", label="value used by the controller")
            ax.axhline(1.0, color="black", lw=0.5, ls=":")
            ax = panel(2, "water level [m]")
            ax.plot(t[win], clean["sump__level_m"][win], color="#999999", lw=0.8)
            ax.plot(t[win], faulty["sump__level_m"][win], color="#0072b2", lw=0.9)
            ax.plot(t[win], faulty["controller__water_input_m"][win], color="#d55e00", lw=0.7, ls="--")
            ax.axhline(3.0, color="black", lw=0.5, ls=":")
            ax = panel(3, "command\nreceived")
            ax.step(t[win], np.nan_to_num(faulty["pump__command"][win]), where="post", color="#d55e00", lw=0.8)
            ax.set_yticks([0, 1])
            ax = panel(4, "motor\nenergized")
            ax.step(t[win], clean["pump__energized"][win], where="post", color="#999999", lw=0.8)
            ax.step(t[win], faulty["pump__energized"][win] * 0.9, where="post", color="#0072b2", lw=0.9)
            hazard = (faulty["methane__concentration_pct"] >= 1.0) & (faulty["pump__energized"] > 0.5) & win
            ax.fill_between(t, 0, 1, where=hazard, step="post", color="#c0392b", alpha=0.7, lw=0)
            ax.set_yticks([0, 1])
            ax.set_xlabel("time [s]", fontsize=6.5)
        fig.axes[1].legend(fontsize=5.5, ncol=3, loc="upper center", bbox_to_anchor=(1.05, 1.36))
        why = c["seed_choice"]
        fig.suptitle(f"{case}: fault scenario {c['fault_scenario']}, condition {manifest['condition']}, seed {c['seed']} "
                     f"(shaded: fault active; red in the last row: motor energized at >= 1 % methane)\n"
                     f"seed chosen by the documented rule; {why.get('seeds_that_differ', 0)} of {why.get('seeds', 256)} seeds differ in {why.get('quantity')}", fontsize=6.5)
        save(fig, f"matched_{case}")


def performance():
    path = PAPER / "data" / "performance" / "performance.json"
    if not path.exists():
        print("performance: no data yet")
        return
    d = json.loads(path.read_text())
    s = pd.DataFrame(d["scaling"])
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.6), gridspec_kw={"wspace": 0.75})
    g = s.groupby("workers")
    for col, label, colour in (("executions_per_second_steady_state", "steady state", "#0072b2"), ("executions_per_second_end_to_end", "including start-up (512 executions)", "#d55e00")):
        ax = axes[0]
        ax.errorbar(g[col].median().index, g[col].median(), yerr=[g[col].median() - g[col].min(), g[col].max() - g[col].median()], marker="o", ms=3, lw=1, capsize=2, color=colour, label=label)
    one = g["executions_per_second_steady_state"].median().iloc[0]
    axes[0].plot(g.size().index, one * g.size().index, ":", color="#999999", lw=0.8, label="proportional to the workers")
    axes[0].set_xlabel("worker processes")
    axes[0].set_ylabel("executions per second")
    axes[0].legend(fontsize=5.5, loc="upper left", bbox_to_anchor=(0.0, 1.22), ncol=1)
    c = pd.DataFrame(d["cost_of_the_temporal_properties"])
    for i, (workers, gc) in enumerate(c.groupby("workers")):
        per = gc["seconds_median"].to_numpy() * workers / gc["executions"].to_numpy() * 1000
        axes[1].barh(np.arange(len(gc)) + (i - 0.5) * 0.38, per, 0.36, label=f"{workers} worker{'s' if workers > 1 else ''}")
        axes[1].set_yticks(range(len(gc)), ["metrics only", "3 signals\nrecorded", "3 signals and\n4 properties"], fontsize=6)
    axes[1].set_xlabel("wall time x workers / executions [ms]")
    axes[1].legend(fontsize=6)
    save(fig, "performance")


if __name__ == "__main__":
    exploration()
    variability()
    comparisons()
    matched()
    performance()
