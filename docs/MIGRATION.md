# Moving from the interfaces before 10 November 2026

| Before | Now |
|---|---|
| `run_station(StationConfig(), seed, until, injector)` | `riskcps.simulate(Architecture(...), Conditions(horizon_s=until), faults, seed=seed, record="all")`. The old call still works (deprecated) and runs the `legacy_2026` physics. |
| `sim.attach_injector(campaign)`, `sim.injection_points()` | `simulate(..., faults=campaign)`, `riskcps.injection_points(architecture)` |
| `trace.series("sump", "level")` | `result.signal("sump.level_m")` → `(times, values)`. `riskcps.compat.legacy_trace(result)` gives the old trace. |
| `trace.first_tagged(name)` | `result.faults.affected(name)` |
| `campaign.log` after a run | `result.faults.log`, `result.faults.activation(name)`, `result.faults.flag(name)` |
| `sim.components["pump"].energy` | `result.metrics["pump_electrical_energy_kwh"]` |
| `riskcps.seams.*` | `riskcps.studies.seams2027.*` (study) and `riskcps.requirements.*` (monitors). `riskcps.seams` and its submodules still import (deprecated). |
| `riskcps.seams.evaluate(design, scenario, fault, seed)` | unchanged call, now through `riskcps.simulate`; legacy physics by default, `profile="minepump_v2_illustrative"` for the new model (new results, new record version). |
| `riskcps.properties.MethaneSafety` ... | `riskcps.requirements.MethaneSafety` ...; they read `energized`, not the received command. |
| `MethaneZone`, `Sump`, `Sensor`, `DirectLink`, `PumpController`, `Pump` classes | internal (`riskcps.components`); build systems through `Architecture`. |

Signal names: `sump/level` → `sump.level_m`; `sump/inflow` → `sump.inflow_background_m3_s` (and the new
`sump.inflow_total_m3_s` with surges); `sump/outflow`, `pump/outflow` → `pump.discharge_m3_s`; `methane/concentration`
→ `methane.concentration_pct`; `pump/on` → `pump.command`; `pump/energized` → `pump.energized`; `pump/operating` →
`pump.hydraulic_active`; `controller/state` → `controller.state`; `<sensor>/reading` → `<sensor>.reading_m` / `_pct`.

Injection point names: see "earlier name" in [REFERENCE_TABLES.md](REFERENCE_TABLES.md); the earlier names are accepted
with a `DeprecationWarning`.

**Results are not transferable between profiles.** Records produced before 10 November 2026, and anything produced with
`legacy_2026`, describe the old physics. With the default profile the same seed gives a different environment (new
random-stream names, methane releases in m³, inflow persistence in physical time) and a different plant. Old evaluation
records (`seams-record-2026-10-15`) stay readable as JSON; records written now carry `physics` and `run_id`
(`seams-record-2026-11-10`).

What changed in behaviour for the legacy profile itself: nothing in the physics (60 stored executions are reproduced
exactly). Stochastic faults draw from a derived seed instead of the execution seed, so their realisations differ from
runs made before; deterministic faults are unaffected.
