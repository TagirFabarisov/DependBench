"""The two figures of Section 4.3, from stored data and the model file only. Simulates nothing; needs no MATLAB.

    python paper/figures/scripts/make_final_figures.py

    fig_results_final.pdf            (a) the explored architectures; (b) the three ways of handling an expired pump
                                     command under loss of commands; (c) A2 and A3 under faults of the interlock
    fig_python_simulink_final.pdf    (a) the structure graph of A2 as exported by DependBench; (b) the Simulink model as
                                     instantiated for A2, drawn from the model file: the seven subsystems, the blocks
                                     in each, every connection, the variant subsystems with the choices active for
                                     A2, and the FIBlock fault injectors per block

Both are 3.33 in wide (one column of the ACM two-column layout) and vector graphics throughout. The positions in the
second panel are chosen here; its content is read from simulink/dependbench_minepump.slx (a zip archive of XML), and
the script stops if what it draws differs from what the file contains. PNG previews are written if pdftocairo is
available.
"""
import json
import shutil
import subprocess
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
FILL = {"environment": "#e8e8e8", "physical process": "#cfe3f3", "sensor": "#fde9c9", "communication": "#e3d5ee", "control": "#d5ecd4",
        "actuator": "#f6d5d5", "protection": "#fff3a8"}
KIND = {"environment": "environment", "ventilation": "actuator", "physical": "physical process", "sensor": "sensor", "link": "communication",
        "control": "control", "actuator": "actuator", "protection": "protection"}


def structure_graph(fig, ax):
    """The structure graph of A2 as dependbench.graph(architecture) exported it, drawn with readable labels."""
    graph = json.loads((PAPER / "data" / "matched_executions" / "selected_F4__A2__graph.json").read_text())
    ax.set_xlim(-0.85, 8.1)                                       # fixed before anything is measured
    ax.set_ylim(-2.25, 4.35)
    ax.axis("off")
    boxes = {}
    for n in graph["nodes"]:
        x, y = POSITION[n["id"]]
        text = LABEL[n["id"]] + (f"\n({n['variant']})" if n.get("variant") and n["id"] != "ventilation" else "")
        boxes[n["id"]] = ax.text(x, y, text, ha="center", va="center", fontsize=5.1, linespacing=0.95, zorder=3,
                                 bbox=dict(boxstyle="round,pad=0.2", fc=FILL[KIND[n["kind"]]], ec="#555555", lw=0.5))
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
    ax.legend(handles=[Line2D([], [], marker="s", ls="", mfc=c, mec="#555555", mew=0.4, ms=4.5, label=name) for name, c in FILL.items()],
              fontsize=4.9, loc="lower center", bbox_to_anchor=(0.5, -0.115), ncol=4, handletextpad=0.05, columnspacing=1.0, labelspacing=0.25)


