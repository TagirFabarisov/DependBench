# Operating scenarios and sample fault configurations

## Operating scenarios

`Conditions(scenario=...)` selects the inflow statistics and the methane release rate. The values are in
[REFERENCE_TABLES.md](REFERENCE_TABLES.md).

| Scenario | In words |
|---|---|
| `nominal` | reference inflow (mean 0.005 m³/s) and one methane release per 2,400 s on average |
| `low_demand` | less water |
| `high_demand` | twice the water |
| `high_methane` | one methane release per 900 s on average |

Anything else is set explicitly: `Conditions(inflow_mean_m3_s=..., methane_release_rate_per_s=..., release_events=[...],
ventilation_schedule=[...], initial_level_m=..., overrides={...})`. With `stochastic_releases=False` only the events you
list occur, which makes an execution fully deterministic apart from sensor noise and inflow.

How demanding these conditions are is measured, not tuned: `python scripts/exposure.py` runs many fault-free
executions and reports, with counts and 95 % intervals, how often the true methane concentration reaches a level and
how long it stays there (results for seeds 0–399 in `records/verification/`). For example, with the nominal scenario
250 of 400 executions of 7,200 s reach 1.0 % methane at some time, and 359 of 400 with `high_methane`. These are
observations on those seeds with illustrative parameters; they are not statements about any real mine.

## Sample fault configurations

All use genuine FIBlock classes. Onsets and durations are examples.

```python
from fiblock import Bias, Drift, Noise, Gain, StuckAt, Freeze, Delay, PacketLoss, Deterministic, FailureRate, ConstantTime, InfiniteTime, MeanTimeToRepair, FaultInjector

window = lambda fault, name, onset=1800.0, duration=1800.0: FaultInjector(fault, Deterministic(onset), ConstantTime(duration), name=name)

SENSING = {
    "methane sensor reads low":        {"methane_sensor.reading_pct": window(Bias(-0.3), "methane_bias")},
    "methane sensor drifts":           {"methane_sensor.reading_pct": window(Drift(0.0005), "methane_drift")},
    "methane sensor stuck":            {"methane_sensor.reading_pct": window(StuckAt(0.2), "methane_stuck")},
    "methane sensor silent":           {"methane_sensor.reading_pct": window(PacketLoss(1.0), "methane_silent")},
    "water sensor noisy":              {"water_sensor.reading_m": window(Noise(0.3), "water_noise")},
    "sensor sees a wrong plant value": {"methane_sensor.input_pct": window(Gain(0.5), "methane_input_half")},
}
COMMUNICATION = {
    "methane link lost":               {"methane_link.message": window(PacketLoss(1.0), "methane_link_lost")},
    "methane link delayed 60 s":       {"methane_link.message": window(Delay(60.0), "methane_link_late")},
    "methane link repeats old message": {"methane_link.message": window(Freeze(), "methane_link_repeat")},
    "value corrupted in transit":      {"methane_link.payload_pct": window(Bias(0.5), "methane_payload_bias")},
    "shared sensor link lost":         {"sensor_link.message": window(PacketLoss(1.0), "sensor_link_lost")},      # comm_topology="shared"
    "command link lost":               {"command_link.message": window(PacketLoss(1.0), "command_lost")},
}
CONTROL_AND_ACTUATION = {
    "command forced ON":               {"controller.command": window(StuckAt(True), "command_stuck_on")},
    "command forced OFF":              {"controller.command": window(StuckAt(False), "command_stuck_off")},
    "pump at half capacity":           {"pump.capacity_m3_s": window(Gain(0.5), "pump_half")},
    "pump seized":                     {"pump.capacity_m3_s": window(Gain(0.0), "pump_seized")},
    "motor supply lost":               {"pump.power_available": window(StuckAt(False), "supply_lost")},
    "random pump wear with repair":    {"pump.capacity_m3_s": FaultInjector(Gain(0.5), FailureRate(1 / 3600.0), MeanTimeToRepair(300.0), name="wear")},
}
VENTILATION = {
    "ventilation off":                 {"ventilation.available": window(StuckAt(False), "ventilation_off")},
    "air flow at 40 %":                {"ventilation.actual_m3_s": window(Gain(0.4), "air_flow_low")},
    "request ignored (half)":          {"ventilation.request_m3_s": window(Gain(0.5), "request_half")},
}
INTERLOCK = {                                                                                                     # methane_interlock="local"
    "interlock sensor reads low":      {"interlock_sensor.reading_pct": window(StuckAt(0.1), "interlock_sensor_low")},
    "interlock sensor silent":         {"interlock_sensor.reading_pct": window(PacketLoss(1.0), "interlock_silent")},
    "gate stuck letting power through": {"interlock.gate": window(StuckAt(True), "gate_stuck_open")},
    "gate stuck shut":                 {"interlock.gate": window(StuckAt(False), "gate_stuck_shut")},
    "enable signal stuck":             {"interlock.enable": window(StuckAt(True), "enable_stuck")},
}
```

Several injectors can be given at once (merge the dictionaries; injector names must be unique); one can trigger another
(`trigger=Trigger(by="name", delay=...)`). RiskCPS has no built-in fault catalogue and no restriction on the number of
faults per execution: these dictionaries are examples to copy.
