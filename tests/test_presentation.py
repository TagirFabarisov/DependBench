import pytest

for _module in ('matplotlib', 'networkx'):
    pytest.importorskip(_module, reason="viewer tests need the optional viewer packages")

"""The viewer-neutral presentation layer: labels, units, cards, chains, properties, trace rows."""
import matplotlib

matplotlib.use("Agg")

from riskcps import StationConfig
from riskcps.viewer import FaultSpec, catalogue, run_experiment
from riskcps.viewer import presentation as P
from riskcps.viewer.labels import ACTIVATION_MODES, DURATION_MODES, FAULT_TYPES, TARGETS

CFG = StationConfig()
CAT = catalogue(CFG)


def _experiment(until=7200):
    specs = [FaultSpec("methane_sensor.reading", "StuckAt", {"value": 0.2}, "Deterministic", {"time": 411.0},
                       "ConstantTime", {"value": 900.0}, title="Methane sensor stuck low"),
             FaultSpec("link.controller->pump", "PacketLoss", {"value": 1.0}, "Deterministic", {"time": 100.0},
                       "ConstantTime", {"value": 60.0}, title="Pump command lost")]
    return run_experiment(specs, 1, until, CFG)


def test_time_and_quantity_formatting():
    assert P.clock(415.5) == "6:55.5" and P.clock(411) == "6:51" and P.clock(3725) == "1:02:05" and P.clock(None) == "–"
    assert P.minutes(900) == "15 min" and P.minutes(7200) == "2 h" and P.minutes(30) == "30 s" and P.minutes(411) == "6.8 min"
    assert P.quantity(0.2, "% CH₄") == "0.2 % CH₄" and P.quantity(0.6, "x") == "×0.6" and P.quantity(1.0, "probability") == "1"


def test_parameter_fields_carry_the_targets_units():
    fields = P.parameter_fields(FAULT_TYPES, "StuckAt", CAT["types"]["StuckAt"], "methane_sensor.reading")
    assert [(f.name, f.kind, f.unit) for f in fields] == [("value", "float", "% CH₄")]
    fields = P.parameter_fields(FAULT_TYPES, "Drift", CAT["types"]["Drift"], "water_sensor.reading")
    assert fields[0].unit == "m/s" and fields[1].kind == "bool"
    fields = P.parameter_fields(FAULT_TYPES, "Gain", CAT["types"]["Gain"], "pump.capacity")
    assert fields[0].unit == "x" and P.field_label(fields[0]) == "Factor (factor)"
    fields = P.parameter_fields(ACTIVATION_MODES, "Deterministic", CAT["events"]["Deterministic"], "pump.capacity")
    assert P.field_label(fields[0]) == "Activation time [s]" and P.field_label(fields[0], advanced=True) == "Activation time [s]  (time)"
    # advanced-only parameters are hidden in the normal view and offered (as free text when optional) in the advanced one
    normal = P.parameter_fields(FAULT_TYPES, "PacketLoss", CAT["types"]["PacketLoss"], "link.controller->pump")
    adv = P.parameter_fields(FAULT_TYPES, "PacketLoss", CAT["types"]["PacketLoss"], "link.controller->pump", advanced=True)
    assert [f.name for f in normal] == ["value"] and [f.name for f in adv] == ["value", "substitute"]


def test_options_and_fault_types_follow_the_catalogue_and_the_advanced_flag():
    assert "FailureTimeDistribution" not in P.options(ACTIVATION_MODES, list(CAT["events"]))
    assert "FailureTimeDistribution" in P.options(ACTIVATION_MODES, list(CAT["events"]), advanced=True)
    assert "DurationDistribution" not in P.options(DURATION_MODES, list(CAT["effects"]))
    assert P.fault_types_for("link.controller->pump", list(CAT["types"])) == ["Delay", "PacketLoss"]
    assert set(P.fault_types_for("link.controller->pump", list(CAT["types"]), advanced=True)) == set(CAT["types"])
    assert set(P.fault_types_for("no.such.point", list(CAT["types"]))) == set(CAT["types"])