# ---- the Simulink model, read from the model file (an .slx file is a zip archive of XML)
def read_simulink_model(slx, choices):
    """Structure of the model for the given variant choices ({variant subsystem: active choice}).

    Returns (subsystems, blocks, edges, alternatives): the top-level subsystems with the names of the blocks shown in
    each; for every shown block the number of FIBlock fault injectors inside it and whether it contains a Stateflow
    chart; the connections between shown blocks, followed through the ports of the subsystems and of the active
    variant choices; and, per variant subsystem, the names of all its choices."""
    import xml.etree.ElementTree as ET
    import zipfile
    archive = zipfile.ZipFile(slx)

    def system(ref):
        return ET.fromstring(archive.read(f"simulink/systems/{ref}.xml"))

    def prop(element, name):
        for q in element.findall("P"):
            if q.get("Name") == name:
                return q.text

    def below(ref):
        for b in system(ref).findall("Block"):
            yield b
            if b.find("System") is not None:
                yield from below(b.find("System").get("Ref"))

    def lines(sysx):
        for line in sysx.findall("Line"):
            src = prop(line, "Src")
            for dst in [prop(line, "Dst")] + [prop(br, "Dst") for br in line.iter("Branch")]:
                if dst:
                    yield src.split("#")[0], int(src.split(":")[1]), dst.split("#")[0], int(dst.split(":")[1])

    def port_block(sysx, kind, number):
        for b in sysx.findall("Block"):
            if b.get("BlockType") == kind and int(prop(b, "Port") or 1) == number:
                return b.get("SID")

    def shown(block):
        """A block is shown itself, or, if it is a variant subsystem, replaced by the blocks of its active choice."""
        return prop(block, "Variant") != "on"

    def active(block):
        inner = system(block.find("System").get("Ref"))
        return [c for c in inner.findall("Block") if c.get("BlockType") == "SubSystem" and c.get("Name") == choices[block.get("Name")]][0]

    def source(sysx, sid, port):
        """The shown block that drives output ``port`` of block ``sid`` of this system."""
        block = {b.get("SID"): b for b in sysx.findall("Block")}[sid]
        if block.get("BlockType") != "SubSystem" or (shown(block) and block.get("Name") in blocks):
            return block.get("Name")
        inner = system((active(block) if not shown(block) else block).find("System").get("Ref"))
        out = port_block(inner, "Outport", port)
        return [source(inner, a, pa) for a, pa, b, pb in lines(inner) if b == out][0]

    def targets(sysx, sid, port):
        block = {b.get("SID"): b for b in sysx.findall("Block")}[sid]
        if block.get("BlockType") != "SubSystem" or (shown(block) and block.get("Name") in blocks):
            return [block.get("Name")]
        inner = system((active(block) if not shown(block) else block).find("System").get("Ref"))
        inp = port_block(inner, "Inport", port)
        return [t for a, pa, b, pb in lines(inner) if a == inp for t in targets(inner, b, pb)]

    root = system("system_root")
    subsystems, blocks, alternatives, inner_systems = {}, {}, {}, []
    for top in root.findall("Block"):
        inner = system(top.find("System").get("Ref"))
        names = []
        for b in inner.findall("Block"):
            if b.get("BlockType") != "SubSystem":
                continue
            if shown(b):
                members, where = [b], inner
            else:
                choice = active(b)
                alternatives[b.get("Name")] = [c.get("Name") for c in system(b.find("System").get("Ref")).findall("Block") if c.get("BlockType") == "SubSystem"]
                where = system(choice.find("System").get("Ref"))
                members = [c for c in where.findall("Block") if c.get("BlockType") == "SubSystem"]
            inner_systems.append(where)
            for m in members:
                content = list(below(m.find("System").get("Ref")))
                blocks[m.get("Name")] = {"subsystem": top.get("Name"), "variant_of": None if shown(b) else b.get("Name"),
                                         "injectors": sum(1 for x in content if x.get("BlockType") == "Reference" and "FIBlock" in (prop(x, "SourceBlock") or "")),
                                         "stateflow": any(prop(x, "SFBlockType") == "Chart" for x in content)}
                names.append(m.get("Name"))
        subsystems[top.get("Name")] = names
    edges = []
    for sysx in [root] + [system(t.find("System").get("Ref")) for t in root.findall("Block")] + inner_systems:
        ids = {b.get("SID"): b for b in sysx.findall("Block")}
        for a, pa, b, pb in lines(sysx):
            if ids[a].get("BlockType") in ("Inport",) or ids[b].get("BlockType") in ("Outport",):
                continue                                          # followed from the level above
            for t in targets(sysx, b, pb):
                edge = (source(sysx, a, pa), t)
                if edge[0] in blocks and edge[1] in blocks:
                    edges.append(edge)
    return subsystems, blocks, sorted(set(edges)), alternatives


FRAME = {"Environment": (2, 162, 62, 240), "Physical processes": (78, 162, 142, 240), "Sensors": (158, 162, 238, 240),
         "Actuators": (2, 80, 62, 148), "Protection": (78, 80, 142, 148), "Network": (158, 80, 238, 148), "Control": (158, 6, 238, 64)}
SUBSYSTEM_KIND = {"Environment": "environment", "Physical processes": "physical process", "Sensors": "sensor", "Network": "communication",
                  "Control": "control", "Actuators": "actuator", "Protection": "protection"}
# centre x, centre y, width, height (points of the drawing) and the name shown; the names are those of the model's blocks
BOX = {"water_environment": (32, 214, 50, 15, "water\nenvironment"), "methane_source": (32, 194, 50, 12, "methane source"),
       "ventilation_schedule": (32, 174, 50, 15, "ventilation\nschedule"), "sump": (110, 214, 40, 14, "sump"),
       "methane_zone": (110, 186, 40, 14, "methane zone"), "water_sensor": (198, 214, 44, 14, "water sensor"),
       "methane_sensor": (198, 186, 44, 14, "methane sensor"), "ventilation": (24, 128, 42, 13, "ventilation"),
       "pump_motor": (48, 97, 22, 15, "pump\nmotor"), "pump_hydraulics": (18, 97, 29, 15, "pump\nhydraulics"),
       "methane_interlock_gate": (95, 106, 26, 15, "interlock\ngate"), "methane_interlock_sensor": (126, 106, 26, 15, "interlock\nsensor"),
       "command_link": (175, 106, 26, 15, "command\nlink"), "sensor_link": (215, 106, 40, 14, "sensor link"),
       "supervisory_controller": (200, 30, 56, 24, "supervisory\ncontroller\n(Stateflow chart)")}
