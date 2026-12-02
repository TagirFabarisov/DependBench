# Experiments of Section 4 — technical report

1 December 2026. DependBench 0.5.0, at the time of the experiments still called RiskCPS (model `minepump_v2_illustrative` 2.0), FIBlock-Python 0.3.1, Python 3.9.6, macOS on
an Apple M4 (10 cores). Specification: `EXPERIMENT_SPECIFICATION.md`; settings: `../configs/campaign.json`; where each
figure and table comes from: `FIGURES_AND_TABLES.md`.

Every physical parameter is an illustrative benchmark value. The requirements P1–P4, the objective J and its
weights are choices of this investigation, not part of DependBench and not mining-industry requirements. The numbers
below are observations on the listed seeds; zero observed events is a count, not a proof.

In this report, **Observed** marks what the stored data show, and **Interpretation** marks my reading of it, which
the data are consistent with but do not establish.

---

## 1. What was run

| Stage | Content | Executions | Wall-clock time |
|---|---|---|---|
| Exploration | Optuna (TPE) and Stable-Baselines3 (PPO), 256 proposals each, one shared evaluation procedure; each architecture on 4 conditions × 5 fault scenarios × seeds 1–16 | 153,920 (481 architectures × 320) | 1 h 31 min, the two searches side by side with 5 worker processes each |
| Re-evaluation | 5 selected architectures on seeds 1001–1256 | 25,600 | 15 min, 10 workers |
| Controlled comparisons | 17 single-decision variants of the default architecture, same panel and seeds | 87,040 | 49 min |
| Additional faults | interlock under a second fault (4 architectures × 6 scenarios), intermittent communication loss (6 architectures × 2), `high_methane`, seeds 1001–1256 | 9,216 | 6 min |
| Matched executions | 5 cases × 2 architectures × (fault-free, faulty), every signal stored | 20 | 3 s |
| Simulink | 3 architectures, 16 seeds, fault-free, F1, F2, and one noise-free execution each | 147 in Simulink (and as many in Python) | 13 min |
| Performance | fixed set of 512 executions; 1, 4, 8, 10 workers, three repetitions; three recording variants | 18,432 | 19 min |

About 276,000 executions of 7,200 simulated seconds each are stored as compact per-execution rows (38 MB in all);
signals are stored only for the 20 matched executions.

### How the specification was implemented where it left a choice

- **Invalid proposals.** A proposal that violates a compatibility constraint (in practice: release threshold not
  below the inhibition threshold) is not simulated and receives J = 11.1, the largest value J can take, in both
  searches. Each search made 256 proposals; PPO's 31 invalid ones count towards its 256.
- **Conditional decisions.** Optuna is asked for the interlock's sensor, policy and threshold only when the interlock
  is present. PPO always emits 16 numbers; those that do not apply are ignored. Before evaluation every architecture
  is brought to one description (inapplicable decisions at their defaults), so one architecture has one identifier.
- **PPO's action.** A point of [−1, 1]¹⁶ mapped to [0, 1]¹⁶ and decoded by DependBench's design encoding; one-step
  episodes; constant observation.
- **Signal alignment.** Sample k carries the time (k + 1) s: level and concentration at the end of step k, motor
  energization during step k. With this alignment the monitors reproduce DependBench's own metric "motor energized at
  ≥ 1 % methane" exactly on actual executions (tested).
- **Motor state in the robustness.** The motor state has no unit; it enters as a saturated signal (±100). P1's and
  P3's robustness is then a methane margin in %, P2's a level margin in m. P4's premise combines a level and a
  concentration, so its robustness mixes two units: it is stored, but P4 should be read through its verdict and delays.
- **Finite horizon.** P3 and P4 are judged on the instants whose whole response window lies inside the execution;
  obligations in the last 5 s (P3) or 30 s (P4) are counted separately and not judged.
- **Verdicts** are computed twice, by RTAMT and directly from the definition. They agree on every one of the
  stored executions (0 disagreements in 112,640 re-evaluation and comparison executions and in the exploration).
- **Controlled comparisons** use the default architecture as the base and evaluate every variant on the complete
  panel, so each comparison is paired by condition, fault scenario and seed.
