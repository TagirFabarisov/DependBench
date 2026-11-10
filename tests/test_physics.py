"""Physical model of the default (illustrative) profile. Acceptance: PHY-01 .. PHY-09.

Reference values are computed here independently of the production code (closed forms written out again,
a fourth-order Runge-Kutta integration, sums over recorded signals). Tolerance for balances, as agreed in
specification 09 §9.3: |residual| <= 1e-9 * max(1, volume processed)."""
import math

import numpy as np
import pytest
from fiblock import Bias, ConstantTime, Deterministic, FaultInjector, Gain, StuckAt

import riskcps as rc
from riskcps.components import first_order, methane_step, pump_flow

V, Q, q = 300.0, 0.9, 0.0045          # the illustrative profile: station volume, air flow, background methane


def tol(total):
    return 1e-9 * max(1.0, abs(total))


def at(onset, duration):
    return Deterministic(float(onset)), ConstantTime(float(duration))


# ------------------------------------------------------------------------------------------ water
WATER = ["sump.level_m", "sump.inflow_total_m3_s", "sump.inflow_background_m3_s", "pump.discharge_m3_s", "sump.surge_m3"]


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_PHY01_water_is_conserved_over_a_long_run_with_surges_and_pumping(seed):
    cond = rc.Conditions(horizon_s=14400.0, overrides={"sump.surge_rate_per_s": 1.0 / 900.0})
    r = rc.simulate(conditions=cond, seed=seed, record=WATER)
    m = r.metrics
    assert abs(m["water_balance_residual_m3"]) <= tol(m["water_incoming_m3"])
    level, total, out = r.signal("sump.level_m")[1], r.signal("sump.inflow_total_m3_s")[1], r.signal("pump.discharge_m3_s")[1]
    area, h0 = cond.environment_values()["sump.area_m2"], r.details["initial"]["water_level_m"]
    independent = area * (level[-1] - h0) - (total.sum() - out.sum()) * 1.0
    assert abs(independent) <= tol(total.sum())
    assert abs(total.sum() - m["water_incoming_m3"]) <= tol(m["water_incoming_m3"]) and abs(out.sum() - m["water_removed_m3"]) <= tol(m["water_removed_m3"])
    assert m["water_removed_m3"] > 0 and len(r.details["surges"]) > 0 and level.min() >= 0.0


def test_PHY01_total_inflow_includes_surges_and_the_background_is_kept_apart():
    r = rc.simulate(conditions=rc.Conditions(horizon_s=7200.0, overrides={"sump.surge_rate_per_s": 1.0 / 600.0}), seed=5, record=WATER)
    total, bg = r.signal("sump.inflow_total_m3_s")[1], r.signal("sump.inflow_background_m3_s")[1]
    surge_volume = sum(v for _, v in r.details["surges"])
    assert surge_volume > 0 and abs((total - bg).sum() * 1.0 - surge_volume) <= tol(surge_volume)
    ts, vs = r.signal("sump.surge_m3")
    assert abs(vs.sum() - surge_volume) <= tol(surge_volume) and len(r.events(kind="surge")) == len(ts)


def test_PHY01_an_empty_sump_gives_no_negative_level_and_no_water_from_nowhere():
    cond = rc.Conditions(horizon_s=1800.0, initial_level_m=0.05, inflow_mean_m3_s=0.0005, inflow_std_m3_s=0.0, stochastic_releases=False,
                         initial_methane_pct=0.2, overrides={"sump.surge_rate_per_s": 0.0})
    forced_on = {"controller.command": FaultInjector(StuckAt(True), *at(0, 1800), name="forced_on")}
    r = rc.simulate(conditions=cond, faults=forced_on, seed=1, record=WATER + ["pump.energized"])
    level, total, out = r.signal("sump.level_m")[1], r.signal("sump.inflow_total_m3_s")[1], r.signal("pump.discharge_m3_s")[1]
    assert r.signal("pump.energized")[1].sum() > 1000, "the motor runs although the sump is empty"
    assert level.min() == 0.0 and (level >= 0.0).all()
    before = np.concatenate([[0.05], level[:-1]])
    assert (out * 1.0 <= before * 10.0 + total * 1.0 + 1e-12).all(), "never more removed than present"
    assert abs(r.metrics["water_balance_residual_m3"]) <= tol(r.metrics["water_incoming_m3"])
    assert r.metrics["water_removed_m3"] <= 0.05 * 10.0 + r.metrics["water_incoming_m3"] + 1e-12


