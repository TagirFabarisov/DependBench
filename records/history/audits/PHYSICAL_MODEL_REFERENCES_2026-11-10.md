# Physical modelling references for the RiskCPS methane model

10 November 2026. Reference investigation for the forthcoming implementation specification.
Nothing in the RiskCPS implementation, its parameters or its dependencies was changed, and no replacement model is proposed.

**How to read the labels.** Every statement carries one of four labels:

- **[V]** verified today in the cited document or source listing (read in the text itself);
- **[M]** measured today on the existing RiskCPS code (branch `SEAMS2027`, `src/riskcps/physics/methane.py`), without modifying it;
- **[I]** my own engineering interpretation;
- **[G]** general knowledge that I did *not* verify in any source during this investigation.

A similar equation appearing in MFIRE or CONTAM shows that the *form* of a model is established practice. It does not validate RiskCPS's parameter values or its release process, and nothing below should be read that way.

---

## 0. Sources and their limits

| Id | Source | What was read |
|---|---|---|
| MF-A | Laage, Greuer, Pomroy (1995), *MFIRE Users Manual Version 2.20*, US Bureau of Mines, Twin Cities Research Center. https://stacks.cdc.gov/view/cdc/9113/cdc_9113_DS1.pdf | Full text. Page numbers are the printed ones. |
| MF-B | Chang, Greuer, Laage (1990), *A User's Manual for MFIRE: A Computer Simulation Program for Mine Ventilation and Fire Modeling*, Bureau of Mines Information Circular IC 9245. https://stacks.cdc.gov/view/cdc/206159/cdc_206159_DS1.pdf | Full text. Appendix A is the complete Fortran 77 listing of MFIRE. The file is a scan; the text layer has character-recognition errors (Q read as O), so code lines were normalised and page numbers are accurate to about ± 1 page. |
| MF-C | Zhou, Smith (2012), J. Fire Sciences 30(1):29–39, doi:10.1177/0734904111418483; Zhou, Smith, Yuan (2016), Mining Engineering 68(6):45–50, doi:10.19150/me.6628 | Full text. |
| MF-D | Zhou, Yuan, Bahrami, Thomas, Rowland (2018), J. Fire Sciences 36(5):406–418, doi:10.1177/0734904118793891 | Read through a summarising tool, not the raw text. |
| CT | Dols, Polidoro (2020), *CONTAM User Guide and Program Documentation Version 3.4*, NIST Technical Note 1887 Revision 1, doi:10.6028/NIST.TN.1887r1 | Theory chapter (Section 8) and Sections 2.4, 3.18 in full; equation pages read as images. Equation numbering restarts at (1) in Section 8.3. |
| CT-V | Emmerich (2001), ASHRAE Transactions 107(2); Emmerich, Nabinger, Gupte, Reed (2003), IBPSA Building Simulation 2003 | Abstracts only. |
| REG | US 30 CFR 75.323 and 75.342 | Read on the Cornell Legal Information Institute copy (law.cornell.edu/cfr/text/30/75.323, …/75.342). The official eCFR site refused automated access, so the official text was not checked. |

Not obtained: the reports that MF-A cites as the origin of MFIRE's concentration method (Greuer 1977, Greuer 1981, Bastow 1979, Chang 1987). The MFIRE manuals contain almost no numbered equations; the formulas below come from the Fortran listing in MF-B.

**Source code.** MFIRE 1.x: printed in full in MF-B [V]. MFIRE 3.0/4.0 (C++): NIOSH offers a source archive for download and the 2016 paper calls it open source [V]; I did not open that archive, so nothing below refers to the current C++ code. CONTAM: the simulation program's source is not public (statement by W. S. Dols, NIST, CONTAM user group, 22 Oct 2020) [V]; only the documentation was used.

---

## 1. Equations and assumptions of the reference tools

### 1.1 MFIRE (mine ventilation network; gas carried along airways)

**How a gas source is given.** Methane is an input per airway: an emission rate for the whole airway in ft³/min at reference conditions (`CH4V`), or per unit of airway surface (`CH4PA`), or back-calculated from concentrations entered at the airway's two ends (MF-A §6, pp. 43, 46–48) [V]. Fumes are given as a contaminated gas inflow (`CONT`, cfm) with a concentration (`CONC`, %) (same pages) [V]. MFIRE does not model *why* methane is emitted; the emission is user data [V].

**Steady dilution along an airway** (MF-B, subroutine `CDENDS`, listing line ≈ 3347) [V]:

```
RDCH4 = (CH4JS · Q + CH4V) / (Q + CH4V)
```

concentration at the airway end = (methane arriving with the air + methane emitted) / (air quantity + methane emitted). With clean incoming air this is c = q / (Q + q).

**Mixing where airways meet** (MF-B, subroutine `CDJUNC`): flow-weighted average of the incoming concentrations, `PRCH4 = Σ(RDCH4·Q) / ΣQ` [V].

**Change over time** (MF-A §2.4 pp. 14–15, §2.6 p. 20) [V]: the mine atmosphere "is divided into control volumes of homogeneous concentrations, which advance with the flow through the ventilation system"; when they meet at a junction they are combined. Each time increment, every block of air is moved by velocity × time increment (MF-B, subroutine `ADPT`). There is no differential equation being integrated: it is transport with a delay along each airway plus instantaneous mixing at junctions.

**Stated assumptions** (MF-A §2.4 p. 14, quoted) [V]: "The simulation of concentration distributions does not involve physical principles other than the law of mass conservation. Additionally, the assumptions are made that perfect mixing of air currents occurs in nodes, no longitudinal diffusion in airways exists, and flow velocities in planes perpendicular to flow directions are equal." Airflow is treated as a sequence of short steady states; inertia is neglected (MF-A pp. 14, 20) [V]. Methane layering under the roof is not mentioned in either manual [V, by text search].

**Airflow** (briefly): pressure drop = R·Q·|Q|; network balanced by the Hardy Cross method; fans by fitted characteristic curves; natural ventilation pressure from temperatures and elevations; calculations in mass flow, referred to a reference density (MF-A §2.3, §2.5; MF-B subroutines `ITR`, `MBLNC`, `NVP1`) [V].

**Time increment**: `TINC`, default 15 s; the listing accepts 0.001–30 s (MF-A p. 40; MF-B subroutine `CDCH`) [V].

**Validation reported**: temperatures against three fire tests in the Waldo Mine (MF-A §2.8 p. 22) [V]; carbon monoxide spread against a belt-fire test, simulated peak 63 ppm against 57–71 ppm measured, with the authors stating that no earlier validation of CO prediction existed (MF-D) [V, via summarising tool]. I found no tracer-gas or methane validation of MFIRE.

### 1.2 CONTAM (connected well-mixed air volumes)

**Definition of concentration** (CT §8.2 p. 249) [V]: "In CONTAM concentration refers to a mass ratio rather than a volumetric ratio unless otherwise specified": C = mass of the species / mass of air in the volume.

**Mass balance of species α in volume i** (CT §8.2.1, Eq. (6), p. 251) [V]:

```
dm_i^α/dt =  Σ_j F_{j→i} (1 − η_j^α) C_j^α   (carried in with incoming air, after filters)
           + G_i^α                            (generation)
           + m_i Σ_β κ^{α,β} C_i^β            (first-order reactions)
           − Σ_j F_{i→j} C_i^α                (carried out with leaving air)
           − R_i^α C_i^α                      (removal)
```

F is an air mass flow in kg/s. For one volume, clean incoming air, no filters, reactions or removal, this reduces to m·dC/dt = G − F·C.

**Source types** (CT §8.2.4, Eqs. (15)–(18), pp. 256–258) [V]: constant, S = G − R·C; pressure-driven, S = G·(P_ambient − P_i)^n; cut-off, S = G·(1 − C/C_cutoff); decaying, S = G·exp(−t/t_c); burst, a stated mass added within one time step ("nothing can be resolved at less than one time step").

**Stated assumptions** (CT §8.1 pp. 247–248, §8.2.3 p. 254) [V]: each volume has one uniform temperature, pressure and concentration; "The well-mixed zone model is appropriate when the time step is longer than the mixing time of the zone"; trace contaminants "do not affect the density of air", and the program keeps treating them so even at levels where in reality they would; no heat-transfer model (temperatures are inputs). For cases where uniform mixing is not acceptable CONTAM offers one-dimensional convection–diffusion volumes and one volume resolved by computational fluid dynamics [V].

**Integration over time** (CT §8.2.2 pp. 251–254, §3.18 pp. 179–188) [V]: the right-hand side is evaluated at the end of the step (implicit; "stable at all time steps"; the traditional default), at mid-step (trapezoidal; "more accurate"), or at the start (explicit). The explicit form becomes unstable when the air passing through a volume in one step exceeds the air it contains; the program stops if any volume exceeds one air change per step. A variable-step solver for stiff problems is available since version 3.2.