# dashed frame of each variant subsystem, and where its name and active choice are written (right end of the text, its middle height)
VARIANT_FRAME = {"methane interlock": ((80.5, 88, 141.5, 123), (122.5, 130.5)), "sensor communication": ((189.5, 88, 237.5, 123), (223, 130.5))}
# the path of each connection (source block, target block): its corner points, the name written beside it, and where
# (x, y, alignment, and a rotation if the name is written along a vertical line)
ROUTE = {("water_environment", "sump"): ([(57, 217.5), (90, 217.5)], "inflow", (63.5, 219, "left")),
         ("methane_source", "methane_zone"): ([(57, 194), (74, 194), (74, 182.5), (90, 182.5)], None, None),
         ("ventilation_schedule", "ventilation"): ([(41, 166.5), (41, 134.5)], "request", (43, 153.5, "left")),
         ("pump_hydraulics", "sump"): ([(18, 104.5), (18, 112), (66, 112), (66, 210.5), (90, 210.5)], "pump flow", (27, 113.2, "left")),
         ("ventilation", "methane_zone"): ([(45, 128), (70, 128), (70, 189.5), (90, 189.5)], "air flow", (73.6, 140, "center", 90)),
         ("sump", "water_sensor"): ([(130, 214), (176, 214)], "level", (144, 215.2, "left")),
         ("methane_zone", "methane_sensor"): ([(130, 186), (176, 186)], None, None),
         ("methane_zone", "methane_interlock_sensor"): ([(150, 186), (150, 155), (126, 155), (126, 113.5)], "methane", (129, 156.2, "left")),
         ("water_sensor", "sensor_link"): ([(220, 214), (232, 214), (232, 113)], "readings", (223, 152.5, "right")),
         ("methane_sensor", "sensor_link"): ([(220, 186), (226, 186), (226, 113)], None, None),
         ("sensor_link", "supervisory_controller"): ([(212, 99), (212, 42)], "delivered\nreadings", (215, 68, "left")),
         ("supervisory_controller", "command_link"): ([(176, 42), (176, 98.5)], "command", (174, 69, "right")),
         ("command_link", "pump_motor"): ([(162, 106), (150, 106), (150, 72), (72, 72), (72, 93), (59, 93)], "delivered command", (92, 73.2, "left")),
         ("methane_interlock_gate", "pump_motor"): ([(82, 106), (76, 106), (76, 100.5), (59, 100.5)], "gate", (64, 107.2, "left")),
         ("methane_interlock_sensor", "methane_interlock_gate"): ([(113, 106), (108, 106)], None, None),
         ("pump_motor", "pump_hydraulics"): ([(37, 97), (32.5, 97)], None, None)}
SECOND_LINE = {("sensor_link", "supervisory_controller"): [(206, 99), (206, 42)]}     # two signals run between these two blocks
BRANCH = (150, 186)                                                                   # where the methane signal branches to the interlock