# ---------------------------------------------------------------------------------------- methane
def rk4(c, Q_, q_, h, n=4000):
    """Independent integration of V dc/dt = q - (Q + q) c together with dE/dt = (Q + q) c (methane exhausted);
    returns (c_end, E_end)."""
    def f(y):
        return np.array([(q_ - (Q_ + q_) * y[0]) / V, (Q_ + q_) * y[0]])
    y, step = np.array([c, 0.0]), h / n
    for _ in range(n):
        k1 = f(y); k2 = f(y + step * k1 / 2); k3 = f(y + step * k2 / 2); k4 = f(y + step * k3)
        y = y + step * (k1 + 2 * k2 + 2 * k3 + k4) / 6
    return float(y[0]), float(y[1])


@pytest.mark.parametrize("c0,Q_,q_,h", [(0.0, Q, q, 600.0), (0.02, Q, 0.0, 300.0), (0.004, 0.0, q, 500.0), (0.01, 0.27, 0.02, 45.5)])
def test_PHY02_exact_methane_step_agrees_with_an_independent_integration(c0, Q_, q_, h):
    c1, exhausted = methane_step(c0, Q_, q_, V, h)
    ref_c, ref_out = rk4(c0, Q_, q_, h)
    assert abs(c1 - ref_c) < 1e-12 and abs(exhausted - ref_out) < 1e-9
    assert abs(V * (c1 - c0) - (q_ * h - exhausted)) < 1e-12, "content change = emitted - exhausted"
    assert 0.0 <= c1 <= 1.0


def test_PHY02_no_air_and_no_methane_flow_leaves_the_concentration_unchanged():
    assert methane_step(0.0123, 0.0, 0.0, V, 1000.0) == (0.0123, 0.0)
    cond = rc.Conditions(horizon_s=600.0, stochastic_releases=False, initial_methane_pct=0.7, overrides={"methane.background_m3_s": 0.0})
    no_air = {"ventilation.available": FaultInjector(StuckAt(False), *at(0, 600), name="no_air")}
    c = rc.simulate(conditions=cond, faults=no_air, seed=1, record=["methane.concentration_pct"]).signal("methane.concentration_pct")[1]
    assert np.allclose(c, 0.7, rtol=0, atol=1e-13)


@pytest.mark.parametrize("dt", [0.5, 1.0, 2.0])
def test_PHY02_closed_form_at_600_s_for_every_step_size(dt):
    expected_pct = 100.0 * (q / (Q + q)) * (1.0 - math.exp(-((Q + q) / V) * 600.0))        # specification 12 §12.4
    cond = rc.Conditions(horizon_s=600.0, physics_dt_s=dt, stochastic_releases=False, initial_methane_pct=0.0)
    r = rc.simulate(conditions=cond, seed=1, record=["methane.concentration_pct"])
    t, c = r.signal("methane.concentration_pct")
    assert t[-1] == 600.0 and abs(c[-1] - expected_pct) < 1e-12
    assert abs(expected_pct - 0.41601) < 1e-5, "the number quoted in the README"
    closed = 100.0 * (q / (Q + q)) * (1.0 - np.exp(-((Q + q) / V) * t))
    assert np.abs(c - closed).max() < 1e-12


def test_PHY02_equilibrium_bounds_and_percent_fraction_conversion():
    cond = rc.Conditions(horizon_s=20000.0, stochastic_releases=False, initial_methane_pct=3.0)
    r = rc.simulate(conditions=cond, seed=1, record=["methane.concentration_pct"])
    c = r.signal("methane.concentration_pct")[1]
    assert abs(c[-1] - 100.0 * q / (Q + q)) < 1e-9 and abs(100.0 * q / (Q + q) - 0.49751) < 1e-4
    assert (np.diff(c[:5000]) < 0).all() and (np.diff(c) <= 0).all() and c.min() > 0 and c.max() <= 3.0, \
        "monotone approach from above, always within [0, 100] %"
    assert r.registry["methane.concentration_pct"].unit == "%" and r.metrics["peak_methane_pct"] == 3.0
    assert r.metrics["final_methane_pct"] == c[-1]
    with pytest.raises(rc.InvalidConditions):
        rc.Conditions(initial_methane_pct=120.0)


