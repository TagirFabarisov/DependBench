<!-- The specification of the experiments as given by the author on 1 December 2026; the scripts in paper/ implement it.
     The exemplar was then called RiskCPS; only the name has been replaced by DependBench in this copy. -->

# DependBench — SEAMS 2027 paper experiments

Now that the artifact preparation and repository cleanup are complete, proceed with the implementation and execution of the experiments for Section 4 of the SEAMS 2027 paper.

The experimental design below supersedes the earlier exploratory experiments. It builds on the findings in `SECTION4_EXPERIMENT_ASSESSMENT.md`.

## 1. Purpose of the experiments

DependBench is being presented as a configurable CPS exemplar for research into dependability, risk modeling, and architecture exploration. We are not presenting a new optimization or architecture synthesis methodology in this paper.

The experiments must demonstrate:

- Heterogeneity of the physical, hardware, and software components.
- Architectural variability through component selection, subsystem configuration, and graph topology.
- Architecture-dependent error manifestation and propagation.
- Stochastic variability of system behavior and fault consequences.
- Integration with external optimization, reinforcement learning, and temporal-logic evaluation libraries.
- Computational feasibility of large-scale architecture exploration.
- Continuity between programmatic exploration in Python and model-based engineering in MATLAB/Simulink.

The experiments should constitute one coherent engineering investigation rather than a collection of unrelated integration examples.

## 2. Paper experiment directory

Prepare and maintain a dedicated `paper/` directory within the DependBench repository.

Use approximately the following organization, adapting it to existing repository conventions where appropriate:

```
paper/
    README.md
    requirements.txt
    configs/
    experiments/
    analysis/
    data/
        preliminary/
        exploration/
        reevaluation/
        matched_executions/
        simulink/
        performance/
    figures/
        scripts/
        generated/
    tables/
    reports/
```

Preserve existing preliminary experiments and their data, clearly identifying their DependBench version and separating them from the new campaign.

All figures and tables used in the paper must be reproducible from the supplied data without rerunning the computational experiments.

Provide separate entry points for:

- Running the complete experiment.
- Resuming an interrupted experiment.
- Performing a reduced-budget smoke test.
- Regenerating all paper figures and tables from existing data.

The paper directory should remain understandable and executable by an external artifact reviewer.

## 3. Design space

Explore the 16 design variables currently exposed by the DependBench design-space definition with nontrivial alternatives or numerical ranges.

### Structural decisions

- Communication topology: independent or shared sensing links.
- Local methane interlock: absent or present.

### Component variants

- Water-level sensor: basic or precise.
- Methane sensor: basic or precise.
- Interlock methane sensor: basic or precise, where applicable.
- Communication links: fast or slow.
- Pump: standard or large.

Use the actual component parameterizations from the current DependBench reference tables. In particular:

- Basic and precise sensors have sampling periods of 10 and 5 s and noise standard deviations of 0.05 and 0.01 in their respective units.
- Fast and slow communication links have latencies of 0.5 and 2 s.
- Standard and large pumps have rated discharge values of 0.02 and 0.03 m³/s, rated powers of 5 and 8 kW, and rotor time constants of 5 and 8 s, respectively.

### Handling of expired measurements and commands

Explore continued use of the last received value and fail-safe responses for:

- Controller methane measurements.
- Controller water-level measurements.
- Pump commands.
- Interlock methane measurements, where applicable.

### Numerical design variables

| Parameter | Search range |
|---|---|
| Upper water-level threshold | 1.5–2.6 m |
| Lower water-level threshold | 0.5–1.4 m |
| Controller methane inhibition threshold | 0.60–0.95% |
| Controller methane release threshold | 0.30–0.75% |
| Interlock methane inhibition threshold | 0.70–0.95% |

Respect all applicability and compatibility constraints.

Keep the ventilation variant, interlock hysteresis, and measurement/command timeout values at their documented defaults during the main exploration.

