# Reference tables

Generated from the code by `scripts/make_reference_tables.py`; do not edit by hand. Package version 0.2.0.

**Every numerical value below is an illustrative benchmark parameter (status `illustrative`) or a value kept from the earlier code for reproduction (status `legacy_unvalidated`). None is measured mine data; none has been validated against an experiment.**

## Model profile `minepump_v2_illustrative`, version 2.0

Status: `illustrative_not_validated`. Equations version 2026-11-10. Methane law `exact_mass_balance`, pump law `speed_and_head_curve`, inflow law `physical_time`, timing `commit_then_sense`, random-stream naming `riskcps-v2`, expiry policies available: hold_last, fail_safe_on_timeout.

specification v1.0: gas balance of one well-mixed volume, ventilation component, release episodes as methane inflow, rotor-speed pump with a head curve, message ages and timeouts.

| parameter | value | unit | variant | status | meaning |
|---|---|---|---|---|---|
| `station.volume_m3` | 300 | m3 | - | illustrative | ventilated volume of the pump station (S02) |
| `methane.background_m3_s` | 0.0045 | m3/s | - | illustrative | steady methane emission into the station (S02) |
| `methane.initial_mean_pct` | 0.5 | % | - | illustrative | mean of the initial methane concentration (S02) |
| `methane.initial_std_pct` | 0.1 | % | - | illustrative | spread of the initial methane concentration (S02) |
| `methane.release_duration_s` | 120 | s | - | illustrative | duration of a stochastic release episode, rectangular (S03) |
| `methane.release_volume_scale_m3` | 1.5 | m3 | - | illustrative | scale of the exponential law of a release's methane volume (S03) |
| `methane.release_volume_cap_m3` | 4.5 | m3 | - | illustrative | cap of a release's methane volume: min(Exp(scale), cap); a design proposal, not a geological maximum (S03) |
| `sump.area_m2` | 10 | m2 | - | illustrative | cross-section of the sump |
| `sump.initial_level_mean_m` | 1.5 | m | - | illustrative | mean of the initial water level |
| `sump.initial_level_std_m` | 0.3 | m | - | illustrative | spread of the initial water level |
| `sump.inflow_correlation_time_s` | 99.4992 | s | - | illustrative | correlation time of the slow inflow variation; -1/ln(0.99) s keeps the earlier behaviour at a 1 s step (S08) |
| `sump.surge_rate_per_s` | 0.000185185 | 1/s | - | illustrative | rate of sudden water influx events (Poisson in physical time) |
| `sump.surge_volume_mean_m3` | 3 | m3 | - | illustrative | mean volume of a surge (exponential) |
| `sump.flood_level_m` | 3 | m | - | illustrative | level above which time is reported as overflow (an observation, no physical diversion) |
| `ventilation.passive_flow_m3_s` | 0 | m3/s | - | illustrative | air flow that remains when the ventilation is not available (S04) |
| `ventilation.response_time_s` | 0 | s | - | illustrative | first-order response time of the air flow; 0 = immediate (S04) |
| `pump.shutoff_head_m` | 12 | m | - | illustrative | head at full speed and zero flow, H0 (S05) |
| `pump.static_head_m` | 4 | m | - | illustrative | static head the pump works against, Hs (S05) |
| `controller.period_s` | 5 | s | - | illustrative | period of the supervisory controller's decisions |
| `controller.stuck_after_s` | 3600 | s | - | illustrative | time in one state after which the controller's `stuck` status flag is raised (a status only) |
| `interlock.response_delay_s` | 0 | s | - | illustrative | delay between the interlock's decision and its gate (S07) |
| `water_sensor.period_s` | 10 | s | water_sensor=basic | illustrative | sampling period of the water-level sensor |
| `water_sensor.noise_std_m` | 0.05 | m | water_sensor=basic | illustrative | standard deviation of the water-level sensor's white noise |
| `water_sensor.period_s` | 5 | s | water_sensor=precise | illustrative | sampling period of the water-level sensor |
| `water_sensor.noise_std_m` | 0.01 | m | water_sensor=precise | illustrative | standard deviation of the water-level sensor's white noise |
| `methane_sensor.period_s` | 10 | s | methane_sensor=basic | illustrative | sampling period of the controller's methane sensor |
| `methane_sensor.noise_std_pct` | 0.05 | % | methane_sensor=basic | illustrative | standard deviation of the methane sensor's white noise |
| `methane_sensor.period_s` | 5 | s | methane_sensor=precise | illustrative | sampling period of the controller's methane sensor |
| `methane_sensor.noise_std_pct` | 0.01 | % | methane_sensor=precise | illustrative | standard deviation of the methane sensor's white noise |
| `interlock_sensor.period_s` | 10 | s | interlock_sensor=basic | illustrative | sampling period of the interlock's own methane sensor (S07) |
| `interlock_sensor.noise_std_pct` | 0.05 | % | interlock_sensor=basic | illustrative | standard deviation of the interlock sensor's white noise (S07) |
| `interlock_sensor.period_s` | 5 | s | interlock_sensor=precise | illustrative | sampling period of the interlock's own methane sensor (S07) |
| `interlock_sensor.noise_std_pct` | 0.01 | % | interlock_sensor=precise | illustrative | standard deviation of the interlock sensor's white noise (S07) |
| `link.latency_s` | 2 | s | link=slow | illustrative | delay of every communication link |
| `link.latency_s` | 0.5 | s | link=fast | illustrative | delay of every communication link |
| `pump.rated_flow_m3_s` | 0.02 | m3/s | pump=standard | illustrative | discharge at full speed against the static head |
| `pump.rated_power_kw` | 5 | kW | pump=standard | illustrative | electrical input while the motor is energized (S05) |
| `pump.tau_up_s` | 5 | s | pump=standard | illustrative | time constant of the rotor speed while energized (S05) |
| `pump.tau_down_s` | 5 | s | pump=standard | illustrative | time constant of the rotor speed while not energized (S05) |
| `pump.rated_flow_m3_s` | 0.03 | m3/s | pump=large | illustrative | discharge at full speed against the static head |
| `pump.rated_power_kw` | 8 | kW | pump=large | illustrative | electrical input while the motor is energized (S05) |
| `pump.tau_up_s` | 8 | s | pump=large | illustrative | time constant of the rotor speed while energized (S05) |
| `pump.tau_down_s` | 8 | s | pump=large | illustrative | time constant of the rotor speed while not energized (S05) |
| `ventilation.nominal_flow_m3_s` | 0.9 | m3/s | ventilation=baseline | illustrative | fresh-air flow requested from and rated for the ventilation (S02, S04) |