@pytest.mark.parametrize("failed", [False, True])
@pytest.mark.parametrize("seed", [1, 4])
def test_PHY03_methane_balance_for_nominal_and_failed_ventilation(seed, failed):
    cond = rc.Conditions(scenario="high_methane", horizon_s=7200.0)
    faults = {"ventilation.available": FaultInjector(StuckAt(False), *at(1800, 1800), name="vent_off")} if failed else None
    r = rc.simulate(conditions=cond, faults=faults, seed=seed, record=["methane.concentration_pct", "methane.emission_m3_s", "ventilation.actual_m3_s"])
    m = r.metrics
    assert abs(m["methane_mass_balance_residual_m3"]) <= tol(m["methane_emitted_m3"])
    c = r.signal("methane.concentration_pct")[1]
    content_change = V * (c[-1] - r.details["initial"]["methane_pct"]) / 100.0
    assert abs(content_change - (m["methane_emitted_m3"] - m["methane_exhausted_m3"])) <= tol(m["methane_emitted_m3"])
    emitted = q * 7200.0 + sum(e["rate_m3_s"] * (min(e["onset_s"] + e["duration_s"], 7200.0) - e["onset_s"]) for e in r.details["releases"])
    assert abs(emitted - m["methane_emitted_m3"]) <= tol(emitted) and abs(r.signal("methane.emission_m3_s")[1].sum() - emitted) <= tol(emitted)
    air = r.signal("ventilation.actual_m3_s")[1]
    assert abs(air.sum() - m["ventilation_air_volume_m3"]) <= tol(air.sum())
    assert (air[1800:3600] == 0.0).all() if failed else (air == Q).all()
    assert len(r.details["releases"]) >= 3 and 0.0 <= c.min() and c.max() <= 100.0


def test_PHY04_overlapping_releases_add_and_a_later_one_never_changes_an_earlier_one():
    cond = rc.Conditions(horizon_s=300.0, stochastic_releases=False, initial_methane_pct=0.0, release_events=[(0.0, 120.0, 1.0), (60.0, 120.0, 0.1)],
                         overrides={"methane.background_m3_s": 0.0})
    r = rc.simulate(conditions=cond, seed=1, record=["methane.emission_m3_s"])
    e = r.signal("methane.emission_m3_s")[1]
    assert np.allclose(e[:60], 1.0 / 120.0, rtol=1e-14) and np.allclose(e[60:120], 1.1 / 120.0, rtol=1e-14)
    assert np.allclose(e[120:180], 0.1 / 120.0, rtol=1e-14) and (e[180:] == 0.0).all(), "first release ends at 120 s, second at 180 s"
    assert abs(e.sum() - 1.1) < 1e-12 and abs(r.metrics["methane_emitted_m3"] - 1.1) < 1e-12
    alone = rc.simulate(conditions=cond.replace(release_events=[(0.0, 120.0, 1.0)]), seed=1, record=["methane.emission_m3_s"])
    assert np.allclose(alone.signal("methane.emission_m3_s")[1][:60], e[:60], rtol=0, atol=0)
    assert [(x.after["event_id"], x.time_s, x.after["total_volume_m3"]) for x in r.events(kind="release_start")] == [
        ("scheduled-0001", 0.0, 1.0), ("scheduled-0002", 60.0, 0.1)]
    assert abs(r.metrics["methane_mass_balance_residual_m3"]) < 1e-12


def test_PHY05_the_same_source_schedule_gives_the_same_trajectory_at_half_and_double_step():
    events = [(100.3, 120.0, 1.0), (150.7, 45.5, 0.4), (500.0, 10.0, 2.0)]
    schedule = [(200.0, 0.3), (400.0, 0.9)]
    runs = {}
    for dt in (0.5, 1.0, 2.0):
        cond = rc.Conditions(horizon_s=900.0, physics_dt_s=dt, stochastic_releases=False, initial_methane_pct=0.4, release_events=events,
                             ventilation_schedule=schedule)
        r = rc.simulate(conditions=cond, seed=1, record=["methane.concentration_pct"])
        t, c = r.signal("methane.concentration_pct")
        runs[dt] = (dict(zip(t.tolist(), c.tolist())), r)
    common = sorted(set(runs[2.0][0]))
    for dt in (0.5, 1.0):
        diff = max(abs(runs[dt][0][t] - runs[2.0][0][t]) for t in common)
        assert diff < 1e-12, f"dt={dt}: exact sub-steps agree to rounding ({diff:.2e})"
    assert len({r.provenance["source_event_digest"] for _, r in runs.values()}) == 1
    assert all(abs(r.metrics["methane_mass_balance_residual_m3"]) < 1e-11 for _, r in runs.values())