Do not modify the physical model or introduce artificial component costs, reliability parameters, or additional design variables.

Record the effective design-space definition and all fixed parameters in the experiment configuration.

## 4. Operating conditions

Use a simulation horizon of 7,200 s.

Evaluate candidate architectures under all four existing operating conditions:

| Condition | Mean water inflow (m³/s) | Inflow standard deviation (m³/s) | Methane-release arrival rate (h⁻¹) |
|---|---:|---:|---:|
| Nominal | 0.005 | 0.002 | 1.5 |
| Low demand | 0.003 | 0.0015 | 1.5 |
| High demand | 0.010 | 0.003 | 1.5 |
| High methane | 0.005 | 0.002 | 4.0 |

Use the existing scenario definitions rather than duplicating their implementation.

Keep the stochastic water inflow, water surges, methane releases, and sensor noise enabled.

Use common environmental seeds across architectures so that their behavior can be compared under equivalent environmental realizations.

## 5. Main fault scenarios

Evaluate every candidate under the following five scenarios.

Use the interval from 2,400 to 4,200 s for the deterministic faults.

| ID | Fault scenario | Specification |
|---|---|---|
| F0 | Fault-free reference | No injected faults |
| F1 | Loss of sensing communication | Packet loss on the communication link carrying methane measurements |
| F2 | Loss of pump commands | Packet loss on the command communication link |
| F3 | Reduced ventilation | Delivered fresh-air flow reduced to 40% of its nominal value |
| F4 | Erroneous methane measurements | Negative bias of 0.3 percentage points at the controller's methane measurement input |

For F1, resolve the injection point from the actual architecture:

- With independent communication links, affect the link carrying the methane measurements.
- With shared communication, affect the shared sensing link.

This is intentionally a communication-component fault. Under the shared topology, it may also prevent water-level measurements from reaching the controller. Do not replace it with a controller-input fault that would remove this structural difference.

F4, in contrast, is applied to the methane measurement channel at the controller input and must not directly modify the water-level measurement.

Use native FIBlock-Python fault injectors and the current public DependBench API.

Record the resolved injection points, fault parameters, activation intervals, and effective modifications for every architecture and scenario.

Do not silently skip a fault because an injection point is missing.

## 6. Temporal properties and physical evaluation quantities

Use RTAMT for STL evaluation.

Let:

- \(h(t)\) denote the true water level in meters.
- \(c(t)\) denote the true methane concentration in percent.
- \(u(t)\in\{0,1\}\) denote the actual electrical energization state of the pump motor.

Use the true physical signals, not the measurements received by the controller. The motor state must represent actual motor energization rather than the issued or received pump command.

Evaluate the following STL properties.

### P1 — Methane safety

\[
\varphi_1 =
\mathbf{G}\left(c < 1.0 \lor u=0\right).
\]

The pump motor must not be energized when the actual methane concentration is at or above 1%.

### P2 — Flood prevention

\[
\varphi_2 =
\mathbf{G}(h\leq 3.0).
\]

The water level must remain below or at the illustrative flood level of 3 m.

### P3 — Bounded methane-induced shutdown

\[
\varphi_3 =
\mathbf{G}\left(
c\geq1.0 \rightarrow
\mathbf{F}_{[0,5]}(u=0)
\right).
\]

When the methane concentration reaches 1%, the motor must be de-energized within 5 s.

P1 expresses strict methane safety. P3 additionally characterizes whether architectures respond within a bounded time when strict safety is violated. Report both, but do not treat them as independent contributions to an aggregate safety score.

### P4 — High-water response

\[
\varphi_4 =
\mathbf{G}\left(
(h\geq2.6 \land c<0.6)
\rightarrow
\mathbf{F}_{[0,30]}(u=1)
\right).
\]

When the water level reaches 2.6 m under low methane concentration, the motor should be energized within 30 s.