## Model profile `legacy_2026`, version 1.0

Status: `legacy_unvalidated`. Equations version 2026-10-16. Methane law `legacy_euler`, pump law `legacy_full_flow_delay`, inflow law `legacy_per_step`, timing `legacy_one_step_lag`, random-stream naming `legacy-2026`, expiry policies available: hold_last.

physics of the code before the consolidation (commit 3089a32); for reproduction only.

| parameter | value | unit | variant | status | meaning |
|---|---|---|---|---|---|
| `station.volume_m3` | 300 | m3 | - | illustrative | ventilated volume of the pump station (S02) |
| `methane.baseline_release_pct_per_s` | 0.0015 | %/s | - | legacy_unvalidated | legacy: rise of concentration per second |
| `methane.ventilation_per_s` | 0.003 | 1/s | - | legacy_unvalidated | legacy: fraction of methane removed per second at nominal air flow |
| `methane.burst_size_mean_pct` | 0.5 | % | - | legacy_unvalidated | legacy: mean concentration added by a burst (unbounded exponential) |
| `methane.burst_duration_s` | 120 | s | - | legacy_unvalidated | legacy: time over which a burst is added |
| `methane.initial_mean_pct` | 0.5 | % | - | illustrative | mean of the initial methane concentration (S02) |
| `methane.initial_std_pct` | 0.1 | % | - | illustrative | spread of the initial methane concentration (S02) |
| `sump.area_m2` | 10 | m2 | - | illustrative | cross-section of the sump |
| `sump.initial_level_mean_m` | 1.5 | m | - | illustrative | mean of the initial water level |
| `sump.initial_level_std_m` | 0.3 | m | - | illustrative | spread of the initial water level |
| `sump.inflow_correlation_per_step` | 0.99 | 1 | - | legacy_unvalidated | legacy: persistence of the inflow per physics step (step-dependent) |
| `sump.surge_rate_per_s` | 0.000185185 | 1/s | - | illustrative | rate of sudden water influx events (Poisson in physical time) |
| `sump.surge_volume_mean_m3` | 3 | m3 | - | illustrative | mean volume of a surge (exponential) |
| `sump.flood_level_m` | 3 | m | - | illustrative | level above which time is reported as overflow (an observation, no physical diversion) |
| `ventilation.passive_flow_m3_s` | 0 | m3/s | - | illustrative | air flow that remains when the ventilation is not available (S04) |
| `ventilation.response_time_s` | 0 | s | - | illustrative | first-order response time of the air flow; 0 = immediate (S04) |
| `controller.period_s` | 5 | s | - | illustrative | period of the supervisory controller's decisions |
| `controller.stuck_after_s` | 3600 | s | - | illustrative | time in one state after which the controller's `stuck` status flag is raised (a status only) |
| `interlock.response_delay_s` | 0 | s | - | illustrative | delay between the interlock's decision and its gate (S07) |
| `water_sensor.period_s` | 10 | s | water_sensor=basic | illustrative | sampling period of the water-level sensor |
| `water_sensor.noise_std_m` | 0.05 | m | water_sensor=basic | illustrative | standard deviation of the water-level sensor's white noise |
| `water_sensor.period_s` | 5 | s | water_sensor=precise | illustrative | sampling period of the water-level sensor |
| `water_sensor.noise_std_m` | 0.01 | m | water_sensor=precise | illustrative | standard deviation of the water-level sensor's white noise |
| `methane_sensor.period_s` | 10 | s | methane_sensor=basic | illustrative | sampling period of the controller's methane sensor |
| `methane_sensor.noise_std_pct` | 0.05 | % | methane_sensor=basic | illustrative | standard deviation of the methane sensor's white noise |
| `methane_sensor.period_s` | 5 | s | methane_sensor=precise | illustrative | sampling period of the controller's methane sensor |
| `methane_sensor.noise_std_pct` | 0.01 | % | methane_sensor=precise | illustrative | standard deviation of the methane sensor's white noise |
| `interlock_sensor.period_s` | 10 | s | interlock_sensor=basic | illustrative | sampling period of the interlock's own methane sensor (S07) |
| `interlock_sensor.noise_std_pct` | 0.05 | % | interlock_sensor=basic | illustrative | standard deviation of the interlock sensor's white noise (S07) |
| `interlock_sensor.period_s` | 5 | s | interlock_sensor=precise | illustrative | sampling period of the interlock's own methane sensor (S07) |
| `interlock_sensor.noise_std_pct` | 0.01 | % | interlock_sensor=precise | illustrative | standard deviation of the interlock sensor's white noise (S07) |
| `link.latency_s` | 2 | s | link=slow | illustrative | delay of every communication link |
| `link.latency_s` | 0.5 | s | link=fast | illustrative | delay of every communication link |
| `pump.rated_flow_m3_s` | 0.02 | m3/s | pump=standard | illustrative | discharge at full speed against the static head |
| `pump.rated_power_kw` | 5 | kW | pump=standard | illustrative | electrical input while the motor is energized (S05) |
| `pump.spin_up_time_s` | 5 | s | pump=standard | legacy_unvalidated | legacy: delay from energization to full flow |
| `pump.spin_down_time_s` | 15 | s | pump=standard | legacy_unvalidated | legacy: time of full flow after de-energization |
| `pump.rated_flow_m3_s` | 0.03 | m3/s | pump=large | illustrative | discharge at full speed against the static head |
| `pump.rated_power_kw` | 8 | kW | pump=large | illustrative | electrical input while the motor is energized (S05) |
| `pump.spin_up_time_s` | 8 | s | pump=large | legacy_unvalidated | legacy: delay from energization to full flow |
| `pump.spin_down_time_s` | 25 | s | pump=large | legacy_unvalidated | legacy: time of full flow after de-energization |
| `ventilation.nominal_flow_m3_s` | 0.9 | m3/s | ventilation=baseline | illustrative | fresh-air flow requested from and rated for the ventilation (S02, S04) |

