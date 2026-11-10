# Changelog

Two independent identifiers: the **package version** (software) and the **physical-model version** (of a model profile).

## Package 0.2.0 — 10 November 2026

Physical model: new default profile **`minepump_v2_illustrative` version 2.0** (specification v1.0, decisions approved
10 November 2026). The physics of all earlier versions is available as **`legacy_2026` version 1.0** and is not the
default. Results are not comparable between the two.

### Physical model (new profile)
- Methane: gas balance of one well-mixed volume in m³ and m³/s, `V dc/dt = q − (Q + q) c`, integrated exactly; methane
  accounting with a balance residual.
- Methane releases as temporary methane inflow: continuous-time Poisson onsets, 120 s, volume `min(Exp(1.5 m³), 4.5 m³)`;
  overlapping releases add; deterministic release schedules.
- Ventilation as a component with requested, available and actual air flow, optional response time, external schedule.
- Pump: rotor speed with first-order response, head curve against a static head, electrical input only while energized;
  the earlier period of full flow without power is gone.
- Message ages and expiry policies (`hold_last`, `fail_safe_on_timeout`) at the controller and at the pump.
- Interlock: own sensor variant, explicit hysteresis, expiry policy, enable signal and gate as injection points.
- Inflow persistence in physical time; surges as a continuous-time Poisson process; total inflow includes surges.
- Physical state committed at the end of the step that starts when it is computed; a sensor reads the state of its
  sampling instant.

### Software
- One simulation path: `Architecture`, `Conditions`, `simulate`, `simulate_pair`, `simulate_many`, `Result`.
- Explicit order of simultaneous events; column recording (`minimal`, named signals, `all`); results saved without pickle.
- 27 typed injection points read off the wiring; fault / point compatibility checked before the run; a fresh, re-seeded
  campaign per execution; fixed injection clock starting at t = 0; configured / activated / effective reported separately.
- Random streams in disjoint namespaces; fault seeds derived from the execution seed.
- Optional parts outside the core: `riskcps.requirements`, `riskcps.studies.seams2027`, `riskcps.adapters.dse`,
  `riskcps.adapters.gym`.
- Deprecated, still working: `riskcps.seams`, `riskcps.station` (`StationConfig`, `run_station`), earlier injection point names.
- Original monitors and viewers read the motor's electrical state instead of the received command.
- Removed: the low-level component classes from the public namespace; `examples/seams_milestone.py` and the calibration
  scripts are archived as not runnable.
- Packaging: `fiblock>=0.2` as a declared dependency (no import-path workaround), extras `gym`, `study`, `viewer`, `desktop`.

## Package 0.1.0 — September / October 2026

First runnable slice, viewers, SEAMS 2027 study layer (physics now called `legacy_2026`).