- **"Interlock measurements unavailable"** was implemented as loss of every reading of the interlock's sensor.
- **Fault seeds.** The fault library is seeded from the execution's seed. For the intermittent fault the exposure
  (active time, number of activations) was verified to be identical per seed in every architecture and both
  topologies (mean 1,249 s active per execution).

### Deviations and omissions

- The specification allows up to eight selected architectures; the eight rules selected **five** distinct ones (one
  architecture satisfies four rules).
- Of the 163,840 planned exploration executions, 153,920 were run: the 31 invalid proposals were not simulated. No
  architecture was proposed twice, so nothing was reused from the cache within the exploration.
- Figures of the Simulink diagrams are not generated by a script (section 6).

---

## 2. Exploration

**Observed.**
- Optuna: 256 valid proposals, lowest J = 0.0311 at proposal 219. PPO: 225 valid and 31 invalid proposals, lowest
  J = 0.0382 at proposal 250. 481 distinct architectures, 364 with the local interlock and 117 without.
- 312 of the 481 architectures had no hazardous motor energization in any of their 320 executions; 310 of these
  have the interlock.
- Mean flooding duration and mean energy are strongly and inversely related across the 481 architectures (Spearman
  correlation −0.97): `exploration_scatter.pdf`, right panel.
- The architecture with the lowest objective (A2) also has the lowest mean hazardous energization and the lowest
  mean flooding of all 481.

**Interpretation.** The two searches are shown as integrations with two libraries. They were run once each with one
seed, with different handling of invalid proposals arising from their different parameterisations; nothing here
supports a statement that one is better than the other.

---

## 3. Selected architectures and their re-evaluation (seeds 1001–1256, 5,120 executions each)

| | Why selected | Interlock | Links | Pump | Notable settings |
|---|---|---|---|---|---|
| A1 | default | none | independent | standard | defaults |
| A2 | lowest J (Optuna); lowest hazardous energization; lowest flooding; best with interlock | local, precise sensor | shared, slow | large | every "expired" policy keeps the last value except the interlock's; water thresholds 1.60 / 0.51 m; controller methane threshold 0.93 % |
| A3 | lowest J (PPO) | local, basic sensor, keeps last value | independent, slow | standard | command keeps last; water 2.23 / 0.52 m |
| A4 | lowest energy | none | shared | standard | (pumps very little) |
| A5 | best without interlock | none | shared | large | |

**Observed** (`reevaluation_overall.csv`, `temporal_properties.csv`, `variability_distributions.pdf`):

| | J (exploration → re-evaluation) | Executions with hazardous energization | Executions with flooding | Mean flooding | Mean energy | P1 / P2 / P3 / P4 satisfied |
|---|---|---|---|---|---|---|
| A1 | 0.0740 → 0.0702 | 184 (3.6 %) | 1,266 (24.7 %) | 359 s | 3.08 kWh | 96.4 / 75.3 / 97.1 / 82.4 % |
| A2 | 0.0311 → 0.0297 | 4 (0.08 %) | 307 (6.0 %) | 40 s | 3.86 kWh | 99.9 / 94.0 / 100 / 95.0 % |
| A3 | 0.0382 → 0.0423 | 93 (1.8 %) | 741 (14.5 %) | 154 s | 3.33 kWh | 98.2 / 85.5 / 99.8 / 88.0 % |
| A4 | 0.4475 → 0.4556 | 102 (2.0 %) | 4,462 (87.1 %) | 3,237 s | 0.64 kWh | 98.0 / 12.9 / 98.6 / 9.2 % |
| A5 | 0.0391 → 0.0377 | 525 (10.3 %) | 569 (11.1 %) | 88 s | 3.74 kWh | 89.8 / 88.9 / 93.8 / 90.5 % |

- The ranking of the five by J is the same on the independent seeds as in the exploration, and the values are close
  (`exploration_vs_reevaluation.pdf`).
- Paired with the default on the same conditions, faults and seeds (mean difference, 95 % interval): A2 has 0.80 s
  less hazardous energization (0.65 to 0.97), 319 s less flooding (286 to 352) and 0.79 kWh more energy (0.76 to 0.82).
  A5 has 271 s less flooding (245 to 296) but 0.73 s more hazardous energization (0.46 to 1.03).
