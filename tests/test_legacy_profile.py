"""The ``legacy_2026`` profile against the reference executions stored before the consolidation
(``tests/fixtures/legacy_2026_baseline_3089a32.json``, produced by the code of commit 3089a32).

This shows that reorganising the code (one core, explicit event order, typed injection points, column
recording, fixed injection clock, derived fault seeds) did not change the old physics. It is a working aid
for the consolidation, not a claim about the default profile: the default profile is a different model with
its own version, and is not expected to agree with these numbers. Acceptance: API-05, M3."""
import hashlib
import json
import warnings
from pathlib import Path

import numpy as np
import pytest
from fiblock import Bias, ConstantTime, Deterministic, FaultInjector, Gain, PacketLoss, StuckAt

import riskcps as rc

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "legacy_2026_baseline_3089a32.json").read_text())
ARCHITECTURES = {
    "default": rc.Architecture.legacy(),
    "interlock": rc.Architecture.legacy(methane_interlock="local"),
    "shared_slow": rc.Architecture.legacy(comm_topology="shared", link="slow"),
    "interlock_precise_large": rc.Architecture.legacy(methane_interlock="local", methane_sensor="precise", water_sensor="precise",
                                                      interlock_sensor="precise", pump="large"),
}
SIGNALS = {"level": "sump.level_m", "methane": "methane.concentration_pct", "outflow": "pump.discharge_m3_s",
           "inflow": "sump.inflow_background_m3_s", "energized": "pump.energized", "operating": "pump.hydraulic_active",
           "commanded": "pump.command"}
LEGACY = rc.Conditions(profile="legacy_2026")


def faults_for(architecture, name):
    if name == "nominal":
        return None
    link = "link.sensors->controller" if architecture == "shared_slow" else "link.methane_sensor->controller"
    point, fault = {"methane_sensor_bias": ("methane_sensor.reading", Bias(-0.3)), "methane_link_loss": (link, PacketLoss(1.0)),
                    "pump_capacity_loss": ("pump.capacity", Gain(0.5)), "command_stuck_on": ("controller.command", StuckAt(1))}[name]
    return {point: FaultInjector(fault, Deterministic(FIXTURE["fault_onset_s"]), ConstantTime(FIXTURE["fault_duration_s"]), name=name)}


def digest(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()[:16]


def test_fixture_is_the_one_made_before_the_consolidation():
    assert FIXTURE["fixture"] == "legacy_2026_baseline_3089a32" and len(FIXTURE["runs"]) == 60 and "3089a32" in FIXTURE["code_of_commit"]
    assert FIXTURE["fiblock_commit"] == "7a32825"


@pytest.mark.parametrize("key", sorted(FIXTURE["runs"]))
def test_legacy_profile_reproduces_the_reference_execution(key):
    architecture, fault, seed = key.split("|")
    ref = FIXTURE["runs"][key]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)          # the fixture uses the point names of its time
        r = rc.simulate(ARCHITECTURES[architecture], LEGACY, faults_for(architecture, fault), seed=int(seed), record=list(SIGNALS.values()))
    assert r.provenance["model_profile"]["id"] == "legacy_2026" and r.provenance["model_profile"]["provenance_status"] == "legacy_unvalidated"
    for name, signal in SIGNALS.items():
        assert digest(r.signal(signal)[1]) == ref["digest"][name], f"{signal} differs from the reference execution"
    m = r.metrics
    assert m["final_water_level_m"] == ref["final_level_m"] and m["peak_methane_pct"] == ref["peak_methane_pct"]
    assert m["motor_energized_s"] == ref["energized_s"] and m["pump_electrical_energy_kwh"] == ref["energy_kwh"]
    assert abs(m["water_removed_m3"] - ref["removed_m3"]) <= 1e-9 * max(1.0, ref["removed_m3"])
    assert r.details["initial"] == {"water_level_m": ref["initial_level_m"], "methane_pct": ref["initial_methane_pct"]}
    assert m["motor_energized_above_1pct_s"] == ref["unsafe_energized_s"]
    assert [[x["kind"], x["time"]] for x in r.faults.log] == [x[:2] for x in ref["activations"]], "activation and deactivation instants"


def test_default_and_legacy_profiles_are_different_models_with_their_own_versions():
    new, old = rc.simulate(seed=1), rc.simulate(rc.Architecture.legacy(), LEGACY, seed=1)
    assert new.provenance["model_profile"]["version"] != old.provenance["model_profile"]["version"] and new.run_id != old.run_id
    assert new.metrics["water_removed_m3"] != old.metrics["water_removed_m3"]
    assert rc.PROFILES["legacy_2026"].is_legacy and rc.DEFAULT_PROFILE == "minepump_v2_illustrative"
    assert rc.Conditions().profile == rc.DEFAULT_PROFILE, "the legacy physics is never the default"


def test_legacy_profile_rejects_what_it_cannot_represent():
    with pytest.raises(rc.InvalidArchitecture, match="Architecture.legacy"):
        rc.simulate(rc.Architecture(), LEGACY, seed=1)                   # fail-safe expiry policies do not exist in the old physics
    with pytest.raises(rc.InvalidConditions, match="release_events"):
        rc.Conditions(profile="legacy_2026", release_events=[(10.0, 60.0, 1.0)])
    with pytest.raises(rc.InvalidArchitecture, match="pump.tau_up_s"):
        rc.simulate(rc.Architecture.legacy(overrides={"pump.tau_up_s": 3.0}), LEGACY, seed=1)
    with pytest.raises(rc.InvalidArchitecture, match="pump.spin_up_time_s"):
        rc.simulate(rc.Architecture(overrides={"pump.spin_up_time_s": 3.0}), seed=1)