def simulink_structure(ax):
    """The Simulink model as instantiated for A2: its structure is read from the model file, the variant choices from
    the architecture exported to Simulink, the quoted parameters from what the Simulink side resolved for it."""
    transfer = json.loads((PAPER / "data" / "simulink" / "transfer_F0.json").read_text())
    decisions = [a for a in transfer["architectures"] if a["label"] == "A2"][0]["decisions"]
    choices = {"sensor communication": decisions["comm_topology"], "methane interlock": decisions["methane_interlock"]}
    subsystems, blocks, edges, alternatives = read_simulink_model(PAPER.parent / "simulink" / "dependbench_minepump.slx", choices)
    resolved = json.loads((PAPER / "data" / "simulink" / "parameters_A2.json").read_text())
    # the drawing must show exactly what the model file contains: every subsystem, every block, every connection
    assert set(subsystems) == set(FRAME), set(subsystems) ^ set(FRAME)
    assert set(blocks) == set(BOX), set(blocks) ^ set(BOX)
    assert set(edges) == set(ROUTE), set(edges) ^ set(ROUTE)
    assert resolved["architecture"]["comm_topology"] == choices["sensor communication"] and resolved["architecture"]["methane_interlock"] == choices["methane interlock"]

    ax.set_xlim(0, 240)
    ax.set_ylim(2, 242)
    ax.axis("off")
    for name, (x0, y0, x1, y1) in FRAME.items():
        ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#fafafa", ec="#222222", lw=0.8, zorder=0))
        ax.text(x0 + 2.5, y1 - 2.5, name, fontsize=5.4, fontweight="bold", va="top", ha="left", zorder=5)
    for name, ((x0, y0, x1, y1), (tx, ty)) in VARIANT_FRAME.items():
        ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fc="none", ec="#555555", lw=0.6, ls=(0, (2.5, 1.5)), zorder=1))
        ax.text(tx, ty, f"{name}:\n" + r"$\bf{" + choices[name] + "}$", fontsize=4.1, va="center", ha="right", linespacing=0.95, color="#222222", zorder=5)
    for (a, b), (points, label, where) in ROUTE.items():
        for path in [points] + ([SECOND_LINE[(a, b)]] if (a, b) in SECOND_LINE else []):
            xs, ys = zip(*path)
            ax.plot(xs, ys, color="#333333", lw=0.55, zorder=2, solid_joinstyle="miter", solid_capstyle="butt")
            (xa, ya), (xb, yb) = path[-2], path[-1]
            length = max(abs(xb - xa), abs(yb - ya))
            back = min(4.0, length)                               # the arrow head sits on the last piece of the path
            ax.annotate("", xy=(xb, yb), xytext=(xb - (xb - xa) / length * back, yb - (yb - ya) / length * back), zorder=2,
                        arrowprops=dict(arrowstyle="-|>", lw=0.55, color="#333333", shrinkA=0, shrinkB=0, mutation_scale=5))
        if label:
            turned = len(where) > 3
            ax.text(where[0], where[1], label, fontsize=4.2, style="italic", color="#444444", ha=where[2], va="center" if turned else "bottom",
                    rotation=where[3] if turned else 0, linespacing=0.9, zorder=6)
    ax.plot([BRANCH[0]], [BRANCH[1]], marker="o", ms=1.6, color="#333333", zorder=3)
    for name, (cx, cy, w, h, text) in BOX.items():
        info = blocks[name]
        kind = SUBSYSTEM_KIND[info["subsystem"]] if name != "methane_interlock_sensor" else "sensor"
        assert ("Stateflow" in text) == info["stateflow"], name
        ax.add_patch(plt.Rectangle((cx - w / 2, cy - h / 2), w, h, fc=FILL[kind], ec="#444444", lw=0.55, zorder=3))
        ax.text(cx, cy, text, fontsize=4.6, ha="center", va="center", linespacing=0.95, zorder=4)
        if info["injectors"]:
            ax.plot([cx + w / 2 - 0.5], [cy + h / 2 - 0.5], marker="o", ms=5.0, mfc="#c0392b", mec="white", mew=0.4, zorder=6)
            ax.text(cx + w / 2 - 0.5, cy + h / 2 - 0.7, str(info["injectors"]), fontsize=3.7, color="white", fontweight="bold", ha="center", va="center", zorder=7)
    total = sum(b["injectors"] for b in blocks.values())
    others = ";\n ".join(f"{k}: " + ", ".join(c for c in v if c != choices[k]) for k, v in alternatives.items())
    pump, link, sensor = resolved["pump"], resolved["link"], resolved["interlock_sensor"]
    ax.plot([6.5], [57], marker="o", ms=5.0, mfc="#c0392b", mec="white", mew=0.4, zorder=6)
    ax.text(6.5, 56.8, "n", fontsize=3.7, color="white", fontweight="bold", ha="center", va="center", zorder=7)
    ax.text(12, 57, f"FIBlock fault injectors inside the block\n({total} in this architecture)", fontsize=4.5, va="center", linespacing=0.95)
    ax.add_patch(plt.Rectangle((2.5, 40), 8, 6, fc="none", ec="#555555", lw=0.6, ls=(0, (2.5, 1.5))))
    ax.text(12, 38.5, f"variant subsystem with the choice active for A2\n(other choices in the model:\n {others})", fontsize=4.5, va="center", linespacing=0.95)
    ax.text(2.5, 14, f"Parameters resolved for A2:\npump {pump['rated_flow_m3_s']:g} m$^3$/s, {pump['rated_power_kw']:g} kW; link latency {link['latency_s']:g} s;\n"
                     f"interlock sensor sampled every {sensor['period_s']:g} s", fontsize=4.5, va="center", linespacing=0.95)


def python_simulink():
    fig = plt.figure(figsize=(WIDTH, 5.85))
    top = fig.add_axes([0.0, 0.632, 1.0, 0.345])
    bottom = fig.add_axes([0.0, 0.0, 1.0, 0.572])
    structure_graph(fig, top)
    simulink_structure(bottom)
    fig.text(0.005, 0.983, "(a)", fontsize=7.5, fontweight="bold", va="center")
    fig.text(0.075, 0.983, "Structure graph of architecture A2 exported by DependBench (Python)", fontsize=6.2, va="center")
    fig.text(0.005, 0.585, "(b)", fontsize=7.5, fontweight="bold", va="center")
    fig.text(0.075, 0.585, "Simulink model instantiated for A2 (structure read from the model file)", fontsize=6.2, va="center")
    fig.savefig(OUT / "fig_python_simulink_final.pdf")
    plt.close(fig)
    preview(OUT / "fig_python_simulink_final.pdf")
    print("wrote", OUT / "fig_python_simulink_final.pdf")


if __name__ == "__main__":
    results()
    python_simulink()