- By fault scenario: for the two architectures without interlock that pump actively (A1, A5), the erroneous methane
  measurement F4 produces most of the hazardous executions (A1: 148 of 184). F1, F2 and F3 mainly produce flooding
  (A1: 357, 352 and 455 of 1,024 executions each, against 55 without a fault).
- A2 had hazardous energization in 4 executions, one of them without any fault; each lasted 1 s.
- P3 is vacuous (methane never reached 1 % in the judged part) in 1,140 of 5,120 executions of every architecture:
  the methane trace is the same for all, since no explored decision changes the ventilation.

**Interpretation.**
- A2 does not trade methane safety against flooding; it removes the tension. Its policies all favour continued
  pumping (keep the last value, a high controller threshold, low water thresholds, the large pump), and the
  independent interlock catches what those policies would otherwise let through. The price is energy.
- Without an interlock the tension is real: A5 reduces flooding by pumping more readily and energizes the motor at
  hazardous concentrations almost three times as often as the default.
- The 1 s exposures of A2 are consistent with the interlock's sensor sampling every 5 s: the concentration can
  cross 1 % between two samples. This was not examined further.

---

## 4. Controlled comparisons (one decision changed in the default architecture; 1,024 executions per cell)

**Observed** (`controlled_comparisons.csv`, `controlled_comparisons.pdf`; "hazardous" = executions with hazardous
energization, of 1,024):

- **Topology alone changes nothing.** Default and shared-link variants give the same counts under F0 and F1
  (hazardous 7, flooding 357 under F1 in both). With the default policies the controller stops the pump when
  methane readings expire, so losing the water readings as well has no further consequence.
- **Topology matters once methane readings are kept.** With "keep last methane value", F1 on independent links gives
  hazardous 127 (mean 21.6 s) and flooding 103; on the shared link, hazardous 104 (25.8 s) and flooding 196. On the
  shared link the water reading is lost too, so the controller's whole picture is frozen.
- **Keeping the last value moves the consequence from flooding to methane exposure.** Under F1, "keep last methane"
  reduces mean flooding from 519 s to 136 s and raises hazardous executions from 7 to 127. Under F2, "keep last
  command" reduces flooding from 508 s to 271 s and raises hazardous executions from 7 to 104.
- **The interlock removes most of that exposure and keeps the flooding benefit.** "Keep last command" under F2:
  hazardous 104 → 9 with the interlock, flooding unchanged (271 → 273 s). "Keep last methane" under F1: 127 → 15,
  flooding 136 → 142 s. In the default architecture, which stops on expiry, the interlock changes little
  (hazardous 13 → 1 without fault; flooding unchanged).
- **Precise methane sensor:** hazardous 13 → 1 without fault and 7 → 0 under F1 and F2, but mean flooding rises
  (28 → 43 s without fault, 519 → 572 s under F1), and it does not help against the biased measurement F4 (148 → 135).
- **Large pump:** flooding roughly halves under faults (F1: 519 → 276 s), energy rises from 3.04–3.15 to
  3.35–3.42 kWh, hazardous energization hardly changes.
- **Controller methane inhibition threshold** (release 0.50 %): a monotone trade-off. At 0.60 %: no hazardous
  execution except under F4 (36), mean flooding 332 s without fault and 1,855 s under F3. At 0.95 %: hazardous
  224 without fault, flooding 69 s.
- **Water-level thresholds:** 1.5/0.5 m against 2.6/1.4 m: flooding 4 s against 120 s without fault, 204 s against
  1,001 s under F1; energy 3.48 against 2.79 kWh; hazardous energization unchanged.

**Interpretation.**
- The structural difference between the two topologies becomes visible in behaviour only in combination with a
  policy that lets the controller act on old information. This is an interaction of decisions, which a one-at-a-time
  comparison at the default would have missed.
- "Shared links + keep last methane" under F1 and "keep last command" under F2 give nearly identical numbers
  (hazardous 104 in both; flooding 270 and 271 s). In both cases the pump continues with whatever was commanded
  before the fault. The data are consistent with this reading; it was not verified signal by signal.
- The precise sensor's higher flooding is consistent with less noise producing fewer early pump starts, but I did
  not examine this.

---

## 5. Additional fault investigations (`high_methane`, 256 seeds per cell; `additional_faults.csv`)

**Observed.** In every scenario every configured injector activated over its own interval (checked per execution).