## Operating scenarios

| scenario | inflow mean [m3/s] | inflow spread [m3/s] | methane release rate [1/s] | description |
|---|---|---|---|---|
| `nominal` | 0.005 | 0.002 | 0.000416667 | reference water inflow and methane release rate |
| `low_demand` | 0.003 | 0.0015 | 0.000416667 | lower water inflow |
| `high_demand` | 0.01 | 0.003 | 0.000416667 | double water inflow |
| `high_methane` | 0.005 | 0.002 | 0.00111111 | frequent methane releases |

## Architecture decisions (`riskcps.design_space()`)

| decision | kind | options / search range | default | unit | applies when | meaning |
|---|---|---|---|---|---|---|
| `comm_topology` | categorical, structural | independent, shared | independent | - | - | one link per sensor, or both sensors on one shared link (a common dependency) |
| `methane_interlock` | categorical, structural | none, local | none | - | - | optional independent protection: own methane sensor and a gate on the motor supply |
| `water_sensor` | categorical | basic, precise | basic | - | - | water-level sensor variant (sampling period, noise) |
| `methane_sensor` | categorical | basic, precise | basic | - | - | the controller's methane sensor variant |
| `interlock_sensor` | categorical | basic, precise | basic | - | {'methane_interlock': 'local'} | the interlock's own methane sensor variant, chosen independently (S07) |
| `link` | categorical | fast, slow | fast | - | - | latency of every communication link |
| `pump` | categorical | standard, large | standard | - | - | pump variant (rated flow, rated power, rotor time constants) |
| `ventilation` | categorical | baseline | baseline | - | - | ventilation variant (rated fresh-air flow); other flows through overrides |
| `methane_stale_policy` | categorical | fail_safe_on_timeout, hold_last | fail_safe_on_timeout | - | - | what the controller does when its methane reading is older than the timeout (S06) |
| `water_stale_policy` | categorical | hold_last, fail_safe_on_timeout | hold_last | - | - | what the controller does when its water reading is older than the timeout (S06) |
| `command_stale_policy` | categorical | fail_safe_on_timeout, hold_last | fail_safe_on_timeout | - | - | what the pump does when its last command is older than the timeout (S06) |
| `interlock_stale_policy` | categorical | fail_safe_on_timeout, hold_last | fail_safe_on_timeout | - | {'methane_interlock': 'local'} | what the interlock does when its own reading is older than the timeout (S07) |
| `water_high_m` | numerical | 1.5 .. 2.6 | 2 | m | - | controller starts pumping at or above |
| `water_low_m` | numerical | 0.5 .. 1.4 | 1 | m | - | controller stops pumping at or below |
| `methane_inhibit_pct` | numerical | 0.6 .. 0.95 | 0.8 | % | - | controller inhibits the pump at or above |
| `methane_release_pct` | numerical | 0.3 .. 0.75 | 0.6 | % | - | controller allows the pump again at or below |
| `interlock_inhibit_pct` | numerical | 0.7 .. 0.95 | 0.9 | % | {'methane_interlock': 'local'} | interlock cuts the motor supply at or above (S07) |
| `interlock_hysteresis_pct` | numerical | no range agreed (settable) | 0.2 | % points | {'methane_interlock': 'local'} | interlock releases at or below inhibit minus this (S07) |
| `methane_timeout_s` | numerical | no range agreed (settable) | 25 | s | - | age at or beyond which the controller's methane reading is expired (S06, illustrative) |
| `water_timeout_s` | numerical | no range agreed (settable) | 30 | s | - | age at or beyond which the controller's water reading is expired (S06, illustrative) |
| `command_timeout_s` | numerical | no range agreed (settable) | 25 | s | - | age at or beyond which the pump's last command is expired (S06, illustrative) |
| `interlock_timeout_s` | numerical | no range agreed (settable) | 25 | s | {'methane_interlock': 'local'} | age at or beyond which the interlock's own reading is expired (the methane-input timeout of S06 applied to the interlock) |

