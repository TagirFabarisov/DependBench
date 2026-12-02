"""The two figures of Section 4.3, from stored data and existing model outputs only. Simulates nothing.

    python paper/figures/scripts/make_final_figures.py

    fig_results_final.pdf            (a) the explored architectures; (b) the three ways of handling an expired pump
                                     command under loss of commands; (c) A2 and A3 under the additional fault scenarios
    fig_python_simulink_final.pdf    (a) the structure graph of A2 as exported by RiskCPS; (b) the Simulink model as
                                     instantiated for A2 (top level and the two active variant subsystems)

Both are 3.33 in wide (one column of the ACM two-column layout). The second figure is assembled with pdflatex from
vector files: the graph drawn here and the diagrams printed by export_simulink_diagram.m (run that once in MATLAB;
its output is stored in paper/data/simulink/diagram_A2/). PNG previews are written if pdftocairo is available.
"""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

PAPER = Path(__file__).resolve().parents[2]
OUT = PAPER / "figures" / "generated"
WIDTH = 3.33
COLOURS = {"A1": "#4d4d4d", "A2": "#0072b2", "A3": "#d55e00", "A4": "#009e73", "A5": "#cc79a7"}
plt.rcParams.update({"font.size": 6.5, "axes.labelsize": 6.5, "xtick.labelsize": 6, "ytick.labelsize": 6, "axes.spines.top": False,
                     "axes.spines.right": False, "pdf.fonttype": 42, "legend.frameon": False, "axes.grid": True, "grid.alpha": 0.25,
                     "grid.linewidth": 0.4, "axes.linewidth": 0.6, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
                     "xtick.major.size": 2.5, "ytick.major.size": 2.5, "savefig.bbox": "standard"})     # exact width: nothing is drawn outside the canvas


def preview(pdf):
    if shutil.which("pdftocairo"):
        subprocess.run(["pdftocairo", "-png", "-r", "300", "-singlefile", str(pdf), str(pdf.with_suffix(""))], check=True)


def wilson(k, n, z=1.959964):
    p = k / n
    centre, half = (p + z * z / (2 * n)) / (1 + z * z / n), z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


