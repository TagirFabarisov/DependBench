"""Write docs/REFERENCE_TABLES.md from the code: parameters of both model profiles, operating scenarios, design
decisions, injection points, signals and metrics. Run after changing any of them:

    python scripts/make_reference_tables.py            # rewrites the file
    python scripts/make_reference_tables.py --check    # exits 1 if the file is out of date
"""
import sys
from pathlib import Path

import riskcps as rc
from riskcps.faults import FAMILIES

OUT = Path(__file__).resolve().parents[1] / "docs" / "REFERENCE_TABLES.md"


def fmt(v):
    if isinstance(v, float):
        return f"{v:.6g}"
    return str(v)


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |" for r in rows]
    return "\n".join(out)


def build() -> str:
    parts = ["# Reference tables", "",
             "Generated from the code by `scripts/make_reference_tables.py`; do not edit by hand. "
             f"Package version {rc.__version__}.", "",
             "**Every numerical value below is an illustrative benchmark parameter (status `illustrative`) or a value kept from "
             "the earlier code for reproduction (status `legacy_unvalidated`). None is measured mine data; none has been "
             "validated against an experiment.**", ""]
    for name in (rc.DEFAULT_PROFILE, rc.LEGACY_PROFILE):
        p = rc.get_profile(name)
        parts += [f"## Model profile `{p.id}`, version {p.version}", "",
                  f"Status: `{p.provenance_status}`. Equations version {p.equations_version}. Methane law `{p.methane_law}`, pump law "
                  f"`{p.pump_law}`, inflow law `{p.inflow_law}`, timing `{p.timing}`, random-stream naming `{p.rng_schema}`, "
                  f"expiry policies available: {', '.join(p.stale_policies)}.", "", p.description + ".", ""]
        rows = [(f"`{r['parameter']}`", fmt(r["value"]), r["unit"], r["variant"] or "-", r["status"], r["description"]) for r in rc.parameter_table(name)]
        parts += [table(["parameter", "value", "unit", "variant", "status", "meaning"], rows), ""]
    parts += ["## Operating scenarios", "",
              table(["scenario", "inflow mean [m3/s]", "inflow spread [m3/s]", "methane release rate [1/s]", "description"],
                    [(f"`{k}`", fmt(v["inflow_mean_m3_s"]), fmt(v["inflow_std_m3_s"]), fmt(v["methane_release_rate_per_s"]), v["description"])
                     for k, v in rc.SCENARIOS.items()]), ""]
    space = rc.design_space()
    parts += ["## Architecture decisions (`riskcps.design_space()`)", "",
              table(["decision", "kind", "options / search range", "default", "unit", "applies when", "meaning"],
                    [(f"`{d['name']}`", d["kind"] + (", structural" if d["structural"] else ""),
                      ", ".join(d["options"]) if d["kind"] == "categorical" else ("no range agreed (settable)" if d["range"] is None else f"{d['range'][0]:g} .. {d['range'][1]:g}"),
                      fmt(d["default"]), d["unit"] or "-", d["applicable_when"] or "-", d["description"]) for d in space["decisions"]]), "",
              "Constraints: " + "; ".join(f"`{c}`" for c in space["constraints"]) + ".", "",
              "Component parameters that can be overridden through `Architecture(overrides={...})`: "
              + ", ".join(f"`{o['name']}`" for o in space["overrides"]) + ".", ""]
    full = rc.Architecture(methane_interlock="local", comm_topology="shared")
    parts += ["## Injection points (`riskcps.injection_points()`)", "",
              "Fault families by kind of value: " + "; ".join(f"**{k}**: {', '.join(v)}" for k, v in FAMILIES.items()) + ". "
              "Where the value cannot be absent, `PacketLoss` needs a `substitute` and `Delay` needs `gap=\"hold\"`. `BitFlip` is not "
              "supported anywhere (no point carries an integer-encoded value).", "",
              table(["point", "from", "to", "kind", "unit", "may be absent", "exists when", "earlier name", "what passes"],
                    [(f"`{p.id}`", p.source, p.destination or "-", p.value_kind, p.unit or "-", "yes" if p.allows_missing else "no",
                      "interlock = local" if p.id.startswith("interlock") else ("topology = shared" if p.id.startswith("sensor_link") else
                                                                               ("topology = independent" if p.id.startswith(("water_link", "methane_link")) else "always")),
                      ", ".join(f"`{a}`" for a in p.aliases) or "-", p.description) for p in rc.injection_points(full)]), ""]
    reg = rc.signal_registry(rc.Architecture(methane_interlock="local"))
    parts += ["## Signals (`riskcps.signal_registry()`)", "",
              "Sampling: `step_end` = state at the sample's time; `step_interval` = value that held during the step ending at the "
              "sample's time; `event` = one value per occurrence, with its own time stamps. Nature: `physical` = true plant "
              "state, `measured` = a reading, `control` / `electrical` / `external` as named. Signals of the interlock exist only "
              "with `methane_interlock=\"local\"`.", "",
              table(["signal", "unit", "type", "owner", "sampling", "nature", "meaning"],
                    [(f"`{s.name}`", s.unit or "-", s.dtype, s.source, s.sampling, s.nature, s.description) for s in reg.values()]), ""]
    r = rc.simulate(conditions=rc.Conditions(horizon_s=60.0, methane_thresholds_pct=(1.0, 1.5)), seed=0)
    meaning = {
        "water_incoming_m3": "all water that entered the sump (background inflow and surges)",
        "water_removed_m3": "water actually discharged by the pump",
        "water_balance_residual_m3": "area x (final - initial level) - (incoming - removed); zero up to rounding",
        "peak_water_level_m": "highest water level (initial level included)", "final_water_level_m": "water level at the end",
        "time_above_flood_level_s": "time with the level above the configured flood level (an observation; nothing is diverted)",
        "pump_electrical_energy_kwh": "integral of the motor's electrical input", "motor_energized_s": "time the motor was supplied with power",
        "pump_discharging_s": "time with non-zero discharge", "motor_energization_changes": "number of changes of the motor's electrical state",
        "peak_methane_pct": "highest true methane concentration (initial value included)", "final_methane_pct": "true methane concentration at the end",
        "methane_time_above_1pct_s": "time with the true concentration at or above 1.0 % (step-end samples); one such metric per level in Conditions.methane_thresholds_pct",
        "motor_energized_above_1pct_s": "time the motor was energized during a step that ended at or above 1.0 % (a descriptive quantity, not a verdict); one per level",
        "methane_emitted_m3": "methane that entered the station", "methane_exhausted_m3": "methane carried out with the air (closed-form integral)",
        "methane_mass_balance_residual_m3": "content change - (emitted - exhausted); zero up to rounding in the default profile",
        "ventilation_air_volume_m3": "fresh air delivered", "controller_transitions": "number of controller state changes",
        "messages_sent": "messages accepted by all links", "messages_delivered": "messages delivered by all links (those still in transit at the end are not counted)",
        "messages_dropped": "messages suppressed on all links", "faults_configured": "injectors configured",
        "faults_activated": "injectors that were active at least once", "faults_effective": "injectors that changed, suppressed or delayed at least one value"}
    rows = []
    for k in r.metrics:
        base = k.replace("1p5pct", "1pct")
        rows.append((f"`{k}`", r.metric_units[k], meaning.get(base, "") if "1p5pct" not in k else "as the 1 % metric, for the level 1.5 % (requested in this example)"))
    parts += ["## Metrics (`Result.metrics`)", "", "Descriptive physical quantities. None is a reward, a requirement outcome or a verdict.", "",
              table(["metric", "unit", "meaning"], rows), ""]
    return "\n".join(parts)


if __name__ == "__main__":
    text = build()
    if "--check" in sys.argv:
        sys.exit(0 if OUT.exists() and OUT.read_text() == text else 1)
    OUT.write_text(text)
    print(f"written {OUT} ({len(text.splitlines())} lines)")