**Validation reported**: the guide has no validation chapter [V, by text search] and describes CONTAM as "an experimental system" based on "a simplified model" (p. iv) [V]. Tracer-gas comparison in a townhouse: predictions averaged over rooms and cases within 10 % of measurement, transient and peak values agreeing less well (CT-V, abstract) [V]. The 2001 review concludes that no single validation effort "can be considered to be complete" (abstract) [V].

### 1.3 Regulatory reference values (not part of either tool)

30 CFR 75.323 (Cornell copy) [V]: at 1.0 % methane or more in a working place, electrically powered equipment in the affected area is de-energized and ventilation changes are made at once; at 1.5 % or more, persons are withdrawn and power is disconnected at the source. Tests are made at least 12 inches from roof, face, ribs and floor. 30 CFR 75.342 [V]: machine-mounted methane monitors give a warning at 1.0 % and de-energize automatically at 2.0 % or when the monitor is not working properly; calibration at least every 31 days.

---

## 2. The current RiskCPS model, set beside them

**What RiskCPS implements** (`physics/methane.py:13–19, 39–52`) [V in code]. One number m, the concentration in percent by volume:

```
m ← m + (release − ventilation · m) · dt          release = 0.0015 %/s, ventilation = 0.003 1/s
bursts: arrive with probability burst_rate·dt per step (1/2400 per s; 1/900 in "high_methane"),
        size exponential with mean 0.5 %, added linearly over 120 s
initial value: normal, mean 0.5 %, standard deviation 0.1 %
```

Only the burst rate differs between operating conditions (`seams/build.py:33`). The concentration depends on nothing else in the mine-pump CPS and nothing in the system acts on it.

| Aspect | MFIRE | CONTAM | RiskCPS |
|---|---|---|---|
| Spatial picture | network of airways; transport delay along each, mixing at junctions | connected well-mixed volumes | one well-mixed volume |
| Governing principle | conservation of mass only | conservation of mass only | first-order balance, same form as one CONTAM volume [I] |
| Concentration unit | percent (volume-flow based, at reference conditions) | mass ratio | percent by volume |
| Gas source | user-given emission rate (ft³/min) | generation rate (kg/s), several source types | rate of concentration rise (%/s); volume and gas flow not separately defined |
| Ventilation | computed from fans, resistances, temperatures | computed from pressure differences, or given flows | one constant (1/s) |
| Release episodes | none; sources are constant or scheduled inputs | "burst": a mass in one time step | random arrivals, exponential size, 120 s release |
| Time integration | blocks of air moved each increment (default 15 s) | implicit by default; explicit and trapezoidal optional | explicit, step 1 s |
| Validation against measurement | temperature and CO in fire tests | tracer gas in buildings | none |

**Correspondence of the equations** [I]. For a volume V (m³) ventilated with an air flow Q (m³/s) and receiving methane at q (m³/s), at constant pressure and with clean incoming air, conservation of methane gives

```
V · dc/dt = q − (Q + q) · c          c = volume fraction
```

so RiskCPS's `ventilation` plays the role of (Q + q)/V ≈ Q/V and `baseline_release` the role of q/V. Its steady state, release/ventilation = q/Q, differs from MFIRE's q/(Q + q) by the factor (1 − c), i.e. by about 0.5 % of the value at c = 0.5 %. In CONTAM's terms it is Eq. (6) for one volume with a constant source. With methane lighter than air [G: molar masses 16.04 and 28.97 g/mol], 1 % by volume is about 0.55 % by mass, so the two tools' numbers are not interchangeable without conversion.

**What the default values imply** [I, arithmetic only]: ventilation 0.003 s⁻¹ is 10.8 air changes per hour (time constant 333 s). Baseline release is 1.5·10⁻⁵ m³ of methane per second per m³ of ventilated volume. A mean burst is 0.005 m³ of methane per m³ of volume. The volume itself is nowhere defined, so none of these can be turned into a gas flow or an air flow.

**Measured behaviour of the existing model** [M] (300 realisations × 7,200 s each, step 1 s):