def test_PHY05_stochastic_source_events_do_not_depend_on_the_time_grid():
    events = {dt: rc.generate_exogenous(rc.Conditions(scenario="high_methane", horizon_s=36000.0, physics_dt_s=dt), 11) for dt in (0.5, 1.0, 2.0)}
    assert len({e.source_event_digest for e in events.values()}) == 1 and len(events[1.0].releases) > 3
    assert events[0.5].surges == events[1.0].surges == events[2.0].surges
    caps = [e.total_volume_m3 for x in (rc.generate_exogenous(rc.Conditions(scenario="high_methane", horizon_s=72000.0), s) for s in range(20)) for e in x.releases]
    assert max(caps) == 4.5 and min(caps) > 0 and sum(v == 4.5 for v in caps) > 0, "volume = min(Exp(1.5 m3), 4.5 m3)"
    assert abs(np.mean(caps) - 1.5 * (1 - math.exp(-3.0))) < 0.08, "mean of the capped exponential"


def autocorrelation(x, lag):
    x = x - x.mean()
    return float((x[:-lag] * x[lag:]).mean() / x.var())


def test_PHY06_inflow_correlation_and_surge_rate_are_the_same_in_physical_time_for_every_step():
    tau = -1.0 / math.log(0.99)
    expected = math.exp(-60.0 / tau)                       # correlation at a 60 s lag: 0.547
    horizon, rate = 400000.0, 1.0 / 600.0
    for dt in (0.5, 1.0, 2.0):
        exo = rc.generate_exogenous(rc.Conditions(horizon_s=horizon, physics_dt_s=dt, overrides={"sump.surge_rate_per_s": rate}), 3)
        x = exo.inflow_m3_s
        assert abs(autocorrelation(x, int(round(60.0 / dt))) - expected) < 0.04, f"dt={dt}"      # sampling error envelope
        assert abs(x.mean() - 0.005) < 2e-4 and abs(x.std() - 0.002) < 1.5e-4 and x.min() >= 0.0
        n = len(exo.surges)
        assert abs(n - rate * horizon) < 4 * math.sqrt(rate * horizon), f"dt={dt}: {n} surges"
        assert abs(exo.surge_m3.sum() - sum(v for _, v in exo.surges)) < 1e-9
    legacy = {dt: autocorrelation(rc.generate_exogenous(rc.Conditions(profile="legacy_2026", horizon_s=horizon, physics_dt_s=dt), 3).inflow_m3_s,
                                  int(round(60.0 / dt))) for dt in (0.5, 2.0)}
    assert legacy[2.0] - legacy[0.5] > 0.3, "the legacy per-step persistence depends on the step (audit D2), kept in the legacy profile only"
    with pytest.raises(rc.InvalidConditions, match="exceeds 1"):
        rc.Conditions(profile="legacy_2026", physics_dt_s=2.0, overrides={"sump.surge_rate_per_s": 0.6})


# ------------------------------------------------------------------------------------ ventilation
def test_PHY07_a_ventilation_fault_changes_methane_but_not_the_release_schedule():
    cond = rc.Conditions(scenario="high_methane", horizon_s=5400.0)
    fault = {"ventilation.actual_m3_s": FaultInjector(Gain(0.3), *at(900, 1800), name="weak_air")}
    nominal, faulty = rc.simulate_pair(None, fault, cond, seed=6, record=["methane.concentration_pct", "ventilation.actual_m3_s", "methane.emission_m3_s"])
    cn, cf = nominal.signal("methane.concentration_pct")[1], faulty.signal("methane.concentration_pct")[1]
    assert np.array_equal(cn[:900], cf[:900]) and (cf[900:] > cn[900:]).all(), "less air, more methane, from the first faulted step on"
    assert np.array_equal(nominal.signal("methane.emission_m3_s")[1], faulty.signal("methane.emission_m3_s")[1])
    assert nominal.provenance["source_event_digest"] == faulty.provenance["source_event_digest"]
    assert nominal.details["releases"] == faulty.details["releases"] and len(nominal.details["releases"]) > 0
    air = faulty.signal("ventilation.actual_m3_s")[1]
    assert np.allclose(air[900:2700], 0.27) and (air[:900] == 0.9).all() and (air[2700:] == 0.9).all()
    assert abs(faulty.metrics["methane_mass_balance_residual_m3"]) <= tol(faulty.metrics["methane_emitted_m3"])
    assert faulty.metrics["ventilation_air_volume_m3"] < nominal.metrics["ventilation_air_volume_m3"]


