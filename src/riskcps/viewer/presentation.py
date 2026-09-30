"""Viewer-neutral presentation of experiments: what a person is shown, in what words.

Everything here is plain data (strings, dicts, lists) computed from the
simulator's objects and the label layer, so both the notebook and the
desktop application read the same wording. No Qt, no matplotlib.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from .campaign_builder import FaultSpec, catalogue
from .experiment import Experiment
from .labels import (ACTIVATION_MODES, DURATION_MODES, FAULT_TYPES, PROPERTIES, STATUS_LABELS, TARGETS, OptionLabel,
                     ParamLabel, component_label, option_label, property_label, target_label, variable_label,
                     variable_unit)

# --------------------------------------------------------------------------- time formatting

def clock(seconds: Optional[float]) -> str:
    """Simulation time as m:ss (or h:mm:ss); tenths of a second are kept when present: 6:55.5."""
    if seconds is None:
        return "–"
    s = float(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    sec_txt = f"{sec:04.1f}" if abs(sec - round(sec)) > 1e-9 else f"{int(round(sec)):02d}"
    return f"{int(h)}:{int(m):02d}:{sec_txt}" if h >= 1 else f"{int(m)}:{sec_txt}"


def minutes(seconds: Optional[float]) -> str:
    """A duration in words: 15 min, 1.5 h, 30 s."""
    if seconds is None:
        return "–"
    s = float(seconds)
    if s < 60:
        return f"{s:g} s"
    if s < 3600:
        return f"{s / 60:g} min" if abs(s / 60 - round(s / 60)) < 1e-9 else f"{s / 60:.1f} min"
    return f"{s / 3600:g} h"


def quantity(value: Any, unit: str = "") -> str:
    """A value with its unit: 0.2 % CH₄, 1 s, ×0.6, probability 1."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        txt = f"{value:g}"
    else:
        txt = str(value)
    if unit == "x":
        return f"×{txt}"
    if unit == "probability":
        return txt
    return f"{txt} {unit}".strip()


# --------------------------------------------------------------------------- parameter fields (forms)

@dataclass(frozen=True)
class Field:
    """One entry of a form: the internal parameter name and how a person sees it."""
    name: str
    label: str
    kind: str                     # float | int | bool | choice | text
    default: Any
    unit: str = ""
    description: str = ""
    choices: Optional[Dict[str, str]] = None
    advanced: bool = False


def resolve_unit(unit: str, point: Optional[str]) -> str:
    """The unit shown for a parameter: "target" means the injection point's own unit."""
    if unit.startswith("target"):
        t = TARGETS.get(point or "")
        base = t.units if t else ""
        return (base + unit[len("target"):]) if base else ""
    return unit


def parameter_fields(table: Dict[str, OptionLabel], key: str, cat_params: Dict[str, Any], point: Optional[str] = None,
                     advanced: bool = False) -> List[Field]:
    """Form fields for option ``key`` of ``table`` (fault type, activation or duration mode).

    ``cat_params`` are the parameter names and defaults from the fiblock catalogue,
    so a parameter the label layer does not know still appears (as raw text).
    """
    fields = []
    for pname, default in cat_params.items():
        o = table.get(key)
        pl: ParamLabel = o.params[pname] if o and pname in o.params else ParamLabel(pname, "", "text")
        if pl.advanced and not advanced:
            continue
        kind = pl.kind
        if kind in ("float", "int") and default is None and pl.advanced:
            kind = "text"                     # optional numeric: empty means "use the default"
        if kind == "text" and default is not None and not isinstance(default, (str, int, float, bool, list, tuple, dict)):
            default = None                    # e.g. fiblock's MISSING sentinel: empty field means "use the default"
        fields.append(Field(pname, pl.label, kind, default, resolve_unit(pl.unit, point), pl.description, pl.choices,
                            pl.advanced))
    return fields


def options(table: Dict[str, OptionLabel], keys: List[str], advanced: bool = False) -> List[str]:
    """The option keys offered in the normal or the advanced view, normal ones first."""
    keys = [k for k in keys if advanced or not (k in table and table[k].advanced)]
    return sorted(keys, key=lambda k: (k in table and table[k].advanced, list(table).index(k) if k in table else 99))


def fault_types_for(point: str, cat_types: List[str], advanced: bool = False) -> List[str]:
    """Fault types offered for an injection point (all of them in the advanced view or for an unlisted point)."""
    t = TARGETS.get(point)
    if advanced or t is None:
        return list(cat_types)
    return [k for k in t.fault_types if k in cat_types]


# --------------------------------------------------------------------------- fault cards