| | nominal (1 burst per 2,400 s) | high methane (1 per 900 s) |
|---|---|---|
| Mean concentration | 0.56 % (theory 0.569 %) | 0.67 % (theory 0.685 %) |
| Share of time at ≥ 1.0 % | 2.9 % | 10.0 % |
| Share of time at ≥ 1.5 % | 0.53 % | 2.4 % |
| Executions that reach 1.0 % at least once | 61 % | 91 % |
| Highest peak seen | 3.0 % | 4.9 % |
| Largest rise within 10 s (median / highest) | 0.055 / 0.25 % | 0.095 / 0.34 % |

Step-size dependence of the deterministic part [M]: decay from 2 % over 600 s gives 0.3297 % at step 1 s against the exact 0.3306 % (0.3 % low); 0.3216 % at 10 s; 0.2749 % at 60 s (17 % low). The burst statistics showed no step dependence beyond sampling scatter for steps 0.5–5 s (share of time ≥ 1.0 %: 3.2 / 2.8 / 3.3 / 3.4 %, 200 realisations each).

Overlapping bursts [M]: when a second burst arrives while one is being released, the remaining amount of *both* is re-spread over a new 120 s (`methane.py:46–47`). A 1.0 % burst followed after 60 s by a 0.1 % burst finishes at 180 s instead of 120 s: a later small burst slows the release of an earlier large one.

---

## 3. Well-founded simplifications

