# 08 — Research-framework adapters and executable examples

## 8.1 Adapter design rule

**Adapters depend on RiskCPS; RiskCPS never depends on adapters.** No core import of Gymnasium, PyTorch, Stable-Baselines3, attention-DSE, RL-DSE, BoTorch, a reward, or a paper-specific campaign. Adapters must invoke public `simulate/simulate_pair/simulate_many` and read `Result`; no duplicate wiring, physics or fault injection. Use optional extras `riskcps[gym]`, `riskcps[viewer]`, etc., not compulsory heavy installs.

## 8.2 Plain-data external DSE adapter — mandatory

Provide `riskcps.adapters.dse` with a small stable protocol:

```python
from riskcps.adapters import dse
space = dse.design_space()          # plain JSON-compatible manifest
observation = dse.evaluate(
    decisions={"methane_interlock": "local", "comm_topology": "independent"},
    conditions={"scenario": "nominal", "horizon_s": 7200.0},
    seeds=[1, 2],
    faults=None,
    record="minimal",
)
# observation contains validated design, run IDs, metrics, optional request-only
# property outcomes, graph, fault provenance, configuration versions and cost.
```

`evaluate` may return a mapping typed by a dataclass with `.to_dict()`. It must not define reward or qualification. `requirements=...` may select optional named monitor set after simulation, but no monitor is obligatory. `cost` here means *actual execution cost / number of simulations*, not the user's design objective. Return number of physical executions. All key names and units documented. Batch calls preserve seed order and reproducibility.

For different optimization methods, the **same input/output schema** is used. No architecture-specific RiskCPS tuning to suit one optimizer. Public graph is derived from actually constructed architecture; no speculative fault-propagation prediction is reported as physical observation.

## 8.3 Gymnasium design-selection adapter — mandatory

`DesignEnv` is an **episodic design evaluator**. One `step(action)` represents choosing one architecture and executing its specified finite experiment. This is not runtime control of a pump. Gymnasium standard API `reset(seed=...) -> (obs, info)` and `step(action) -> (obs, reward, terminated, truncated, info)`; action and observation spaces are fixed and implementable.

Proposal:

- Action: a `gymnasium.spaces.Dict` or `MultiDiscrete` encoding only the actual finite/quantized design choices. Continuous parameter options are explicit `Box` with bounded ranges. Include `decode_action`/`encode_architecture` and validate conditional choices. Invalid actions follow a *documented* policy (recommended: raise an informative error rather than silently repair/snap).
- Observation: fixed-schema numeric feature vector with architecture encoding, last evaluation metrics and mask, remaining budget; use masks for unset initial fields, no NaNs in spaces that reject them. Include exact schema in documentation. Do **not** prewire P1–P5 or raw variable-length traces into fixed observations.
- Reward: **callable supplied by the user**, receiving the result(s)/optional evaluation, not built into RiskCPS. For a runnable example only, provide a documented trivial objective such as `water_removed_m3` and label it illustrative; this is not the historical IECON or DSN reward.
- Episode: `reset` clears selected-design history and uses a newly specified run-seed stream; `terminated` follows explicit user goal/condition if configured; `truncated` when evaluation budget is exhausted; both meanings documented. `info` includes run identifiers, full result references or summaries, fault evidence and actual execution count.
- `check_env` must pass; repeated reset with same seed reproducible; action mapping deterministic; external RL libraries optional, not required for tests.

**No assumption that the model learns anything.** This is a benchmark adapter, not a complete RL algorithm.

## 8.4 Gymnasium runtime-control adapter — optional / deferred approval

`ControlEnv` would let an agent control the pump every supervisory period based only on delivered sensor readings (including faults), never true latent states unless explicitly selected as an observation model. This **changes the plant's control boundary** and requires scientific choice of external command authority, action/observation space, reward, episode termination, and safety-override semantics. It is **not mandatory for v1**, despite the old audit suggesting two Gym adapters. Do not fabricate it as a “free” wrapper.

If separately approved: build an external-controller component through the same public simulator stepping facilities, preserve interlock, timestamp semantics and FIBlock access, define an explicit `step` until next decision boundary, and pass Gymnasium's environment checker. Do not implement by repeatedly reconstructing the system or by bypassing its physical state.

## 8.5 Examples required for the exemplar

All examples use **public imports**, require no edit to RiskCPS source, and run in a clean environment. Examples must be executed by test suite in a quick mode and ship with stable expected-output schema, not hard-coded stochastic pass rates.

1. `examples/01_nominal.py`: choose an architecture and conditions; simulate; read water level, methane, motor energized and discharge; print physical metrics and model-version provenance.
2. `examples/02_fiblock_fault.py`: enumerate typed injection points; construct real FIBlock fault; inject methane-sensor bias; demonstrate configured/activated/effective and print fault flag and traces.
3. `examples/03_ventilation_fault.py`: inject airflow degradation; simulate nominal/faulty pair with shared exogenous methane source; compare Q and c; show both event digest and endogenous difference.
4. `examples/04_matched_pair.py`: nominal-versus-faulty repeated seeds; demonstrate exact environmental matching, per-seed outcomes and record versions, without claiming all runs are safe.
5. `examples/05_external_dse.py`: a dependency-free random architecture search using **the plain-data API** and an explicitly user-defined illustrative objective; enough to demonstrate plug-and-play; no DSN search internals.
6. `examples/06_gym_design.py`: Gymnasium `DesignEnv`, random actions, reset and step, result via `info`; requires `[gym]` extra only.
7. `examples/07_properties_optional.py`: simulate first, optionally evaluate P1–P5 or other named example requirements; show one `not_exercised`/`undefined` case on constructed evidence, so absence is not interpreted as pass.
8. `examples/08_batch_and_save.py`: run workers=1 and parallel, save/load results and inspect source digests/provenance.

Retain viewer support as optional; update old viewers to new signals and true electrical safety only if doing so does not create an alternate simulator path. Clearly label old examples broken or migrate them; previously audited `examples/seams_milestone.py` crashes with a TypeError and cannot remain advertised as runnable.

## 8.6 Usability acceptance

For a fresh user who knows Python but not RiskCPS internals, the README must explain: installation (including FIBlock), physical-system overview, what is illustrative, one command to run nominal, one to inject a fault, one to inspect fault flags and a signal, one to connect external DSE, one optional Gym command, one to reproduce test baseline. No dependency on `../FIBlock-Py/src` or existing sibling repo layout. Provide exact documented error messages for unknown points, unsupported faults, unavailable optional extras, invalid configurations and missing recorded signals.