def test_PHY07_air_flow_is_never_negative_and_never_above_the_rating_raw_value_kept():
    cond = rc.Conditions(horizon_s=900.0)
    for fault, low, high in ((Bias(-5.0), -4.1, 0.0), (Gain(3.0), 2.7, 0.9)):
        r = rc.simulate(conditions=cond, faults={"ventilation.actual_m3_s": FaultInjector(fault, *at(300, 300), name="f")}, seed=1,
                        record=["ventilation.actual_m3_s", "ventilation.raw_actual_m3_s"])
        actual, raw = r.signal("ventilation.actual_m3_s")[1], r.signal("ventilation.raw_actual_m3_s")[1]
        assert actual.min() >= 0.0 and actual.max() <= 0.9 and np.allclose(raw[300:600], low) and np.allclose(actual[300:600], high)
        ev = r.events(kind="actual_flow_saturated")
        assert len(ev) == 1 and ev[0].caused_by == ("f",) and abs(ev[0].before - low) < 1e-12 and ev[0].after == high
        assert r.details["ventilation"]["saturated_steps"] == 300


def test_ventilation_request_schedule_and_first_order_response():
    cond = rc.Conditions(horizon_s=600.0, ventilation_schedule=[(100.0, 0.45), (300.0, 2.0)])
    r = rc.simulate(conditions=cond, seed=1, record=["ventilation.request_m3_s", "ventilation.actual_m3_s"])
    req, act = r.signal("ventilation.request_m3_s")[1], r.signal("ventilation.actual_m3_s")[1]
    assert (req[:100] == 0.9).all() and (req[100:300] == 0.45).all() and (req[300:] == 2.0).all()
    assert (act[100:300] == 0.45).all() and (act[300:] == 0.9).all(), "a request above the rating gives the rated flow"
    assert [e.time_s for e in r.events(kind="scheduled_request")] == [100.0, 300.0]
    slow = rc.simulate(rc.Architecture(overrides={"ventilation.response_time_s": 60.0}), cond, seed=1, record=["ventilation.actual_m3_s"])
    a = slow.signal("ventilation.actual_m3_s")[1]
    assert (np.diff(a[100:300]) < 0).all() and a[299] > 0.45, "first-order approach to the new request"
    end_of_step_160 = first_order(0.9, 0.45, 60.0, 60.0)
    assert abs(a[159] - (0.45 + (first_order(0.9, 0.45, 60.0, 59.0) - 0.45) * (1 - math.exp(-1 / 60.0)) * 60.0)) < 1e-12 and a[159] > end_of_step_160


# ------------------------------------------------------------------------------------------- pump
PUMP = ["pump.command", "pump.energized", "pump.speed_fraction", "pump.discharge_m3_s", "pump.power_kw", "pump.hydraulic_active"]
STEADY = dict(horizon_s=400.0, initial_level_m=2.5, initial_methane_pct=0.2, stochastic_releases=False, inflow_std_m3_s=0.0,
              overrides={"sump.surge_rate_per_s": 0.0})


def test_PHY09_pump_curve_cut_off_speed_and_duty_point():
    H0, Hs, Qr = 12.0, 4.0, 0.02
    reference = lambda r: Qr * math.sqrt(max(H0 * r * r - Hs, 0.0) / (H0 - Hs))
    assert pump_flow(1.0, Qr, H0, Hs) == Qr
    cut_off = math.sqrt(Hs / H0)
    assert abs(cut_off - 0.57735) < 1e-5 and pump_flow(cut_off - 1e-9, Qr, H0, Hs) == 0.0 and pump_flow(cut_off + 1e-6, Qr, H0, Hs) > 0.0
    for r in (0.0, 0.3, 0.6, 0.75, 0.9, 1.0):
        assert abs(pump_flow(r, Qr, H0, Hs) - reference(r)) < 1e-15
    assert abs(pump_flow(0.5, Qr, H0, 0.0) - 0.5 * Qr) < 1e-15, "without static head the flow is proportional to the speed"
    with pytest.raises(rc.InvalidArchitecture, match="shutoff_head"):
        rc.simulate(rc.Architecture(overrides={"pump.static_head_m": 12.0}), seed=1)