def fault_title(spec: FaultSpec, name: Optional[str] = None) -> str:
    """"F1 — Methane sensor stuck low" when the fault has a title, else "F1 — Methane sensor reading, stuck at a fixed value"."""
    name = name or spec.name or "F?"
    if spec.title:
        return f"{name} — {spec.title}"
    return f"{name} — {target_label(spec.point)}, {option_label(FAULT_TYPES, spec.fault_type).lower()}"


def field_label(f: Field, advanced: bool = False) -> str:
    """The label of a form field with its unit: "Activation time [s]", "Fixed value [% CH₄]", "Loss probability"."""
    label = f.label
    if f.unit and label.endswith(f" ({f.unit})"):
        label = label[: -len(f" ({f.unit})")]
    if f.unit and f.kind in ("float", "int", "text") and f.unit not in ("x", "probability"):
        label += f" [{f.unit}]"
    elif f.unit == "x":
        label += " (factor)"
    if advanced:
        label += f"  ({f.name})"
    return label


def _param_lines(table: Dict[str, OptionLabel], key: str, params: Dict[str, Any], point: str) -> List[Dict[str, str]]:
    out = []
    o = table.get(key)
    for k, v in params.items():
        pl = o.params[k] if o and k in o.params else ParamLabel(k, "", "text")
        if pl.kind == "bool" and not v:
            continue
        if pl.kind == "choice" and pl.choices and v in pl.choices:
            out.append({"label": pl.label, "value": pl.choices[v]})
        elif pl.kind == "bool":
            out.append({"label": pl.label, "value": "yes"})
        elif pl.unit == "s":
            out.append({"label": pl.label.replace(" (s)", ""), "value": minutes(v) if isinstance(v, (int, float)) else str(v)})
        else:
            out.append({"label": pl.label, "value": quantity(v, resolve_unit(pl.unit, point))})
    return out


def fault_card(spec: FaultSpec, name: Optional[str] = None, advanced: bool = False) -> Dict[str, Any]:
    """The readable card of one fault: title and labelled rows; ``raw`` holds the identifiers."""
    name = name or spec.name or "F?"
    when = option_label(ACTIVATION_MODES, spec.event)
    how_long = option_label(DURATION_MODES, spec.effect)
    rows = [{"label": "Target", "value": target_label(spec.point)},
            {"label": "Fault", "value": option_label(FAULT_TYPES, spec.fault_type)}]
    rows += _param_lines(FAULT_TYPES, spec.fault_type, spec.fault_params, spec.point)
    ev = _param_lines(ACTIVATION_MODES, spec.event, spec.event_params, spec.point)
    if spec.event == "Deterministic" and ev:
        rows.append({"label": "Starts", "value": f"at {ev[0]['value']}"})
    else:
        rows.append({"label": "Starts", "value": when.lower() + ("" if not ev else " (" + ", ".join(
            f"{r['label'].lower()} {r['value']}" for r in ev) + ")")})
    du = _param_lines(DURATION_MODES, spec.effect, spec.effect_params, spec.point)
    if spec.effect == "ConstantTime" and du:
        rows.append({"label": "Duration", "value": du[0]["value"]})
    else:
        rows.append({"label": "Duration", "value": how_long.lower() + ("" if not du else " (" + ", ".join(
            f"{r['label'].lower()} {r['value']}" for r in du) + ")")})
    card = {"name": name, "title": fault_title(spec, name), "rows": rows}
    if advanced:
        card["raw"] = spec.describe(raw=True)
    return card


# --------------------------------------------------------------------------- propagation

