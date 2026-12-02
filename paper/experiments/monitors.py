"""The four temporal properties of the paper's experiments, evaluated with RTAMT on the true physical signals.

Signals, all on the per-step grid of an execution (sample k carries the time (k + 1) dt, dt = 1 s):
    h   true water level [m], value at the end of step k
    c   true methane concentration [% by volume], value at the end of step k
    u   motor electrically energized (1) or not (0) during step k (the interval that ends at that time)
So (h_k, c_k, u_k) are read at one time stamp; this is also how DependBench computes its own metric
"motor energized while methane >= 1 %", which test_monitors.py uses to check the alignment.

    P1  G(c < 1.0 or u = 0)                           methane safety
    P2  G(h <= 3.0)                                   flood prevention
    P3  G(c >= 1.0 -> F[0,5](u = 0))                  bounded methane-induced shutdown
    P4  G((h >= 2.6 and c < 0.6) -> F[0,30](u = 1))   high-water response

Robustness. The motor state has no physical unit, so it enters the formulas as a saturated signal: "off" is +K when
the motor is not energized and -K when it is ("on" the reverse), with K = 100, larger than any margin of the other
signals. The robustness of P1 and P3 is then a methane margin in % (or +K when the motor state alone decides), that of
P2 a level margin in m. P4's premise combines a level and a concentration, so its robustness mixes two units; it is
stored but the verdict and the response delays are what should be read for P4. Robustness values of different
properties are never combined.

Finite horizon. A response obligation that starts less than its bound before the end of the execution cannot be
judged. P3 and P4 are therefore judged on the instants whose whole window lies inside the execution; the number of
obligations in the unjudged tail is reported.

Verdicts are computed twice: from the sign of the RTAMT robustness and directly from the definition (NumPy). Both
are stored; they can differ only when a robustness is exactly zero.
"""
import numpy as np

K = 100.0
SIGNALS = ["sump.level_m", "methane.concentration_pct", "pump.energized"]
FORMULAS = {   # RTAMT text; for P3 and P4 the part inside G is monitored and G is taken over the judged instants
    "p1": "always((c < 1.0) or (off >= 0.0))",
    "p2": "always(h <= 3.0)",
    "p3": "(c >= 1.0) implies (eventually[0:5](off >= 0.0))",
    "p4": "((h >= 2.6) and (c < 0.6)) implies (eventually[0:30](on >= 0.0))",
}
BOUND = {"p3": 5, "p4": 30}     # in steps of 1 s
_SPECS = {}


def _spec(name):
    """The RTAMT monitor of one property (made once per process)."""
    if name not in _SPECS:
        import rtamt
        spec = rtamt.StlDiscreteTimeSpecification()
        spec.name = name
        for var in ("h", "c", "on", "off", "out"):
            spec.declare_var(var, "float")
        spec.set_sampling_period(1000, "ms", 0.1)
        spec.spec = "out = " + FORMULAS[name]
        spec.parse()
        _SPECS[name] = spec
    return _SPECS[name]


def rtamt_series(name, h, c, u):
    """Robustness of the monitored formula at every instant, by RTAMT."""
    on = np.where(u > 0.5, K, -K)
    trace = {"time": list(range(len(h))), "h": h.tolist(), "c": c.tolist(), "on": on.tolist(), "off": (-on).tolist()}
    spec = _spec(name)
    return np.array([value for _, value in spec.evaluate(trace)], dtype=float)


def _response(trigger, response, bound):
    """For a bounded response G(trigger -> F[0,bound] response) on samples: verdict over the judged instants,
    number of trigger samples, of separate trigger episodes, of trigger samples in the unjudged tail, and the longest
    observed delay in steps (inf if a judged obligation was not met before the end)."""
    n = len(trigger)
    judged = n - bound
    nxt = np.full(n + 1, np.inf)                      # index of the next sample at or after k with response true
    for k in range(n - 1, -1, -1):
        nxt[k] = k if response[k] else nxt[k + 1]
    delay = nxt[:n] - np.arange(n)
    idx = np.flatnonzero(trigger[:judged])
    worst = float(delay[idx].max()) if len(idx) else float("nan")
    satisfied = bool(len(idx) == 0 or worst <= bound)
    episodes = int(np.count_nonzero(trigger[1:] & ~trigger[:-1]) + int(trigger[0])) if n else 0
    return satisfied, int(np.count_nonzero(trigger)), episodes, int(np.count_nonzero(trigger[judged:])), worst


def evaluate(h, c, u, dt=1.0, use_rtamt=True):
    """All stored outcomes of the four properties for one execution (plain numbers)."""
    h, c, u = np.asarray(h, float), np.asarray(c, float), np.asarray(u, float)
    on = u > 0.5
    out = {}
    # P1, P2: invariants
    out["p1_sat_direct"] = bool(np.all((c < 1.0) | ~on))
    out["p2_sat_direct"] = bool(np.all(h <= 3.0))
    # P3, P4: bounded responses
    for name, trigger, response in (("p3", c >= 1.0, ~on), ("p4", (h >= 2.6) & (c < 0.6), on)):
        sat, samples, episodes, tail, worst = _response(trigger, response, BOUND[name])
        out[f"{name}_sat_direct"] = sat
        out[f"{name}_trigger_samples"] = samples
        out[f"{name}_trigger_episodes"] = episodes
        out[f"{name}_trigger_samples_unjudged_tail"] = tail
        out[f"{name}_vacuous"] = bool(samples - tail == 0)
        out[f"{name}_worst_delay_s"] = worst * dt
    if use_rtamt:
        out["p1_rob"] = float(rtamt_series("p1", h, c, u)[0])
        out["p2_rob"] = float(rtamt_series("p2", h, c, u)[0])
        for name in ("p3", "p4"):
            series = rtamt_series(name, h, c, u)
            out[f"{name}_rob"] = float(series[:len(series) - BOUND[name]].min())
        for name in ("p1", "p2", "p3", "p4"):
            rob = out[f"{name}_rob"]
            out[f"{name}_sat"] = bool(rob > 0.0 or (rob == 0.0 and out[f"{name}_sat_direct"]))
    return out
