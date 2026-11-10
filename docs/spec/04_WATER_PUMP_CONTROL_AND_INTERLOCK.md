# 04 — Water/pump physics, control and independent interlock

## 4.1 Water balance and signals

The sump has area `A_m2`, level `h_m`, incoming flow `Q_in_m3_s`, actual pump discharge `Q_out_m3_s`. For a constant cross-sectional area:

`A * (h_next-h_now) = integral(Q_in-Q_out) dt`.

Enforce `h>=0` through conservation-consistent outflow limitation (cannot remove more water than exists during an interval), record any overflow relative to a configured flood level as a benchmark observation (not an automatic invented physical diversion). Distinguish background inflow and surge volume, and record total incoming volume for balance checks. Preserve existing illustrative area 10 m² unless separately approved. Existing random inflow and surge mechanics should be modernized only as required by `03` physical-time semantics.

Public signals: `sump.level_m`, `sump.inflow_background_m3_s`, `sump.inflow_total_m3_s` (or event+integral with clear semantics), `sump.surge_m3`, `pump.discharge_m3_s`, cumulative `water.incoming_m3`, `water.removed_m3`. Never infer actual pumping solely from command or energized state.

## 4.2 Motor and pump states

Implement four distinct causal quantities:

1. `pump.command` (last delivered controller command, potentially stale);
2. `pump.energized` (actual motor electrical state, subject to local interlock and command watchdog);
3. `pump.speed_fraction` (`r` in [0,1], proxy for rotating mass);
4. `pump.discharge_m3_s` (hydraulic service actually delivered).

Electrical safety monitors use #2 and the **true simulated methane concentration**, not #1 or #4. Service and reward may use #4, but should not implicitly substitute it for power state. Faults/conditions can cause these to disagree.

## 4.3 Proposed lightweight physically interpretable pump (requires S05 approval)

Keep existing rated choices: standard `(Q_rated=0.02 m³/s, P_rated=5 kW)` and large `(0.03 m³/s, 8 kW)`; their legacy spin-up/down numbers are **not validated**. Proposed state:

`dr/dt = (r_target-r)/tau`, `r_target=1` when energized and `0` otherwise, exact constant-target update `r_next = r_target + (r_prev-r_target)*exp(-h/tau)`; `tau=0` is instantaneous speed transition. `tau_up`, `tau_down` are explicit unitful parameters, not the existing 'flow full after N seconds' behavior.

**Proposed pump curve under static head:** take full-speed shutoff head `H0_m`, static head `Hs_m`, and combined curve coefficient `K_H` with `H0 > Hs >=0`; `Q(r)=sqrt(max(H0*r²-Hs, 0)/K_H)`. Derive `K_H=(H0-Hs)/Q_rated²` at r=1. If Hs=0, behavior tends to flow ∝ r. This is a deliberately simplified pump/system-curve intersection, not calibrated fluid machinery. Flow also limited by available sump water. Head/curve are illustrative explicit component parameters, and require scientific approval. **Provisional example only:** H0=12 m, Hs=4 m gives cut-off speed sqrt(1/3)≈0.577. These values are not sourced and cannot be released as an approved default without S05 sign-off.

To avoid inventing energy physics, proposed **benchmark-level electrical power model** is: when energized, input power `P_electric=P_rated` (including spin-up) and otherwise `0`, and `E_kWh = integral(P_electric_kW dt)/3600`. This intentionally treats rated electrical draw as a simplified constant input, not a motor efficiency/torque curve. Coast-down may deliver diminishing flow from the assumed speed state after disconnection but no electrical energy is drawn, which must be explained as dissipation of stored kinetic energy; it is not proof of accurate coast-down. A more physically detailed power curve belongs to a later validated profile.

Propose initial `tau_up=5s/8s`, `tau_down=5s/8s` for standard/large respectively as *illustrative candidate settings*, not substitutions for the old 5/8 and 15/25 full-flow delays. These are intentionally **not approved values**. Any final selected time constants, static head and curve parameters must be in S05-approved parameter table and serialized.

