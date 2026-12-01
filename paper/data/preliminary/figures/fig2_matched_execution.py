"""Figure 2: one environment, one fault, two architectures. The controller loses its methane readings for 30 minutes;
one architecture stops trusting the old reading (fail-safe), the other keeps using it (hold-last).

    python paper/figures/fig2_matched_execution.py

A demonstration of use: the fault, the seed and the 1.0 % level drawn in the middle panel are choices of this figure.
"""
import numpy as np
from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

import riskcps as rc
from style import AQUA, BLUE, COLUMN_IN, CRITICAL, FAULT_BAND, INK, INK2, MUTED, NEUTRAL, ORANGE, plt, save

SEED, ONSET, DURATION, LEVEL_PCT = 23, 2400.0, 1800.0, 1.0
T0, T1 = 1800.0, 5400.0
SIGNALS = ["sump.level_m", "methane.concentration_pct", "pump.energized", "controller.methane_input_pct"]

conditions = rc.Conditions(scenario="high_methane", horizon_s=7200.0)
fault = {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(ONSET), ConstantTime(DURATION), name="methane_readings_lost")}
fail_safe = rc.Architecture(methane_stale_policy="fail_safe_on_timeout")
hold_last = rc.Architecture(methane_stale_policy="hold_last")
free, safe = rc.simulate_pair(fail_safe, fault, conditions, seed=SEED, record=SIGNALS)
free2, hold = rc.simulate_pair(hold_last, fault, conditions, seed=SEED, record=SIGNALS)
assert all(np.array_equal(free.signal(s)[1], free2.signal(s)[1]) for s in SIGNALS), "without the fault the two policies behave identically"
assert free.provenance["exogenous_scenario_id"] == safe.provenance["exogenous_scenario_id"] == hold.provenance["exogenous_scenario_id"]

t = free.signal("sump.level_m")[0]
minutes = t / 60.0
win = (t >= T0) & (t <= T1)
runs = [("without the fault", free, NEUTRAL), ("fault, fail-safe", safe, BLUE), ("fault, hold-last", hold, ORANGE)]

fig, axes = plt.subplots(3, 1, figsize=(COLUMN_IN, 3.75), sharex=True, gridspec_kw={"height_ratios": [1.05, 1.0, 0.62], "hspace": 0.20})
for ax in axes:
    ax.axvspan(ONSET / 60, (ONSET + DURATION) / 60, color=FAULT_BAND, lw=0, zorder=0)
    ax.grid(axis="x", visible=False)

# (a) water level
ax = axes[0]
for label, r, colour in runs:
    ax.plot(minutes[win], r.signal("sump.level_m")[1][win], color=colour, zorder=3 if r is not free else 2)
ax.set_ylabel("water level [m]")
ax.set_ylim(0.8, 4.1)
ax.add_patch(plt.Rectangle((0.0, 1.045), 0.045, 0.07, transform=ax.transAxes, facecolor=FAULT_BAND, edgecolor=MUTED, lw=0.4, clip_on=False))
ax.text(0.06, 1.08, "fault active: no methane readings reach the controller", transform=ax.transAxes, color=INK2, fontsize=6.8, va="center")
ax.text(47.5, 3.50, "fault, fail-safe", color=INK, fontsize=7, va="center")
ax.text(60.5, 2.62, "without the fault", color=INK, fontsize=7, va="center")
ax.text(40.6, 1.10, "fault, hold-last", color=INK, fontsize=7, va="center")

# (b) methane: the truth (same in all three executions) and what the controller is told
ax = axes[1]
ax.plot(minutes[win], free.signal("methane.concentration_pct")[1][win], color=INK, lw=1.0, zorder=3)
tr, vr = safe.signal("controller.methane_input_pct")
sel = (tr >= T0) & (tr <= T1)
ax.plot(tr[sel] / 60, vr[sel], ls="none", marker="o", ms=1.7, mfc=AQUA, mec="none", zorder=4)
ax.axhline(LEVEL_PCT, color=MUTED, lw=0.6, zorder=1)
ax.text(T1 / 60 - 0.3, LEVEL_PCT + 0.03, f"{LEVEL_PCT:.1f} %", color=INK2, fontsize=6.6, ha="right", va="bottom")
ax.set_ylabel("methane [% vol.]")
ax.set_ylim(0.2, 2.0)
ax.plot([71.4, 73.6], [1.82, 1.82], color=INK, lw=1.0)
ax.text(74.4, 1.82, "true concentration", color=INK, fontsize=6.8, va="center")
ax.plot([72.5], [1.52], ls="none", marker="o", ms=2.2, mfc=AQUA, mec="none")
ax.text(74.4, 1.52, "readings reaching\nthe controller", color=INK, fontsize=6.8, va="center", linespacing=0.95)

# (c) motor energized, one strip per execution; where it is energized at or above the level, marked
ax = axes[2]
ax.grid(False)
methane = free.signal("methane.concentration_pct")[1]
for row, (label, r, colour) in enumerate(reversed(runs)):
    en = r.signal("pump.energized")[1] & win
    edges = np.flatnonzero(np.diff(np.concatenate([[0], en.astype(int), [0]])))
    for a, b in zip(edges[::2], edges[1::2]):
        ax.broken_barh([(t[a] / 60 - 1 / 60, (b - a) / 60)], (row - 0.30, 0.60), facecolors=colour, lw=0)
    bad = en & (methane >= LEVEL_PCT)
    edges = np.flatnonzero(np.diff(np.concatenate([[0], bad.astype(int), [0]])))
    for a, b in zip(edges[::2], edges[1::2]):
        ax.broken_barh([(t[a] / 60 - 1 / 60, (b - a) / 60)], (row - 0.44, 0.10), facecolors=CRITICAL, lw=0)
    if bad.any():
        ax.text(t[np.flatnonzero(bad)[-1]] / 60 + 0.6, row - 0.40, f"energized at ≥ {LEVEL_PCT:.1f} %: {int(bad.sum())} s", color=CRITICAL, fontsize=6.6, va="center")
ax.set_yticks(range(3))
ax.set_yticklabels(["hold-last", "fail-safe", "no fault"])
ax.set_ylim(-0.66, 2.55)
ax.tick_params(axis="y", length=0)
ax.set_xlabel("time [min]")
ax.set_xlim(T0 / 60, T1 / 60 + 0.3)
ax.set_ylabel("motor\nenergized", labelpad=2)
for ax, tag in zip(axes, "abc"):
    ax.text(0.012, 0.90, f"({tag})", transform=ax.transAxes, fontsize=7.5, fontweight="bold", va="center", ha="left", color=INK)
fig.align_ylabels(axes)
save(fig, "fig2_matched_execution")

for label, r, _ in runs[1:]:
    a = r.faults.activation("methane_readings_lost")
    print(f"{label}: fault activated {a.activated_s:g} s, deactivated {a.deactivated_s:g} s, messages suppressed {a.modified_count}; "
          f"peak level {r.metrics['peak_water_level_m']:.2f} m, energized at >= 1 %: {r.metrics['motor_energized_above_1pct_s']:.0f} s, "
          f"water removed {r.metrics['water_removed_m3']:.1f} m3")
print(f"without the fault: peak level {free.metrics['peak_water_level_m']:.2f} m, energized at >= 1 %: {free.metrics['motor_energized_above_1pct_s']:.0f} s, "
      f"water removed {free.metrics['water_removed_m3']:.1f} m3; exogenous scenario {free.provenance['exogenous_scenario_id']}")