Use fixed requirement thresholds across architectures. Do not substitute architecture-specific control thresholds into the requirements.

These requirements are researcher-defined experimental requirements, not mining-industry certification requirements.

### Evaluation semantics

For every execution, retain:

- Satisfaction verdict of each STL property.
- Quantitative robustness of each property.
- Duration of flooding.
- Peak water level.
- Duration of motor energization at methane concentrations of at least 1%.
- Electrical energy consumption in kWh.
- Total water removed.
- Total motor energization duration.

Where useful, also retain the number of motor switching events.

For bounded-response properties, report trigger occurrence and distinguish vacuous satisfaction from observed satisfaction. Account explicitly for the finite simulation horizon and incomplete future windows.

Use consistent temporal alignment of the physical and electrical signals. Validate the monitor implementation against synthetic traces and manually calculated examples.

Do not combine unnormalized STL robustness values of different physical units into one scalar quantity.

## 7. Common architecture evaluation and search objective

Implement one architecture-evaluation function used unchanged by both external search methods.

For each architecture, evaluate the Cartesian product of:

- Four operating conditions.
- Five fault scenarios.
- Sixteen exploration seeds.

Use exploration seeds 1–16.

This gives 320 simulation executions per candidate architecture.

Define the following dimensionless quantities for one execution:

\[
z_m=\frac{T_m}{T},
\qquad
z_f=\frac{T_f}{T},
\qquad
z_e=\frac{E}{P_{\max}T/3600},
\]

where:

- \(T_m\) is the duration of hazardous motor energization.
- \(T_f\) is the flooding duration.
- \(E\) is the electrical energy consumption in kWh.
- \(T=7200\) s.
- \(P_{\max}=8\) kW, the highest rated pump power in the explored design space.

Use the scalar minimization objective

\[
J(x)=
10\,\overline{z_m}
+\overline{z_f}
+0.1\,\overline{z_e}.
\]

The averages are taken over the complete operating-condition, fault-scenario, and seed panel.

The weighting represents an illustrative engineering preference for avoiding hazardous motor energization, followed by flooding and energy consumption. It is not a generally applicable risk measure or a proposed DependBench methodology.

Retain the individual quantities, per-condition results, STL outcomes, and distributions independently of the scalar objective.

Do not discard architectures because they violate a temporal property. Their violations are important experimental evidence.

## 8. Integration with Optuna and Stable-Baselines3

Implement two search procedures using the same architecture-evaluation function.

### Optuna

- Use the TPE sampler.
- Support categorical, numerical, and conditionally applicable decisions.
- Minimize \(J(x)\).
- Use a search budget of 256 candidate evaluations.
- Use optimizer seed 42.

### Gymnasium and Stable-Baselines3

- Use PPO with a Gymnasium environment built around the DependBench design encoding.
- Use the same design variables and architecture-evaluation function.
- Each valid action selects a complete candidate architecture.
- Return the reward \(r=-J(x)\).
- Use a budget of 256 candidate evaluations.
- Use PPO seed 42.
- Use 64 rollout steps and a batch size of 32.

Ensure the environment does not conduct an additional redundant simulation before calling the shared evaluation function.

Handle conditional decisions and invalid parameter combinations consistently. Log invalid proposals and any additional method-specific operations.

Where repeated candidate architectures occur, reuse their evaluation results if the complete experimental configuration is identical. Record the distinction between candidate proposals, valid evaluations, unique architectures, cached evaluations, and actual simulation executions.

The maximum planned exploration cost is:

\[
2\times256\times4\times5\times16
=163840
\]

simulation executions, before cache reuse and any invalid proposals.

This is a demonstration of integration with two different research libraries. Do not present it as a statistically rigorous comparison between PPO and TPE, and do not claim superiority of either method.

Report their search trajectories and the architectures they discover.

## 9. Independent architecture reevaluation

Select up to eight distinct representative architectures from the exploration results:

1. The default DependBench architecture.
2. The architecture with the lowest scalar objective found by Optuna.
3. The architecture with the lowest scalar objective found by PPO.
4. The architecture with the lowest mean hazardous motor energization, breaking ties by flooding and then energy consumption.
5. The architecture with the lowest mean flooding duration, breaking ties by hazardous motor energization and then energy consumption.
6. The architecture with the lowest mean energy consumption, breaking ties by hazardous motor energization and then flooding.
7. A representative architecture without a local methane interlock, selected by the lowest scalar objective among such architectures.
8. A representative architecture with a local methane interlock, selected by the lowest scalar objective among such architectures.

If categories select the same architecture, deduplicate them. Retain all selection reasons.

Reevaluate these architectures under the complete set of operating conditions and fault scenarios using 256 independent seeds, numbered 1001–1256.

Do not use these seeds during exploration or architecture selection.

For eight distinct architectures, this requires 40,960 simulation executions.

Report:

- Mean, median, standard deviation, and relevant quantiles of physical evaluation quantities.
- Number and proportion of realizations with hazardous motor energization.
- Number and proportion of realizations with flooding.
- STL satisfaction frequencies and robustness distributions.
- Results separately for each operating condition and fault scenario.
- Paired differences between selected architectures using common seeds.

Include uncertainty intervals for empirical event frequencies and relevant paired estimates.

Do not interpret zero observed violations as proof of safety.

## 10. Controlled architectural comparisons

In addition to the architectures selected through exploration, conduct targeted comparisons in which one relevant architectural decision is changed while the remaining decisions are held constant.

Use the independent reevaluation seed set.

### Communication topology

Compare independent and shared sensing links under F1.

Investigate the loss of methane and water-level measurements, measurement age, controller decisions, motor commands, and physical consequences.

### Policies for expired information

Compare continued use of the last received measurement or command against the corresponding fail-safe response.

Examine F1 and F2.

### Local methane interlock

Compare otherwise identical architectures with and without the local methane interlock under F1 and F2.

Investigate whether the interlock prevents an erroneous pump command from resulting in motor energization under hazardous methane concentrations.

### Component heterogeneity

Compare basic and precise methane sensors and standard and large pumps while keeping other design variables fixed.

Investigate their influence on controller decisions, flooding, motor energization, and electrical energy consumption.

### Numerical control parameters

Examine the controller methane inhibition threshold at 0.60, 0.70, 0.80, and 0.95%, holding the release threshold at 0.50%.

Examine the three water-level threshold pairs:

- 1.5/0.5 m.
- 2.0/1.0 m.
- 2.6/1.4 m.

Use these comparisons to identify which changes explain the observed physical and temporal-property outcomes.

Do not manufacture trade-offs. If a configuration improves both flooding and methane safety, report that observation.

Reuse already available execution results wherever possible.

## 11. Additional fault investigations

Conduct a focused investigation of the selected protection mechanisms rather than incorporating architecture-dependent interlock faults into the main optimization objective.

For architectures with an interlock, evaluate:

- Loss of pump commands combined with an interlock gate stuck in the conducting state.
- Loss of pump commands combined with a negative interlock sensor bias of 0.5 percentage points.
- Loss of pump commands combined with unavailable interlock measurements.
- Positive interlock sensor bias of 0.5 percentage points without a communication fault.

Use the deterministic interval of 2,400–4,200 s.

Compare these results against the appropriate single-fault and fault-free references.

For multiple-point fault injection, verify that each fault has its own correctly instantiated event and effect objects and that each injector behaves as configured.

Also evaluate stochastic intermittent loss of sensing communication, using the existing fault model with a failure rate of \(1/600\ \mathrm{s}^{-1}\) and mean repair duration of 120 s.

Use the high-methane operating condition and the independent reevaluation seeds for these supplementary investigations.

For stochastic faults, control and record the fault random seeds separately where supported. Verify reproducibility and comparable fault exposure across architectures.