# ------------------------------------------------------------------------------------------------- figure 1
def results():
    arch = pd.read_csv(PAPER / "data" / "exploration" / "architectures.csv")
    selected = json.loads((PAPER / "data" / "reevaluation" / "selection.json").read_text())["selected"]
    comp = pd.read_csv(PAPER / "tables" / "controlled_comparisons.csv")
    extra = pd.read_csv(PAPER / "tables" / "additional_faults.csv")

    fig = plt.figure(figsize=(WIDTH, 5.05))
    grid = fig.add_gridspec(3, 2, height_ratios=[2.05, 0.8, 1.3], hspace=0.66, wspace=0.12, left=0.215, right=0.985, top=0.955, bottom=0.085)

    # (a) the explored architectures
    ax = fig.add_subplot(grid[0, :])
    norm = plt.Normalize(arch.mean_energy_kwh.min(), arch.mean_energy_kwh.max())
    for value, marker in (("local", "s"), ("none", "o")):
        g = arch[arch.methane_interlock == value]
        points = ax.scatter(g.mean_hazardous_energization_s, g.mean_flooding_s, c=g.mean_energy_kwh, cmap="viridis", norm=norm, s=9, marker=marker,
                            linewidths=0.25, edgecolors="white", alpha=0.9)
    offsets = {"A1": (7, 4), "A2": (7, -2), "A3": (7, 3), "A4": (-17, -2), "A5": (7, -8)}
    for e in selected:
        x, y = e["exploration"]["mean_hazardous_energization_s"], e["exploration"]["mean_flooding_s"]
        ax.scatter(x, y, s=46, marker="s" if e["decisions"]["methane_interlock"] == "local" else "o", facecolors="none", edgecolors="black", linewidths=1.1, zorder=5)
        ax.annotate(e["label"], (x, y), xytext=offsets[e["label"]], textcoords="offset points", fontsize=7, fontweight="bold", zorder=6)
    ax.set_xscale("symlog", linthresh=0.1, linscale=0.6)
    ax.set_yscale("log")
    ax.set_xlim(-0.03, 30)
    ax.set_xticks([0, 0.1, 1, 10], ["0", "0.1", "1", "10"])
    ax.set_xlabel("mean hazardous motor energization [s]", labelpad=1)
    ax.set_ylabel("mean flooding duration [s]", labelpad=1)
    n_local, n_none = int((arch.methane_interlock == "local").sum()), int((arch.methane_interlock == "none").sum())
    ax.legend(handles=[Line2D([], [], marker="s", ls="", mfc="#7a7a7a", mec="none", ms=3.5, label=f"with local methane interlock ({n_local})"),
                       Line2D([], [], marker="o", ls="", mfc="#7a7a7a", mec="none", ms=3.5, label=f"without ({n_none})")],
              fontsize=5.6, loc="upper center", bbox_to_anchor=(0.42, 1.13), ncol=2, handletextpad=0.1, columnspacing=0.8)
    box = ax.get_position()
    ax.set_position([box.x0, box.y0, box.width * 0.86, box.height])
    bar = fig.colorbar(points, cax=ax.inset_axes([1.025, 0.0, 0.035, 1.0]))
    bar.ax.tick_params(labelsize=5.8, length=2, width=0.4)
    bar.ax.set_title("energy\n[kWh]", fontsize=5.8, pad=3, linespacing=0.95)
    bar.outline.set_linewidth(0.4)
    ax.text(-0.30, 1.06, "(a)", transform=ax.transAxes, fontsize=7.5, fontweight="bold")

    # (b) loss of pump commands: three ways of handling the expired command (default architecture otherwise)
    rows = [("stop pump\n(fail-safe)", "base"), ("keep last\ncommand", "command_keep_last"), ("keep last\n+ interlock", "command_keep_last+interlock")]
    g = comp[(comp.group == "local methane interlock") & (comp.fault_scenario == "F2")].set_index("variant")
    colours = ["#8c8c8c", "#d98c1f", "#2b7bba"]
    y = np.arange(len(rows))[::-1]
    left, right = fig.add_subplot(grid[1, 0]), fig.add_subplot(grid[1, 1])
    flooding = [g.loc[v, "time_above_flood_level_s_mean"] for _, v in rows]
    left.barh(y, flooding, 0.62, color=colours)
    for yi, v in zip(y, flooding):
        left.text(v + 12, yi, f"{v:.0f} s", va="center", fontsize=6)
    left.set_yticks(y, [name for name, _ in rows], fontsize=6)
    left.set_xlim(0, 690)
    left.set_xlabel("mean flooding duration [s]", labelpad=1)
    counts = [int(g.loc[v, "executions_with_hazardous_energization"]) for _, v in rows]
    n = int(g.loc["base", "executions"])
    err = np.array([[k - wilson(k, n)[0] * n, wilson(k, n)[1] * n - k] for k in counts]).T
    right.barh(y, counts, 0.62, color=colours, xerr=err, error_kw={"lw": 0.6, "capsize": 1.5})
    for yi, k, hi in zip(y, counts, err[1]):
        right.text(k + hi + 4, yi, f"{k}", va="center", fontsize=6)
    right.set_yticks(y, [])
    right.set_xlim(0, 152)
    right.set_xticks([0, 50, 100])
    right.set_xlabel(f"executions with hazardous\nenergization (of {n:,})", labelpad=1)
    for a in (left, right):
        a.grid(axis="y", visible=False)
    left.text(-0.59, 1.13, "(b)", transform=left.transAxes, fontsize=7.5, fontweight="bold")
    left.text(-0.40, 1.14, "Loss of pump commands: handling of the expired command", transform=left.transAxes, fontsize=6.2)

    # (c) the two selected architectures with an interlock under the additional fault scenarios
    ax = fig.add_subplot(grid[2, :])
    scenarios = [("D0", "no\nfault"), ("D1", "commands\nlost"), ("D2", "+ gate\nstuck"), ("D3", "+ sensor\nreads low"),
                 ("D4", "+ readings\nlost"), ("D5", "sensor\nreads high")]
    e = extra[extra.group == "interlock_architectures"]
    x = np.arange(len(scenarios))
    ax.axvspan(3.5, 4.5, color="#f2e3b3", alpha=0.6, lw=0)
    for i, label in enumerate(("A2", "A3")):
        rows_ = [e[(e.architecture == label) & (e.fault_scenario == d)].iloc[0] for d, _ in scenarios]
        k = np.array([int(r.executions_with_hazardous_energization) for r in rows_])
        n = int(rows_[0].executions)
        err = np.array([[ki - wilson(ki, n)[0] * n, wilson(ki, n)[1] * n - ki] for ki in k]).T
        pos = x + (i - 0.5) * 0.38
        ax.bar(pos, k, 0.36, color=COLOURS[label], label=label, yerr=err, error_kw={"lw": 0.6, "capsize": 1.5})
        for p, ki, hi in zip(pos, k, err[1]):
            ax.text(p, ki + hi + 1.5, f"{ki}", ha="center", va="bottom", fontsize=5.8, fontweight="bold" if p > 3.5 and p < 4.5 else "normal")
    ax.set_xticks(x, [name for _, name in scenarios], fontsize=5.5, linespacing=0.95)
    ax.set_ylim(0, 122)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_ylabel(f"executions with hazardous\nenergization (of {n})", labelpad=1)
    ax.grid(axis="x", visible=False)
    ax.legend(fontsize=6.2, loc="upper left", ncol=1, handlelength=1.0, labelspacing=0.2, bbox_to_anchor=(0.0, 0.86))
    ax.text(2.5, 112, "pump commands lost", ha="center", va="bottom", fontsize=5.6)
    ax.plot([0.58, 0.58, 4.42, 4.42], [106, 110, 110, 106], color="black", lw=0.5)
    ax.text(-0.26, 1.04, "(c)", transform=ax.transAxes, fontsize=7.5, fontweight="bold")
    ax.text(-0.07, 1.05, "Faults of the interlock (gate, its sensor) in A2 and A3", transform=ax.transAxes, fontsize=6.2)

    fig.savefig(OUT / "fig_results_final.pdf")
    plt.close(fig)
    preview(OUT / "fig_results_final.pdf")
    print("wrote", OUT / "fig_results_final.pdf")