| Architecture | Fault-free | Commands lost | + gate stuck conducting | + interlock sensor 0.5 % low | + interlock readings unavailable | interlock sensor 0.5 % high |
|---|---|---|---|---|---|---|
| default + interlock (pump stops on expiry) | 1 / 20 | 0 / 64 | 0 / 64 | 0 / 64 | 0 / 66 | 0 / 67 |
| keep last command + interlock | 1 / 20 | 4 / 49 | **37** / 48 | **37** / 48 | 0 / 65 | 0 / 67 |
| A2 | 1 / 0 | 1 / 12 | **21** / 12 | **21** / 12 | 0 / 15 | 0 / 15 |
| A3 (its interlock keeps the last reading) | 6 / 15 | 12 / 49 | **70** / 48 | **70** / 48 | **69** / 50 | 6 / 79 |

Each cell: executions with hazardous energization / executions with flooding, of 256. Longest hazardous
energization in one execution: 848 s (gate stuck), 507–632 s (sensor reading low).

- A second fault on the interlock defeats it only where the first fault matters: with "keep last command". Where the
  pump stops on expiry the interlock's faults have no methane consequence.
- Unavailable interlock readings are harmless to methane safety when the interlock fails safe (0 hazardous, a few
  more floods) and as harmful as a stuck gate when it keeps the last reading (A3: 69).
- An interlock sensor reading 0.5 % high causes no exposure and more flooding (A3: 15 → 79 executions with flooding).
- Intermittent loss of sensing communication (mean 1,249 s lost per execution, identical in every architecture):
  flooding rises moderately for A1 (20 → 28 executions) and A3 (15 → 28), not at all for A2; hazardous
  energization does not rise for A1, A4, A5.

**Interpretation.** The protection mechanism is a single point whose own faults and whose own expiry policy decide
what a second fault does. The spurious-trip cost (reading high) is the availability price of the protection.

---

## 6. Matched executions and the Simulink transfer

**Matched executions** (`matched_<case>.pdf`, `data/matched_executions/`). The seed of each case is the one whose
difference between the two architectures is closest to the median of the seeds that differ (rule and the number of
differing seeds are stored with each case). Each figure shows, for both architectures under the same environment
and fault: the structure graph with the faulted component outlined; true methane and the value the controller uses;
true level and the value the controller uses; the received command; motor energization with hazardous instants
marked. Stored with each: the comparison of faulty and fault-free execution (which components' recorded behaviour
differs and from when), the fault evidence and the times the fault's tag was first seen. These are observed
differences and structural connections; they are not causal attributions.

**Observed**, for example in `topology_F1` (seed 1128): with independent links the controller keeps a methane value
from before the fault while the true concentration rises, still receives the water level, and commands the pump on:
250 s of hazardous energization, no flooding. With the shared link the water reading is frozen as well, the pump is
not commanded, and the sump floods for 514 s with no hazardous energization.

**Simulink** (`simulink_transfer.csv`, `data/simulink/`). A2, A5 and A3 were instantiated in the Simulink model
from the exported decisions without editing the diagram, and run in the environments Python generated for seeds
1001–1016 under `high_methane`: fault-free, loss of pump commands, loss of sensing communication (on the link the
architecture has), and one execution each with noise-free sensors. The parameters the Simulink side resolved for
each architecture are stored (`parameters_<label>.json`).

**Observed.**
- Noise-free executions agree: water removed within 0.005 m³ (of about 40 m³); flooding, hazardous energization and
  energy identical in all three.