Constraints: `water_low_m < water_high_m`; `methane_release_pct < methane_inhibit_pct`; `0 <= interlock_hysteresis_pct <= interlock_inhibit_pct`.

Component parameters that can be overridden through `Architecture(overrides={...})`: `controller.period_s`, `controller.stuck_after_s`, `interlock.response_delay_s`, `interlock_sensor.noise_std_pct`, `interlock_sensor.period_s`, `link.latency_s`, `methane_sensor.noise_std_pct`, `methane_sensor.period_s`, `pump.rated_flow_m3_s`, `pump.rated_power_kw`, `pump.shutoff_head_m`, `pump.static_head_m`, `pump.tau_down_s`, `pump.tau_up_s`, `ventilation.nominal_flow_m3_s`, `ventilation.passive_flow_m3_s`, `ventilation.response_time_s`, `water_sensor.noise_std_m`, `water_sensor.period_s`.

## Injection points (`riskcps.injection_points()`)

Fault families by kind of value: **float**: Bias, Drift, Noise, Gain, StuckAt, Freeze, Delay, PacketLoss; **boolean**: StuckAt, Freeze, Delay, PacketLoss; **message**: PacketLoss, Delay, Freeze. Where the value cannot be absent, `PacketLoss` needs a `substitute` and `Delay` needs `gap="hold"`. `BitFlip` is not supported anywhere (no point carries an integer-encoded value).