@pytest.mark.parametrize("variant,rated,tau,power", [("standard", 0.02, 5.0, 5.0), ("large", 0.03, 8.0, 8.0)])
def test_PHY08_PHY09_speed_discharge_and_energy_through_start_and_loss_of_supply(variant, rated, tau, power):
    cut = {"pump.power_available": FaultInjector(StuckAt(False), *at(200, 100), name="no_supply")}
    r = rc.simulate(rc.Architecture(pump=variant), rc.Conditions(**STEADY), cut, seed=1, record=PUMP)
    cmd, en, speed, flow, kw = (r.signal(n)[1] for n in PUMP[:5])
    start = int(np.flatnonzero(en)[0])
    # start: speed rises as 1 - exp(-t / tau); no discharge below the cut-off speed; rated flow at full speed
    k = np.arange(1, 40)
    assert np.allclose(speed[start:start + 39], 1.0 - np.exp(-k / tau), atol=1e-12)
    below = speed[start:start + 39] < math.sqrt(4.0 / 12.0)
    assert below.any() and (flow[start:start + 39][below] == 0.0).all()
    assert abs(speed[199] - 1.0) < 1e-6 and abs(flow[199] - rated) < 1e-7
    # supply lost at 200 s while the command stays ON: three different signals
    window = slice(200, 300)
    assert cmd[window].all() and not en[window].any(), "commanded ON, not energized"
    assert flow[200] > 0.0 and not en[200], "still discharging while not energized (coast-down)"
    assert (np.diff(speed[199:300]) < 0).all() and np.allclose(speed[200:230], np.exp(-np.arange(1, 31) / tau), atol=1e-6)
    coast = flow[200:300]
    assert coast[0] < rated and (np.diff(coast) <= 0).all() and coast.min() == 0.0 and (coast >= 0).all(), "declining, never a plateau"
    steps_to_zero = int(np.flatnonzero(coast == 0.0)[0])
    assert steps_to_zero <= math.ceil(tau * math.log(1.0 / math.sqrt(4.0 / 12.0))) + 1, "flow stops when the speed passes the cut-off"
    # electrical input only while energized; energy = integral of that input
    assert (kw[~en] == 0.0).all() and (kw[en] == power).all()
    energy = kw.sum() * 1.0 / 3600.0
    assert abs(r.metrics["pump_electrical_energy_kwh"] - energy) < 1e-12 and abs(energy - power * r.metrics["motor_energized_s"] / 3600.0) < 1e-12
    assert r.metrics["pump_electrical_energy_kwh"] >= 0 and r.metrics["pump_discharging_s"] > r.metrics["motor_energized_s"] - 10


def test_PHY09_the_legacy_full_flow_plateau_exists_only_in_the_legacy_profile():
    cut = {"pump.power_available": FaultInjector(StuckAt(False), *at(200, 100), name="no_supply")}
    new = rc.simulate(rc.Architecture(), rc.Conditions(**STEADY), cut, seed=1, record=PUMP)
    old = rc.simulate(rc.Architecture.legacy(), rc.Conditions(profile="legacy_2026", **STEADY), cut, seed=1, record=PUMP)
    en_old, flow_old = old.signal("pump.energized")[1], old.signal("pump.discharge_m3_s")[1]
    off = int(np.flatnonzero(~en_old[1:] & en_old[:-1])[0]) + 1
    assert (flow_old[off:off + 15] == 0.02).all() and flow_old[off + 15] == 0.0, "legacy: 15 s at full flow without power"
    en_new, flow_new = new.signal("pump.energized")[1], new.signal("pump.discharge_m3_s")[1]
    off = int(np.flatnonzero(~en_new[1:] & en_new[:-1])[0]) + 1
    assert (flow_new[off:off + 15] < 0.02).all() and (flow_new[off + 4:off + 15] == 0.0).all(), "default: no plateau"
    assert new.provenance["model_profile"]["id"] == "minepump_v2_illustrative" and old.provenance["model_profile"]["provenance_status"] == "legacy_unvalidated"


def test_capacity_fault_scales_the_discharge_and_a_negative_capacity_is_recorded_as_saturated():
    half = {"pump.capacity_m3_s": FaultInjector(Gain(0.5), *at(100, 100), name="half")}
    r = rc.simulate(conditions=rc.Conditions(**STEADY), faults=half, seed=1, record=PUMP)
    flow = r.signal("pump.discharge_m3_s")[1]
    assert np.allclose(flow[100:200], 0.01, atol=1e-8) and abs(flow[250] - 0.02) < 1e-7
    neg = {"pump.capacity_m3_s": FaultInjector(Bias(-1.0), *at(100, 100), name="neg")}
    r = rc.simulate(conditions=rc.Conditions(**STEADY), faults=neg, seed=1, record=PUMP)
    assert (r.signal("pump.discharge_m3_s")[1][100:200] == 0.0).all() and len(r.events(kind="capacity_saturated")) == 1
