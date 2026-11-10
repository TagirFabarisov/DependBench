# 05 — Native FIBlock-Python connection contract

## 5.1 Actual current mechanism and target

The audited RiskCPS already uses FIBlock's real `Campaign.advance(t)` and `Campaign.inject(point,value)` via `InjectionHooks`, preserving caused-by tags; **do not reimplement fault events or effects**. The requested change is richer signal wiring, validation, lifecycle management, and user observability. Use verified FIBlock-Python commit `7a32825` as reference and inspect its live API before committing. Correct upstream FIBlock only where the feature is genuinely generic and owner permits; maintain its 57 tests.

A user must be able to pass genuine FIBlock `Campaign`, `FaultInjector`, fault type, event, duration/repair and chained trigger objects. Arbitrary FIBlock combinations need **type validation**, not a tiny RiskCPS-only fault catalogue. Keep serialization through FIBlock's own `campaign.spec()`/`from_spec()` where possible.

## 5.2 Canonical point discovery and metadata

Define `injection_points(architecture) -> tuple[PointInfo,...]`, stable order, with at minimum:

```
PointInfo(id: str, source: str, destination: str|None,
          signal: str, value_kind: str, unit: str|None,
          allowed_fault_families: tuple[str,...],
          writable: bool, active_in_architecture: bool)
```

Every *modeled* intercomponent value crossing must have a semantic point. At minimum cover sensor raw readings and delivered readings, water/methane links, command issued and command received, interlock sensor/enable/gate, pump capacity/electrical input where physically meaningful, ventilation request/available/actual airflow, and true environmental plant→sensor measurement boundary. Avoid injecting arbitrary objects into FIBlock numeric `Bias`/`Gain` faults.

**Naming recommendation:** stable path `component.port` for a source signal, `source.port->target.port` where two different fault boundaries are meaningful. Maintain explicit aliases for old point names and fail with deprecation notice on conflicts; silently dropping old points is prohibited. Do not manufacture hundreds of redundant names for the same physical signal.

## 5.3 Type compatibility — mandatory fail-fast behavior

Document a point/type matrix and test it. A proposed minimum:

| Signal kind | Valid examples | Invalid examples |
|---|---|---|
| scalar float (`methane_sensor.reading_pct`, `ventilation.actual_m3_s`) | FIBlock numeric bias, drift, noise, gain, stuck-at, freeze, and supported time faults | nonsensical bit flips unless explicitly typed/encoded |
| boolean (`interlock.gate`, `pump.command`) | supported stuck-at, freeze, omission/delay through a message boundary | `Bias(0.3)` on a Boolean |
| message delivery boundary | PacketLoss, Delay, Freeze where semantically supported | direct arithmetic on `Message` object |
| discrete mode / enum | supported categorical fault semantics only if FIBlock supplies them; otherwise explicitly unsupported | numeric bias on a state string |

On a link, apply numeric value faults to the **typed payload**, retaining `Message` metadata, original sample/delivery timestamps and fault tags. Apply timing/loss faults at delivery boundary using FIBlock's mechanisms. If FIBlock's actual API cannot express a requested combination, raise `UnsupportedFaultAtPoint` with point, data type, fault class, and a supported-alternatives hint; never let a `TypeError` escape from trying to add numeric bias to `Message`.

Unknown point -> `UnknownInjectionPoint` before run. Inactive due to architecture -> clear `UnavailableInjectionPoint`. Two fault injectors with same name -> reject or namespace deterministically, never silently collide. Validate bound values, no implicit numeric/unit conversions, and document physically constrained outputs (raw corrupted vs clamped/saturated physical flow).

## 5.4 Campaign lifecycle and simulation clock