def chain_rows(exp: Experiment, fault: str) -> Dict[str, Any]:
    """The ordered propagation of one fault in plain words: rows of (time, component, what happened)."""
    ch = exp.chains[fault]
    spec = exp.spec_of(fault)
    unit = TARGETS[spec.point].units if spec.point in TARGETS else ""
    rows = []
    for s in ch["steps"]:
        comp, st, dom, rec = s["component"], s.get("status"), s["domain"], s["record"]
        v = s["value"]
        if st == "origin":
            if dom == "sensing":
                what = f"Erroneous reading produced: {quantity(v, unit)}"
            elif dom == "communication":
                what = "Message dropped" if rec == "dropped" else "Message delivery altered"
            elif dom == "control":
                what = f"Erroneous pump command produced: {'run' if v == 1 else 'stop'}"
            elif dom == "actuation":
                what = f"Pump capacity altered ({variable_label(comp, rec).lower()} = {quantity(v, variable_unit(comp, rec))})"
            else:
                what = "Fault injected here"
        elif dom == "communication":
            what = "Erroneous data carried over the link"
        elif dom == "control":
            what = ("Decision used erroneous data; controller behaviour changed compared with the comparison run"
                    if st == "affected" else "Decision used erroneous data; decision unchanged (tolerated)")
        elif dom == "actuation":
            what = ("Actuation differed from the comparison run" if st == "affected"
                    else "Pump received erroneous command data; behaviour unchanged (tolerated)")
        elif dom == "physical":
            what = ("Physical water trajectory changed" if st == "consequence"
                    else "Physical state received the influence; trajectory unchanged (tolerated)")
        else:
            what = STATUS_LABELS.get(st, st or "")
        rows.append({"t": s["t"], "time": clock(s["t"]), "component": comp, "label": component_label(comp),
                     "status": st, "what": what})
    stop = None
    if ch["stop"]:
        stop = ch["stop"][0].upper() + ch["stop"][1:]
    elif ch["reached_physical_state"]:
        stop = None
    return {"fault": fault, "title": fault_title(spec, fault), "activation": clock(ch["activation_time"]),
            "activated": ch["activation_time"] is not None, "rows": rows, "stop": stop,
            "reached_physical_state": ch["reached_physical_state"], "compared": ch["compared_with_nominal"],
            "status": ch["status"]}


# --------------------------------------------------------------------------- overview

def overview(exp: Experiment) -> Dict[str, Any]:
    """What happened in this run, as blocks of short sentences."""
    faults = []
    for f in exp.fault_names:
        ch = exp.chains[f]
        spec = exp.spec_of(f)
        lines = []
        if ch["activation_time"] is None:
            lines.append("Never activated in this run.")
        else:
            lines.append(f"Activated at {clock(ch['activation_time'])}.")
            if not ch["steps"]:
                lines.append("Active but changed no value: the fault stayed dormant.")
            else:
                carried = [component_label(s["component"]) for s in ch["steps"] if s["status"] != "origin"]
                if carried:
                    lines.append("Erroneous data reached " + ", ".join(carried) + ".")
                else:
                    lines.append("Nothing downstream received it.")
                changed = [component_label(s["component"]) for s in ch["steps"]
                           if s["status"] in ("affected", "consequence") and s["domain"] != "communication"]
                if ch["compared_with_nominal"]:
                    if changed:
                        lines.append("Behaviour changed compared with the comparison run at: " + ", ".join(changed) + ".")
                    else:
                        lines.append("No component behaved differently from the comparison run.")
                if ch["reached_physical_state"]:
                    lines.append("The water trajectory differed from the comparison run.")
                elif ch["stop"]:
                    lines.append(ch["stop"][0].upper() + ch["stop"][1:] + ".")
        faults.append({"name": f, "title": fault_title(spec, f), "lines": lines})
    violated = [property_label(v.property) for v in exp.verdicts if not v.satisfied]
    satisfied = [property_label(v.property) for v in exp.verdicts if v.satisfied]
    pump = exp.sim.components["pump"]
    return {"duration": minutes(exp.until), "seed": exp.seed, "n_faults": len(exp.specs), "faults": faults,
            "violated": violated, "satisfied": satisfied,
            "pump": f"ran {minutes(pump.running_time)}, {pump.energy:.2f} kWh",
            "compared": exp.nominal is not None}


# --------------------------------------------------------------------------- properties