# ------------------------------------------------------------------------------------------------- figure 2
LABEL = {"water_environment": "Water inflow", "methane_source": "Methane release", "ventilation": "Ventilation", "methane_zone": "Mine\natmosphere\n(methane)",
         "sump": "Sump\n(water level)", "water_sensor": "Water-level\nsensor", "methane_sensor": "Methane\nsensor", "sensor_link": "Shared sensing\nlink",
         "water_link": "Water link", "methane_link": "Methane link", "command_link": "Command\nlink", "supervisory_controller": "Controller",
         "methane_interlock_sensor": "Interlock\nmethane\nsensor", "methane_interlock_gate": "Interlock\ngate", "pump_motor": "Pump motor",
         "pump_hydraulics": "Pump\nhydraulics"}
POSITION = {"ventilation": (0, 3.15), "methane_source": (0, 2.2), "water_environment": (0, 0.6), "methane_zone": (1.75, 2.65), "sump": (1.75, 0.6),
            "methane_interlock_sensor": (3.5, 3.75), "methane_sensor": (3.5, 2.3), "water_sensor": (3.5, 0.6), "methane_interlock_gate": (5.25, 3.75),
            "sensor_link": (5.25, 1.45), "water_link": (5.25, 0.6), "methane_link": (5.25, 2.3), "supervisory_controller": (6.95, 1.45),
            "command_link": (6.95, -0.9), "pump_motor": (4.2, -0.9), "pump_hydraulics": (1.75, -0.9)}
KIND = {"environment": ("#e8e8e8", "environment"), "ventilation": ("#e8e8e8", "environment"), "physical": ("#cfe3f3", "physical process"),
        "sensor": ("#fde9c9", "sensor"), "link": ("#e3d5ee", "communication"), "control": ("#d5ecd4", "control"), "actuator": ("#f6d5d5", "actuator"),
        "protection": ("#fff3a8", "protection")}