The purpose of this investigation is to demonstrate multiple-point and stochastic fault injection and the limitations of individual protection mechanisms.

## 12. Matched executions and error propagation analysis

Select representative matched executions from the independent reevaluation and controlled comparisons.

Retain complete multivariate time series and fault evidence for these executions.

Where applicable, include:

- True water level.
- True methane concentration.
- Sensor measurements.
- Measurements received by the controller.
- Measurement ages and expiration states.
- Issued and received pump commands.
- Controller state.
- Motor energization.
- Rotor speed and pump discharge.
- Ventilation flow.
- Interlock measurement and gate state.
- Fault injection intervals.
- Directly modified signals and recorded fault effects.

Use architecture graphs to identify the relevant component interconnections and structural error propagation paths.

Show how the selected architectures differ in their behavior under the same environmental realization and corresponding fault specification.

Distinguish structural reachability and observed signal differences from formally established causal relationships.

Select illustrative traces using documented criteria. They should contextualize the statistical results rather than substitute for them or conceal contradictory observations.

## 13. Computational performance

Measure computational performance using the actual paper evaluation workflow, including temporal-property monitoring and data retention.

Record:

- Hardware and operating system.
- Python, DependBench, FIBlock-Python, RTAMT, Optuna, Gymnasium, and Stable-Baselines3 versions.
- Number of candidate proposals and unique evaluated architectures.
- Actual number of simulation executions.
- Simulation horizon and number of recorded samples.
- Number of worker processes.
- Simulation execution time.
- Temporal-property evaluation time.
- End-to-end campaign time.
- Parallel execution throughput.
- Volume of stored data.
- Peak memory consumption, where measurable.

Benchmark the common evaluation procedure with 1, 4, 8, and, where supported, 10 worker processes using a fixed set of 512 executions.

Use three repetitions per worker configuration and distinguish cold-start overhead from steady-state throughput.

Measure the additional cost of evaluating the four STL properties.

Compute temporal-property outcomes inside worker processes if this functionality has been implemented during the cleanup.

Do not retain all simulation signals for every execution. Retain the scalar metrics, temporal-property outcomes, provenance, and identifiers. Store full signals selectively for the matched-execution analysis.

Ensure that selected executions can be reproduced from their stored configurations and seeds.

## 14. Python–Simulink interoperability

Select up to three distinct architectures obtained from the actual exploration and independent reevaluation:

- The lowest-objective discovered architecture.
- A representative architecture without an interlock.
- A representative architecture with an interlock or different communication topology.

Automatically transfer their architecture definitions to MATLAB/Simulink.

Transfer compatible operating conditions, environmental realizations, and deterministic fault configurations.

Use 16 of the independent reevaluation seeds, numbered 1001–1016, under the high-methane operating condition.

Use the fault-free reference and compatible deterministic communication-loss or command-loss scenarios.

Demonstrate:

- Automatic instantiation of the selected architecture.
- Correspondence of component variants and parameters.
- Correspondence of subsystem composition and interconnections.
- Execution of the corresponding Simulink model.
- Inspection of the physical subsystems, communication paths, Stateflow controller, and protection mechanisms.
- Availability of the executable models for subsequent model-based modification and investigation.

Include one noise-free matched execution per transferred architecture to check numerical correspondence. Keep the stochastic runs separate.

Do not claim numerical equivalence of individual noisy trajectories. The Python and MATLAB implementations may generate different sensor noise realizations, and threshold-dependent decisions can amplify these differences.

Document any unsupported fault types or remaining interoperability restrictions.

## 15. Figures and tables

Generate publication-quality vector PDF figures from stored experimental data.

Prepare the following figure candidates. We will decide which panels enter the final paper according to the available space.

### Architecture exploration

- Scatter plots of flooding duration against hazardous motor energization.
- Flooding duration against electrical energy consumption.
- Highlight selected architectures and distinguish architectures with and without a methane interlock.
- Search trajectories for Optuna and PPO, without claims of comparative superiority.

