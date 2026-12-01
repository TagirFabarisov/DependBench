"""Figure 4: two checks of the physical model against values computed independently of the simulator.
(a) methane concentration against the closed-form solution, for three physics steps;
(b) rotor speed and discharge after the motor loses its supply, against the first-order law and the pump curve.

    python paper/figures/fig4_physics_check.py
"""
import math

import numpy as np
from fiblock import ConstantTime, Deterministic, FaultInjector, StuckAt

import riskcps as rc
from style import AQUA, BLUE, COLUMN_IN, INK, INK2, MUTED, ORANGE, plt, save

V, Q, q = 300.0, 0.9, 0.0045                      # station volume [m3], air flow [m3/s], background methane [m3/s]
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(COLUMN_IN, 1.72), gridspec_kw={"wspace": 0.42})

# (a) methane from zero, no release events
closed = lambda t: 100.0 * q / (Q + q) * (1.0 - np.exp(-(Q + q) * t / V))
tt = np.linspace(0, 1800, 400)
ax1.plot(tt / 60, closed(tt), color=INK, lw=1.0, zorder=2, label="closed form")
worst = 0.0
for dt, colour, marker, offset in ((0.5, BLUE, "o", 0), (1.0, ORANGE, "s", 100), (2.0, AQUA, "^", 200)):
    cond = rc.Conditions(horizon_s=1800.0, physics_dt_s=dt, stochastic_releases=False, initial_methane_pct=0.0)
    t, c = rc.simulate(conditions=cond, seed=1, record=["methane.concentration_pct"]).signal("methane.concentration_pct")
    worst = max(worst, float(np.abs(c - closed(t)).max()))
    pick = np.isin(t, np.arange(100 + offset, 1800, 300))
    ax1.plot(t[pick] / 60, c[pick], ls="none", marker=marker, ms=3.2, mfc=colour, mec="white", mew=0.3, label=f"step {dt:g} s", zorder=3)
ax1.set_xlabel("time [min]")
ax1.set_ylabel("methane [% vol.]")
ax1.set_ylim(0, 0.56)
ax1.legend(loc="lower right", handletextpad=0.1, labelspacing=0.2, borderaxespad=0.1)

# (b) supply lost at 200 s while the command stays ON
cond = rc.Conditions(horizon_s=400.0, initial_level_m=2.5, initial_methane_pct=0.2, stochastic_releases=False, inflow_std_m3_s=0.0,
                     overrides={"sump.surge_rate_per_s": 0.0})
cut = {"pump.power_available": FaultInjector(StuckAt(False), Deterministic(200.0), ConstantTime(100.0), name="supply_lost")}
r = rc.simulate(rc.Architecture(), cond, cut, seed=1, record=["pump.speed_fraction", "pump.discharge_m3_s"])
t, speed = r.signal("pump.speed_fraction")
flow = r.signal("pump.discharge_m3_s")[1] / 0.02
w = (t >= 196) & (t <= 214)
s = np.linspace(0, 14, 200)
law = np.exp(-s / 5.0)                                                    # first-order decay, time constant 5 s
curve = np.sqrt(np.maximum(12.0 * law ** 2 - 4.0, 0.0) / 8.0)            # pump curve against the static head
ax2.plot(200 + s, law, color=INK, lw=0.9, zorder=2)
ax2.plot(200 + s, curve, color=INK, lw=0.9, zorder=2)
ax2.plot(t[w], speed[w], ls="none", marker="o", ms=3.0, mfc=BLUE, mec="white", mew=0.3, zorder=3)
ax2.plot(t[w] - 0.5, flow[w], ls="none", marker="s", ms=3.0, mfc=ORANGE, mec="white", mew=0.3, zorder=3)     # a step's mean, drawn at its middle
ax2.axhline(math.sqrt(4.0 / 12.0), color=MUTED, lw=0.6, zorder=1)
ax2.text(213.8, math.sqrt(4.0 / 12.0) + 0.03, "cut-off speed", fontsize=6.6, color=INK2, ha="right")
ax2.text(205.2, 0.47, "speed", fontsize=7, color=INK)
ax2.text(200.3, 0.10, "discharge", fontsize=7, color=INK)
ax2.set_xlabel("time [s]")
ax2.set_ylabel("fraction of rated value")
ax2.set_xlim(196, 214)
ax2.set_ylim(-0.04, 1.08)
ax2.set_xticks([200, 205, 210])
ax2.text(200.3, 1.02, "supply lost", fontsize=6.6, color=INK2, va="center")
ax2.axvline(200, color=MUTED, lw=0.6, zorder=1)
for ax, tag in ((ax1, "a"), (ax2, "b")):
    ax.text(-0.30, 1.04, f"({tag})", transform=ax.transAxes, fontsize=7.5, fontweight="bold", va="bottom", color=INK)
save(fig, "fig4_physics_check")
k = np.arange(1, 15)
i200 = int(np.flatnonzero(t == 200.0)[0])
print(f"(a) largest difference between simulation and closed form over three steps: {worst:.1e} % methane")
print(f"(b) largest difference between simulated speed and exp(-t/5): {np.abs(speed[i200 + k] - np.exp(-k / 5.0)).max():.1e}")