| point | from | to | kind | unit | may be absent | exists when | earlier name | what passes |
|---|---|---|---|---|---|---|---|---|
| `ventilation.request_m3_s` | ventilation | ventilation | float | m3/s | no | always | - | air flow asked from the ventilation |
| `ventilation.available` | ventilation | ventilation | boolean | - | no | always | - | whether the ventilation can run (power, mechanical availability) |
| `ventilation.actual_m3_s` | ventilation | methane_zone | float | m3/s | no | always | - | fresh-air flow delivered to the station |
| `pump.command_received` | command_link | pump_motor | boolean | - | yes | always | - | the command word as it arrives at the pump |
| `pump.power_available` | pump_motor | pump_motor | boolean | - | no | always | - | whether electrical supply is available to the motor |
| `pump.capacity_m3_s` | pump_hydraulics | sump | float | m3/s | no | always | `pump.capacity` | the pump's rated discharge (loss of effectiveness, seizure) |
| `controller.water_input_m` | water_link | supervisory_controller | float | m | yes | always | - | the water reading as it reaches the controller |
| `controller.methane_input_pct` | methane_link | supervisory_controller | float | % | yes | always | - | the methane reading as it reaches the controller |
| `controller.command` | supervisory_controller | command_link | boolean | - | yes | always | - | the command word as the controller issues it (True = ON) |
| `command_link.payload` | command_link | pump_motor | boolean | - | no | always | - | the command value inside messages on command_link |
| `command_link.message` | command_link | pump_motor | message | - | yes | always | `link.controller->pump` | delivery of messages on command_link (loss, delay, repetition) |
| `water_link.payload_m` | water_link | supervisory_controller | float | m | no | topology = independent | - | the water_level value inside messages on water_link |
| `water_link.message` | water_link | supervisory_controller | message | - | yes | topology = independent | `link.water_sensor->controller` | delivery of messages on water_link (loss, delay, repetition) |
| `methane_link.payload_pct` | methane_link | supervisory_controller | float | % | no | topology = independent | - | the methane value inside messages on methane_link |
| `methane_link.message` | methane_link | supervisory_controller | message | - | yes | topology = independent | `link.methane_sensor->controller` | delivery of messages on methane_link (loss, delay, repetition) |
| `water_sensor.input_m` | sump | water_sensor | float | m | no | always | - | the true value entering water_sensor (plant-to-sensor boundary) |
| `water_sensor.reading_m` | water_sensor | water_link | float | m | yes | always | `water_sensor.reading` | the reading leaving water_sensor |
| `methane_sensor.input_pct` | methane_zone | methane_sensor | float | % | no | always | - | the true value entering methane_sensor (plant-to-sensor boundary) |
| `methane_sensor.reading_pct` | methane_sensor | methane_link | float | % | yes | always | `methane_sensor.reading` | the reading leaving methane_sensor |
| `interlock.sensor_input_pct` | methane_interlock_sensor | methane_interlock_gate | float | % | yes | interlock = local | - | the interlock sensor's reading as it reaches the interlock |
| `interlock.enable` | methane_interlock_gate | methane_interlock_gate | boolean | - | no | interlock = local | - | the interlock's decision before the gate (True = power permitted) |
| `interlock.gate` | methane_interlock_gate | pump_motor | boolean | - | no | interlock = local | - | the state of the gate in the motor's supply (True = lets power through) |
| `interlock_sensor.input_pct` | methane_zone | methane_interlock_sensor | float | % | no | interlock = local | - | the true value entering interlock_sensor (plant-to-sensor boundary) |
| `interlock_sensor.reading_pct` | methane_interlock_sensor | methane_interlock_gate | float | % | yes | interlock = local | `interlock_sensor.reading` | the reading leaving interlock_sensor |
| `sensor_link.water_payload_m` | sensor_link | supervisory_controller | float | m | no | topology = shared | - | the water_level value inside messages on sensor_link |
| `sensor_link.methane_payload_pct` | sensor_link | supervisory_controller | float | % | no | topology = shared | - | the methane value inside messages on sensor_link |
| `sensor_link.message` | sensor_link | supervisory_controller | message | - | yes | topology = shared | `link.sensors->controller` | delivery of messages on sensor_link (loss, delay, repetition) |