def structure_graph(path):
    """The structure graph of A2 as riskcps.graph(architecture) exported it, drawn with readable labels."""
    graph = json.loads((PAPER / "data" / "matched_executions" / "selected_F4__A2__graph.json").read_text())
    fig, ax = plt.subplots(figsize=(WIDTH, 2.5))
    fig.subplots_adjust(left=0.0, right=1.0, top=1.0, bottom=0.10)
    ax.set_xlim(-0.85, 8.1)                                       # fixed before anything is measured
    ax.set_ylim(-2.25, 4.35)
    ax.axis("off")
    boxes = {}
    for n in graph["nodes"]:
        x, y = POSITION[n["id"]]
        text = LABEL[n["id"]] + (f"\n({n['variant']})" if n.get("variant") and n["id"] != "ventilation" else "")
        boxes[n["id"]] = ax.text(x, y, text, ha="center", va="center", fontsize=5.1, linespacing=0.95, zorder=3,
                                 bbox=dict(boxstyle="round,pad=0.2", fc=KIND[n["kind"]][0], ec="#555555", lw=0.5))
    fig.canvas.draw()                                             # the boxes get their sizes, so that arrows can end at their edges
    to_data = ax.transData.inverted()

    def border(node, towards):
        """The point where the straight line from the centre of ``node`` towards ``towards`` leaves the node's box."""
        ext = boxes[node].get_window_extent()                    # extent of the text; the box around it is 0.2 of the font size wider
        pad = (0.2 * 5.1 + 1.0) * fig.dpi / 72
        (xa, ya), (xb, yb) = to_data.transform((ext.x0 - pad, ext.y0 - pad)), to_data.transform((ext.x1 + pad, ext.y1 + pad))
        cx, cy = POSITION[node]
        dx, dy = towards[0] - cx, towards[1] - cy
        scale = min(((xb - xa) / 2) / abs(dx) if dx else np.inf, ((yb - ya) / 2) / abs(dy) if dy else np.inf)
        return cx + dx * scale, cy + dy * scale
    for e in graph["edges"]:
        (x0, y0), (x1, y1) = POSITION[e["source_id"]], POSITION[e["target_id"]]
        if e["source_id"] == "methane_interlock_gate":          # the interlock acts on the motor's supply, apart from the control path
            ax.plot([x0 + 0.55, 7.95, 7.95, x1, x1], [y0, y0, -2.0, -2.0, y1 - 0.62], color="#8a6d00", lw=0.9, solid_joinstyle="round", zorder=1)
            ax.annotate("", xy=(x1, y1 - 0.40), xytext=(x1, y1 - 0.75), arrowprops=dict(arrowstyle="-|>", lw=0.9, color="#8a6d00", shrinkA=0, shrinkB=0, mutation_scale=7))
            ax.text(5.9, -1.92, "electrical supply of the motor", fontsize=5.0, color="#8a6d00", ha="center", va="bottom")
            continue
        ax.annotate("", xy=border(e["target_id"], (x0, y0)), xytext=border(e["source_id"], (x1, y1)), zorder=4,
                    arrowprops=dict(arrowstyle="-|>", lw=0.6, color="#333333", shrinkA=1.0, shrinkB=1.0, mutation_scale=6.5))
    seen = {}
    for colour, name in KIND.values():
        seen.setdefault(name, colour)
    ax.legend(handles=[Line2D([], [], marker="s", ls="", mfc=c, mec="#555555", mew=0.4, ms=4.5, label=name) for name, c in seen.items()],
              fontsize=4.9, loc="lower center", bbox_to_anchor=(0.5, -0.115), ncol=4, handletextpad=0.05, columnspacing=1.0, labelspacing=0.25)
    fig.savefig(path)
    plt.close(fig)


def python_simulink():
    diagrams = PAPER / "data" / "simulink" / "diagram_A2"
    info = json.loads((diagrams / "diagram_A2.json").read_text())
    assert info["architecture"] == "A2" and info["sensor_communication"] == "shared" and info["methane_interlock"] == "local" and not info["simulated"]
    work = Path(tempfile.mkdtemp())
    structure_graph(work / "graph.pdf")
    for name in ("top", "sensor_communication_active", "methane_interlock_active"):
        subprocess.run(["pdfcrop", "--margins", "2", str(diagrams / f"{name}.pdf"), str(work / f"{name}.pdf")], check=True, capture_output=True)
    (work / "figure.tex").write_text(r"""\documentclass[border=1pt]{standalone}
\usepackage{graphicx}
\usepackage[scaled=0.9]{helvet}
\renewcommand{\familydefault}{\sfdefault}
\newcommand{\panel}[1]{\fontsize{7.5}{9}\selectfont\textbf{#1}}
\newcommand{\note}[1]{\fontsize{5.6}{6.6}\selectfont #1}
\begin{document}
\begin{minipage}{3.33in}\raggedright
\panel{(a)}\quad\note{RiskCPS structure graph of architecture A2 (Python)}\\[1pt]
\includegraphics[width=\linewidth]{graph.pdf}\\[4pt]
\panel{(b)}\quad\note{Simulink model instantiated for A2: top level}\\[2pt]
\includegraphics[width=\linewidth]{top.pdf}\\[5pt]
\begin{minipage}[c]{0.44\linewidth}\raggedright
\note{Network\,/\,sensor communication:\\active variant \textbf{shared}\\(both readings through one link)}
\end{minipage}\hfill
\begin{minipage}[c]{0.52\linewidth}
\includegraphics[width=\linewidth]{sensor_communication_active.pdf}
\end{minipage}\\[5pt]
\note{Protection\,/\,methane interlock: active variant \textbf{local} (own sensor, gate in the motor's supply)}\\[2pt]
\includegraphics[width=0.94\linewidth]{methane_interlock_active.pdf}
\end{minipage}
\end{document}
""")
    done = subprocess.run(["pdflatex", "-interaction=nonstopmode", "figure.tex"], cwd=work, capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(done.stdout[-2000:])
    shutil.copy(work / "figure.pdf", OUT / "fig_python_simulink_final.pdf")
    preview(OUT / "fig_python_simulink_final.pdf")
    print("wrote", OUT / "fig_python_simulink_final.pdf")


if __name__ == "__main__":
    results()
    python_simulink()
