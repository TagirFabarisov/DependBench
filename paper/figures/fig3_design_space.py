"""Figure 3: every combination of the categorical architecture decisions (1,280), each executed under faults on the same
sixteen environments, read through two quantities that pull against each other: time with the water above the flood
level, and time the motor is energized while methane is at or above 1.0 %.

    python paper/explore.py            # about 20 minutes on ten processes; writes paper/data/exploration.json
    python paper/figures/fig3_design_space.py

A demonstration of use. The two quantities, the 1.0 % level, the faults and the seeds are choices of this demonstration.
"""
import json
from collections import Counter
from pathlib import Path

import numpy as np

from style import AQUA, BLUE, INK, INK2, MUTED, NEUTRAL, ORANGE, TEXT_IN, plt, save

data = json.loads((Path(__file__).resolve().parents[1] / "data" / "exploration.json").read_text())
meta, archs = data["meta"], data["architectures"]
X, Y = "time_above_flood_level_s", "motor_energized_above_1pct_s"
SCATTER = [("methane_readings_lost", "methane readings lost", "methane_stale_policy", "expired methane readings"),
           ("command_lost", "pump commands lost", "command_stale_policy", "expired pump commands")]
GROUPS = [("stop the pump", BLUE, "o", lambda c, key: c[key] == "fail_safe_on_timeout"),
          ("keep last value, no interlock", ORANGE, "s", lambda c, key: c[key] == "hold_last" and c["methane_interlock"] == "none"),
          ("keep last value, with interlock", AQUA, "^", lambda c, key: c[key] == "hold_last" and c["methane_interlock"] == "local")]
RANGES = [("none", "no fault", NEUTRAL), ("methane_readings_lost", "methane readings lost", INK2),
          ("command_lost", "pump commands lost", INK2), ("ventilation_degraded", "ventilation at 40 %", INK2)]


def minutes(fault):
    return np.array([a["stats"][fault]["mean"][X] for a in archs]) / 60.0


def seconds(fault):
    return np.array([a["stats"][fault]["mean"][Y] for a in archs])


xmax = 1.04 * max(minutes(f).max() for f, _, _ in RANGES)
ymax = max(seconds(f).max() for f, _, _, _ in SCATTER)
fig, axes = plt.subplots(1, 3, figsize=(TEXT_IN, 2.3), sharex=True, gridspec_kw={"wspace": 0.09, "width_ratios": [1, 1, 1]})

# (a), (b): one mark per distinct result; its area grows with the number of architectures that share the result.
for ax, tag, (fault, title, key, what) in zip(axes[:2], "ab", SCATTER):
    x, y = minutes(fault), seconds(fault)
    for label, colour, marker, member in GROUPS:
        m = np.array([member(a["choices"], key) for a in archs])
        same = Counter(zip(np.round(x[m], 3), np.round(y[m], 2)))
        px, py = np.array([p[0] for p in same]), np.array([p[1] for p in same])
        area = 6.0 + 0.55 * np.array(list(same.values()), dtype=float)
        ax.scatter(px, py, s=area, marker=marker, facecolor=colour, edgecolor="white", linewidth=0.3, alpha=0.8, zorder=3,
                   label=f"{label} ({int(m.sum())})")
    ax.set_title(f"({tag}) {title}", loc="left", color=INK, pad=12)
    ax.text(0.0, 1.025, f"groups: policy for {what}", transform=ax.transAxes, fontsize=6.6, color=INK2, va="bottom")
    ax.set_ylim(-0.06 * ymax, 1.12 * ymax)
    if tag == "a":
        legend = fig.legend(*ax.get_legend_handles_labels(), loc="upper center", bbox_to_anchor=(0.385, -0.075), ncol=3, handletextpad=0.1,
                            columnspacing=1.2, borderaxespad=0.0, fontsize=6.8, scatterpoints=1)
        for handle in legend.legend_handles:
            handle.set_sizes([16.0])
    ax.set_xlabel("water above the flood level [min]")
axes[0].set_ylabel("motor energized at ≥ 1.0 % methane [s]")
axes[1].tick_params(labelleft=False)
axes[1].set_ylim(axes[0].get_ylim())

# (c): the same architectures by condition: the whole range, the middle half and the median of the time above the flood level.
ax = axes[2]
for row, (fault, label, colour) in enumerate(RANGES):
    v = minutes(fault)
    yy = len(RANGES) - 1 - row
    q1, med, q3 = np.percentile(v, [25, 50, 75])
    ax.plot([v.min(), v.max()], [yy, yy], color=colour, lw=0.8, solid_capstyle="butt", zorder=3)
    ax.plot([q1, q3], [yy, yy], color=colour, lw=3.6, solid_capstyle="butt", zorder=3)
    ax.plot([med], [yy], marker="o", ms=3.4, mfc="white", mec=colour, mew=0.8, zorder=4)
    unsafe = int(np.sum(seconds(fault) > 0))
    note = "energized at ≥ 1.0 % methane: " + ("in no architecture" if unsafe == 0 else f"in {unsafe} architectures")
    ax.text(0.0, yy + 0.17, label, color=INK, va="bottom", ha="left", fontsize=7)
    ax.text(0.0, yy - 0.17, note, color=INK2, va="top", ha="left", fontsize=6.2)
ax.set_ylim(-0.55, len(RANGES) - 0.3)
ax.set_yticks([])
ax.spines["left"].set_visible(False)
ax.grid(axis="y", visible=False)
ax.set_title("(c) all 1,280 architectures, by condition", loc="left", color=INK, pad=12)
ax.text(0.0, 1.025, "whole range, middle half and median", transform=ax.transAxes, fontsize=6.6, color=INK2, va="bottom")
ax.set_xlabel("water above the flood level [min]")
ax.set_xlim(-0.03 * xmax, xmax)

save(fig, "fig3_design_space")

duration = f"in {meta['wall_s'] / 60:.0f} min on {meta['workers']} processes" if meta.get("wall_s") else "(run in more than one session)"
print(f"{meta['architectures']} architectures x {len(meta['faults'])} conditions x {len(meta['seeds'])} seeds = {meta['executions']} executions "
      f"{duration}; model {meta['model_profile']['id']} {meta['model_profile']['version']}")
for fault, title, key, _ in SCATTER:
    x, y = minutes(fault) * 60, seconds(fault)
    print(f"{title}: water above flood level {x.min():.0f}..{x.max():.0f} s; energized at >= 1 %: {y.min():.0f}..{y.max():.0f} s; "
          f"architectures never energized at >= 1 %: {int(np.sum(y == 0))}")
    for label, _, _, member in GROUPS:
        m = np.array([member(a["choices"], key) for a in archs])
        print(f"    {label:36s} n={int(m.sum()):4d}  water {x[m].mean():6.0f} s  energized {y[m].mean():6.1f} s  with any: {int(np.sum(y[m] > 0))}")
for fault, label, _ in RANGES:
    v = minutes(fault) * 60
    print(f"{label:24s} water above flood level: min {v.min():.0f}, median {np.median(v):.0f}, max {v.max():.0f} s")
