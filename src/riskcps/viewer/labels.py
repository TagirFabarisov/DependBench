"""Plain-language vocabulary for the viewer.

The simulator and FIBlock name things by internal identifiers
(``methane_sensor.reading``, ``link.controller->pump``, ``StuckAt``,
``ConstantTime``). This module maps every identifier a user can meet to a
label, a short description and, where useful, units, so that the notebook
never has to show the identifier itself. Anything not listed here falls back
to the identifier, so a new fault type or injection point still appears; it
just appears under its raw name until a label is added.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# --------------------------------------------------------------------------- components

@dataclass(frozen=True)
class ComponentLabel:
    label: str
    domain: str          # physical | sensing | control | communication | actuation
    description: str


COMPONENTS: Dict[str, ComponentLabel] = {
    "sump": ComponentLabel("Sump (water)", "physical",
                           "The water reservoir at the bottom of the mine: fed by a varying inflow and occasional "
                           "surges, drained by the pump."),
    "methane": ComponentLabel("Mine atmosphere (methane)", "physical",
                              "Methane concentration in the station's air: a steady release, ventilation removal "
                              "and occasional bursts."),
    "water_sensor": ComponentLabel("Water level sensor", "sensing", "Samples the true water level and reports it."),
    "methane_sensor": ComponentLabel("Methane sensor", "sensing",
                                     "Samples the true methane concentration and reports it."),
    "controller": ComponentLabel("Pump controller", "control",
                                 "Decides whether the pump should run from the latest readings it received: pump when "
                                 "the water is high, stop when it is low, never run while methane is high."),
    "pump": ComponentLabel("Pump", "actuation", "Runs on command and moves water out of the sump."),
    "link.water_sensor->controller": ComponentLabel("Water sensor → controller communication", "communication",
                                                    "Carries the water level readings to the controller."),
    "link.methane_sensor->controller": ComponentLabel("Methane sensor → controller communication", "communication",
                                                      "Carries the methane readings to the controller."),
    "link.controller->pump": ComponentLabel("Controller → pump communication", "communication",
                                            "Carries the on/off command to the pump."),
}

DOMAINS: Dict[str, str] = {
    "physical": "Physical",
    "sensing": "Sensing",
    "control": "Control / computation",
    "communication": "Communication",
    "actuation": "Actuation",
}


def component_label(name: str) -> str:
    c = COMPONENTS.get(name)
    return c.label if c else name


# --------------------------------------------------------------------------- injection points

@dataclass(frozen=True)
class TargetLabel:
    """One injection point as the user sees it: where a fault can be placed."""
    label: str
    group: str                 # the group shown in the "Where?" step
    component: str             # the component the point belongs to
    description: str
    units: str = ""
    fault_types: List[str] = field(default_factory=list)    # fault types that make sense here (normal view)


TARGET_GROUPS: List[str] = ["Physical / actuation", "Sensing", "Control / computation", "Communication"]

_VALUE_FAULTS = ["StuckAt", "Bias", "Drift", "Noise", "Gain", "Freeze", "Delay", "PacketLoss"]
_MESSAGE_FAULTS = ["Delay", "PacketLoss"]

TARGETS: Dict[str, TargetLabel] = {
    "water_sensor.reading": TargetLabel(
        "Water level sensor reading", "Sensing", "water_sensor",
        "The water level as the sensor reports it, before it is sent to the controller.", "m", _VALUE_FAULTS),
    "methane_sensor.reading": TargetLabel(
        "Methane sensor reading", "Sensing", "methane_sensor",
        "The methane concentration as the sensor reports it, before it is sent to the controller.",
        "% by volume", _VALUE_FAULTS),
    "controller.command": TargetLabel(
        "Controller's pump command", "Control / computation", "controller",
        "The on/off word the controller computes (1 = run, 0 = stop), before it is sent to the pump.",
        "0 or 1", ["StuckAt", "BitFlip", "Freeze", "Delay", "PacketLoss"]),
    "link.water_sensor->controller": TargetLabel(
        "Water sensor → controller communication", "Communication", "link.water_sensor->controller",
        "Delivery of the water readings to the controller.", "", _MESSAGE_FAULTS),
    "link.methane_sensor->controller": TargetLabel(
        "Methane sensor → controller communication", "Communication", "link.methane_sensor->controller",
        "Delivery of the methane readings to the controller.", "", _MESSAGE_FAULTS),
    "link.controller->pump": TargetLabel(
        "Controller → pump communication", "Communication", "link.controller->pump",
        "Delivery of the on/off command to the pump.", "", _MESSAGE_FAULTS),
    "pump.capacity": TargetLabel(
        "Pump capacity", "Physical / actuation", "pump",
        "The pump's effective pumping rate while it runs. A fault here is a physical degradation "
        "(reduced effectiveness) or a seizure (no flow).", "m³/s", ["Gain", "StuckAt", "Bias", "Drift", "Noise", "Freeze"]),
}


def target_label(point: str) -> str:
    t = TARGETS.get(point)
    return t.label if t else point


def target_component(point: str) -> str:
    """The component an injection point belongs to (by convention when unlisted)."""
    t = TARGETS.get(point)
    if t:
        return t.component
    if point.startswith("link."):
        return point
    return point.split(".", 1)[0]


def targets_by_group(points: List[str]) -> Dict[str, List[str]]:
    """The given injection points grouped for the "Where?" step; unlisted points go to "Other"."""
    groups: Dict[str, List[str]] = {g: [] for g in TARGET_GROUPS}
    for p in points:
        t = TARGETS.get(p)
        groups.setdefault(t.group if t else "Other", []).append(p)
    return {g: ps for g, ps in groups.items() if ps}


# --------------------------------------------------------------------------- fault types, activation, duration

@dataclass(frozen=True)
class ParamLabel:
    label: str
    description: str = ""
    kind: str = "float"          # float | int | bool | choice | text
    choices: Optional[Dict[str, str]] = None    # for kind == "choice": internal value -> label
    advanced: bool = False       # only shown in the advanced view


@dataclass(frozen=True)
class OptionLabel:
    """A fault type, an activation mode or a duration mode as the user sees it."""
    label: str
    description: str
    params: Dict[str, ParamLabel] = field(default_factory=dict)
    advanced: bool = False       # only offered in the advanced view (needs objects a form cannot hold)


FAULT_TYPES: Dict[str, OptionLabel] = {
    "StuckAt": OptionLabel("Stuck at a fixed value", "The value is replaced by a fixed value for as long as the fault is active.",
                           {"value": ParamLabel("Fixed value", "The value that replaces the true one.")}),
    "Bias": OptionLabel("Constant offset", "A constant offset is added to the value.",
                        {"value": ParamLabel("Offset", "Added to the true value (in the target's units)."),
                         "relative": ParamLabel("Offset is relative", "If ticked, the offset is a fraction of the true value "
                                                "(0.1 = +10 %).", "bool")}),
    "Drift": OptionLabel("Drift growing with time", "An offset that grows linearly with the time since activation.",
                         {"value": ParamLabel("Drift rate (per second)", "Offset added per second of activity."),
                          "relative": ParamLabel("Drift is relative", "If ticked, the rate is a fraction of the true value "
                                                 "per second.", "bool")}),
    "Noise": OptionLabel("Added random noise", "Random noise is added to every value.",
                         {"value": ParamLabel("Noise magnitude", "Standard deviation of the added noise (in the target's units)."),
                          "relative": ParamLabel("Noise is relative", "If ticked, the magnitude is a fraction of the true value.", "bool"),
                          "distribution": ParamLabel("Noise distribution", "A fiblock distribution object; standard normal "
                                                     "when left empty.", "text", advanced=True)}),
    "Gain": OptionLabel("Scaled by a factor", "The value is multiplied by a factor (0.6 = 60 % effectiveness, 0 = nothing).",
                        {"value": ParamLabel("Factor", "Multiplies the true value.")}),
    "Freeze": OptionLabel("Frozen at the last correct value", "The value stays at the last correct value seen before the fault "
                          "activated.", {}),
    "BitFlip": OptionLabel("Bit flip", "Randomly chosen bits of the value's binary representation are inverted.",
                           {"value": ParamLabel("Number of bits flipped", "", "int"),
                            "width": ParamLabel("Bit width", "Width of the binary representation; automatic when empty.",
                                                "int", advanced=True)}),
    "Delay": OptionLabel("Delayed delivery", "Values arrive late. Until the first late value is due, nothing arrives "
                         "(or the last correct value is held).",
                         {"value": ParamLabel("Delay (s)", "How late each value arrives."),
                          "gap": ParamLabel("Before the first late value", "", "choice",
                                            {"missing": "nothing arrives", "hold": "the last correct value is held"})}),
    "PacketLoss": OptionLabel("Lost (not delivered)", "Each value is dropped with a given probability while the fault is active.",
                              {"value": ParamLabel("Probability of loss", "1 = every value is lost while active."),
                               "substitute": ParamLabel("Substitute value", "Delivered instead of a dropped value; "
                                                        "nothing when empty.", "text", advanced=True)}),
}

ACTIVATION_MODES: Dict[str, OptionLabel] = {
    "Deterministic": OptionLabel("At a fixed time", "The fault activates once, at the given simulation time.",
                                 {"time": ParamLabel("Activation time (s)", "Seconds from the start of the run "
                                                     "(600 = 10 min).")}),
    "MeanTimeToFailure": OptionLabel("Random, with a mean time to failure",
                                     "The activation time is drawn at random with the given mean (exponential unless a spread is given).",
                                     {"value": ParamLabel("Mean time to failure (s)"),
                                      "spread": ParamLabel("Spread", "Standard deviation of the activation time; "
                                                           "exponential when empty.", "float", advanced=True),
                                      "repeat": ParamLabel("Can fail again after recovery", "", "bool")}),
    "FailureRate": OptionLabel("Random, with a failure rate",
                               "In every simulation step the fault activates with probability rate × step length.",
                               {"value": ParamLabel("Failure rate (per second)"),
                                "repeat": ParamLabel("Can fail again after recovery", "", "bool")}),
    "FailureProbability": OptionLabel("Random, with a per-step probability",
                                      "In every simulation step the fault activates with the given probability.",
                                      {"value": ParamLabel("Probability per step"),
                                       "repeat": ParamLabel("Can fail again after recovery", "", "bool")}),
    "FailureTimeDistribution": OptionLabel("Random, from a given distribution",
                                           "The activation time is drawn from a fiblock distribution object.",
                                           {"distribution": ParamLabel("Distribution", "", "text"),
                                            "repeat": ParamLabel("Can fail again after recovery", "", "bool"),
                                            "offset": ParamLabel("Offset (s)")}, advanced=True),
    "Never": OptionLabel("Never by itself", "Only activates when triggered by another fault (chaining; not "
                         "configurable in this viewer).", {}, advanced=True),
}

DURATION_MODES: Dict[str, OptionLabel] = {
    "ConstantTime": OptionLabel("Fixed duration", "The fault stays active for the given time, then the value is correct again.",
                                {"value": ParamLabel("Duration (s)")}),
    "InfiniteTime": OptionLabel("Permanent", "The fault stays active until the end of the run.", {}),
    "Once": OptionLabel("A single step", "The fault affects one step only, then disappears (a transient fault).", {}),
    "MeanTimeToRepair": OptionLabel("Random, with a mean time to repair",
                                    "The duration is drawn at random with the given mean (exponential unless a spread is given).",
                                    {"value": ParamLabel("Mean time to repair (s)"),
                                     "spread": ParamLabel("Spread", "Standard deviation of the duration; exponential "
                                                          "when empty.", "float", advanced=True)}),
    "DurationDistribution": OptionLabel("Random, from a given distribution",
                                        "The duration is drawn from a fiblock distribution object.",
                                        {"distribution": ParamLabel("Distribution", "", "text")}, advanced=True),
}


def option_label(table: Dict[str, OptionLabel], key: str) -> str:
    o = table.get(key)
    return o.label if o else key


def param_label(table: Dict[str, OptionLabel], key: str, param: str) -> ParamLabel:
    o = table.get(key)
    if o and param in o.params:
        return o.params[param]
    return ParamLabel(param, "", "text")


def describe_params(table: Dict[str, OptionLabel], key: str, params: Dict[str, Any]) -> str:
    """``value=0.2, relative=False`` → ``fixed value 0.2``: parameters as a readable phrase."""
    parts = []
    for k, v in params.items():
        pl = param_label(table, key, k)
        if pl.kind == "bool":
            if v:
                parts.append(pl.label.lower())
            continue
        if pl.kind == "choice" and pl.choices and v in pl.choices:
            v = pl.choices[v]
        name = pl.label.lower()
        if name.endswith(" (s)"):                      # "activation time (s)" 600 → "activation time 600 s"
            parts.append(f"{name[:-4]} {v:g} s" if isinstance(v, (int, float)) else f"{name[:-4]} {v} s")
        else:
            parts.append(f"{name} {v}")
    return ", ".join(parts)


# --------------------------------------------------------------------------- signals, states, properties

SIGNAL_LABELS: Dict[str, str] = {
    "water level, true [m]": "True water level [m]",
    "water level, sensed [m]": "Water level as sensed [m]",
    "methane, true [%]": "True methane concentration [% vol]",
    "methane, sensed [%]": "Methane as sensed [% vol]",
    "controller state": "Controller state",
    "controller command": "Pump command (1 = run)",
    "pump on": "Pump running",
    "stuck flag": "Controller stuck",
}

STATE_LABELS: Dict[str, str] = {
    "Stopped": "Stopped (offline)",
    "Ready": "Ready",
    "Running": "Running",
    "WaterLowStopped": "Stopped: water low",
    "MethaneHighStopped": "Stopped: methane high",
}


@dataclass(frozen=True)
class PropertyLabel:
    label: str
    description: str
    margin: str          # what the margin means


PROPERTIES: Dict[str, PropertyLabel] = {
    "methane_safety": PropertyLabel("Methane safety",
                                    "The pump never runs while the true methane concentration is above the critical level.",
                                    "critical level minus the highest concentration seen while the pump ran (% vol); "
                                    "negative = violated"),
    "flood_protection": PropertyLabel("Flood protection", "The true water level never exceeds the flood level.",
                                      "flood level minus the peak level (m); negative = violated"),
    "pump_reactivity": PropertyLabel("Pump reactivity",
                                     "When the water is high and the methane safe, the pump is running within the deadline.",
                                     "deadline minus the slowest reaction (s); negative = violated"),
    "fail_safe_shutdown": PropertyLabel("Fail-safe shutdown",
                                        "When the water is low or the methane unsafe while the pump runs, the pump is off "
                                        "within the deadline.", "deadline minus the slowest shutdown (s); negative = violated"),
    "non_stuck": PropertyLabel("Controller not stuck", "The controller never stays in one state longer than its watchdog "
                               "allows.", "not defined"),
}


def property_label(name: str) -> str:
    p = PROPERTIES.get(name)
    return p.label if p else name


# --------------------------------------------------------------------------- statuses on the schematic

STATUS_LABELS: Dict[str, str] = {
    "origin": "fault injected here",
    "affected": "received or computed from erroneous data",
    "consequence": "physical state changed",
    "tolerated": "received erroneous data, behaviour unchanged",
    "not_reached": "not reached",
}