### Architecture-dependent behavior

- Side-by-side architecture graphs showing independent and shared sensing links.
- Architecture graphs with and without the local methane interlock.
- Matched time-series panels showing error manifestation and physical consequences.

### Stochastic variability

- Empirical distributions of flooding and hazardous motor energization.
- Event occurrence frequencies.
- Comparison between exploration results and independent reevaluation.

### Controlled comparisons

- Effects of communication topology and expired-information policies.
- Effects of component variants.
- Effects of methane inhibition and water-level thresholds.
- Effects of multiple faults on the protection mechanism.

### Computational performance

- Throughput as a function of worker count.
- Simulation and temporal-property evaluation cost.
- Campaign-scale execution and storage statistics.

### Python–Simulink interoperability

- Selected architecture obtained through Python exploration.
- Corresponding instantiated Simulink model.
- Representative execution traces or aggregate comparisons.

Also produce machine-readable tables and LaTeX table fragments for:

- Experimental settings.
- Selected architecture configurations.
- Temporal-property outcomes.
- Physical evaluation quantities.
- Computational performance.

Use consistent visual conventions, colors, labels, units, and architecture identifiers across figures.

All plots must be generated from data rather than manually edited to improve the appearance of results.

## 16. Reproducibility and artifact evaluation

Maintain complete provenance for the final results:

- Source-code commit.
- Software and dependency versions.
- Experiment configuration.
- Architecture identifiers and effective parameter values.
- Operating conditions and fault specifications.
- Environmental and fault seeds.
- Execution identifiers.
- Recorded metrics and temporal-property outcomes.

Maintain a mapping between every paper figure/table and its:

- Experiment configuration.
- Source dataset.
- Analysis script.
- Figure-generation script.
- Generated output.

Provide a README containing exact commands for installation, smoke testing, full execution, resumption, analysis, and regeneration of figures and tables.

Avoid requiring reviewers to download hundreds of gigabytes of raw simulation data. Supply compact per-execution data and selected complete traces sufficient to reproduce the reported analysis.

Do not publish releases, upload datasets externally, or push repository changes without authorization.

## 17. Execution procedure

Proceed in the following order:

1. Inspect the existing implementation and the changes made during artifact cleanup.
2. Implement the experiment configuration and shared evaluation procedure.
3. Implement and test the STL properties against synthetic and actual DependBench traces.
4. Verify the fault scenarios for all relevant architecture configurations.
5. Implement both search integrations.
6. Run a small complete smoke test.
7. Confirm reproducibility, correct temporal alignment, correct metric units, absence of redundant simulations, and successful storage and resumption.
8. Execute the main exploration campaign.
9. Select and independently reevaluate the architectures.
10. Execute the controlled architectural comparisons and additional fault investigations.
11. Execute the computational performance measurements and MATLAB/Simulink transfer.
12. Generate the data tables, figures, and experiment report.

The experimental settings above constitute the specification. You may adjust purely technical implementation details where necessary, but do not silently change the scientific semantics, objective weights, STL formulas, thresholds, fault specifications, seed sets, or evaluation budgets.

If a setting exposes a genuine implementation limitation, document it and complete all unaffected experimental tasks. Do not fabricate results or modify the physical model to obtain more interesting behavior.

## 18. Deliverables

Provide:

- Complete experiment source code.
- Configuration files.
- Tests and smoke-test results.
- Experimental data and provenance.
- Publication-quality figures.
- CSV and LaTeX tables.
- Reproducibility instructions.
- A concise technical report summarizing the actual results, computational costs, observed architectural differences, unexpected findings, and limitations.

The report must clearly distinguish experimentally supported observations from hypotheses and interpretations.

The main purpose is to provide the evidence needed to write Section 4 of the SEAMS paper and a reproducible experimental package for its artifact reviewers.