## Signals (`riskcps.signal_registry()`)

Sampling: `step_end` = state at the sample's time; `step_interval` = value that held during the step ending at the sample's time; `event` = one value per occurrence, with its own time stamps. Nature: `physical` = true plant state, `measured` = a reading, `control` / `electrical` / `external` as named. Signals of the interlock exist only with `methane_interlock="local"`.

| signal | unit | type | owner | sampling | nature | meaning |
|---|---|---|---|---|---|---|
| `sump.level_m` | m | float | sump | step_end | physical | true water level |
| `sump.inflow_background_m3_s` | m3/s | float | water_environment | step_interval | external | slowly varying water inflow, surges excluded |
| `sump.inflow_total_m3_s` | m3/s | float | water_environment | step_interval | external | all water entering during the step, surges included, divided by the step |
| `sump.surge_m3` | m3 | float | water_environment | event | external | volume of a surge, at the end of the step in which it entered |
| `ventilation.request_m3_s` | m3/s | float | ventilation | step_interval | control | air flow requested during the step |
| `ventilation.available` | - | bool | ventilation | step_interval | electrical | ventilation available during the step |
| `ventilation.raw_actual_m3_s` | m3/s | float | ventilation | step_interval | physical | actual air flow before it is confined to [0, rated flow] (differs only under a fault) |
| `ventilation.actual_m3_s` | m3/s | float | ventilation | step_interval | physical | fresh-air flow used by the methane balance during the step |
| `methane.concentration_pct` | % | float | methane_zone | step_end | physical | true methane concentration by volume (not a sensor reading) |
| `methane.emission_m3_s` | m3/s | float | methane_source | step_interval | external | methane entering the station during the step (background plus active releases), step mean |
| `pump.command` | - | bool | pump_motor | step_interval | control | command last delivered to the pump, ON = True (may be old) |
| `pump.command_age_s` | s | float | pump_motor | step_interval | control | age of the command last delivered, from its creation; NaN before the first command |
| `pump.energized` | - | bool | pump_motor | step_interval | electrical | motor actually supplied with power during the step |
| `pump.power_kw` | kW | float | pump_motor | step_interval | electrical | electrical input during the step |
| `pump.speed_fraction` | 1 | float | pump_motor | step_end | physical | rotor speed as a fraction of full speed (legacy profile: 1 while delivering, else 0) |
| `pump.hydraulic_active` | - | bool | pump_hydraulics | step_interval | physical | pump able to deliver flow during the step (speed above cut-off; legacy: operating) |
| `pump.discharge_m3_s` | m3/s | float | pump_hydraulics | step_interval | physical | water actually removed from the sump during the step, divided by the step |
| `controller.water_input_m` | m | float | supervisory_controller | event | measured | water reading as delivered to the controller |
| `controller.methane_input_pct` | % | float | supervisory_controller | event | measured | methane reading as delivered to the controller |
| `controller.state` | - | str | supervisory_controller | event | control | controller state at each decision |
| `controller.command` | - | bool | supervisory_controller | event | control | command issued at each decision (True = ON), after any fault on it |
| `controller.methane_stale` | - | bool | supervisory_controller | event | control | methane reading expired at the decision |
| `controller.water_stale` | - | bool | supervisory_controller | event | control | water reading expired at the decision |
| `controller.methane_age_s` | s | float | supervisory_controller | event | control | age of the methane reading at the decision (NaN before the first) |
| `controller.water_age_s` | s | float | supervisory_controller | event | control | age of the water reading at the decision (NaN before the first) |
| `controller.stuck` | - | bool | supervisory_controller | event | control | status flag: longer than stuck_after in one state |
| `water_sensor.reading_m` | m | float | water_sensor | event | measured | reading of water_sensor as sent (after noise and any fault); absent readings are not listed |
| `methane_sensor.reading_pct` | % | float | methane_sensor | event | measured | reading of methane_sensor as sent (after noise and any fault); absent readings are not listed |
| `interlock.sensor_reading_pct` | % | float | methane_interlock_gate | event | measured | methane reading as received by the interlock |
| `interlock.inhibit` | - | bool | methane_interlock_gate | step_interval | control | interlock demands that the motor be without power (reading high, or expired under fail-safe) |
| `interlock.gate_open` | - | bool | methane_interlock_gate | step_interval | electrical | gate lets power through to the motor (True) during the step |
| `interlock.input_age_s` | s | float | methane_interlock_gate | step_interval | control | age of the interlock's reading (NaN before the first) |
| `interlock_sensor.reading_pct` | % | float | methane_interlock_sensor | event | measured | reading of interlock_sensor as sent (after noise and any fault); absent readings are not listed |