def test_fault_card_is_readable_and_keeps_identifiers_for_the_advanced_view():
    sp = FaultSpec("methane_sensor.reading", "StuckAt", {"value": 0.2}, "Deterministic", {"time": 411.0},
                   "ConstantTime", {"value": 900.0}, title="Methane sensor stuck low")
    card = P.fault_card(sp, "F1")
    assert card["title"] == "F1 — Methane sensor stuck low"
    rows = {r["label"]: r["value"] for r in card["rows"]}
    assert rows == {"Target": "Methane sensor reading", "Fault": "Stuck at a fixed value", "Fixed value": "0.2 % CH₄",
                    "Starts": "at 6.8 min", "Duration": "15 min"}
    assert "raw" not in card
    text = " ".join(rows.values()) + card["title"]
    for ident in ("methane_sensor.reading", "StuckAt", "Deterministic", "ConstantTime"):
        assert ident not in text
    assert "StuckAt(value=0.2) on methane_sensor.reading" in P.fault_card(sp, "F1", advanced=True)["raw"]
    untitled = FaultSpec("pump.capacity", "Gain", {"value": 0.0}, "MeanTimeToFailure", {"value": 1800.0}, "InfiniteTime", {})
    assert P.fault_title(untitled, "F2") == "F2 — Pump physical capacity, gain / scaling error"
    rows = {r["label"]: r["value"] for r in P.fault_card(untitled, "F2")["rows"]}
    assert rows["Starts"].startswith("stochastic: mean time to failure") and rows["Duration"] == "permanent"


def test_chain_rows_distinguish_reaching_the_physical_state_from_a_tolerated_fault():
    exp = _experiment()
    c1 = P.chain_rows(exp, "F1")
    assert c1["title"] == "F1 — Methane sensor stuck low" and c1["activated"] and c1["reached_physical_state"] and c1["stop"] is None
    assert [r["label"] for r in c1["rows"]][0] == "Methane sensor" and c1["rows"][0]["what"] == "Erroneous reading produced: 0.2 % CH₄"
    assert c1["rows"][-1]["label"] == "Sump (water)" and c1["rows"][-1]["what"] == "Physical water trajectory changed"
    assert any("controller behaviour changed" in r["what"] for r in c1["rows"])
    c2 = P.chain_rows(exp, "F2")
    assert not c2["reached_physical_state"] and c2["rows"][0]["what"] == "Message dropped" and "tolerated" in c2["stop"]
    assert c2["status"]["link.controller->pump"] == "origin" and c2["status"]["pump"] == "not_reached"


def test_overview_properties_and_trace_rows_use_human_words_only():
    exp = _experiment()
    o = P.overview(exp)
    assert o["duration"] == "2 h" and o["n_faults"] == 2 and o["violated"] == ["Methane safety", "Fail-safe shutdown"]
    assert o["faults"][1]["lines"][0] == "Activated at 1:40." and "tolerated" in o["faults"][1]["lines"][-1]
    props = {r["property"]: r for r in P.property_rows(exp)}
    assert props["Fail-safe shutdown"]["result"] == "VIOLATED" and "deadline" in props["Fail-safe shutdown"]["details"]
    assert "pump did not shut down by the deadline" in props["Fail-safe shutdown"]["details"]
    assert props["Flood protection"]["margin"].endswith("below the flood level")
    assert "raw" not in props["Methane safety"] and "raw" in P.property_rows(exp, advanced=True)[0]
    rows = P.trace_rows(exp, component="controller", variable="state", t_to=60)
    assert rows and rows[0]["component"] == "Pump controller" and rows[0]["event"] == "Controller state" and rows[0]["value"] == "Ready"
    rows = P.trace_rows(exp, fault="F1", t_to=420)
    assert rows and all("F1" in r["faults"] for r in rows)
    ev = P.fault_events(exp)
    assert ev[0]["event"] == "Fault activated" and ev[0]["target"] == "Controller → pump communication"
    for ident in ("methane_safety", "fail_safe_shutdown", "link.controller->pump", "received_methane"):
        assert ident not in str(o) and ident not in str([{k: v for k, v in r.items()} for r in P.property_rows(exp)])


def test_statistics_tables_use_titles_and_property_labels():
    from riskcps.viewer.stats import multi_seed
    from riskcps.viewer.campaign_builder import named
    specs = named([FaultSpec("water_sensor.reading", "StuckAt", {"value": 0.5}, "Deterministic", {"time": 300.0},
                             "InfiniteTime", {}, title="Water sensor stuck")])
    t = P.statistics_tables(multi_seed(specs, [1, 2], 1800.0, CFG), specs)
    assert t["runs"] == 2 and t["faults"][0]["title"] == "F1 — Water sensor stuck"
    assert "Water-level sensor" in t["faults"][0]["reach"] and {p["property"] for p in t["properties"]} >= {"Methane safety", "Controller not stuck"}


def test_every_target_has_a_unit_or_is_a_message_link():
    for point, t in TARGETS.items():
        assert t.units or point.startswith("link."), point