- User-provided `Campaign` reused across runs must not retain prior simulation time or random state accidentally; create run-local cloned campaign from `spec` if safe, else explicit reset and re-seeding with proven test equivalence. Do not mutate the caller's campaign in a way that breaks repeatability without documentation.
- Advance FIBlock at **t=0** and on a documented regular injection clock (proposed period = physics step, `01:S08`). Do not advance on each incidental event arrival, whose number depends on architecture.
- FIBlock events scheduled at arbitrary real-valued times have **scheduled time** and **realized activation time**. Quantization follows first injection tick at/after scheduled onset; if at t=0, activate at t=0 when FIBlock semantics permit. A failure `FailureRate` is physical-time hazard; `FailureProbability` applies per regular poll and is labeled accordingly.
- FIBlock's trigger chaining, stochastic repair, and simultaneous active injectors must be preserved. Fixed-campaign wrappers may restrict scenarios only as study-specific helpers, never as core restrictions.
- If advancing at regular ticks changes old activation times, update physical profile/protocol version and reference tests explicitly; do not claim identical historical results.
- Use disjoint named RNG namespaces: `riskcps.environment.*`, `riskcps.component.*` and `fiblock.*` or FIBlock-side equivalent, with cross-process stable cryptographic name hashing. Two names may never intentionally be equal for independent streams (audit collision L7).

## 5.5 Fault state versus physical effect: exact result meaning

Expose three logically distinct quantities per fault injector:

- **Configured:** campaign has a fault definition; known before execution.
- **Activated:** FIBlock reports start/end or active interval (including activation that never reaches a sampled signal).
- **Effective:** at least one actual value or delivery was changed/suppressed/delayed by that injected fault, recorded with a valid causal source. Do **not** treat activation as effect, or a static enabled definition as activation.

Define `FaultActivation` schema at minimum:

```
name, point, fault_type, configured_event, configured_effect,
scheduled_s (optional), activated_s (optional), deactivated_s (optional),
first_modified_s (optional), last_modified_s (optional),
modified_count, active_at_end, observed_effect: bool,
provenance: campaign/injector spec + seed
```

`first_modified_s` may be null when activated but no value was altered. `deactivated_s` null for open/never-ended intervals. A fault with `Bias(0)` can activate and yet be ineffective. For packet loss, an actual suppressed message is an effective event even though no downstream value appears. For delay, actual delivery shift is effective. Signal tags must remain attributable after the message envelope is reconstructed.

`result.faults.flag(name)` returns time-aligned Boolean **active state** for configured injector on the defined grid (not effectiveness). `result.faults.effect_flag(name)` or equivalent returns separate true events/intervals when changed values occurred; document sparse versus dense representation. `result.faults.affected(name)` is *observed propagation provenance*, not a causal proof; tags may be conservative across downstream arithmetic. Expose configured campaign JSON and activation log in every faulted Result even with minimal trace recording.

## 5.6 Thin integration layer

Implement `riskcps/faults.py` or equivalently small module with:

- public point discovery and compatibility lookup;
- mapping/binding FIBlock campaigns to typed points;
- validation, cloning/reset/seeding, deterministic start/stop semantics;
- conversion of log records to activation intervals/flags; storing minimal provenance;
- mapping of FIBlock `MISSING` into actual RiskCPS absence semantics without redefining it independently.

Do not write new `Bias`, `PacketLoss`, `FailureRate`, etc. classes. A generic `InjectionLog.intervals()` helper may belong upstream FIBlock, but do not make RiskCPS installation depend on unmerged code; choose a thin RiskCPS adapter if necessary and document the upstream candidate. Avoid adding unnecessary FIBlock runtime overhead to nominal runs.

## 5.7 Mandatory FIBlock acceptance scenarios

1. Known methane sensor Bias at t=1800 for 600 s alters **only** appropriate reading and downstream effects; activation and actual modifications reported; same seeded repeat identical across processes.
2. Numeric Bias on a link must affect the numeric **payload** when the point is explicitly payload-typed; Bias on message envelope fails before simulation with typed error.
3. Unknown/misspelled point fails before execution (not silent no-op).
4. `Bias(0)` activates but is recorded ineffective; PacketLoss activated when no message sent may have zero modifications.
5. Fault at t=0 activates at prescribed first timestamp; off-grid scheduled 100.3s activates on selected grid tick and both times recorded.
6. Reusing same Campaign for two runs either clones or resets reproducibly without “time backwards” errors.
7. Two independent faults and one chained trigger behave according to FIBlock's own semantics; activation and deactivation times tested.
8. Common communication link fault affects two readings only in shared topology; does not falsely cross independent topology.
9. Ventilation flow fault changes methane state while **gas source event digest** remains identical in matched pair.
10. FIBlock package install/version/import and its own 57 tests pass cleanly with no sibling path hack; FIBlock's upstream license/version remain intact unless approved.