## Metrics (`Result.metrics`)

Descriptive physical quantities. None is a reward, a requirement outcome or a verdict.

| metric | unit | meaning |
|---|---|---|
| `water_incoming_m3` | m3 | all water that entered the sump (background inflow and surges) |
| `water_removed_m3` | m3 | water actually discharged by the pump |
| `water_balance_residual_m3` | m3 | area x (final - initial level) - (incoming - removed); zero up to rounding |
| `peak_water_level_m` | m | highest water level (initial level included) |
| `final_water_level_m` | m | water level at the end |
| `time_above_flood_level_s` | s | time with the level above the configured flood level (an observation; nothing is diverted) |
| `pump_electrical_energy_kwh` | kWh | integral of the motor's electrical input |
| `motor_energized_s` | s | time the motor was supplied with power |
| `pump_discharging_s` | s | time with non-zero discharge |
| `motor_energization_changes` | count | number of changes of the motor's electrical state |
| `peak_methane_pct` | % | highest true methane concentration (initial value included) |
| `final_methane_pct` | % | true methane concentration at the end |
| `methane_time_above_1pct_s` | s | time with the true concentration at or above 1.0 % (step-end samples); one such metric per level in Conditions.methane_thresholds_pct |
| `motor_energized_above_1pct_s` | s | time the motor was energized during a step that ended at or above 1.0 % (a descriptive quantity, not a verdict); one per level |
| `methane_time_above_1p5pct_s` | s | as the 1 % metric, for the level 1.5 % (requested in this example) |
| `motor_energized_above_1p5pct_s` | s | as the 1 % metric, for the level 1.5 % (requested in this example) |
| `methane_emitted_m3` | m3 | methane that entered the station |
| `methane_exhausted_m3` | m3 | methane carried out with the air (closed-form integral) |
| `methane_mass_balance_residual_m3` | m3 | content change - (emitted - exhausted); zero up to rounding in the default profile |
| `ventilation_air_volume_m3` | m3 | fresh air delivered |
| `controller_transitions` | count | number of controller state changes |
| `messages_sent` | count | messages accepted by all links |
| `messages_delivered` | count | messages delivered by all links (those still in transit at the end are not counted) |
| `messages_dropped` | count | messages suppressed on all links |
| `faults_configured` | count | injectors configured |
| `faults_activated` | count | injectors that were active at least once |
| `faults_effective` | count | injectors that changed, suppressed or delayed at least one value |
