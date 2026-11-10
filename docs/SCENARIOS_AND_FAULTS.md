# Operating scenarios and sample fault configurations

## Operating scenarios

`Conditions(scenario=...)` selects the inflow statistics and the methane release rate. The four scenarios are those of
the earlier study, unchanged in name and meaning; the values are in [REFERENCE_TABLES.md](REFERENCE_TABLES.md).

| Scenario | In words |
|---|---|
| `nominal` | reference inflow (mean 0.005 m³/s) and one methane release per 2,400 s on average |
| `low_demand` | less water |
| `high_demand` | twice the water |
| `high_methane` | one methane release per 900 s on average |

Anything else is set explicitly: `Conditions(inflow_mean_m3_s=..., methane_release_rate_per_s=..., release_events=[...],
ventilation_schedule=[...], initial_level_m=..., overrides={...})`. With `stochastic_releases=False` only the events you
list occur, which makes an execution fully deterministic apart from sensor noise and inflow.

How demanding these conditions are is reported, not tuned. Observed on 400 executions of 7,200 s per scenario with the
default architecture and the default profile (seeds 0–399; `docs/verification/exposure_2026-11-10.json`): see the
compliance report, section "Exposure of the default conditions". These frequencies are observations on those seeds with
illustrative parameters; they are not guarantees and not statements about any real mine.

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
(`trigger=Trigger(by="name", delay=...)`). The nine fault types of the earlier study's catalogue
(`riskcps.studies.seams2027.FAULT_CATALOGUE`) remain available there as a study-specific helper; the core has no
catalogue and no restriction to one fault per execution.