Legacy mode `legacy_2026` reproduces old `operating` full-flow delay behavior for archival comparison and remains clearly marked `legacy_unvalidated`; it must never become the default new profile by accident. After approval, new profile should be named e.g. `minepump_v2_illustrative` with its own explicit parameter/version record.

## 4.4 Controller behavior and stale data

Preserve the existing five-state supervisor logic, water thresholds and methane inhibit/release hysteresis until a separately approved change. Controller decisions use **last delivered sensor values with timestamps**, never direct access to true plant states. Introduce explicit `reading.valid` and `age_s` and the selected policy from S06.

- `hold_last`: legacy behavior, use last value indefinitely; warn through `stale=True`, not pretend fresh.
- `fail_safe_on_timeout`: after `age_s >= timeout_s`, methane input is not trusted; inhibit new energization and command off. Separate water stale policy: may hold last water reading but must surface stale state. No automatic switch to a fictitious 0% methane.
- Pump command link: the pump tracks time of last delivered command (distinct from issued command). Under selected `fail_safe_on_timeout`, de-energize when `age_s >= actuator_timeout_s`. Under `hold_last`, preserve old behavior and flag stale state. Packet loss is missing transmission, while value-fault-to-zero is an actual command delivered as zero; they must be distinguishable.
- At the precise timeout equality, treat input as expired (`>=`), and test `t just below`, `t equal`, `t above`. A duplicate message with old sample timestamp must not refresh a measurement's freshness unless that is an explicit protocol decision. Record creation/sample and delivery timestamps.

The exact default policy/timeouts are proposals in `01:S06`. An external RL controller may be added through an **optional** adapter but must not alter supervisory behavior of the normal simulator.

## 4.5 Independent methane interlock

Optional interlock consists of a separate methane sensor instance, own sampling schedule, optional response delay, own input validity/timeout and an electrical gate. It inhibits motor energization when its measured concentration crosses `interlock_inhibit`, and releases only after a separate threshold/hysteresis condition. It does **not** alter methane itself, water physics, or the controller's internal state. Represent `interlock.inhibit`, `interlock.input_age_s`, `interlock.sensor_reading_pct`, `interlock.gate_open` (with precise Boolean polarity) as separate outputs.

- Use existing nominal inhibit 0.9% and hysteresis 0.2 percentage points as **proposed legacy-preserving values**, now explicit config.
- Default behavior on missing/stale interlock reading proposed fail-safe (gate inhibits power); selectable `hold_last` is an explicit alternative only if approved.
- Distinct sensor noise and random streams; **same underlying environmental concentration** unless spatial model deliberately extended later. Sampling and fault scenarios can cause the two observed readings to differ.
- FIBlock points on interlock sensor reading, command/enable path, and gate where legal; a fault must be able to defeat protection when correctly targeted, with clear actual electrical consequence. No hidden idealization that turns a dropped gate signal into guaranteed safe state unless explicitly encoded as the chosen safe-state convention.
- Prevent the protective gate from becoming a loophole where `pump.energized` records true while it is physically disconnected. The actual motor state is the downstream outcome.

## 4.6 Explicit physical/functional tests

- Command ON, power inhibited: command=ON, energized=False, flow decays/zero according to rotor dynamics, not instant equivalence.
- Command OFF with coast-down: energized=False immediately at chosen grid boundary, speed monotonically decreases, discharge decreases/ceases as required by pump curve, electrical draw=0 while off; no full-plateau legacy behavior in new profile.
- Pump energy over known ON interval equals integrated input power; coast-down cannot create negative energy.
- Empty sump: no negative level, no removal exceeding available water.
- Methane reading missing / stale: `hold_last` and timeout safety paths differ in predictable, tested way; identical exogenous environment.
- Interlock active with controller command ON: actual power inhibited, independent gate recorded; fault on main methane link cannot erase independent interlock state.
- Fault on interlock path: actual activation, altered signal, changed motor behavior where the fault has modeled reach; no unwarranted safety guarantee.
- All thresholds and policy/variant choices returned in `Result.provenance`.