1. **A single well-mixed volume with a first-order balance.** This is the building block of CONTAM (Eq. (6)) and the junction rule of MFIRE, and both state perfect mixing as an explicit assumption [V]. For one pump station it is a recognised simplification [I]. It is appropriate only where the mixing time is short against the time scale of interest (CONTAM's own condition, p. 254) [V]; whether a pump station satisfies that is not established (§4.5).
2. **Steady state = release / ventilation.** Agrees with MFIRE's dilution formula to within the factor (1 − c), negligible at these concentrations [I].
3. **Methane as a trace gas that does not change the air's density or the air flow.** CONTAM makes the same assumption for trace contaminants [V]. At a few percent methane the density change is small [I].
4. **Constant temperature and pressure, no fire, no airflow network.** Both tools need these only because they model whole mines or buildings and fires [I].
5. **Percent by volume.** It is the unit of the regulation and of MFIRE's input and output [V], and of methane sensors [G].
6. **Explicit integration at a 1 s step.** ventilation × step = 0.003, three orders of magnitude inside the limit CONTAM enforces (one air change per step) [V]; measured error 0.3 % after 600 s [M].
7. **The source is an input, not derived from geology.** Both tools do the same [V].
8. **The 1.0 % critical level.** Coincides with the de-energization level of 30 CFR 75.323(b)(1) [V]. RiskCPS's documents do not currently cite it.

## 4. Unsupported, inconsistent or insufficiently documented

1. **The parameters are composite rates without a physical basis.** `baseline_release` (%/s) and `ventilation` (1/s) are not traceable to a volume, an air flow and a gas flow. Both tools take those three quantities separately [V]. As it stands, the values cannot be compared with any mine data or regulation on air quantity [I].
2. **The burst process has no counterpart in either tool and no cited source.** Random arrival, exponential size and a fixed 120 s linear release are RiskCPS's own construction. MFIRE has no episodic methane release; CONTAM's burst is a deterministic mass in one step [V]. The reference tools therefore neither support nor contradict it. Its origin, and what physical event it stands for, is undocumented.
3. **Burst size is unbounded, and the resulting environment sits in the regulatory action range most of the time it is observed.** Under nominal conditions 61 % of 2-hour executions reach 1.0 %, the level at which the regulation requires de-energization *and* immediate ventilation changes; 0.5 % of the time is spent at or above the 1.5 % withdrawal level [M, V]. In RiskCPS nothing responds on the ventilation side. Whether this is a deliberately demanding environment or an unintended consequence of the chosen values is not recorded [I].
4. **Ventilation is a constant that nothing can change.** In both tools the air flow is the *result* of fans, resistances and pressures [V]. In RiskCPS it cannot degrade, and it offers no connection point (already noted as M4 in the audit).
5. **One uniform concentration, read without delay at every sensor.** Both tools state uniform mixing as an assumption, and both offer something beyond it where it fails (MFIRE: travel time along airways; CONTAM: one-dimensional and resolved volumes) [V]. RiskCPS's two methane sensors (controller's and interlock's) read the identical number at the identical instant, so they can never disagree for a physical reason. The regulation's rule on where to measure [V] and the known tendency of methane to collect under the roof [G] suggest location matters in reality.
6. **Overlapping bursts are released more slowly than single ones** (§2) [M]. This follows from the code, not from any stated intention.
7. **Methane is independent of everything**: of pump operation, water, and time of day. Neither tool gives guidance here, since both take the source as given [V]. The independence is an assumption that should be stated, not a finding.
8. **Initial concentration** N(0.5, 0.1²) %: equal to the burst-free steady state, below the long-run mean with bursts (0.57 %) [M]; no stated basis.
9. **No balance record for methane.** The water side keeps a volume balance (verified to 1.2·10⁻¹³ m in the audit); the methane side records only concentration and burst sizes, so "amount released = amount removed + change in content" cannot be checked from a trace [V in code].
10. **Step-size sensitivity is not guarded.** The explicit update loses accuracy as the step grows (17 % at 60 s) [M] and the burst arrival test allows at most one burst per step; both are harmless at 1 s and undocumented as conditions.

## 5. Relationships and checks that could be incorporated without changing the simulator's character

These are candidates for the specification, listed without recommendation of values. None needs a new dependency.

**Relationships**

- Express the model through volume V, air flow Q and methane inflow q, with `ventilation` = Q/V and `release` = q/V derived. The equation stays the same; the parameters acquire units and can be checked against data [I].
- The exact solution over one step for a constant source, m ← m_ss + (m − m_ss)·exp(−ventilation·dt), which removes the step-size error of §2 [I]. (CONTAM addresses the same issue with implicit or trapezoidal evaluation [V].)
- Named source types in the manner of CONTAM §8.2.4 [V]: constant; decaying, G·exp(−t/t_c); a stated amount at a stated time. These would let a release episode be described deterministically as well as randomly.
- A transport delay between the place of release and a sensor (distance / air velocity), which is MFIRE's whole treatment of change over time [V], as the simplest way for two sensors to see different things.
- Ventilation as a quantity that a component provides, so that it can vary; MFIRE and CONTAM derive it from fans and resistances [V], but a single given flow is enough for a single volume [I].

**Checks**

- *Analytical*: steady state q/(Q + q); exponential approach with time constant V/Q; response to a single burst of known size.
- *Conservation*: methane released − methane removed = change of content, to rounding, in every execution.
- *Step size*: results at half and double the step agree within a stated tolerance; a guard that ventilation × step and burst_rate × step stay well below one (CONTAM's one-air-change-per-step rule is the precedent [V]).
- *Statistics of the release process*: long-run mean = (release + burst_rate × mean size) / ventilation (confirmed today: 0.56 against 0.569 %) [M].
- *Against regulation*: report the share of time at ≥ 1.0 % and ≥ 1.5 % of the fault-free environment as a documented property of each operating condition.
- *External comparison*, if wanted: one single-volume case computed once by hand in CONTAM or by MFIRE's dilution formula and stored as a reference number. This compares equations, not reality; neither tool has published methane validation that I found.

## 6. Questions that need your scientific decision

1. **Physical basis of the parameters.** Should the station have a stated volume, air flow and methane inflow (and from what source: a published mine, a regulation on minimum air quantity, or stated as illustrative)? Or do the composite rates stay, explicitly declared as illustrative?
2. **What a burst represents.** Which physical event is it, should its size or rise rate be bounded, and is the 120 s release meant? This is the same question as §J.2 item 1 of the audit (fault-free violations), now with the environment quantified: 61 % of nominal 2-hour executions reach 1.0 %.
3. **How demanding the fault-free environment should be relative to the regulation.** Is an atmosphere that regularly enters the 1.0–1.5 % range intended as the test condition, and should the 1.5 % and 2.0 % levels of 30 CFR 75.323/75.342 appear in the requirements at all?
4. **Is the 1.0 % level to be cited to 30 CFR 75.323**, or kept as a free parameter of the case study?
5. **Ventilation as part of the system.** Constant of the environment, or a component whose degradation is one of the things the case study can expose?
6. **Uniform concentration or not.** Is it acceptable that both methane sensors always see the same value, or should location (a delay, or separate volumes) be represented so that sensors can differ for physical reasons?
7. **Independence of methane from the rest of the system.** Keep and state it, or introduce a dependence (and on what)?
8. **Overlapping bursts.** Is the slowed release an error to correct, or should overlapping releases simply add?
9. **Level of validation claimed.** Analytical and conservation checks only, or also a comparison with published measurements or with one of the two tools; and how this limit is worded in the paper.
10. **Unit.** Stay with percent by volume throughout (my reading of the sources supports it), with a mass-based formulation only if comparison with CONTAM is wanted.