def property_rows(exp: Experiment, advanced: bool = False) -> List[Dict[str, Any]]:
    """One row per property, with bounded-response properties explained in obligation/deadline words."""
    rows = []
    for v in exp.verdicts:
        pl = PROPERTIES.get(v.property)
        d = v.detail or {}
        row = {"property": property_label(v.property), "requirement": pl.description if pl else "",
               "result": "SATISFIED" if v.satisfied else "VIOLATED",
               "first": clock(v.first_violation) if v.first_violation is not None else "–", "details": ""}
        if "deadline" in d:
            dl = d["deadline"]
            parts = [f"{d.get('instances', 0)} obligation(s) triggered"]
            if d.get("worst_delay") is not None:
                parts.append(f"slowest response {minutes(d['worst_delay'])} against a deadline of {minutes(dl)}")
            if not v.satisfied and v.first_violation is not None:
                parts.append(f"obligation triggered at {clock(v.first_violation)}, deadline {clock(v.first_violation + dl)}, "
                             + ("pump did not shut down by the deadline" if v.property == "fail_safe_shutdown"
                                else "pump was not running by the deadline"))
            if d.get("unresolved_at_end"):
                parts.append(f"{d['unresolved_at_end']} still open at the end of the run")
            row["details"] = "; ".join(parts)
            row["margin"] = "" if v.margin is None else f"{v.margin:+.0f} s to spare" if v.margin >= 0 else f"{-v.margin:.0f} s late"
        elif v.property == "methane_safety":
            row["details"] = (f"pump ran while methane exceeded {d.get('critical', '?')} % CH₄ for {minutes(v.violation_duration)}"
                              if not v.satisfied else f"pump ran for {d.get('pump_on_samples', 0)} s in total, always below the critical level")
            row["margin"] = "" if v.margin is None else f"{v.margin:+.2f} % CH₄ below the critical level" if v.margin >= 0 else f"{-v.margin:.2f} % CH₄ above the critical level"
        elif v.property == "flood_protection":
            row["details"] = f"peak level {d.get('peak_level', float('nan')):.2f} m against a flood level of {d.get('max_level', '?')} m"
            row["margin"] = "" if v.margin is None else f"{v.margin:+.2f} m below the flood level" if v.margin >= 0 else f"{-v.margin:.2f} m above the flood level"
        elif v.property == "non_stuck":
            row["details"] = f"longest stay in one state {minutes(d.get('longest_stay_in_one_state', 0))}"
            row["margin"] = ""
        else:
            row["details"] = str(d)
            row["margin"] = "" if v.margin is None else f"{v.margin:g}"
        if advanced:
            row["raw"] = v.to_dict()
        rows.append(row)
    return rows


# --------------------------------------------------------------------------- trace log

def trace_rows(exp: Experiment, component: Optional[str] = None, variable: Optional[str] = None,
               fault: Optional[str] = None, t_from: Optional[float] = None, t_to: Optional[float] = None,
               limit: int = 2000) -> List[Dict[str, Any]]:
    """Trace records as a person reads them: time, component, event, value with unit, fault influence."""
    rows = []
    for r in exp.trace.records:
        if component and r.component != component:
            continue
        if variable and r.variable != variable:
            continue
        if fault and fault not in r.tags:
            continue
        if t_from is not None and r.t < t_from:
            continue
        if t_to is not None and r.t > t_to:
            continue
        v = r.value
        if r.variable == "state":
            from .labels import STATE_LABELS
            value = STATE_LABELS.get(v, str(v))
        elif r.variable == "command":
            value = "run" if v == 1 else "stop"
        elif isinstance(v, bool):
            value = "yes" if v else "no"
        elif v is None:
            value = "(nothing arrived)"
        elif isinstance(v, float):
            value = quantity(round(v, 4), variable_unit(r.component, r.variable))
        else:
            value = str(v)
        rows.append({"t": r.t, "time": clock(r.t), "component": component_label(r.component), "component_id": r.component,
                     "event": variable_label(r.component, r.variable), "variable": r.variable, "value": value,
                     "faults": ", ".join(sorted(r.tags))})
        if len(rows) >= limit:
            break
    return rows


def fault_events(exp: Experiment) -> List[Dict[str, Any]]:
    """Activation and deactivation events of the campaign, in words."""
    out = []
    if exp.campaign is None:
        return out
    for rec in exp.campaign.log.faults():
        out.append({"t": rec.time, "time": clock(rec.time), "fault": rec.injector,
                    "event": "Fault activated" if rec.kind == "activation" else "Fault deactivated",
                    "target": target_label(rec.point), "raw": str(rec)})
    return out


# --------------------------------------------------------------------------- statistics

def statistics_tables(stats: Dict[str, Any], specs: List[FaultSpec]) -> Dict[str, Any]:
    """The multi-seed statistics with human labels: per-fault rates, reach per component, property violations."""
    titles = {sp.name: fault_title(sp, sp.name) for sp in specs if sp.name}
    faults = [{"name": f, "title": titles.get(f, f), "activated": stats["activated"][f], "data_error": stats["data_error"][f],
               "reach": {component_label(c): p for c, p in stats["reach_probability"][f].items()},
               "time_to_reach": {component_label(c): (sorted(v)[len(v) // 2] if v else None)
                                 for c, v in stats["time_to_reach"][f].items()}}
              for f in stats["faults"]]
    props = [{"property": property_label(p), "violated": stats["violation_probability"][p],
              "median_margin": (sorted(m)[len(m) // 2] if (m := stats["margins"].get(p)) else None),
              "margin_means": PROPERTIES[p].margin if p in PROPERTIES else ""}
             for p in stats["violation_probability"]]
    return {"runs": stats["runs"], "seeds": stats["seeds"], "faults": faults, "properties": props}