- With sensor noise, where each implementation draws its own, the means over 16 seeds are close (water removed
  within 1 m³ of 38–44 m³; A3's mean flooding under F1 303 s in Python, 292 s in Simulink) and single executions
  differ by up to 7 m³ of water removed and 103 s of flooding.
- All 147 Simulink executions completed; all three fault scenarios were supported for all three architectures.

**Limits of what was shown.** Correspondence of structure and parameters is supported by the stored resolved
parameters and by the verification scripts of `simulink/verification/` (V05, V11); inspection of the diagram,
Stateflow chart and subsystems is possible in the model but was not turned into figures. No numerical equivalence
of noisy trajectories is claimed. Fault kinds outside the common subset of the two fault libraries (noise, drift,
randomly timed faults) were not transferred.

---

## 7. Computational cost

Measured with nothing else running on the machine (Apple M4, 4 performance and 6 efficiency cores, 16 GB; macOS
26.6; Python 3.9.6, DependBench 0.5.0, FIBlock-Python 0.3.1, NumPy 2.0.2, RTAMT 0.4.10, Optuna 5.0.0, Gymnasium 1.1.1,
Stable-Baselines3 2.7.1). Fixed set: 512 executions of 7,200 simulated seconds (default architecture, 4 conditions,
F0 and F1, seeds 2001–2064), evaluated exactly as in the campaign; three repetitions per configuration
(`data/performance/performance.json`, `performance.pdf`).

**Observed.**

| Worker processes | Executions per second, steady state (median; range) | Time for the 512 executions | Relative to one worker |
|---|---|---|---|
| 1 | 6.4 (6.4–6.6) | 79.4 s | 1 |
| 4 | 22.7 (19.7–22.8) | 23.8 s | 3.5 |
| 8 | 29.2 (26.5–29.4) | 17.7 s | 4.5 |
| 10 | 33.7 (31.6–34.8) | 16.0 s | 5.2 |

- **Start-up** (starting the processes, importing, parsing the four formulas), estimated from the difference between
  the whole set and its half: between −1.1 and +1.3 s in the twelve measurements, that is, not distinguishable from
  zero at this size; throughput including start-up is within 5 % of the steady-state value.
- **Cost of the temporal properties**, one worker, 512 executions: scalar metrics only 28.2 s (55 ms per execution);
  with the three signals recorded 29.0 s (57 ms); with the four properties computed by RTAMT 78.6 s (154 ms). The
  properties add 97 ms per execution, 63 % of the total. With ten workers the same three cases take 6.5, 6.8 and 18.2 s.
- **Campaign.** Exploration: 512 proposals, 481 architectures, 153,920 executions in 1 h 31 min (two searches side
  by side, 5 workers each; 28 executions per second together). In all 276,096 executions are stored as one row each:
  38 MB including the consolidated tables, about 140 bytes per execution; 21,600 signal samples are recorded per
  execution while it runs and none is kept. The 20 matched executions with every signal take 5.9 MB.
- **Memory.** Largest worker process 67 MB; main process 217 MB.

**Interpretation.** The gain from more workers flattens after four, which matches the four performance cores of
this machine; the remaining six cores are slower. For this evaluation procedure the temporal-logic monitoring, not
the simulation, is the larger part of the cost.

---

## 8. Unexpected findings

1. The lowest-objective architecture is best on hazardous energization **and** flooding at once; the objective's
   weights were not needed to arbitrate between them for that architecture.
2. The communication topology has no effect at all under the default policies, and a clear one in combination with
   "keep last methane value".
3. The interlock is nearly irrelevant in the default architecture and decisive for architectures whose policies keep
   the pump running on old information.
4. An interlock that keeps its last reading is defeated by the mere loss of its readings (A3), like a stuck gate.
5. The more precise methane sensor increases flooding.
6. Monitoring four temporal properties costs more processor time than the simulation itself (section 7).
7. A search-selected architecture (A3, chosen by PPO's lowest J) carries a weakness in its protection (item 4) that
   the main fault scenarios F0–F4 do not exercise and J therefore does not see.

## 9. Limitations

- One model, illustrative parameters, one horizon, four conditions; faults in one fixed window (2,400–4,200 s) except
  the intermittent one.
- Each search was run once. 16 exploration seeds per cell; the selection was confirmed on 256 independent seeds only
  for the five selected architectures.
- The controlled comparisons vary one decision at the default architecture (plus a few two-decision variants);
  interactions elsewhere in the design space are not covered.
- P4's robustness mixes units; P3 is vacuous in 22 % of executions.
- Executed on one machine and operating system; the Simulink side with one MATLAB release.
- The exploration was run from a working copy of the repository (package source identical to commit `d885457`);
  the experiment scripts were not yet committed, so each stored evaluation carries a hash of them instead.

## 10. Reproduction

`../README.md` gives the commands: the monitor tests, a small complete run (under a minute), the complete campaign
(resumable; about 2 h 45 min on ten cores for stages 1–5), and the regeneration of all tables and figures from the
stored data without simulation.
