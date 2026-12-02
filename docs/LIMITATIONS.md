# Limitations

What DependBench is: a small, fast, reproducible executable model of one mine dewatering station with a configurable
architecture and native fault injection. It runs the system and reports what happened; it evaluates nothing.

What it is not, and what its results therefore cannot support:

1. **Not validated against measurements.** The equations are mass balances verified against their closed forms. The
   parameters are illustrative benchmark values. Agreement with an established equation is not empirical validation.
2. **Not a regulatory or certification instrument.** No claim is made about compliance with any regulation. The
   levels for which time above is reported (`Conditions.methane_thresholds_pct`, by default 1.0 %) are descriptive
   settings and mean nothing normative.
3. **One well-mixed volume.** No layering under the roof, no transport delay between a release and a sensor, no airway
   network, no fire, no temperature or pressure effects. Both methane sensors see the same concentration and can
   differ only by sampling instant, noise and faults.
4. **The methane source is exogenous and its statistics are a design choice.** Poisson onsets, rectangular 120 s
   releases, volume `min(Exp(1.5 m³), 4.5 m³)`. The cap is not a geological maximum. Emission does not depend on
   pumping or water.
5. **The pump is a surrogate.** First-order rotor speed, a quadratic head curve against a static head, rated electrical
   input whenever energized. No efficiency curve, no torque, no start-up current, no cavitation, no water hammer.
   Discharge over a step is the mean of the curve at the step's ends.
6. **Sensors** add white Gaussian noise and have no response time of their own.
7. **The electrical state changes on the physics grid** (default 1 s). Faster phenomena are not represented.
8. **The interlock is not a certified safety function.** It is an independent path with its own faults; a fault on its
   gate, enable signal or sensor defeats it.
9. **Ventilation has no control loop.** It is requested at its rated flow or by an external schedule; nothing reacts
   to methane automatically. Only one named ventilation variant (`baseline`) has an approved value; other flows are set
   through `overrides`.
10. **No redundancy variants** (duplicate voting sensors, standby pump), no multiple stations, no network simulator
    behind the links (fixed latency only).
11. **Finite evidence, no built-in evaluation.** An execution, or any number of them, describes those executions.
    DependBench defines no requirements, objectives or verdicts; whatever a user evaluates on the results holds for the
    executions evaluated and is the user's claim.
12. **The fault tag is conservative.** `affected(name)` lists where a fault's tag was seen; tags are passed through
    decisions and physics without checking that the value really changed, so it is evidence of a possible path, not
    of cause.
13. **Where it has been run.** macOS on Apple silicon with Python 3.9 to 3.14 and NumPy 2.0 to 2.5, and, by the
    automated procedure on GitHub's machines, Linux and Windows with Python 3.10 to 3.14 (details in
    `INSTALLATION.md`). Identical results across processes and across Python and NumPy versions were verified on
    macOS; on Linux and Windows the documented value of one seeded execution was reproduced to six decimals.
14. **One architecture family.** The design space is the one listed in `docs/REFERENCE_TABLES.md`; only one
    ventilation variant has a value.
15. **Visualisation is optional and descriptive.** `dependbench.viz` draws executions, matched pairs, sweeps and the built
    architecture; it needs Matplotlib (and ipywidgets for the notebook panel), is never imported by the simulator, and
    shows no verdict and no cause.
16. **Comparison is not attribution.** `dbench.compare` reports when a fault was active, when it modified a value, where
    two executions were observed to differ, and what the wiring makes reachable, each separately. An observed
    difference and reachability are not proofs of cause, and only recorded signals are compared.
17. **A controller of your own replaces the decision only.** It is called at the simulator's decision instants with
    what the controller has received; there is no step-by-step interface and no way to act between decisions or on
    anything but the pump command. The controller-side architecture choices are then information for that logic, not
    behaviour enforced by DependBench. The independent interlock and the pump's treatment of an expired command stay in force.
18. **A second implementation exists in MATLAB/Simulink** (`simulink/`). The two represent the same exemplar and are
    not numerically equivalent; see `docs/SIMULINK_PYTHON_CORRESPONDENCE.md` for what is common and what differs.
