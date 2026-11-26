# Inventory of the Simulink mine-pump model `mine_pump_system_GA.slx`

Produced on 2026-11-26 by reading the file contents only (a `.slx` file is a zip archive of XML). MATLAB was not opened and no model was run. Nothing under `WP3_project/` or `MATLAB/RLFI/` was modified.

**How to read this document**

- "Stored" means the value is written in the model file. Simulink writes only values that differ from the block type's built-in default; where a value is absent I give the built-in default of R2024b as I know it and mark it *(default, not stored)*. Those defaults are not read from the file.
- "SID" is Simulink's internal block number; it is the stable identifier of a block inside one model file.
- **UNDETERMINED** marks anything that cannot be settled from the files. All such items are collected again at the end.
- Three kinds of evidence are kept apart: (1) what the model file says (the main content); (2) what the MATLAB scripts say; (3) *corroboration from stored traces*: result files of an earlier batch (`WP3_project/test_runs/BO_mine_pump_eval_records_20260712_013126`, produced 2026-07-12 with an **earlier revision** of this model). Kind (3) is always labelled, because it describes model revision 1.724–1.726, not revision 1.729 inventoried here.
- Extraction scripts and raw tables are in `scratchpad/simulink/scripts/` and `scratchpad/simulink/out/` (for example `out/mine_pump_system_GA.txt`, `out/mine_pump_system_GA.sf.txt`).

**Model revisions that exist** (this matters for interpreting older results)

| Revision | Where | Saved (UTC) | SHA-256 (first 12) | Remark |
|---|---|---|---|---|
| 1.724 | git commit `d070176` in WP3_project | 2026-07-01T20:02:28Z | 41e2b50c1b43 | Dep/Rec inputs of the fault injectors come from `From` blocks whose tags have no `Goto` |
| 1.726 | git commit `b320d30` (HEAD) | 2026-07-12T07:47:35Z | 317c8d80215a | same wiring as 1.724 |
| (1.727/1.728) | not available | early Sept 2026 | 2f39d76d5c37, 2fc7b0ec894f | checksums recorded by September re-run folders `test_runs/mine_pump_rerun_mprv_*`; file contents not available, not examined |
| **1.729** | **working copy (uncommitted), the file inventoried here** | 2026-09-04T11:59:59Z | c6e62dc3a93b | Dep/Rec inputs come from `Constant` blocks; all scopes but one commented out |

---

## A. Model-level settings

| Item | Value | Source |
|---|---|---|
| File | `/Users/tagir.fabarisov/Documents/WP3_project/case_studies/WMPumpSystem/mine_pump_system_GA.slx`, 314,169 bytes | file system |
| Saved with | MATLAB/Simulink **R2024b** (24.2.0.2923080, Update 6, build date Mar 28 2025) | `metadata/mwcorePropertiesReleaseInfo.xml` |
| Model version / dates | version 1.729; created 2025-05-15T13:09:03Z; last modified 2026-09-04T11:59:59Z by tagir.fabarisov; saved on architecture `maca64` | `metadata/coreProperties.xml`, `blockdiagram.xml` |
| Simulation mode | `normal` | `blockdiagram.xml` |
| Solver | `SolverName = FixedStepAuto` (fixed step, Simulink chooses the integration method automatically) | `configSet0.xml` |
| Step size | `FixedStep = 0.1` (seconds) | `configSet0.xml` |
| Start / stop time | `StartTime = 0.0`, `StopTime = 1500` | `configSet0.xml` |
| Sample rates present | continuous; 0.1 s; 1.0 s | `ScheduleCore.xml` (rate annotations Cont, D1 = .1, D2 = 1.0) |
| Tasking | `EnableMultiTasking = off`, `AutoInsertRateTranBlk = off`, `SampleTimeConstraint = Unconstrained` | `configSet0.xml` |
| Other solver fields (inactive for a fixed-step run but stored) | `RelTol = 1e-3`, `AbsTol = auto`, `MaxStep = auto`, `MinStep = auto`, `InitialStep = auto`, `MaxOrder = 5`, `ExtrapolationOrder = 4`, `NumberNewtonIterations = 1`, `ODENIntegrationMethod = ode3`, `ZeroCrossControl = UseLocalSettings`, `ZeroCrossAlgorithm = Nonadaptive`, `EnableFixedStepZeroCrossing = off`, `SolverResetMethod = Fast`, `AlgebraicLoopSolver = Auto` | `configSet0.xml` |
| Diagnostics relevant here | `AlgebraicLoopMsg = none`, `ArtificialAlgebraicLoopMsg = none`, `UnconnectedInputMsg = none`, `UnconnectedOutputMsg = none`, `UnconnectedLineMsg = none`, `SingleTaskRateTransMsg = none`, `MultiTaskRateTransMsg = error` | `configSet0.xml` |
| Data import/export | `SaveTime = on` (`tout`), `SaveOutput = on` (`yout`), `SaveState = off`, `SaveFinalState = off`, `SignalLogging = on` (`logsout`), `DSMLogging = on`, `SaveFormat = Dataset`, `DatasetSignalFormat = timeseries`, `LimitDataPoints = off`, `Decimation = 1`, `ReturnWorkspaceOutputs = on` (single output object named `out`), `LoggingToFile = off`, `LoadExternalInput = off`, `LoadInitialState = off` | `configSet0.xml` |
| Signals marked for logging | none (no line or port has `DataLogging = on`; the Reward output port only keeps a leftover custom logging name `RewardOut`) | `systems/*.xml` |
| Simscape logging | `SimscapeLogType = none` | `configSet0.xml` |
| Model callbacks (PreLoadFcn, PostLoadFcn, InitFcn, StartFcn, StopFcn, CloseFcn, …) | **none stored** in the file (searched every XML part for these names) | all parts |
| Model workspace variables | **none** (the archive has no model-workspace part) | archive listing |
| Data dictionary | none (`modelDictionary.xml` holds an empty interface) | `modelDictionary.xml` |
| Variables the model expects in the MATLAB base workspace | `controlDep`, `pumpDep`, `sensorDep`, `controlRec`, `pumpRec`, `sensorRec`, `initWaterLevel`, `initMethaneLevel`, `Hs`, `Dia`, `Ln` | block parameters (section C) |
| Global MATLAB variable used at run time | `finjectors` (a `containers.Map` of `FaultInjector` objects, created by the fault-injection block masks) | `RLFI/FIInit.m`, `RLFI/Fault_injection/wrapper.m` |

**Which integration method "FixedStepAuto" resolves to: UNDETERMINED from the file.** *Corroboration from stored traces:* the water level rises by exactly `initWaterLevel × 0.1` per step for the ten steps ending at t = 1.0 s and not at all afterwards, which is what a method that evaluates the derivative at the end of each step produces (an implicit method such as `ode14x` or `ode1be`, the usual automatic choice for a model containing a Simscape network), and not what an explicit Runge–Kutta method would produce.

**Referenced libraries and products**

| Library (as referenced in the file) | Blocks used in `mine_pump_system_GA` | Product |
|---|---|---|
| `FIBlockLib/FIBlock` | 4 instances: `SignalDelayFault`, `BiasedSignalFault`, `FaultyWaterPump`, `ErroneousControlSignal` | Tagir's fault-injection library `/Users/tagir.fabarisov/Documents/MATLAB/RLFI/FIBlockLib.slx` (must be on the MATLAB path together with `RLFI/FIInit.m` and `RLFI/Fault_injection/`) |
| `sh_lib` (Simscape hydraulics library, "SimHydraulics") | `Centrifugal Pump`, `Resistive Pipe LP`, `Hydraulic Fluid` | Simscape Fluids (hydraulics / isothermal liquid legacy library); `blockdiagram.xml` records `PhysicalModelingProducts = SimHydraulics|Simscape` |
| `fl_lib` (Simscape Foundation library) | `Hydraulic Flow Rate Sensor`, `Hydraulic Pressure Sensor`, `Hydraulic Reference`, `Ideal Angular Velocity Source`, `Mechanical Rotational Reference` | Simscape |
| `nesl_utility` | `Solver Configuration`, `Simulink-PS Converter`, `PS-Simulink Converter1` | Simscape |
| Stateflow | 1 chart (`MineWaterPumpController`), 2 MATLAB Function blocks (`Properties for verification`, `Reward calculation`), plus the MATLAB Function block inside each `FIBlock` | Stateflow / Simulink |
| Reinforcement Learning Toolbox (`rllib/RL Agent`) | **not present in `mine_pump_system_GA`**; present in all `mine_pump_system*` sibling variants | — |
| DSP System Toolbox (`dspstat3/Mean`) | only in `mine_pump_system_mid` | — |

Toolboxes needed by the scripts (from the functions they call): Statistics and Machine Learning Toolbox (`bayesopt`, `optimizableVariable`; also `makedist`/`random` inside the fault injector's "Mean Time To Repair" routine), Reinforcement Learning Toolbox and Deep Learning Toolbox (only `dse/agent_create.m`, `dse/agent_noQ.m`).

---

## B. Complete hierarchy of `mine_pump_system_GA`

The model is flat: everything sits at the top level except three masked wrappers that Simulink creates automatically around a Stateflow chart or MATLAB Function block (each wrapper contains only the ports, one `S-Function` placeholder for the code, a `Demux` and a `Terminator`). The four `FIBlock` instances are links into `FIBlockLib.slx`; their inner structure is given at the end of this section.

Port naming: `in1`, `out1` are ordinary signal ports; `lconn`/`rconn` are physical (Simscape) connection ports on the left/right side of a block.


#### System `mine_pump_system_GA` (129 blocks, 145 connections; file `simulink/systems/system_root.xml`)

| Block name | SID | Kind | Ports (in/out/physical) | Commented out |
|---|---|---|---|---|
| Clock | 127 | Clock | (default for the block type) |  |
| Clock1 | 195 | Clock | (default for the block type) |  |
| Clock2 | 227 | Clock | (default for the block type) |  |
| Clock3 | 270 | Clock | (default for the block type) |  |
| Clock4 | 300 | Clock | (default for the block type) |  |
| Clock5 | 378 | Clock | (default for the block type) |  |
| Constant | 4 | Constant | (default for the block type) |  |
| Constant1 | 442 | Constant | (default for the block type) |  |
| Constant10 | 229 | Constant | (default for the block type) |  |
| Constant11 | 295 | Constant | (default for the block type) |  |
| Constant12 | 296 | Constant | (default for the block type) |  |
| Constant13 | 443 | Constant | (default for the block type) |  |
| Constant14 | 441 | Constant | (default for the block type) |  |
| Constant15 | 379 | Constant | (default for the block type) |  |
| Constant16 | 380 | Constant | (default for the block type) |  |
| Constant17 | 444 | Constant | (default for the block type) |  |
| Constant18 | 445 | Constant | (default for the block type) |  |
| Constant19 | 446 | Constant | (default for the block type) |  |
| Constant2 | 294 | Constant | (default for the block type) |  |
| Constant20 | 461 | Constant | (default for the block type) |  |
| Constant21 | 462 | Constant | (default for the block type) |  |
| Constant3 | 210 | Constant | (default for the block type) |  |
| Constant4 | 207 | Constant | (default for the block type) |  |
| Constant5 | 208 | Constant | (default for the block type) |  |
| Constant6 | 75 | Constant | (default for the block type) |  |
| Constant7 | 211 | Constant | (default for the block type) |  |
| Constant8 | 212 | Constant | (default for the block type) |  |
| Constant9 | 228 | Constant | (default for the block type) |  |
| allowRestart | 236 | Constant | (default for the block type) |  |
| md_rate1 | 80 | Constant | (default for the block type) |  |
| md_rate2 | 168 | Constant | (default for the block type) |  |
| mi_rate1 | 61 | Constant | (default for the block type) |  |
| mi_rate2 | 162 | Constant | (default for the block type) |  |
| mi_rate3 | 191 | Constant | (default for the block type) |  |
| mi_rate4 | 192 | Constant | (default for the block type) |  |
| systemOnline | 235 | Constant | (default for the block type) |  |
| Data Type Conversion | 241 | DataTypeConversion | (default for the block type) |  |
| From | 256 | From | (default for the block type) |  |
| From1 | 261 | From | (default for the block type) |  |
| From12 | 314 | From | (default for the block type) |  |
| From2 | 263 | From | (default for the block type) |  |
| From3 | 264 | From | (default for the block type) |  |
| From4 | 277 | From | (default for the block type) |  |
| Gain | 397 | Gain | (default for the block type) |  |
| Gain1 | 416 | Gain | (default for the block type) |  |
| Gain2 | 423 | Gain | (default for the block type) |  |
| cu m / s | 12 | Gain | (default for the block type) |  |
| Goto | 258 | Goto | (default for the block type) |  |
| Goto1 | 262 | Goto | (default for the block type) |  |
| Goto2 | 265 | Goto | (default for the block type) |  |
| Goto3 | 266 | Goto | (default for the block type) |  |
| Goto4 | 275 | Goto | (default for the block type) |  |
| Goto8 | 297 | Goto | (default for the block type) |  |
| Goto9 | 313 | Goto | (default for the block type) |  |
| Integrator1 | 67 | Integrator | in=1, out=1 |  |
| PumpingOut | 96 | Integrator | in=1, out=1 |  |
| WaterIntake | 87 | Integrator | in=1, out=1 |  |
| Multiport Switch | 204 | MultiPortSwitch | in=7, out=1 |  |
| Product | 394 | Product | in=2, out=1 |  |
| Product1 | 417 | Product | in=2, out=1 |  |
| Product2 | 424 | Product | in=2, out=1 |  |
| RunningWaterPump | 103 | Product | in=2, out=1 |  |
| Rate Transition | 224 | RateTransition | (default for the block type) |  |
| BiasedSignalFault | 93 | library block `FIBlockLib/FIBlock` | in=2, out=2 |  |
| Centrifugal Pump | 3 | library block `sh_lib/Pumps and Motors/Centrifugal Pump` | lconn=1, rconn=2 |  |
| ErroneousControlSignal | 238 | library block `FIBlockLib/FIBlock` | in=2, out=2 |  |
| FaultyWaterPump | 231 | library block `FIBlockLib/FIBlock` | in=2, out=2 |  |
| Hydraulic Flow Rate Sensor | 13 | library block `fl_lib/Hydraulic/Hydraulic Sensors/Hydraulic Flow Rate Sensor` | lconn=1, rconn=3 |  |
| Hydraulic Fluid | 14 | library block `sh_lib/Hydraulic Utilities/Hydraulic Fluid` | rconn=1 |  |
| Hydraulic Pressure Sensor | 15 | library block `fl_lib/Hydraulic/Hydraulic Sensors/Hydraulic Pressure Sensor` | lconn=1, rconn=2 |  |
| Hydraulic Reference | 16 | library block `fl_lib/Hydraulic/Hydraulic Elements/Hydraulic Reference` | lconn=1 |  |
| Ideal Angular Velocity Source | 17 | library block `fl_lib/Mechanical/Mechanical Sources/Ideal Angular Velocity Source` | lconn=1, rconn=2 |  |
| Mechanical Rotational Reference | 18 | library block `fl_lib/Mechanical/Rotational Elements/Mechanical Rotational Reference` | lconn=1 |  |
| PS-Simulink Converter1 | 20 | library block `nesl_utility/PS-Simulink Converter` | out=1, lconn=1 |  |
| Resistive Pipe LP | 21 | library block `sh_lib/Low-Pressure Blocks/Resistive Pipe LP` | lconn=1, rconn=1 |  |
| SignalDelayFault | 66 | library block `FIBlockLib/FIBlock` | in=2, out=2 |  |
| Simulink-PS Converter | 22 | library block `nesl_utility/Simulink-PS Converter` | in=1, rconn=1 |  |
| Solver Configuration | 23 | library block `nesl_utility/Solver Configuration` | rconn=1 |  |
| MethaneExceed | 76 | RelationalOperator | in=2, out=1 |  |
| Round | 448 | Rounding | (default for the block type) |  |
| ActualMethaneLevel | 84 | Scope | in=2 |  |
| CurrentWaterLevel | 129 | Scope | in=3 | YES |
| FaultyMethaneSensor | 92 | Scope | in=3 | YES |
| Scope1 | 305 | Scope | in=1 | YES |
| Scope13 | 365 | Scope | in=2 | YES |
| Scope14 | 366 | Scope | in=1 | YES |
| Scope2 | 303 | Scope | in=1 | YES |
| Scope20 | 433 | Scope | in=1 | YES |
| Scope21 | 434 | Scope | in=1 | YES |
| Scope3 | 306 | Scope | in=1 | YES |
| Scope4 | 307 | Scope | in=1 | YES |
| Scope5 | 308 | Scope | in=1 | YES |
| Scope6 | 315 | Scope | in=1 | YES |
| Scope8 | 322 | Scope | in=1 | YES |
| Scope9 | 327 | Scope | in=1 | YES |
| MineWaterPumpController | 110 | SubSystem (Stateflow Chart) | in=5, out=2 |  |
| Properties for verification | 244 | SubSystem (MATLAB Function) | in=6, out=5 |  |
| Reward calculation | 299 | SubSystem (MATLAB Function) | in=13, out=1 |  |
| Sum | 65 | Sum | in=3, out=1 |  |
| Sum1 | 164 | Sum | in=2, out=1 |  |
| Sum2 | 126 | Sum | in=3, out=1 |  |
| Sum3 | 221 | Sum | in=2, out=1 |  |
| Sum4 | 150 | Sum | in=3, out=1 |  |
| Water In and Out | 95 | Sum | in=2, out=1 |  |
| InitMethLevel | 381 | Switch | (default for the block type) |  |
| InitWaterLevel | 226 | Switch | (default for the block type) |  |
| MethaneDecayRate | 163 | Switch | (default for the block type) |  |
| MethaneInflowRate | 161 | Switch | (default for the block type) |  |
| Switch | 400 | Switch | (default for the block type) |  |
| Switch1 | 418 | Switch | (default for the block type) |  |
| Switch2 | 425 | Switch | (default for the block type) |  |
| WaterIntakeRate | 189 | Switch | (default for the block type) |  |
| To Workspace | 435 | ToWorkspace | in=1 |  |
| To Workspace1 | 450 | ToWorkspace | in=1 |  |
| To Workspace2 | 451 | ToWorkspace | in=1 |  |
| To Workspace3 | 452 | ToWorkspace | in=1 |  |
| To Workspace4 | 453 | ToWorkspace | in=1 |  |
| To Workspace5 | 454 | ToWorkspace | in=1 |  |
| To Workspace6 | 455 | ToWorkspace | in=1 |  |
| To Workspace7 | 456 | ToWorkspace | in=1 |  |
| To Workspace8 | 458 | ToWorkspace | in=1 |  |
| To Workspace9 | 460 | ToWorkspace | in=1 |  |
| Uniform Random Number | 157 | UniformRandomNumber | (default for the block type) |  |
| Uniform Random Number1 | 158 | UniformRandomNumber | (default for the block type) |  |
| Uniform Random Number2 | 91 | UniformRandomNumber | (default for the block type) |  |
| Uniform Random Number3 | 159 | UniformRandomNumber | (default for the block type) |  |
| Uniform Random Number4 | 165 | UniformRandomNumber | (default for the block type) |  |
| Uniform Random Number8 | 190 | UniformRandomNumber | (default for the block type) |  |
| Uniform Random Number9 | 222 | UniformRandomNumber | (default for the block type) |  |

Connections (source block[SID]:port -> destination block[SID]:port):

```
PHYSICAL NODE (undirected Simscape connection): Hydraulic Fluid[14]:rconn1 -- Hydraulic Reference[16]:lconn1 -- Hydraulic Flow Rate Sensor[13]:rconn2 -- Centrifugal Pump[3]:rconn2 -- Solver Configuration[23]:rconn1
PHYSICAL NODE (undirected Simscape connection): Hydraulic Flow Rate Sensor[13]:lconn1 -- Resistive Pipe LP[21]:rconn1 -- Hydraulic Pressure Sensor[15]:rconn1
PHYSICAL NODE (undirected Simscape connection): Resistive Pipe LP[21]:lconn1 -- Hydraulic Pressure Sensor[15]:lconn1 -- Centrifugal Pump[3]:rconn1
PHYSICAL NODE (undirected Simscape connection): Centrifugal Pump[3]:lconn1 -- Ideal Angular Velocity Source[17]:lconn1
PHYSICAL NODE (undirected Simscape connection): Hydraulic Pressure Sensor[15]:rconn2 -- (open end, nothing attached)
PHYSICAL NODE (undirected Simscape connection): Mechanical Rotational Reference[18]:lconn1 -- Ideal Angular Velocity Source[17]:rconn2
PHYSICAL NODE (undirected Simscape connection): PS-Simulink Converter1[20]:lconn1 -- Hydraulic Flow Rate Sensor[13]:rconn1
PHYSICAL NODE (undirected Simscape connection): Ideal Angular Velocity Source[17]:rconn1 -- Simulink-PS Converter[22]:rconn1
Constant[4]:out1 -> Simulink-PS Converter[22]:in1
Constant6[75]:out1 -> MethaneExceed[76]:in2
BiasedSignalFault[93]:out1 -> FaultyMethaneSensor[92]:in3
BiasedSignalFault[93]:out1 -> Goto2[265]:in1
BiasedSignalFault[93]:out1 -> MineWaterPumpController[110]:in4
MineWaterPumpController[110]:out1 -> Data Type Conversion[241]:in1
MineWaterPumpController[110]:out1 -> Goto[258]:in1
WaterIntake[87]:out1 -> Water In and Out[95]:in2
PS-Simulink Converter1[20]:out1 -> Rate Transition[224]:in1
Clock[127]:out1 -> MineWaterPumpController[110]:in1
Sum[65]:out1 -> Integrator1[67]:in1
Sum4[150]:out1 -> Sum[65]:in1
Uniform Random Number1[158]:out1 -> Sum1[164]:in2
Uniform Random Number3[159]:out1 -> MethaneInflowRate[161]:in2
mi_rate1[61]:out1 -> MethaneInflowRate[161]:in1
mi_rate2[162]:out1 -> MethaneInflowRate[161]:in3
md_rate2[168]:out1 -> MethaneDecayRate[163]:in3
md_rate1[80]:out1 -> MethaneDecayRate[163]:in1
Uniform Random Number4[165]:out1 -> MethaneDecayRate[163]:in2
MethaneDecayRate[163]:out1 -> Sum1[164]:in1
Sum1[164]:out1 -> Sum[65]:in2
Uniform Random Number8[190]:out1 -> WaterIntakeRate[189]:in2
mi_rate3[191]:out1 -> WaterIntakeRate[189]:in1
mi_rate4[192]:out1 -> WaterIntakeRate[189]:in3
Multiport Switch[204]:out1 -> Sum[65]:in3
Multiport Switch[204]:out1 -> Multiport Switch[204]:in7
Constant4[207]:out1 -> Multiport Switch[204]:in2
Constant5[208]:out1 -> Multiport Switch[204]:in3
Constant3[210]:out1 -> Multiport Switch[204]:in4
Constant7[211]:out1 -> Multiport Switch[204]:in5
Constant8[212]:out1 -> Multiport Switch[204]:in6
MethaneExceed[76]:out1 -> ActualMethaneLevel[84]:in1
SignalDelayFault[66]:out1 -> BiasedSignalFault[93]:in1
RunningWaterPump[103]:out1 -> PumpingOut[96]:in1
PumpingOut[96]:out1 -> Water In and Out[95]:in1
PumpingOut[96]:out1 -> Goto9[313]:in1
PumpingOut[96]:out1 -> Scope6[315]:in1
Sum3[221]:out1 -> RunningWaterPump[103]:in1
Rate Transition[224]:out1 -> cu m / s[12]:in1
Clock2[227]:out1 -> InitWaterLevel[226]:in2
Constant9[228]:out1 -> InitWaterLevel[226]:in1
Constant10[229]:out1 -> InitWaterLevel[226]:in3
cu m / s[12]:out1 -> FaultyWaterPump[231]:in1    [signal name "Q"]
FaultyWaterPump[231]:out1 -> Sum3[221]:in1
Uniform Random Number9[222]:out1 -> Sum3[221]:in2
systemOnline[235]:out1 -> MineWaterPumpController[110]:in2
allowRestart[236]:out1 -> MineWaterPumpController[110]:in3
ErroneousControlSignal[238]:out1 -> RunningWaterPump[103]:in2
Data Type Conversion[241]:out1 -> ErroneousControlSignal[238]:in1
Data Type Conversion[241]:out1 -> Scope13[365]:in2
From[256]:out1 -> To Workspace6[455]:in1
From[256]:out1 -> Properties for verification[244]:in2
Integrator1[67]:out1 -> ActualMethaneLevel[84]:in2
Integrator1[67]:out1 -> Goto1[262]:in1
Integrator1[67]:out1 -> Scope13[365]:in1
Integrator1[67]:out1 -> FaultyMethaneSensor[92]:in1
Integrator1[67]:out1 -> SignalDelayFault[66]:in1
Integrator1[67]:out1 -> MethaneExceed[76]:in1
From1[261]:out1 -> To Workspace7[456]:in1
From1[261]:out1 -> Properties for verification[244]:in3
From2[263]:out1 -> Properties for verification[244]:in4
From3[264]:out1 -> To Workspace8[458]:in1
From3[264]:out1 -> Properties for verification[244]:in5
Properties for verification[244]:out4 -> Scope2[303]:in1
Properties for verification[244]:out4 -> Reward calculation[299]:in8
Properties for verification[244]:out4 -> To Workspace4[453]:in1
Properties for verification[244]:out3 -> To Workspace3[452]:in1
Properties for verification[244]:out3 -> Scope3[306]:in1
Properties for verification[244]:out3 -> Reward calculation[299]:in7
Properties for verification[244]:out2 -> To Workspace2[451]:in1
Properties for verification[244]:out2 -> Scope4[307]:in1
Properties for verification[244]:out2 -> Reward calculation[299]:in6
Properties for verification[244]:out1 -> Scope5[308]:in1
Properties for verification[244]:out1 -> Reward calculation[299]:in5
Properties for verification[244]:out1 -> To Workspace1[450]:in1
Clock3[270]:out1 -> Properties for verification[244]:in1
Water In and Out[95]:out1 -> MineWaterPumpController[110]:in5
Water In and Out[95]:out1 -> Goto3[266]:in1
Water In and Out[95]:out1 -> CurrentWaterLevel[129]:in1
Properties for verification[244]:out5 -> To Workspace5[454]:in1
Properties for verification[244]:out5 -> Reward calculation[299]:in9
Properties for verification[244]:out5 -> Scope1[305]:in1
MineWaterPumpController[110]:out2 -> Scope14[366]:in1
MineWaterPumpController[110]:out2 -> Goto4[275]:in1
From4[277]:out1 -> To Workspace9[460]:in1
From4[277]:out1 -> Properties for verification[244]:in6
Constant2[294]:out1 -> CurrentWaterLevel[129]:in2
Constant11[295]:out1 -> CurrentWaterLevel[129]:in3
Clock4[300]:out1 -> Reward calculation[299]:in4
InitWaterLevel[226]:out1 -> Sum2[126]:in3
WaterIntakeRate[189]:out1 -> Sum2[126]:in2
Uniform Random Number2[91]:out1 -> Sum2[126]:in1
Sum2[126]:out1 -> WaterIntake[87]:in1
From12[314]:out1 -> Reward calculation[299]:in10
Constant1[442]:out1 -> Reward calculation[299]:in2
Reward calculation[299]:out1 -> Goto8[297]:in1
Reward calculation[299]:out1 -> To Workspace[435]:in1
Reward calculation[299]:out1 -> Scope9[327]:in1
Constant16[380]:out1 -> InitMethLevel[381]:in1
Clock5[378]:out1 -> InitMethLevel[381]:in2
Constant15[379]:out1 -> InitMethLevel[381]:in3
Uniform Random Number[157]:out1 -> Sum4[150]:in3
InitMethLevel[381]:out1 -> Sum4[150]:in1
MethaneInflowRate[161]:out1 -> Sum4[150]:in2
Constant12[296]:out1 -> FaultyMethaneSensor[92]:in2
Product[394]:out1 -> Gain[397]:in1
Gain[397]:out1 -> Switch[400]:in2
Gain[397]:out1 -> Switch[400]:in1
Switch[400]:out1 -> SignalDelayFault[66]:in2
Constant13[443]:out1 -> Switch[400]:in3
Constant13[443]:out1 -> Reward calculation[299]:in3
SignalDelayFault[66]:out2 -> BiasedSignalFault[93]:in2
Product1[417]:out1 -> Scope21[434]:in1
Product1[417]:out1 -> Gain1[416]:in1
Gain1[416]:out1 -> Switch1[418]:in2
Gain1[416]:out1 -> Switch1[418]:in1
Constant14[441]:out1 -> Switch1[418]:in3
Constant14[441]:out1 -> Reward calculation[299]:in1
Switch1[418]:out1 -> ErroneousControlSignal[238]:in2
Switch1[418]:out1 -> Scope20[433]:in1
Product2[424]:out1 -> Gain2[423]:in1
Gain2[423]:out1 -> Switch2[425]:in2
Gain2[423]:out1 -> Switch2[425]:in1
Constant20[461]:out1 -> Switch2[425]:in3
Switch2[425]:out1 -> FaultyWaterPump[231]:in2
Constant21[462]:out1 -> Product2[424]:in1
FaultyWaterPump[231]:out2 -> Product2[424]:in2
Constant19[446]:out1 -> Product[394]:in1
Constant19[446]:out1 -> Reward calculation[299]:in13
BiasedSignalFault[93]:out2 -> Product[394]:in2
Constant17[444]:out1 -> Product1[417]:in1
Constant17[444]:out1 -> Reward calculation[299]:in11
ErroneousControlSignal[238]:out2 -> Product1[417]:in2
ErroneousControlSignal[238]:out2 -> Scope8[322]:in1
Constant18[445]:out1 -> Reward calculation[299]:in12
Clock1[195]:out1 -> Round[448]:in1
Round[448]:out1 -> Multiport Switch[204]:in1
```

Text annotations on the canvas: "Methane accumulating and dissipating in the mine shaft"; "Water pump simulation - pumping out water away from the mine shaft"; "Water flowing into the mine shaft"

#### System `mine_pump_system_GA/MineWaterPumpController` (10 blocks, 9 connections; file `simulink/systems/system_110.xml`)

| Block name | SID | Kind | Ports (in/out/physical) | Commented out |
|---|---|---|---|---|
| Demux | 110::90 | Demux | in=1, out=1 |  |
| allowRestartSignal | 110::100 | Inport | (default for the block type) |  |
| methaneLevel | 110::94 | Inport | (default for the block type) |  |
| systemOnlineSignal | 110::99 | Inport | (default for the block type) |  |
| time | 110::98 | Inport | (default for the block type) |  |
| waterLevel | 110::95 | Inport | (default for the block type) |  |
| pumpRunning | 110::97 | Outport | (default for the block type) |  |
| stuck | 110::102 | Outport | (default for the block type) |  |
| SFunction | 110::89 | S-Function | in=5, out=3 |  |
| Terminator | 110::91 | Terminator | (default for the block type) |  |

Connections (source block[SID]:port -> destination block[SID]:port):

```
time[110::98]:out1 ->  SFunction [110::89]:in1
systemOnlineSignal[110::99]:out1 ->  SFunction [110::89]:in2
allowRestartSignal[110::100]:out1 ->  SFunction [110::89]:in3
methaneLevel[110::94]:out1 ->  SFunction [110::89]:in4
waterLevel[110::95]:out1 ->  SFunction [110::89]:in5
 SFunction [110::89]:out2 -> pumpRunning[110::97]:in1    [signal name "pumpRunning"]
 SFunction [110::89]:out3 -> stuck[110::102]:in1    [signal name "stuck"]
 Demux [110::90]:out1 ->  Terminator [110::91]:in1
 SFunction [110::89]:out1 ->  Demux [110::90]:in1
```

#### System `mine_pump_system_GA/Properties for verification` (14 blocks, 13 connections; file `simulink/systems/system_244.xml`)

| Block name | SID | Kind | Ports (in/out/physical) | Commented out |
|---|---|---|---|---|
| Demux | 244::26 | Demux | in=1, out=1 |  |
| actualMethaneLevel | 244::28 | Inport | (default for the block type) |  |
| erroneousMethaneLevel | 244::29 | Inport | (default for the block type) |  |
| pumpOn | 244::1 | Inport | (default for the block type) |  |
| simTime | 244::34 | Inport | (default for the block type) |  |
| stuckFlag | 244::36 | Inport | (default for the block type) |  |
| waterLevel | 244::30 | Inport | (default for the block type) |  |
| sp1 | 244::5 | Outport | (default for the block type) |  |
| sp2 | 244::31 | Outport | (default for the block type) |  |
| sp3 | 244::32 | Outport | (default for the block type) |  |
| sp4 | 244::33 | Outport | (default for the block type) |  |
| sp5 | 244::35 | Outport | (default for the block type) |  |
| SFunction | 244::25 | S-Function | in=6, out=6 |  |
| Terminator | 244::27 | Terminator | (default for the block type) |  |

Connections (source block[SID]:port -> destination block[SID]:port):

```
simTime[244::34]:out1 ->  SFunction [244::25]:in1
pumpOn[244::1]:out1 ->  SFunction [244::25]:in2
actualMethaneLevel[244::28]:out1 ->  SFunction [244::25]:in3
erroneousMethaneLevel[244::29]:out1 ->  SFunction [244::25]:in4
waterLevel[244::30]:out1 ->  SFunction [244::25]:in5
stuckFlag[244::36]:out1 ->  SFunction [244::25]:in6
 SFunction [244::25]:out2 -> sp1[244::5]:in1    [signal name "sp1"]
 SFunction [244::25]:out3 -> sp2[244::31]:in1    [signal name "sp2"]
 SFunction [244::25]:out4 -> sp3[244::32]:in1    [signal name "sp3"]
 SFunction [244::25]:out5 -> sp4[244::33]:in1    [signal name "sp4"]
 SFunction [244::25]:out6 -> sp5[244::35]:in1    [signal name "sp5"]
 Demux [244::26]:out1 ->  Terminator [244::27]:in1
 SFunction [244::25]:out1 ->  Demux [244::26]:in1
```

#### System `mine_pump_system_GA/Reward calculation` (17 blocks, 16 connections; file `simulink/systems/system_299.xml`)

| Block name | SID | Kind | Ports (in/out/physical) | Commented out |
|---|---|---|---|---|
| Demux | 299::26 | Demux | in=1, out=1 |  |
| controlDep | 299::41 | Inport | (default for the block type) |  |
| controlRec | 299::43 | Inport | (default for the block type) |  |
| pumpDep | 299::42 | Inport | (default for the block type) |  |
| pumpRec | 299::44 | Inport | (default for the block type) |  |
| pumpUsage | 299::39 | Inport | (default for the block type) |  |
| sensorDep | 299::40 | Inport | (default for the block type) |  |
| sensorRec | 299::45 | Inport | (default for the block type) |  |
| simTime | 299::1 | Inport | (default for the block type) |  |
| sp1 | 299::28 | Inport | (default for the block type) |  |
| sp2 | 299::29 | Inport | (default for the block type) |  |
| sp3 | 299::30 | Inport | (default for the block type) |  |
| sp4 | 299::31 | Inport | (default for the block type) |  |
| sp5 | 299::32 | Inport | (default for the block type) |  |
| Reward | 299::33 | Outport | (default for the block type) |  |
| SFunction | 299::25 | S-Function | in=13, out=2 |  |
| Terminator | 299::27 | Terminator | (default for the block type) |  |

Connections (source block[SID]:port -> destination block[SID]:port):

```
controlDep[299::41]:out1 ->  SFunction [299::25]:in1
pumpDep[299::42]:out1 ->  SFunction [299::25]:in2
sensorDep[299::40]:out1 ->  SFunction [299::25]:in3
simTime[299::1]:out1 ->  SFunction [299::25]:in4
sp1[299::28]:out1 ->  SFunction [299::25]:in5
sp2[299::29]:out1 ->  SFunction [299::25]:in6
sp3[299::30]:out1 ->  SFunction [299::25]:in7
sp4[299::31]:out1 ->  SFunction [299::25]:in8
sp5[299::32]:out1 ->  SFunction [299::25]:in9
pumpUsage[299::39]:out1 ->  SFunction [299::25]:in10
controlRec[299::43]:out1 ->  SFunction [299::25]:in11
pumpRec[299::44]:out1 ->  SFunction [299::25]:in12
sensorRec[299::45]:out1 ->  SFunction [299::25]:in13
 SFunction [299::25]:out2 -> Reward[299::33]:in1    [signal name "Reward"]
 Demux [299::26]:out1 ->  Terminator [299::27]:in1
 SFunction [299::25]:out1 ->  Demux [299::26]:in1
```

#### Physical (Simscape) network in words

Port identities (from each block's stored port layout): Centrifugal Pump — `lconn1` = S (shaft), `rconn1` = P (outlet), `rconn2` = T (inlet); Resistive Pipe LP — `lconn1` = A, `rconn1` = B; Hydraulic Flow Rate Sensor — `lconn1` = A, `rconn1` = Q (signal), `rconn2` = B, `rconn3` = M (signal, unused); Hydraulic Pressure Sensor — `lconn1` = A, `rconn1` = B, `rconn2` = P (signal); Ideal Angular Velocity Source — `lconn1` = R, `rconn1` = S (signal input), `rconn2` = C.

- Hydraulic circuit (a closed loop through the hydraulic reference): `Hydraulic Reference` → pump inlet T → pump outlet P → pipe port A → pipe port B → flow sensor A → flow sensor B → `Hydraulic Reference`. `Hydraulic Fluid` and `Solver Configuration` are attached to the reference node.
- The pressure sensor is connected across the pipe (A at the pump outlet, B at the pipe outlet); its signal output P is **not connected to anything**.
- Mechanical side: `Constant` (value `(2*pi*1750)/60`) → `Simulink-PS Converter` → S input of `Ideal Angular Velocity Source`; source port R → pump shaft S; source port C → `Mechanical Rotational Reference`.
- Only one quantity leaves the physical network: the flow sensor's Q → `PS-Simulink Converter1` → Simulink signal.

#### Inner structure of the library block `FIBlockLib/FIBlock` (used four times)

`FIBlock` is a masked, atomic subsystem (mask type "Fault Injector Block") with inputs `Idata` (port 1), `Iflag` (port 2) and outputs `Fdata` (port 1), `Fflag` (port 2).

| Inner block | Kind | Parameters |
|---|---|---|
| Clock | Clock | — |
| FaultInjectionBlock | MATLAB Function block (atomic), `SystemSampleTime = 0.005` in the library, **overridden to `0.1` in all four instances of this model** | S-function parameter: `FIBlockName` |
| Switch | Switch | Criteria `u2 > Threshold`, Threshold `0` *(default, not stored)* |
| Constant1 | Constant | Value `1` *(default, not stored)* |
| Constant0 | Constant | Value `0` |

```
Clock:out1 -> FaultInjectionBlock:in1 (time)
Idata:out1 -> FaultInjectionBlock:in2 (data)
Iflag:out1 -> FaultInjectionBlock:in3 (input_flag)
FaultInjectionBlock:out1 (error_data) -> Fdata
FaultInjectionBlock:out2 (error_flag) -> Switch:in2
Constant1 -> Switch:in1 ; Constant0 -> Switch:in3 ; Switch:out1 -> Fflag
```

So `Fdata` is the (possibly corrupted) data and `Fflag` is 1 while `error_flag > 0`, else 0.

---

## C. Block parameters that carry a number, an expression or a workspace variable

Workspace variables appear verbatim (`initWaterLevel`, `Hs`, …). Units in square brackets are the unit strings stored with Simscape parameters. For Simscape blocks, parameters whose names end in `_conf` (all `compiletime`) are omitted.


#### Parameters in system `mine_pump_system_GA`

| Block | Kind | Parameters |
|---|---|---|
| Clock1 | Clock | Decimation = `1` |
| Constant | Constant | Value = `(2*pi*1750)/60`; SampleTime = `inf` *(default, not stored)* |
| Constant1 | Constant | Value = `pumpDep`; SampleTime = `inf` *(default, not stored)* |
| Constant10 | Constant | Value = `initWaterLevel`; SampleTime = `1` |
| Constant11 | Constant | Value = `2`; SampleTime = `inf` *(default, not stored)* |
| Constant12 | Constant | Value = `2`; SampleTime = `inf` *(default, not stored)* |
| Constant13 | Constant | Value = `sensorDep`; SampleTime = `inf` *(default, not stored)* |
| Constant14 | Constant | Value = `controlDep`; SampleTime = `inf` *(default, not stored)* |
| Constant15 | Constant | Value = `initMethaneLevel`; SampleTime = `1` |
| Constant16 | Constant | Value = `0`; SampleTime = `1` |
| Constant17 | Constant | Value = `controlRec`; SampleTime = `inf` *(default, not stored)* |
| Constant18 | Constant | Value = `pumpRec`; SampleTime = `inf` *(default, not stored)* |
| Constant19 | Constant | Value = `sensorRec`; SampleTime = `inf` *(default, not stored)* |
| Constant2 | Constant | Value = `1` *(default, not stored)*; SampleTime = `inf` *(default, not stored)* |
| Constant20 | Constant | Value = `pumpDep`; SampleTime = `inf` *(default, not stored)* |
| Constant21 | Constant | Value = `pumpRec`; SampleTime = `inf` *(default, not stored)* |
| Constant3 | Constant | Value = `0.007`; SampleTime = `inf` *(default, not stored)* |
| Constant4 | Constant | Value = `0.003`; SampleTime = `inf` *(default, not stored)* |
| Constant5 | Constant | Value = `-0.004`; SampleTime = `inf` *(default, not stored)* |
| Constant6 | Constant | Value = `2`; SampleTime = `inf` *(default, not stored)* |
| Constant7 | Constant | Value = `-0.008`; SampleTime = `inf` *(default, not stored)* |
| Constant8 | Constant | Value = `-0.004`; SampleTime = `inf` *(default, not stored)* |
| Constant9 | Constant | Value = `0`; SampleTime = `1` |
| allowRestart | Constant | Value = `1` *(default, not stored)*; SampleTime = `inf` *(default, not stored)* |
| md_rate1 | Constant | Value = `-0.008`; SampleTime = `1` |
| md_rate2 | Constant | Value = `-0.015`; SampleTime = `1` |
| mi_rate1 | Constant | Value = `0.01`; SampleTime = `1` |
| mi_rate2 | Constant | Value = `0.02`; SampleTime = `1` |
| mi_rate3 | Constant | Value = `0.001`; SampleTime = `1` |
| mi_rate4 | Constant | Value = `-0.001`; SampleTime = `1` |
| systemOnline | Constant | Value = `1` *(default, not stored)*; SampleTime = `inf` *(default, not stored)* |
| Data Type Conversion | DataTypeConversion | OutDataTypeStr = `double` |
| From | From | GotoTag = `A` *(default, not stored)* |
| From1 | From | GotoTag = `B` |
| From12 | From | GotoTag = `PumpUsage` |
| From2 | From | GotoTag = `C` |
| From3 | From | GotoTag = `D` |
| From4 | From | GotoTag = `E` |
| Gain | Gain | Gain = `100` |
| Gain1 | Gain | Gain = `100` |
| Gain2 | Gain | Gain = `100` |
| cu m / s | Gain | Gain = `6`; output signal name `Q` |
| Goto | Goto | GotoTag = `A` *(default, not stored)*; TagVisibility = `local` *(default, not stored)* |
| Goto1 | Goto | GotoTag = `B`; TagVisibility = `local` *(default, not stored)* |
| Goto2 | Goto | GotoTag = `C`; TagVisibility = `local` *(default, not stored)* |
| Goto3 | Goto | GotoTag = `D`; TagVisibility = `local` *(default, not stored)* |
| Goto4 | Goto | GotoTag = `E`; TagVisibility = `local` *(default, not stored)* |
| Goto8 | Goto | GotoTag = `Reward`; TagVisibility = `local` *(default, not stored)* |
| Goto9 | Goto | GotoTag = `PumpUsage`; TagVisibility = `local` *(default, not stored)* |
| Integrator1 | Integrator | InitialCondition = `0` *(default, not stored)*; ExternalReset = `none` *(default, not stored)*; LimitOutput = `off (no upper/lower limit)` *(default, not stored)* |
| PumpingOut | Integrator | InitialCondition = `0` *(default, not stored)*; ExternalReset = `none` *(default, not stored)*; LimitOutput = `off (no upper/lower limit)` *(default, not stored)* |
| WaterIntake | Integrator | InitialCondition = `0` *(default, not stored)*; ExternalReset = `none` *(default, not stored)*; LimitOutput = `off (no upper/lower limit)` *(default, not stored)* |
| Multiport Switch | MultiPortSwitch | DataPortOrder = `Specify indices`; Inputs = `5`; DataPortIndices = `{200,300,400,500,600,0}`; DataPortForDefault = `Last data port` *(default, not stored)* |
| Product | Product | Inputs = `2 (both multiplied)` *(default, not stored)* |
| Product1 | Product | Inputs = `2 (both multiplied)` *(default, not stored)* |
| Product2 | Product | Inputs = `2 (both multiplied)` *(default, not stored)* |
| RunningWaterPump | Product | Inputs = `2 (both multiplied)` *(default, not stored)* |
| Rate Transition | RateTransition | OutPortSampleTime = `1`; Integrity = `on` *(default, not stored)*; Deterministic = `on` *(default, not stored)*; InitialCondition = `0` *(default, not stored)* |
| BiasedSignalFault | library block `FIBlockLib/FIBlock` | FIBlockName = `2`; FInjEnable = `on`; FaultType = `Bias/Offset`; FaultValue = `-0.2`; FaultEvent = `Failure probability`; EventValue = `0.0008`; FaultEffect = `Constant time`; EffectValue = `5`; inner block `FaultInjectionBlock`: SystemSampleTime = `0.1` (overrides the library value) |
| Centrifugal Pump | library block `sh_lib/Pumps and Motors/Centrifugal Pump` | mdl_type = `2`; c_1 = `326.8` [Pa*m^3/kg]; c_2 = `3.104e4` [Pa*s/kg]; c_3 = `1.097e7` [Pa*s^2/(kg*m^3)]; c_4 = `2.136e5` [Pa*s^2/(kg*m^3)]; c_f = `0.8`; design_del = `130` [m^3/s]; ref_velocity = `1750` [rpm]; ref_density = `1000` [kg/m^3]; leak_resistance = `1e8` [Pa*s/m^3]; T_const = `0.1` [N*m]; trq_press_coeff = `0.1e-5` [N*m/Pa]; pump_del_1D = `[0, 0.002, 0.004, 0.006, 0.008, 0.01, 0.012, 0.014, 0.016, 0.018, 0.02, 0.022, 0.024, 0.026 ]` [m^3/s]; press_diff_1D = `[343137, 338235, 333333, 326960, 316666, 303921, 292156, 275490, 259803, 238235, 215686, 178431, 137254, 78431]` [Pa]; pump_del_power_1D = `[ 0.002, 0.004, 0.006, 0.008, 0.01, 0.012, 0.014, 0.016, 0.018, 0.02, 0.022, 0.024, 0.026 ]` [m^3/s]; power_1D = `[2256, 3335, 3926, 4225, 4608, 4941, 5215, 5473, 5721, 6079, 6235, 6463,6800]` [W]; pump_vel_2D = `[3200, 3300, 3400, 3500]` [rpm]; pump_del_2D = `[0, 50, 100, 150, 200, 250, 300, 350]` [lpm]; press_diff_2D = `[8.3, 8.8, 9.3, 9.9; 7.8, 8.3, 8.8, 9.4; 7.2, 7.6, 8.2, 8.7; 6.5, 7, 7.5, 8; 5.6, 6.1, 6.6, 7.1; 4.7, 5.2, 5.7, 6.2; 3.4, 4, 4.4, 4.9; 2.3, 2.7, 3.4, 3.6]` [bar]; pump_del_power_2D = `[0, 50, 100, 150, 200, 250, 300, 350]` [lpm]; power_2D = `[1223, 1341, 1467, 1600; 1414, 1551, 1696, 1850; 1636, 1794, 1962, 2140; 1941, 2129, 2326, 2540; 2224, 2439, 2660, 2910; 2453, 2691, 2947, 3210; 2757, 3024, 3307, 3608; 2945, 3230, 3533, 3854]` [W]; omega_threshold = `1e-9` [rad/s]; interp_method = `2`; extrap_method = `1` |
| ErroneousControlSignal | library block `FIBlockLib/FIBlock` | FIBlockName = `4`; FInjEnable = `on`; FaultType = `Package drop`; FaultValue = `0`; FaultEvent = `Failure probability`; EventValue = `0.001`; FaultEffect = `Constant time`; EffectValue = `5`; inner block `FaultInjectionBlock`: SystemSampleTime = `0.1` (overrides the library value) |
| FaultyWaterPump | library block `FIBlockLib/FIBlock` | FIBlockName = `3`; FInjEnable = `on`; FaultType = `Noise`; FaultValue = `150`; FaultEvent = `Failure probability`; EventValue = `0.005`; FaultEffect = `Constant time`; EffectValue = `1`; inner block `FaultInjectionBlock`: SystemSampleTime = `0.1` (overrides the library value) |
| Hydraulic Fluid | library block `sh_lib/Hydraulic Utilities/Hydraulic Fluid` | SelFluid = `24`; SysTemp = `60`; TrapAir = `0.005`; ViscDerFactor = `1`; range_error = `2` |
| PS-Simulink Converter1 | library block `nesl_utility/PS-Simulink Converter` | PhysicalDomain = `network_engine_domain`; SubClassName = `ps_output`; LeftPortType = `input`; RightPortType = `output`; PseudoPeriodic = `off`; Frequencies = `[]`; VectorFormat = `inherit`; Unit = `inherit`; AffineConversion = `off` |
| Resistive Pipe LP | library block `sh_lib/Low-Pressure Blocks/Resistive Pipe LP` | cs_type = `1`; d_in = `Dia` [in]; area = `1e-4` [m^2]; D_h = `1.12e-2` [m]; s_factor = `64`; length = `Ln` [m]; length_ad = `0` [m]; roughness = `15e-6` [m]; Re_lam = `2000`; Re_turb = `4000`; elevation_A = `0` [m]; elevation_B = `Hs` [m]; g = `9.80665` [m/s^2]; pressure_drop_specify = `off`; pressure_drop_priority = `None`; pressure_drop = `0` [Pa]; pressure_drop_nominal_specify = `off`; pressure_drop_nominal_value = `1`; flow_rate_specify = `off`; flow_rate_priority = `None`; flow_rate = `0` [m^3/s]; flow_rate_nominal_specify = `off`; flow_rate_nominal_value = `1` |
| SignalDelayFault | library block `FIBlockLib/FIBlock` | FIBlockName = `1`; FInjEnable = `on`; FaultType = `Time delay`; FaultValue = `10`; FaultEvent = `Failure probability`; EventValue = `0.0008`; FaultEffect = `Constant time`; EffectValue = `1`; inner block `FaultInjectionBlock`: SystemSampleTime = `0.1` (overrides the library value) |
| Simulink-PS Converter | library block `nesl_utility/Simulink-PS Converter` | PhysicalDomain = `network_engine_domain`; SubClassName = `ps_input`; LeftPortType = `input`; RightPortType = `output`; PseudoPeriodic = `off`; Frequencies = `[]`; NoiseDistribution = `none`; NoiseParameters = `[]`; Unit = `1`; AffineConversion = `off`; FilteringAndDerivatives = `provide`; SimscapeFilterOrder = `1`; InputFilterTimeConstant = `0.001`; UdotUserProvided = `0` |
| Solver Configuration | library block `nesl_utility/Solver Configuration` | PhysicalDomain = `network_engine_domain`; SubClassName = `solver`; LeftPortType = `input`; RightPortType = `generic`; Tones = `[]`; Harmonics = `[]`; SimulateNoise = `off`; Profile = `off`; UseLocalSampling = `off`; EnableSwitchedLinearOptims = `on`; FrequencyDomain = `off`; UseCCode = `off`; RelTol = `0.001`; AbsTol = `0.001`; MinStep = `1e-09`; ToWorkspace = `off`; RevertToSquareIcSolve = `off`; NumHomotopyIterations = `100`; PhasorMode = `off`; PhasorModeNumHarmonics = `1`; ConsistencySolver = `NEWTON_FTOL`; IndexReductionMethod = `DerivativeReplacement`; DoDC = `off`; ResidualTolerance = `1e-09`; ConsistencyTolSource = `GLOBAL`; ConsistencyAbsTol = `0.001`; ConsistencyRelTol = `0.001`; ConsistencyTolFactor = `0.001`; UseLocalSolver = `off`; LocalSolverChoice = `NE_BACKWARD_EULER_ADVANCER`; ResolveIndetEquations = `on`; FunctionEvalNumThread = `1`; LocalSolverSampleTime = `0.001`; DoFixedCost = `off`; MaxNonlinIter = `3`; MaxModeIter = `2`; ComputeImpulses = `off`; ImpulseIterations = `2`; LinearAlgebra = `auto`; LinearAlgebraNumThread = `0`; EquationFormulation = `NE_TIME_EF`; DelaysMemoryBudget = `1024`; AutomaticFiltering = `on`; FilteringTimeConstant = `0.001`; PartitionStorageMethod = `AS_NEEDED`; PartitionMemoryBudget = `1024`; PartitionMethod = `ROBUST`; MultibodyUseLocalSolver = `off`; MultibodyLocalSolverChoice = `ODE1`; MultibodyLocalSolverSampleTime = `0.001` |
| MethaneExceed | RelationalOperator | Operator = `>`; OutDataTypeStr = `boolean` |
| Round | Rounding | Operator = `round` |
| ActualMethaneLevel | Scope | Scope.LineNames = `'MethaneExceed','Integrator1'` |
| CurrentWaterLevel | Scope | Scope.LineNames = `'Water In and Out','Constant2','Constant11'` |
| FaultyMethaneSensor | Scope | Scope.LineNames = `'Integrator1','Constant12','BiasedSignalFault/error_data'` |
| Scope1 | Scope | Scope.LineNames = `'Properties for verification/sp5'` |
| Scope13 | Scope | Scope.LineNames = `'Integrator1','Data Type Conversion'` |
| Scope14 | Scope | Scope.LineNames = `'MineWaterPumpController/stuck'` |
| Scope2 | Scope | Scope.LineNames = `'Properties for verification/sp4'` |
| Scope20 | Scope | Scope.LineNames = `'Switch1'` |
| Scope21 | Scope | Scope.LineNames = `'Product1'` |
| Scope3 | Scope | Scope.LineNames = `'Properties for verification/sp3'` |
| Scope4 | Scope | Scope.LineNames = `'Properties for verification/sp2'` |
| Scope5 | Scope | Scope.LineNames = `'Properties for verification/sp1'` |
| Scope6 | Scope | Scope.LineNames = `'PumpingOut'` |
| Scope8 | Scope | Scope.LineNames = `'ErroneousControlSignal/2'` |
| Scope9 | Scope | Scope.LineNames = `'Reward calculation'` |
| Properties for verification | SubSystem (MATLAB Function) | SystemSampleTime = `0.1` |
| Reward calculation | SubSystem (MATLAB Function) | SystemSampleTime = `0.1` |
| Sum | Sum | Inputs = `\|+++` |
| Sum1 | Sum | Inputs = `\|++` |
| Sum2 | Sum | Inputs = `\|+++` |
| Sum3 | Sum | Inputs = `\|++` |
| Sum4 | Sum | Inputs = `\|+++` |
| Water In and Out | Sum | Inputs = `\|-+` |
| InitMethLevel | Switch | Criteria = `u2 > Threshold`; Threshold = `1` |
| InitWaterLevel | Switch | Criteria = `u2 > Threshold`; Threshold = `1` |
| MethaneDecayRate | Switch | Criteria = `u2 > Threshold`; Threshold = `0.5` |
| MethaneInflowRate | Switch | Criteria = `u2 > Threshold`; Threshold = `0.5` |
| Switch | Switch | Criteria = `u2 > Threshold`; Threshold = `0` *(default, not stored)* |
| Switch1 | Switch | Criteria = `u2 > Threshold`; Threshold = `0` *(default, not stored)* |
| Switch2 | Switch | Criteria = `u2 > Threshold`; Threshold = `0` *(default, not stored)* |
| WaterIntakeRate | Switch | Criteria = `u2 > Threshold`; Threshold = `0.5` |
| To Workspace | ToWorkspace | VariableName = `Reward`; MaxDataPoints = `inf`; SaveFormat = `Timeseries`; SampleTime = `-1`; Decimation = `1` *(default, not stored)* |
| To Workspace1 | ToWorkspace | VariableName = `sp1`; MaxDataPoints = `inf`; SaveFormat = `Timeseries`; SampleTime = `-1`; Decimation = `1` *(default, not stored)* |
| To Workspace2 | ToWorkspace | VariableName = `sp2`; MaxDataPoints = `inf`; SaveFormat = `Timeseries`; SampleTime = `-1`; Decimation = `1` *(default, not stored)* |
| To Workspace3 | ToWorkspace | VariableName = `sp3`; MaxDataPoints = `inf`; SaveFormat = `Timeseries`; SampleTime = `-1`; Decimation = `1` *(default, not stored)* |
| To Workspace4 | ToWorkspace | VariableName = `sp4`; MaxDataPoints = `inf`; SaveFormat = `Timeseries`; SampleTime = `-1`; Decimation = `1` *(default, not stored)* |
| To Workspace5 | ToWorkspace | VariableName = `sp5`; MaxDataPoints = `inf`; SaveFormat = `Timeseries`; SampleTime = `-1`; Decimation = `1` *(default, not stored)* |
| To Workspace6 | ToWorkspace | VariableName = `pumpOn`; MaxDataPoints = `inf`; SaveFormat = `Timeseries`; SampleTime = `-1`; Decimation = `1` *(default, not stored)* |
| To Workspace7 | ToWorkspace | VariableName = `actualMethaneLevel`; MaxDataPoints = `inf`; SaveFormat = `Timeseries`; SampleTime = `-1`; Decimation = `1` *(default, not stored)* |
| To Workspace8 | ToWorkspace | VariableName = `waterLevel`; MaxDataPoints = `inf`; SaveFormat = `Timeseries`; SampleTime = `-1`; Decimation = `1` *(default, not stored)* |
| To Workspace9 | ToWorkspace | VariableName = `stuckFlag`; MaxDataPoints = `inf`; SaveFormat = `Timeseries`; SampleTime = `-1`; Decimation = `1` *(default, not stored)* |
| Uniform Random Number | UniformRandomNumber | Minimum = `0.01`; Maximum = `0.1`; SampleTime = `0.1`; Seed = `0` *(default, not stored)* |
| Uniform Random Number1 | UniformRandomNumber | Minimum = `-0.1`; Maximum = `-0.01`; SampleTime = `0.1`; Seed = `0` *(default, not stored)* |
| Uniform Random Number2 | UniformRandomNumber | Minimum = `-0.01`; Maximum = `0.02`; Seed = `1`; SampleTime = `1` |
| Uniform Random Number3 | UniformRandomNumber | Minimum = `0`; SampleTime = `1`; Maximum = `1` *(default, not stored)*; Seed = `0` *(default, not stored)* |
| Uniform Random Number4 | UniformRandomNumber | Minimum = `0`; SampleTime = `1`; Maximum = `1` *(default, not stored)*; Seed = `0` *(default, not stored)* |
| Uniform Random Number8 | UniformRandomNumber | Minimum = `0`; SampleTime = `1`; Maximum = `1` *(default, not stored)*; Seed = `0` *(default, not stored)* |
| Uniform Random Number9 | UniformRandomNumber | Minimum = `-0.04`; Maximum = `0.02`; Seed = `1`; SampleTime = `1` |

**Notes on specific parameters**

- `Multiport Switch`: `DataPortOrder = Specify indices`, `DataPortIndices = {200,300,400,500,600,0}` (six data ports → seven inputs with the control port), stored `Inputs = 5` (stale, inconsistent with six indices). The control input is `round(clock time)`. Data port for index 0 (input 7) is wired back from the block's own output.
- `Centrifugal Pump`: `mdl_type = 2` is the stored index of the "Model parameterization" choice. In the block's option list index 2 is the option using two one-dimensional tables (pressure differential versus delivery, and power versus delivery); the option label is not stored in the file. With that option the polynomial coefficients `c_1…c_4`, `c_f`, `design_del` and the two-dimensional tables (`pump_vel_2D`, `pump_del_2D`, `press_diff_2D`, `power_2D`) are stored but not used. `interp_method = 2`, `extrap_method = 1` are option indices (labels not stored).
- `Hydraulic Fluid`: `SelFluid = 24` is an index into the block's fluid list — **which fluid index 24 is: UNDETERMINED** (the list is not stored in the model; in the usual ordering of that list it is probably "Water", not verified). `SysTemp = 60` (°C), `TrapAir = 0.005` (relative amount of trapped air), `ViscDerFactor = 1`.
- `Resistive Pipe LP`: `cs_type = 1` (index; circular cross-section, since the diameter field `d_in` is the one populated with a variable), internal diameter `Dia` [in], length `Ln` [m], additional (aggregate equivalent) length 0 m, roughness 15e-6 m, laminar/turbulent Reynolds limits 2000/4000, elevation of port A 0 m, of port B `Hs` [m], g = 9.80665 m/s². `area = 1e-4 m^2`, `D_h = 1.12e-2 m`, `s_factor = 64` belong to the non-circular option and are not used.
- `Simulink-PS Converter`: unit `1` (the input number is taken as rad/s by the velocity source), first-order input filtering with time constant 0.001 s. `PS-Simulink Converter1`: unit `inherit` (the flow rate arrives in m³/s).

---

## D. MATLAB Function blocks and Stateflow chart (verbatim)

### D.1 Stateflow chart `mine_pump_system_GA/MineWaterPumpController` (chart id 76)

- Inputs (port order): 1 `time` (from `Clock`), 2 `systemOnlineSignal` (from Constant `systemOnline` = 1), 3 `allowRestartSignal` (from Constant `allowRestart` = 1), 4 `methaneLevel` (from `BiasedSignalFault` output 1, i.e. the methane reading after both sensor-side fault injectors), 5 `waterLevel` (from the Sum block `Water In and Out`, the true level).
- Outputs: 1 `pumpRunning` (boolean), 2 `stuck` (double).
- Chart properties stored: action language MATLAB (`actionLanguage = 2`), user-specified transition order, `saturateOnIntegerOverflow = 1`. No update method or sample time is stored → default (inherited); with a 0.1 s fixed step the chart is evaluated every 0.1 s. *(Corroboration from stored traces: `pumpOn` changes on a 0.1 s grid.)*

States (label text verbatim; the first line is the state name):

State SSID 1:
```
Stopped

during: systemOnline = true;
```
State SSID 5:
```
WaterLowStopped

entry:
   stateEntryTime = time;
during:
pumpRunning = false;
if time - stateEntryTime > 1000
    stuck = true;
else
    stuck = false;
end
```
State SSID 3:
```
Ready
entry:
   stateEntryTime = time;
during:
 if time - stateEntryTime > 1000
     stuck = true;
 else
     stuck = false;
 end
```
State SSID 6:
```
MethaneHighStopped

entry:
   stateEntryTime = time;
during: pumpRunning = false;
 %disp('critical Methane');
 allowRestart = true;
 if time - stateEntryTime > 1000
     stuck = true;
 else
     stuck = false;
 end
```
State SSID 4:
```
Running

entry:
   stateEntryTime = time;
during:
pumpRunning = true;
if time - stateEntryTime > 1000
    stuck = true;
else
    stuck = false;
end
```

Data:

| Name | Scope | Type | Initial value |
|---|---|---|---|
| time | INPUT_DATA | Inherit: Same as Simulink | (none stored) |
| systemOnlineSignal | INPUT_DATA | Inherit: Same as Simulink | (none stored) |
| allowRestartSignal | INPUT_DATA | Inherit: Same as Simulink | (none stored) |
| methaneThreshold | CONSTANT_DATA | double | 2 |
| lowWaterThreshold | CONSTANT_DATA | double | 1 |
| methaneLevel | INPUT_DATA | Inherit: Same as Simulink | (none stored) |
| waterLevel | INPUT_DATA | Inherit: Same as Simulink | (none stored) |
| pumpRunning | OUTPUT_DATA | boolean | (none stored) |
| highWaterThreshold | CONSTANT_DATA | double | 2 |
| allowRestart | LOCAL_DATA | Inherit: From definition in chart | (none stored) |
| systemOnline | LOCAL_DATA | Inherit: From definition in chart | (none stored) |
| stuck | OUTPUT_DATA | Inherit: Same as Simulink | (none stored) |
| stateEntryTime | LOCAL_DATA | Inherit: From definition in chart | (none stored) |

Transitions (label verbatim; "order" is the evaluation order among the transitions leaving the same state):

| SSID | From | To | Order | Label |
|---|---|---|---|---|
| 2 | (default transition, taken at start) | Stopped | 1 | `{systemOnline = boolean(systemOnlineSignal); pumpRunning = false; allowRestart = boolean(allowRestartSignal); stuck = false;}` |
| 31 | Running | Stopped | 3 | `[systemOnline == false]` |
| 13 | WaterLowStopped | Stopped | 1 | `[systemOnline == false]` |
| 14 | MethaneHighStopped | Stopped | 1 | `[systemOnline == false]` |
| 7 | Stopped | Ready | 1 | `[systemOnline == true]` |
| 12 | Ready | Stopped | 2 | `[systemOnline == false]` |
| 11 | Ready | Running | 1 | `[methaneLevel < methaneThreshold && waterLevel > highWaterThreshold]` |
| 25 | Running | WaterLowStopped | 2 | `[waterLevel < lowWaterThreshold]` |
| 26 | WaterLowStopped | Running | 2 | `[waterLevel > highWaterThreshold]` |
| 22 | Running | MethaneHighStopped | 1 | `[methaneLevel > methaneThreshold]{allowRestart = false;}` |
| 23 | MethaneHighStopped | Running | 2 | `[methaneLevel < methaneThreshold && allowRestart == true]` |

Reading notes (mine, not in the file):
- `pumpRunning` and `stuck` are assigned in `during` actions, so they change one chart step (0.1 s) after the transition into a state. `allowRestart = false` set on the transition Running → MethaneHighStopped is set back to `true` by that state's first `during`, so the earliest return to Running is two steps (0.2 s) after the shutdown.
- `Stopped` → `Ready` happens on the first step (`systemOnline` is 1). `Ready` never assigns `pumpRunning`.
- The return transition WaterLowStopped → Running checks only the water level, not methane.
- Transitions to `Stopped` on `systemOnline == false` can never fire (the input constant is 1 and `Stopped` sets it true).

### D.2 MATLAB Function block `mine_pump_system_GA/Properties for verification` (chart id 60)

- Sample time of the block: `SystemSampleTime = 0.1`.
- Inputs (port order): 1 `simTime` (`Clock3`), 2 `pumpOn` (controller output `pumpRunning` via Goto/From tag `A`), 3 `actualMethaneLevel` (`Integrator1` via tag `B`), 4 `erroneousMethaneLevel` (`BiasedSignalFault` output 1 via tag `C`), 5 `waterLevel` (`Water In and Out` via tag `D`), 6 `stuckFlag` (controller output `stuck` via tag `E`).
- Outputs: `sp1` … `sp5`. All data are "Inherit: Same as Simulink", size −1 (inherited); no initial values stored.

```matlab
function [sp1, sp2, sp3, sp4, sp5] = fcn(simTime, pumpOn, actualMethaneLevel, erroneousMethaneLevel, waterLevel, stuckFlag)
% Evaluate system property violations for RL reward feedback
%
% Inputs:
%   simTime              - Simulation time
%   pumpOn               - Boolean: whether pump is currently active
%   actualMethaneLevel   - Ground truth methane level
%   erroneousMethaneLevel- Possibly faulty methane sensor value
%   waterLevel           - Current water level in the shaft
%   stuckFlag            - Boolean flag for state freeze/deadlock
%
% Outputs:
%   sp1–sp5              - Booleans indicating violation of each property

% sp1: Pump must be off when methane is present (safety)
% sp2: If water is high and no methane, pump should respond eventually (reactivity)
% sp3: If water is low or methane appears, pump must shut off eventually (fail-safe)
% sp4: Pump should not remain off when water is high and no methane (liveness)
% sp5: The system should not enter a frozen or unresponsive state (progress)

% P1. Security: The pump must never be on when methane is present
%     [] (methane -> !pumpOn)
% 
% P2. Reactivity: If water is high and there is no methane, the pump should eventually turn on
%     [] ((high && !methane) -> <> pumpOn)
% 
% P3. Safety shut-off: If water is low or methane appears, the pump must eventually turn off
%     [] ((h <= 0.2 || m >= 1.0) -> <> !pumpOn)
% 
% P4. Liveness: The pump does not remain indefinitely off when water is high and no methane
%     [] ((h >= 2.0 && m < 1.0) -> <> pumpOn)
% 
% P5. Avoid deadlock: The system always evolves and doesn’t freeze
%     []<>(true)
% 
% P6. No indefinite operation with danger: We never reach a state where pump is on and methane is high forever
%     !<>[] (pumpOn && m >= 1.0)

% Evaluate system property violations for RL reward feedback with time-aware tracking
% Persistent timestamps to track LTL-like temporal conditions
persistent triggerP2Time triggerP3Time triggerP4Time
persistent sp2Active sp3Active sp4Active

% Time thresholds to evaluate eventuality
reactionTimeThreshold = 2.0; % [sec], allowed time to react

% Initialize persistent variables on first call
if isempty(triggerP2Time)
    triggerP2Time = -Inf;
    triggerP3Time = -Inf;
    triggerP4Time = -Inf;
    sp2Active = false;
    sp3Active = false;
    sp4Active = false;
end

% Default: no property violations
sp1 = false;
sp2 = false;
sp3 = false;
sp4 = false;
sp5 = false;

%% ===== Property 1: Safety =====
% Pump must be off when methane is present
if pumpOn == 1 && actualMethaneLevel > 2.0
    sp1 = true;
end

%% ===== Property 2: Reactivity =====
% If water is high and no methane, the pump should eventually turn on
if actualMethaneLevel < 1.0 && waterLevel > 2.0
    if pumpOn == 0 && ~sp2Active
        triggerP2Time = simTime;
        sp2Active = true;
    elseif pumpOn == 1
        sp2Active = false;
    end
end
if sp2Active && (simTime - triggerP2Time > reactionTimeThreshold)
    sp2 = true;
    sp2Active = false;
end

%% ===== Property 3: Fail-Safe Shutdown =====
% If water is low or methane appears, the pump must eventually turn off
if (waterLevel < 1.0 || actualMethaneLevel > 1.0)
    if pumpOn == 1 && ~sp3Active
        triggerP3Time = simTime;
        sp3Active = true;
    elseif pumpOn == 0
        sp3Active = false;
    end
end
if sp3Active && (simTime - triggerP3Time > reactionTimeThreshold*10)
    sp3 = true;
    sp3Active = false;
end

%% ===== Property 4: Liveness =====
% Pump should not remain off when water is high and no methane
if pumpOn == 0 && waterLevel > 2.0 && actualMethaneLevel < 1.0
    if ~sp4Active
        triggerP4Time = simTime;
        sp4Active = true;
    end
elseif pumpOn == 1
    sp4Active = false;
end
if sp4Active && (simTime - triggerP4Time > reactionTimeThreshold)
    sp4 = true;
    sp4Active = false;
end

%% ===== Property 5: Progress (Deadlock Avoidance) =====
% The system must continue evolving (checked externally by stuckFlag)
if stuckFlag == 1
    sp5 = true;
end

% Sensor consistency check (not used in reward, optional debug)
% if actualMethaneLevel ~= erroneousMethaneLevel
%     disp(['Sensor mismatch at time ', num2str(simTime)]);
% end

end
```

### D.3 MATLAB Function block `mine_pump_system_GA/Reward calculation` (chart id 41)

- Sample time of the block: `SystemSampleTime = 0.1`.
- Inputs (port order): 1 `controlDep` (`Constant14`), 2 `pumpDep` (`Constant1`), 3 `sensorDep` (`Constant13`), 4 `simTime` (`Clock4`), 5–9 `sp1`…`sp5`, 10 `pumpUsage` (`PumpingOut` integrator via tag `PumpUsage`), 11 `controlRec` (`Constant17`), 12 `pumpRec` (`Constant18`), 13 `sensorRec` (`Constant19`).
- Output: `Reward` (the running total).

```matlab
function Reward = fcn(controlDep, pumpDep, sensorDep, simTime, ...
                      sp1, sp2, sp3, sp4, sp5, pumpUsage, ...
                      controlRec, pumpRec, sensorRec)
% Accumulated Reward Function for Simulink + GA/RL

% === Persistent State ===
persistent lastBudgetCheckTime lastPropPenaltyTime lastComplianceTime
persistent totalReward

if isempty(lastBudgetCheckTime)
    lastBudgetCheckTime = -Inf;
end
if isempty(lastPropPenaltyTime)
    lastPropPenaltyTime = -Inf(1, 5);
end
if isempty(lastComplianceTime)
    lastComplianceTime = -Inf;
end

% === Reset accumulator at simulation start ===
if simTime == 0 || isempty(totalReward)
    totalReward = 0;
end

% === Parameters ===
overallBudget = 100;
recBudget = 100;
budgetCooldown = 1.0;
penaltyBudgetOver = 0.005;
penaltyBudgetUnder = 0.002;
penaltyRecBudgetOver = 0.005;
penaltyRecBudgetUnder = 0.002;
minDesignThreshold = 40;
penaltyLazyDesign = 2.0;
rewardBudgetFitMax = 6.0;
finalPumpBonus = 10;
usageThreshold = 10;
propertyPenalties = [5.0, 1.5, 4.2, 1.0, 1.8];
imbalanceWeight = 0.01;
complianceReward = 2.0;
complianceCooldown = 10;
scaleFactor = 10;
maxPenaltyCap = 10;
survivalBonus = 1.0;
budgetSigma = 5;

% === Cost Evaluation ===
componentLevels = [controlDep, pumpDep, sensorDep];
componentCosts = 1.2 * ((11 - componentLevels).^2);
totalCost = sum(componentCosts);

recComponentLevels = [controlRec, pumpRec, sensorRec];
recComponentCosts = 1.2 * ((11 - recComponentLevels).^2);
recTotalCost = sum(recComponentCosts);

% === Budget Handling ===
BudgetPenalty = 0;
BudgetReward = 0;
RecBudgetPenalty = 0;
RecBudgetReward = 0;

if totalCost > overallBudget
    over = totalCost - overallBudget;
    BudgetPenalty = min(maxPenaltyCap, penaltyBudgetOver * over^2);
else
    under = overallBudget - totalCost;
    BudgetReward = rewardBudgetFitMax * exp(-(under^2) / (2 * budgetSigma^2));
    BudgetReward = BudgetReward + 0.5 * min(totalCost / overallBudget, 1.0);
    if totalCost < 0.7 * overallBudget
        BudgetPenalty = BudgetPenalty + 1.5;
    end
end

if recTotalCost > recBudget
    over = recTotalCost - recBudget;
    RecBudgetPenalty = min(maxPenaltyCap, penaltyRecBudgetOver * over^2);
else
    under = recBudget - recTotalCost;
    RecBudgetReward = rewardBudgetFitMax * exp(-(under^2) / (2 * budgetSigma^2));
    RecBudgetReward = RecBudgetReward + 0.5 * min(recTotalCost / recBudget, 1.0);
    if recTotalCost < 0.7 * recBudget
        RecBudgetPenalty = RecBudgetPenalty + 1.5;
    end
end

lastBudgetCheckTime = simTime;

% === Property Violation Penalty ===
systemProperties = [sp1, sp2, sp3, sp4, sp5];
PropPenalty = 0;
for i = 1:5
    if systemProperties(i) == 1 && (simTime - lastPropPenaltyTime(i)) >= budgetCooldown
        PropPenalty = PropPenalty + propertyPenalties(i);
        lastPropPenaltyTime(i) = simTime;
    end
end

% === Compliance Reward ===
if all(systemProperties == 0) && (simTime - lastComplianceTime) >= complianceCooldown
    BudgetReward = BudgetReward + complianceReward;
    lastComplianceTime = simTime;
end

% === Efficiency Bonus ===
PumpBonus = 0;
if abs(simTime - 1499.9) < 1e-3 && pumpUsage < usageThreshold
    PumpBonus = finalPumpBonus;
end

% === Step-wise Reward Calculation ===
stepReward = BudgetReward - BudgetPenalty ...
           + RecBudgetReward - RecBudgetPenalty ...
           - PropPenalty + PumpBonus + survivalBonus;

stepReward = max(stepReward, -20);

% === Accumulate ===
totalReward = totalReward + stepReward;

% === Output the accumulated reward ===
Reward = totalReward;
end
```

### D.4 MATLAB Function block inside every `FIBlock` (`FIBlockLib/FIBlock/FaultInjectionBlock`, chart id 15 of the library)

Inputs `time`, `data`, `input_flag`; parameter `FIBlockName`; outputs `error_data`, `error_flag`.

```matlab
function [error_data, error_flag] = fcn(time, data, input_flag, FIBlockName)
coder.extrinsic('wrapper');
d = data;
t = time;
n = num2str(FIBlockName);
f = input_flag;
error_data = coder.nullcopy(zeros(size(d)));
error_flag = 0;
[error_data, error_flag] = wrapper(d, t, n, f);
end
```

`wrapper` is `/Users/tagir.fabarisov/Documents/MATLAB/RLFI/Fault_injection/wrapper.m` (executed in MATLAB itself, not compiled, because it is declared extrinsic). Verbatim, with comment-only lines kept:

```matlab
function [error_data, error_flag] = wrapper(data, time, name, flag)
d = data;
t = time;
n = name;
f = flag;
%global f_flag;
%f = f_flag;
error_data = d;
error_flag = 0;
global finjectors;
ff = 2;
try 
    ff = finjectors(n);
catch
    ne = n;
    %warning('NOT EXIST');
    %warning(n);
    %disp(n);
end
%disp(ff);
if ff ~= 2
    if (ff.fexp_flag == 1)
        if (f > 0 && ff.fail_trigger ~= 1)
            %ff.setfail_trigger(1);
            %disp(time);
        elseif f <= 0
            %ff.setfail_trigger(0);
        end
        error_data = ff.finject(d, t);
        error_flag = ff.fail_flag;
        %disp('injecting');
    end
end

if ff ~= 2
    %if (abs(time - 0) < 1e-3) && (f > 0) && (f < 100)
    if (f > 0) && (f < 100)
       ff.setCriticality(f);
       %disp('set');
    end
    if (f > 100)
        ff.setRecover(f);
    end
end

%global faultdatas;
%faultdatas = containers.Map;
%faultdatas(n) = error_data;
%disp('____________________');
end
```

---

## E. The physical processes as modelled

All quantities below are Simulink signals without unit annotations. The metadata in `dse/runBOBatch.m` calls the water unit "level" and the methane unit "concentration". There is no sump geometry (no area, no volume) anywhere in the model.

### E.1 Water level

```
waterLevel(t) = WaterIntake(t) − PumpingOut(t)                      (Sum block "Water In and Out", signs "-+": −PumpingOut + WaterIntake)
d/dt WaterIntake = U2(t) + S8(t) + I_w(t)                           (Sum2)
d/dt PumpingOut  = [ Qfi(t) + U9(t) ] × cmd(t)                      (Sum3, Product "RunningWaterPump")
```

- `WaterIntake` and `PumpingOut` are plain Integrator blocks: initial condition 0 *(default)*, **no saturation limits** (the level can become negative; there is no overflow limit either).
- `U2` = `Uniform Random Number2`: uniform on [−0.01, 0.02], new value every 1 s, **seed 1**.
- `S8` = Switch `WaterIntakeRate`: `+0.001` (`mi_rate3`) if `Uniform Random Number8` > 0.5, else `−0.001` (`mi_rate4`). `Uniform Random Number8`: uniform on [0, 1], every 1 s, seed 0 *(default)*.
- Mean inflow rate = 0.005 + 0 = **0.005 level units per second** (7.5 units over 1500 s); the instantaneous inflow rate lies in [−0.011, 0.021], so the "inflow" can be negative. No surges, no time-of-day pattern, no dependence on anything else in the model.
- `I_w` = Switch `InitWaterLevel`: equals `initWaterLevel` while `Clock2 ≤ 1`, and 0 afterwards (criterion `u2 > 1` selects the 0). This is how the initial level enters: **the level starts at 0 at t = 0 and is ramped up during the first second** by integrating the constant `initWaterLevel`. Whether the integral equals exactly `initWaterLevel` depends on the integration method (UNDETERMINED from the file). *Corroboration from stored traces:* level = 0, 0.2791, 0.5583, …, 2.7904 at t = 0, 0.1, …, 1.0 s and no further ramp after t = 1.0 s, i.e. the level reaches `initWaterLevel × 1.0` at t = 1.0 s.
- `cmd` = output 1 of `ErroneousControlSignal` (the controller's `pumpRunning` converted to double, possibly replaced by 0 by the fault injector).
- `Qfi` = output 1 of `FaultyWaterPump`, whose input is `Q = 6 × (flow rate from the Simscape network, sampled every 1 s)`.
- `U9` = `Uniform Random Number9`: uniform on [−0.04, 0.02], every 1 s, **seed 1** (mean −0.01).

### E.2 Pump and pipe hydraulics (Simscape)

- Pump: `Centrifugal Pump` driven at constant speed `(2*pi*1750)/60` = 183.26 rad/s = 1750 rpm by an ideal angular velocity source. **The physical pump model runs all the time**; switching the pump on and off is done only by multiplying the measured flow by the command (Product `RunningWaterPump`). The controller has no influence on the Simscape network.
- Pump characteristic used (option index 2, one-dimensional tables at reference speed 1750 rpm and reference density 1000 kg/m³):
  - delivery `pump_del_1D` = [0, 0.002, 0.004, 0.006, 0.008, 0.01, 0.012, 0.014, 0.016, 0.018, 0.02, 0.022, 0.024, 0.026] m³/s
  - pressure differential `press_diff_1D` = [343137, 338235, 333333, 326960, 316666, 303921, 292156, 275490, 259803, 238235, 215686, 178431, 137254, 78431] Pa
  - power table `power_1D` = [2256, 3335, 3926, 4225, 4608, 4941, 5215, 5473, 5721, 6079, 6235, 6463, 6800] W over `pump_del_power_1D` = [0.002 … 0.026] m³/s
  - `leak_resistance = 1e8 Pa*s/m^3`, `T_const = 0.1 N*m`, `trq_press_coeff = 0.1e-5 N*m/Pa`, `omega_threshold = 1e-9 rad/s`.
  The pump equations themselves are those of the library component `sh.pumps_motors.centrifugal_pump` (not stored in the model).
- Pipe: `Resistive Pipe LP` (library component `sh.low_pressure_blocks.pipe_res_low_press`): friction losses of a circular pipe with internal diameter `Dia` inches, length `Ln` m, roughness 15e-6 m, plus the hydrostatic head of an elevation gain `Hs` m from port A to port B. With the values set by `init.m`/`localResetFcn.m`: `Dia = 2` in, `Ln = 500` m, `Hs = 10` m.
- Circuit: reference → pump → pipe → flow sensor → reference (see B). There is **no tank or sump component** in the physical network; the sump is the pair of Simulink integrators of E.1.
- Flow measurement path: flow sensor Q [m³/s] → `PS-Simulink Converter1` → `Rate Transition` (output sample time 1 s) → Gain `cu m / s` (**gain 6**, output signal named `Q`) → `FaultyWaterPump` → `Sum3` (+ `U9`) → `RunningWaterPump` (× command) → integrator `PumpingOut`.
- The steady flow of the pump–pipe pair is not stored anywhere (it results from the simulation): UNDETERMINED from the file. *Corroboration from stored traces (revision of 2026-07-12, one trace):* with the pump commanded on (all such samples, fault episodes included) the level changes by −0.0037 per second on average (standard deviation 0.010, range −0.046 … +0.037); with the pump commanded off by +0.0046 per second; this implies a mean pump-out term `6Q + U9` of about 0.008–0.009 per second, hence `6 × Q ≈ 0.018–0.019` per second and Q ≈ 0.003 m³/s. In that trace the level fell from 2.79 to 1.0 in about 455 s of continuous pumping. Because `U9` ranges over [−0.04, 0.02], the term `6Q + U9` is negative for part of the time: "pumping" then raises the level.

### E.3 Methane

```
d/dt methane = I_m(t) + S3(t) + U(t) + S4(t) + U1(t) + M(t)        (Sum4 + Sum1 + Multiport Switch → Sum → Integrator1)
```

- `Integrator1`: initial condition 0 *(default)*, **no limits** (methane can become negative).
- `I_m` = Switch `InitMethLevel`: `initMethaneLevel` while `Clock5 ≤ 1`, 0 afterwards — the same first-second ramp as for water.
- `S3` = Switch `MethaneInflowRate`: `0.01` (`mi_rate1`) if `Uniform Random Number3` > 0.5, else `0.02` (`mi_rate2`); every 1 s; seed 0 *(default)*.
- `U` = `Uniform Random Number`: uniform on [0.01, 0.1], every 0.1 s, seed 0 *(default)*.
- `S4` = Switch `MethaneDecayRate`: `−0.008` (`md_rate1`) if `Uniform Random Number4` > 0.5, else `−0.015` (`md_rate2`); every 1 s; seed 0 *(default)*.
- `U1` = `Uniform Random Number1`: uniform on [−0.1, −0.01], every 0.1 s, seed 0 *(default)*.
- `M` = `Multiport Switch`, a time schedule: control input `round(t)`; outputs `0.003` when `round(t) = 200`, `−0.004` at 300, `0.007` at 400, `−0.008` at 500, `−0.004` at 600; for every other value (and for index 0) it outputs **its own output** (the output is wired back to the last data port). Read literally this is an algebraic loop "output = output"; the intended and apparent effect is "hold the last scheduled value". *Corroboration from stored traces:* measured mean slopes of `actualMethaneLevel` per second were 0.0038 (20–190 s), 0.0028 (210–290 s), 0.0012 (310–390 s), 0.0116 (410–490 s), −0.0041 (510–590 s), −0.0006 (610–1490 s). The last three agree with the expected values below, and the last one persists for 900 s, which confirms that the last scheduled value is held; the value before t ≈ 199.5 s behaves as 0. The 210–290 s slope is lower than the expected 0.0065 by about two standard deviations of the noise on an 80 s slope (≈0.0018), so the traces neither confirm nor exclude the step at 200 s.
- Mean drift from the random terms: `S3 + S4` has mean 0.015 − 0.0115 = +0.0035 per second; `U + U1` has mean 0. Expected methane drift per second: +0.0035 until ≈199.5 s, +0.0065 until ≈299.5 s, −0.0005 until ≈399.5 s, +0.0105 until ≈499.5 s, −0.0045 until ≈599.5 s, −0.0005 afterwards.
- **There is no ventilation, no dependence of methane on the pump, on the water level or on anything the controller does.** Methane is an autonomous process: a random walk with drift plus a fixed time schedule. The block `MethaneExceed` (methane > 2, constant `Constant6`) only feeds a display scope.
- Because all random blocks have fixed seeds (section J), the methane trajectory is the same in every run with the same `initMethaneLevel`. *Corroboration from stored traces:* the `actualMethaneLevel` series of different evaluations and different search seeds are identical to the last stored digit (e.g. 0.3878 at 100 s, 2.3814 at 500 s, 1.9823 at 600 s, 2.1024 at 1000 s, 1.5398 at 1500 s).

### E.4 Initial conditions and where they come from

| Variable | Set by | Value |
|---|---|---|
| `initWaterLevel` | `init.m` and `localResetFcn.m` | `3.3 + randn * 0.3` after `rng('shuffle')` |
| `initMethaneLevel` | `init.m` and `localResetFcn.m` | `0.1 + randn * 0.1` after `rng('shuffle')` (can be negative) |
| `Hs` | `init.m` (`Hs_values = [10]`), `localResetFcn.m` | 10 (static head, metres) |
| `Dia` | `init.m` (`Dia_values = [2]`), `localResetFcn.m` | 2 (pipe diameter, inches) |
| `Ln` | `init.m` (`Ln_values = [500]`), `localResetFcn.m` | 500 (pipe length, metres) |
| six design variables | `init.m`, `setDefaultActionInputs.m` | 10 each (defaults) |

The search and validation scripts in `dse/` (`runBOBatch`, `runBOSingleSeed`, `runCandidateValidation`) **do not set** `initWaterLevel`, `initMethaneLevel`, `Hs`, `Dia`, `Ln`; they use whatever is in the base workspace, i.e. the values left by the last manual run of `init.m`. *Corroboration from stored traces:* in the 2026-07-12 batch the level at t = 1.0 s is 2.788–2.793 in all 150 traces examined (three search runs), so one single `initWaterLevel ≈ 2.79` was in force for the whole batch.

### E.5 Units

| Quantity | Unit in the model |
|---|---|
| time | seconds |
| water level, water rates | dimensionless "level" and "level per second" |
| methane, methane rates | dimensionless "concentration" and per second |
| pump speed | rad/s (1750 rpm) |
| Simscape flow rate | m³/s; multiplied by 6 and then used directly as "level per second" (no sump area; the gain block is named `cu m / s`) |
| pipe | diameter in inches, length and elevation in metres |
| pressures | Pa (table), pressure sensor output unused |
| thresholds | water 1.0 / 2.0 level units; methane 1.0 / 2.0 concentration units |

---

## F. Sensors, network and controller

### F.1 Sensors

- **Water level:** there is no sensor block. The controller and the property monitor both receive the true level (`Water In and Out`) directly: no noise, no sampling block, no quantisation, no delay, no fault injector.
- **Methane:** there is no nominal sensor model (no noise, no quantisation). The "sensor" is the series of two fault injectors on the true value: `Integrator1` → `SignalDelayFault` → `BiasedSignalFault` → controller input `methaneLevel`. Both injectors execute every 0.1 s, so the controller sees a 0.1 s sampled value. In the absence of an active fault the value passes unchanged.
- **Pump flow:** Simscape flow sensor, sampled every 1 s by `Rate Transition` (Integrity `on`, Deterministic `on`, initial condition 0 — defaults), then gain 6, then the injector `FaultyWaterPump` and the additive uniform noise `U9`. This is plant behaviour (how much water leaves), not a measurement used by the controller.
- The Simscape pressure sensor's output is unconnected.

### F.2 Communication

There is no network model (no queue, no buffer, no transport delay block, no packet abstraction). Two fault injectors carry network-flavoured fault types:

- `ErroneousControlSignal` (fault type "Package drop", value 0) on the command from the controller to the pump: while active, the command value is replaced by 0, i.e. the pump stops pumping. It cannot switch the pump on.
- `SignalDelayFault` (fault type "Time delay") on the methane reading.

Missing data is not represented: the controller always receives a number.

### F.3 Controller logic (chart of D.1)

- Constants: `methaneThreshold = 2`, `lowWaterThreshold = 1`, `highWaterThreshold = 2`.
- States: `Stopped` (initial), `Ready`, `Running`, `WaterLowStopped`, `MethaneHighStopped`.
- Start: default transition sets `systemOnline = boolean(systemOnlineSignal)`, `pumpRunning = false`, `allowRestart = boolean(allowRestartSignal)`, `stuck = false`; `Stopped` → `Ready` at once (`systemOnline == true`).
- `Ready` → `Running` when `methaneLevel < 2 && waterLevel > 2`.
- `Running`: `pumpRunning = true`. Leaves, in this order of evaluation: (1) to `MethaneHighStopped` when `methaneLevel > 2` (action `allowRestart = false`); (2) to `WaterLowStopped` when `waterLevel < 1`; (3) to `Stopped` when `systemOnline == false` (cannot happen).
- `MethaneHighStopped`: `pumpRunning = false; allowRestart = true`. Back to `Running` when `methaneLevel < 2 && allowRestart == true` (evaluation order 2; order 1 is the impossible `systemOnline == false`).
- `WaterLowStopped`: `pumpRunning = false`. Back to `Running` when `waterLevel > 2` (methane not checked on this transition).
- Hysteresis: water has a band (start above 2, stop below 1). Methane has a single threshold 2 with no band and no minimum off-time beyond the two chart steps described in D.1.
- Timers: each of `Ready`, `Running`, `WaterLowStopped`, `MethaneHighStopped` stores `stateEntryTime = time` on entry and sets `stuck = true` when `time − stateEntryTime > 1000` (seconds), else `stuck = false`. This is the only watchdog-like element; `stuck` is an output for the property monitor (property sp5) and **triggers no action** in the controller.
- No handling of missing or implausible data, no sensor voting, no fail-safe on loss of the reading.
- No separate safety or interlock path exists: the only path from methane to the pump is sensor chain → chart → command.
- Command path to the pump: chart output `pumpRunning` (boolean) → `Data Type Conversion` (to double) → `ErroneousControlSignal` (fault injector) → second input of Product `RunningWaterPump`, which multiplies the pump flow term. The property monitor and the logged `pumpOn` use the controller's `pumpRunning` **before** the command fault injector (via tag `A`), so a dropped command is not visible in `pumpOn`.

---

## G. Fault injection

### G.1 The four injector instances

All four are instances of `FIBlockLib/FIBlock`, executed every 0.1 s (`SystemSampleTime` override 0.1), all with `FInjEnable = on`.

| Block (path at top level) | Mask "name" `FIBlockName` | Sits between | `FaultType` | `FaultValue` | `FaultEvent` | `EventValue` | `FaultEffect` | `EffectValue` |
|---|---|---|---|---|---|---|---|---|
| `SignalDelayFault` | 1 | `Integrator1` (true methane) → `BiasedSignalFault` in1 | Time delay | 10 (field hidden for this type; not used by the code) | Failure probability | 0.0008 | Constant time | 1 |
| `BiasedSignalFault` | 2 | `SignalDelayFault` out1 → controller input `methaneLevel` (also → tag `C` → monitor input `erroneousMethaneLevel`) | Bias/Offset | −0.2 | Failure probability | 0.0008 | Constant time | 5 |
| `FaultyWaterPump` | 3 | Gain `cu m / s` (signal `Q`) → `Sum3` | Noise | 150 | Failure probability | 0.005 | Constant time | 1 |
| `ErroneousControlSignal` | 4 | `Data Type Conversion` (pump command) → `RunningWaterPump` in2 | Package drop | 0 | Failure probability | 0.001 | Constant time | 5 |

What each type does to the signal (from `RLFI/Fault_injection/es_inject_error_gen.m` and the routines it calls; the other reader covers the library in depth):

- Bias/Offset: `error_data = time_data + obj.fault_value` (reading − 0.2 while active).
- Package drop: `error_data = obj.fault_value` (command = 0 while active).
- Noise: `es_inject_error_noise(time_data, 150)`: `a = −150*x/100; b = +150*x/100; error_data = x + (rand(1)*(b−a)+a)`, i.e. the flow term is multiplied by a fresh uniform factor in [−0.5, 2.5] at every execution while active.
- Time delay: `error_data = obj.past_output(obj.counter − obj.delay_counter)` with a buffer of all past inputs. As I read `es_inject_error_gen_fpr_constime.m`/`…_mttr.m`: while the fault is active the output stays at the value held when the fault began (the delay counter grows by one per execution); when the fault ends the counter is decreased by one only, so afterwards the signal is passed with a **permanent lag** about as long as the fault lasted, and every further episode adds to the lag. (The mask text says "During the delay the value is zero"; the code does not do that.)

### G.2 Activation and duration model as configured in the masks

- "Failure probability" (`es_inject_error_gen_fpr_*`): at each execution while no fault is active, `randomNum = rand; if (randomNum > 1 − obj.event_value || obj.fail_trigger == 1)` → fault starts, `fail_time = simul_time`. (`fail_trigger` is never set: the lines that would set it in `wrapper.m` are commented out.)
- "Constant time": the fault ends at the first execution with `simul_time >= obj.effect_value + obj.fail_time`.
- "Mean Time To Repair" (reached only through the run-time override below): at fault start `fail_time = random(makedist('Normal','mu',obj.effect_value)) + simul_time` (normal distribution, mean = effect value, standard deviation 1), fault ends at the first execution with `simul_time > obj.fail_time`.

### G.3 How the model overrides these values at run time through the second input (`Iflag`)

`wrapper.m` treats the number arriving at the second input `f` as a command (after the injection step of the same call):

```matlab
    if (f > 0) && (f < 100)
       ff.setCriticality(f);      % FaultInjector: failureProb = 0.0001 * criticLevel; obj.event_value = failureProb;
    end
    if (f > 100)
        ff.setRecover(f);          % FaultInjector: mttr = 0.01 * recoverLevel; obj.effect_type = 'Mean Time To Repair'; obj.effect_value = mttr;
    end
```

The model builds `f` for three of the injectors with the same small circuit: `Product` (Rec constant × the injector's flag output) → `Gain` 100 → `Switch` (criterion `u2 > 0`; inputs 1 and 2 both from the Gain, input 3 = Dep constant) → `Iflag`. Hence:

- while the flag is 0: `f = Dep` (1…10) → `event_value = 0.0001 × Dep` (probability of a fault start per execution);
- while the flag is 1: `f = 100 × Rec` → for Rec ≥ 2 the effect becomes "Mean Time To Repair" with mean `0.01 × 100 × Rec = Rec` seconds, permanently for the rest of the run; for **Rec = 1**, `f = 100` satisfies neither `f < 100` nor `f > 100`, so nothing changes and the mask's "Constant time" value stays in force.

The feedback path is closed without any delay block (flag output → Product → Gain → Switch → flag input of the same injector), which formally is an algebraic loop around a MATLAB Function block; `AlgebraicLoopMsg = none` suppresses the message. **How Simulink resolves these loops, in particular how many times per 0.1 s step the injector function (and therefore `rand`) is executed: UNDETERMINED from the files.** *Corroboration from stored traces (earlier revision, same loop structure):* observed fault starts per 0.1 s step were about twice the mask probability (≈0.0021–0.0024 against `EventValue` 0.001 for the dropped command; ≈0.0080–0.0097 against 0.005 for the pump noise), which is what two executions of the function per step would give; this is an inference, not a reading.

Per injector in revision 1.729:

| Injector | What arrives at `Iflag` | Resulting behaviour |
|---|---|---|
| `ErroneousControlSignal` (4) | `Switch1`: `100 × controlRec × own flag` if > 0, else `controlDep` (`Constant17`, `Product1`, `Gain1`, `Constant14`) | start probability per execution `0.0001 × controlDep` (the mask value 0.001 applies only until the first call has set it); repair time ~ Normal(`controlRec`, 1) s once the first episode has been seen (for `controlRec = 1`: constant 5 s) |
| `FaultyWaterPump` (3) | `Switch2`: `100 × pumpRec × own flag` if > 0, else `pumpDep` (`Constant21`, `Product2`, `Gain2`, `Constant20`) | start probability `0.0001 × pumpDep` (mask 0.005 only initially); repair time ~ Normal(`pumpRec`, 1) s (for `pumpRec = 1`: constant 1 s) |
| `SignalDelayFault` (1) | `Switch`: `100 × sensorRec × flag of BiasedSignalFault` if > 0, else `sensorDep` (`Constant19`, `Product`, `Gain`, `Constant13`) — note: the flag used is that of the **other** sensor-side injector | start probability `0.0001 × sensorDep`; its effect switches to Normal(`sensorRec`, 1) s only after `BiasedSignalFault` has been active at least once (before that: constant 1 s) |
| `BiasedSignalFault` (2) | flag output of `SignalDelayFault` (0 or 1) directly | the value 1 falls in `0 < f < 100` → `setCriticality(1)` → its start probability becomes 0.0001 from the first delay fault onwards (0.0008 before); its duration stays constant 5 s; **it is not affected by any design variable except indirectly** |

Consequence for the first episode of a run of injectors 3 and 4: it starts under "Constant time" (`fail_time` = start time); as soon as `100 × Rec` arrives the type is switched to "Mean Time To Repair", whose end test `simul_time > fail_time` is then already true, so that first episode lasts only one or two executions. Later episodes follow Normal(Rec, 1).

### G.4 How injection is enabled and how `finjectors` and `FaultInjector` are involved

- Enabling: mask checkbox `FInjEnable` (`on` for all four). There is no model-level or script-level switch; the scripts in `dse/` never touch the injectors.
- Each `FIBlock` mask's initialisation code ends with two calls of the script `FIInit` (`RLFI/FIInit.m`). `FIInit` declares `global finjectors`, sets it to a new empty `containers.Map`, creates `FaultInjector(FaultType, FaultValue, FaultEvent, EventValue, FaultEffect, EffectValue)` under the key `FIBlockName` (as text), merges with the variable `finjectors` of the base workspace (`finjectors = [baseFI; finjectors]`), writes the merged map back to both the global and the base variable, calls `reset_fi` on the object and sets its enable flag from `FInjEnable`. Mask values that are not numbers are evaluated in the base workspace. The fault-type names are translated: "Time delay" → `'Network: Time delay'`, "Bias/Offset" → `'Sensor: Offset'`, "Noise" → `'Sensor: Noise'`, "Package drop" → `'Network: Package drop'`.
- At run time the MATLAB Function block calls `wrapper(data, time, num2str(FIBlockName), input_flag)`, which looks up `finjectors(name)` in the **global** map and calls `ff.finject(d, t)`; the returned flag is `ff.fail_flag`.
- Mask initialisation code runs when the diagram is updated at the start of a simulation, so the injector objects are rebuilt from the mask values for every simulation (stated from Simulink's documented behaviour; not verifiable from the files).
- `localResetFcn.m` (used only by the reinforcement-learning scripts) builds its own map with keys `'1'` (Stuck-at, value 1, probability 0.0008, constant 1), `'2'` (Offset −0.2, 0.0008, constant 5), `'5'` (Noise 150, 0.0008, constant 1), `'4'` (Package drop 0, 0.0008, constant 5). This does not match the masks (block 1 is a time delay, the noise block has name 3, probabilities differ) and is replaced by `FIInit` when the model initialises. In `init.m` the same lines are commented out.

- Library versions: the run-time override of G.3 depends on **uncommitted edits** in `/Users/tagir.fabarisov/Documents/MATLAB/RLFI` (`git status` there shows `Fault_injection/wrapper.m` and `Fault_injection/FaultInjector.m` modified, file dates 2025-06-25, against the last commit `a6352d6` of 2025-06-20). The edits add `setRecover` and the `f > 100` branch, and change the Dep branch from `if (abs(time - 0) < 1e-3) && (f > 0)` (set the probability once, at time 0) to `if (f > 0) && (f < 100)` (set it at every call). The committed library has no repair-level mechanism. `WP3_project/RLFI/` holds a copy identical to this working copy (compared file by file).

### G.5 What is recorded about activations

Nothing is recorded. The flag outputs go only to the Product blocks of G.3 and to one commented-out scope (`Scope8`). There is no To Workspace block, log or counter for fault starts, ends or types. After a run, each `FaultInjector` object still holds `fail_flag`, the last `fail_time`, the buffer `past_output` (for the delay type) and the possibly overridden `event_value`/`effect_type`/`effect_value`, but no history.

---

## H. The six design variables and other variability

### H.1 Where each design variable enters (revision 1.729)

| Variable | Constant blocks holding it | Used by | Effect |
|---|---|---|---|
| `controlDep` | `Constant14` | `Switch1` input 3 → `Iflag` of `ErroneousControlSignal`; `Reward calculation` input 1 | fault-start probability of the command drop = `0.0001 × controlDep` per execution; cost term `1.2 × (11 − controlDep)^2` |
| `pumpDep` | `Constant20`; `Constant1` | `Constant20` → `Switch2` input 3 → `Iflag` of `FaultyWaterPump`; `Constant1` → `Reward calculation` input 2 | fault-start probability of the pump-flow noise = `0.0001 × pumpDep`; cost term |
| `sensorDep` | `Constant13` | `Switch` input 3 → `Iflag` of `SignalDelayFault`; `Reward calculation` input 3 | fault-start probability of the methane-reading delay = `0.0001 × sensorDep`; cost term |
| `controlRec` | `Constant17` | `Product1` (× flag of `ErroneousControlSignal`) → `Gain1` (100) → `Switch1`; `Reward calculation` input 11 | repair time of the command drop ~ Normal(`controlRec`, 1) s (not for value 1); cost term `1.2 × (11 − controlRec)^2` |
| `pumpRec` | `Constant21`; `Constant18` | `Constant21` → `Product2` (× flag of `FaultyWaterPump`) → `Gain2` (100) → `Switch2`; `Constant18` → `Reward calculation` input 12 | repair time of the pump-flow noise ~ Normal(`pumpRec`, 1) s (not for value 1); cost term |
| `sensorRec` | `Constant19` | `Product` (× flag of `BiasedSignalFault`) → `Gain` (100) → `Switch` → `Iflag` of `SignalDelayFault`; `Reward calculation` input 13 | repair time of the methane-reading delay ~ Normal(`sensorRec`, 1) s, but only after the bias injector has been active once; cost term |

Direction of the scale: by `setCriticality` ("higher level -> "worse" component" is the comment in `FaultInjector.m`) a **higher Dep value means a higher fault probability**, and a higher Rec value means a longer repair time; the cost `1.2 × (11 − level)^2` makes high levels cheap (level 10 costs 1.2, level 1 costs 120). The metadata in `runBOBatch.m` nevertheless names the variables "dependability" and "recoverability" with range [1, 10] and attaches `x_S_dep`/`x_S_rec` to the subsystem `methane_sensor`, `x_P_*` to `pump_actuator`, `x_C_*` to `controller`.

Nothing else in the model depends on the design variables: not the plant, not the controller thresholds, not the monitor. The bias injector on the methane reading is governed by no design variable.

**Earlier revisions (1.724 and 1.726, the committed ones):** the same six inputs of the Switch/Product blocks were fed by `From` blocks with tags `controllerDep`, `pumpDepend`, `methSensorDepend`, `controllerRec`, `pumpRec`, `methSensorRec`, for which the model contained **no `Goto` block** (the matching `Goto` blocks exist only in the variants that have the reinforcement-learning agent). What Simulink feeds into such an unmatched `From` is UNDETERMINED from the files. *Corroboration from stored traces of the 2026-07-12 batch (150 traces of three search runs):* fault starts per second of pump-on time were the same for every level of `controlDep` (0.019–0.023 per s for levels 1…10) and of `pumpDep` (0.076–0.085 per s), and episode lengths were the mask constants (5.0 s for the dropped command, 1.0 s for the pump noise in 97 % of cases) for every level of `controlRec`/`pumpRec`. In that batch the design vector therefore did not reach the fault injectors; it acted only through the cost terms of the reward. Table: `out/trace_faults_runs1-3.txt` (reproduced in section L.6).

### H.2 Other structural variability

None in `mine_pump_system_GA`: no variant subsystems, no enabled or triggered subsystems, no model references, no alternative controllers, no manual switches. The only switches are the data switches listed in C. The inputs `systemOnline` and `allowRestart` of the controller are constants equal to 1.

---

## I. Observables

### I.1 Signals written by To Workspace blocks (the only data that leave a run)

All ten blocks: `SaveFormat = Timeseries`, `MaxDataPoints = inf`, `SampleTime = −1` (inherited), `Decimation = 1` *(default)*. *Corroboration from stored result files (`simout_inspection_eval001.csv`):* each series has 15001 samples (t = 0, 0.1, …, 1500); the output object also contains `tout` (15001 × 1).

| Block | Variable | Source signal | Meaning | Unit |
|---|---|---|---|---|
| `To Workspace` | `Reward` | `Reward calculation` output | running total of the reward | reward units |
| `To Workspace1`…`5` | `sp1` … `sp5` | `Properties for verification` outputs | 1 at the sample where the monitor reports a violation, else 0 (see I.3) | — |
| `To Workspace6` | `pumpOn` | controller `pumpRunning` via tag `A` (before the command fault injector) | commanded pump state | boolean |
| `To Workspace7` | `actualMethaneLevel` | `Integrator1` via tag `B` | true methane | concentration |
| `To Workspace8` | `waterLevel` | `Water In and Out` via tag `D` | true water level | level |
| `To Workspace9` | `stuckFlag` | controller `stuck` via tag `E` | controller has been in one state for more than 1000 s | 0/1 |

Not observable from outside: the methane reading seen by the controller, the command after the fault injector, the pump flow, the fault flags, the controller state.

### I.2 Scopes, outports, logged lines

- Root-level Outport/Inport blocks: none. (`ScheduleCore.xml` still lists a root input `portpumpOn` and a root output `portpumpRunning`; no such blocks exist — leftover.)
- Lines marked for signal logging: none.
- Scopes: 15; **14 are commented out** (`CurrentWaterLevel`, `FaultyMethaneSensor`, `Scope1`, `Scope2`, `Scope3`, `Scope4`, `Scope5`, `Scope6`, `Scope8`, `Scope9`, `Scope13`, `Scope14`, `Scope20`, `Scope21`). The one active scope is `ActualMethaneLevel` (inputs: `MethaneExceed`, `Integrator1`). `runBOBatch`/`runCandidateValidation` switch `OpenAtSimulationStart` off for all scopes.
- Named signals: `Q` (output of gain `cu m / s`), `pumpRunning`, `stuck`, `sp1`…`sp5`, `Reward`, `error_data`.

### I.3 Properties as implemented in the model (monitor code of D.2, evaluated every 0.1 s)

| Output | Condition coded | Time bound |
|---|---|---|
| `sp1` | `pumpOn == 1 && actualMethaneLevel > 2.0` → `sp1 = true` at that sample | none |
| `sp2` | arming: `actualMethaneLevel < 1.0 && waterLevel > 2.0` and `pumpOn == 0` and not armed → record time; disarm when `pumpOn == 1` (only tested while the condition holds); violation when armed and `simTime − triggerP2Time > 2.0`; then disarm | `reactionTimeThreshold = 2.0` s |
| `sp3` | arming: `(waterLevel < 1.0 || actualMethaneLevel > 1.0)` and `pumpOn == 1`; disarm when `pumpOn == 0` (only tested while the condition holds); violation when armed and `simTime − triggerP3Time > reactionTimeThreshold*10` | 20 s |
| `sp4` | arming: `pumpOn == 0 && waterLevel > 2.0 && actualMethaneLevel < 1.0`; disarm whenever `pumpOn == 1`; violation when armed and `simTime − triggerP4Time > 2.0` | 2.0 s |
| `sp5` | `stuckFlag == 1` | none (the 1000 s is inside the controller) |

A violation of sp2, sp3 or sp4 is reported for one sample and the timer is then re-armed if the condition still holds, so a continuing violation produces one report roughly every bound + 0.1 s. Once armed, sp2 and sp3 are not disarmed when the triggering condition itself stops holding. The input `erroneousMethaneLevel` is not used (only in a commented-out check). The monitor's methane limit for sp3 is 1.0 while the controller switches off at 2.0.

### I.4 Reward as implemented in the model (code of D.3, evaluated every 0.1 s, 15001 times per run)

Per step:
```
componentCosts    = 1.2 * ((11 - [controlDep, pumpDep, sensorDep]).^2);   totalCost    = sum
recComponentCosts = 1.2 * ((11 - [controlRec, pumpRec, sensorRec]).^2);   recTotalCost = sum
if totalCost > 100:  BudgetPenalty = min(10, 0.005 * (totalCost-100)^2)
else:                BudgetReward  = 6.0 * exp(-((100-totalCost)^2) / (2 * 5^2)) + 0.5 * min(totalCost/100, 1.0);
                     if totalCost < 70: BudgetPenalty = 1.5
(the same for recTotalCost with recBudget = 100 → RecBudgetReward, RecBudgetPenalty)
PropPenalty  = sum over i of propertyPenalties(i) = [5.0, 1.5, 4.2, 1.0, 1.8] for each sp_i == 1, at most once per 1.0 s per property (budgetCooldown)
compliance   : if all sp == 0 and at least 10 s since the last award: BudgetReward += 2.0
PumpBonus    = 10 if abs(simTime - 1499.9) < 1e-3 && pumpUsage < 10   (pumpUsage = integrator PumpingOut)
stepReward   = BudgetReward - BudgetPenalty + RecBudgetReward - RecBudgetPenalty - PropPenalty + PumpBonus + 1.0 (survivalBonus)
stepReward   = max(stepReward, -20)
totalReward  = totalReward + stepReward ;  Reward = totalReward
```
The objective used by the scripts is the last sample of `Reward` (`simOut.get('Reward').Data(end)`). Size of the terms: the two cost-fit terms and the survival bonus are added at every 0.1 s step (up to 6.5 + 6.5 + 1.0 = 14 per step, about 210,000 per run), whereas property penalties are at most 13.5 per second. *Check against a stored record:* design [7,5,1,10,7,4] gives totalCost 182.4 (penalty 10), recTotalCost 79.2 (reward ≈ 0.397), i.e. about −8.6 per step × 15001 ≈ −129,000; the stored reward of that evaluation is −129,036.49.

Defined in the code but not used: `penaltyBudgetUnder`, `penaltyRecBudgetUnder`, `minDesignThreshold`, `penaltyLazyDesign`, `imbalanceWeight`, `scaleFactor`; `lastBudgetCheckTime` is written but never read.

### I.5 What `EvaluationLogger.m` records

- Constructor: creates `<outputFolder>/traces/`, deletes any existing `<outputFolder>/evaluation_records.jsonl`; `TraceSignalNames = config.trace_signal_names`.
- `writeEvaluation(record, simOut)`: requires `record.record_id`; if trace names are configured, writes one trace file and adds `record.trace_reference`; appends `jsonencode(record)` as one line to `evaluation_records.jsonl`.
- `writeTrace`: for each configured name, `values = simOut.get(signalName)`; stores `name`, `time = values.Time(:)'`, `values = values.Data(:)'` under `trace.signals.<name>`; file `traces/<record_id>.json` (`record_id` with characters outside `[a-zA-Z0-9_\-]` replaced by `_`).
- `writeMetadata(outputFolder, metadata, fileName)`: writes `jsonencode(metadata)`.
- Trace names configured by both drivers: `{'Reward', 'sp1', 'sp2', 'sp3', 'sp4', 'sp5', 'pumpOn', 'actualMethaneLevel', 'waterLevel', 'stuckFlag'}` (all at 0.1 s, 15001 samples).
- The logger defines no derived quantity, property, threshold or objective of its own.

Record fields written by `runBOSingleSeed.makeEvaluationRecord`: `record_id = sprintf('minepump_BO_seed%02d_eval%06d', seed, evalCounter)`, `case_study = 'mine_pump'`, `experiment_id = 'iecon_bo_rerun_wp3_interface_stage1'`, `algorithm = 'BO'`, `run_id = sprintf('BO_seed%02d', seed)`, `seed`, `evaluation_index`, `iteration`, `design_vector` (order: controlDep, pumpDep, sensorDep, controlRec, pumpRec, sensorRec), `reward.total`, `evaluation_cost.simulink_evaluations = 1`, `evaluation_cost.simulation_time_seconds = 1500`, `evaluation_cost.wall_clock_time_seconds`, `algorithm_context.acquisition_function`, `evaluation_status = 'success'`, `trace_reference`.

### I.6 `createMinePumpMetadata` in `dse/runBOBatch.m` (quoted)

Design variables (all `range [1 10]`):

| index | name | symbol | subsystem | dimension |
|---|---|---|---|---|
| 1 | `controller_dependability` | `x_C_dep` | `controller` | dependability |
| 2 | `pump_dependability` | `x_P_dep` | `pump_actuator` | dependability |
| 3 | `sensor_dependability` | `x_S_dep` | `methane_sensor` | dependability |
| 4 | `controller_recoverability` | `x_C_rec` | `controller` | recoverability |
| 5 | `pump_recoverability` | `x_P_rec` | `pump_actuator` | recoverability |
| 6 | `sensor_recoverability` | `x_S_rec` | `methane_sensor` | recoverability |

Properties:

| id | name | formula | monitor output | trigger_condition | temporal_bound |
|---|---|---|---|---|---|
| `phi_1` | `methane_safety` | `G(m > mcrit -> not p)` | `sp1` | `actualMethaneLevel > methane_critical_threshold && pumpOn == true` | — |
| `phi_2` | `high_water_reactivity` | `G((h > hhigh and m < msafe) -> F_leq_tau p)` | `sp2` | `waterLevel > water_high_threshold && actualMethaneLevel < methane_safe_threshold && pumpOn == false` | `reaction_time_bound` |
| `phi_3` | `fail_safe_shutdown` | `G((h < hlow or m > msafe) -> F_leq_10tau not p)` | `sp3` | `(waterLevel < water_low_threshold || actualMethaneLevel > methane_safe_threshold) && pumpOn == true` | `fail_safe_shutdown_bound` |
| `phi_4` | `prolonged_inactivity` | `G((h > hhigh and m < msafe) -> not G_leq_tau not p)` | `sp4` | `waterLevel > water_high_threshold && actualMethaneLevel < methane_safe_threshold && pumpOn == false` | `reaction_time_bound` |
| `phi_5` | `non_stuck_execution` | `G not z` | `sp5` | `stuckFlag == true` | — |

Thresholds:

| name | value | unit |
|---|---|---|
| `methane_critical_threshold` | 2.0 | `concentration` |
| `methane_safe_threshold` | 1.0 | `concentration` |
| `water_high_threshold` | 2.0 | `level` |
| `water_low_threshold` | 1.0 | `level` |
| `reaction_time_bound` | 2.0 | `s` |
| `fail_safe_shutdown_bound` | 20.0 | `s` ("Deliberately 10x reaction_time_bound.") |

Reward text: `reward_formula = 'R(t) = R_dep(t) - P_dep(t) + R_rec(t) - P_rec(t) - P_phi(t) + R_comp(t) + R_use(t)'`. Terms listed: `total` (field `reward.total`, the only logged one); `dependability_budget_reward` (`BudgetReward`, "Gaussian fit of component cost to overallBudget (100)"); `dependability_budget_penalty` (`BudgetPenalty`); `recoverability_budget_reward` (`RecBudgetReward`, recBudget 100); `recoverability_budget_penalty` (`RecBudgetPenalty`); `temporal_property_penalty` (`PropPenalty`, "P_phi = sum_i w_i * sp_i", weights `sp1 5.0, sp2 1.5, sp3 4.2, sp4 1.0, sp5 1.8`); `sustained_compliance_reward` (`complianceReward`, "value 2.0, 10 s cooldown"); `operational_use_bonus` (`PumpBonus`, "End-of-simulation bonus (10) when total pump usage stays below the usage threshold (10)"); `survival_bonus` ("Per-step +1.0 survival bonus present in the implementation but NOT in the paper Eq. (3); reconcile.", `in_paper_eq3 = false`). `trace_signals_stage_2` = the ten names of I.5. These numbers agree with the model code (D.2, D.3).

Other constants in `runBOBatch`: `highRewardThreshold1 = 190000`, `highRewardThreshold2 = 200000` (used for counting and plotting only).

### I.7 Reinforcement-learning agent

`mine_pump_system_GA` contains **no** RL Agent block. In the sibling variants (section L) the block `RLAgent` (`rllib/RL Agent`, parameter `Agent = agentObj`) has: observation = Bus Creator of [tag `B` = true methane level, tag `D` = true water level]; reward = tag `Reward` (output of `Reward calculation`); the third input (is-done) is not connected; action (6 × 1) → MATLAB Function `unpackAction` (round and clamp each element to [1, 10]) → `Goto` tags `controllerDep`, `pumpDepend`, `methSensorDepend`, `controllerRec`, `pumpRec`, `methSensorRec`. Script side (`dse/agent_create.m`): `obsInfo = rlNumericSpec([2 1], 'LowerLimit', -5*ones(2,1), 'UpperLimit', 5*ones(2,1))` named "water and methane levels"; `actInfo = rlNumericSpec([6 1], 'LowerLimit', ones(6,1), 'UpperLimit', 10*ones(6,1))`.

---

## J. Randomness and repeatability

| # | Random source | Where | Seed handling | Same in two runs? |
|---|---|---|---|---|
| 1 | `Uniform Random Number` (SID 157), [0.01, 0.1], every 0.1 s | methane | seed 0 *(default, not stored)* | yes |
| 2 | `Uniform Random Number1` (158), [−0.1, −0.01], every 0.1 s | methane | seed 0 *(default)* | yes |
| 3 | `Uniform Random Number3` (159), [0, 1], every 1 s | methane inflow switch | seed 0 *(default)* | yes |
| 4 | `Uniform Random Number4` (165), [0, 1], every 1 s | methane decay switch | seed 0 *(default)* | yes |
| 5 | `Uniform Random Number8` (190), [0, 1], every 1 s | water intake switch | seed 0 *(default)* | yes |
| 6 | `Uniform Random Number2` (91), [−0.01, 0.02], every 1 s | water intake | **seed 1 (stored)** | yes |
| 7 | `Uniform Random Number9` (222), [−0.04, 0.02], every 1 s | pump flow noise | **seed 1 (stored)** | yes |
| 8 | `rand` in `es_inject_error_gen_fpr_constime.m` / `…_fpr_mttr.m` (one draw per execution of each injector while it has no active fault) | fault starts | MATLAB's global generator; not seeded by the model | no, unless the caller sets `rng` |
| 9 | `random(makedist('Normal','mu',effect_value))` in `…_fpr_mttr.m` | repair time | MATLAB's global generator | as 8 |
| 10 | `rand(1)` in `es_inject_error_noise.m` (each execution while the pump-noise fault is active) | pump flow | MATLAB's global generator | as 8 |
| 11 | `randi([-2,2])` in the `FIBlock` mask icon code for the "Sensor: Noise" type (10 draws each time the icon of `FaultyWaterPump` is redrawn) | none on the simulation, but it consumes numbers from the same global generator | MATLAB's global generator | — |
| 12 | `randn` in `init.m` / `localResetFcn.m` after `rng('shuffle')` | `initWaterLevel`, `initMethaneLevel` | clock-seeded, value not recorded by `init.m` | different at every call of `init.m` |
| 13 | `bayesopt` internals | choice of the next design | MATLAB's global generator, seeded by `rng(seed, 'twister')` once per search run | — |

Consequences:

- Sources 1–7 have fixed seeds, so **the plant disturbances (water inflow, pump noise, methane) are identical in every simulation**. Blocks with equal seed and equal sample time produce the same underlying sequence, so sources 3, 4, 5 switch together (methane +0.002 with water +0.001, or methane +0.005 with water −0.001), sources 1 and 2 are perfectly correlated (their sum is uniform on [−0.09, 0.09]), and sources 6 and 7 are perfectly correlated. *Corroboration from stored traces:* with the pump commanded off, the level increment at each time step is identical across 150 traces (largest across-run difference 0); the methane series are identical.
- What differs between two runs of the same configuration: only the fault process (sources 8–10) and whatever it changes downstream (methane reading, pump command, pump flow → water level → controller → monitor → reward), plus the initial levels if `init.m` was run again in between.
- Seeding in the scripts: `runBOSingleSeed` calls `rng(seed, 'twister')` **once per search run** (seed = run index), not per simulation; the generator state at the start of the k-th simulation therefore depends on all earlier simulations and on `bayesopt`'s own draws. `runCandidateValidation` calls `rng(r, 'twister')` once per repeat r, then simulates all candidates in sequence. `init.m`, `localResetFcn.m`, `agent_create.m` call `rng('shuffle')`.
- A run is repeatable only if the global generator is set immediately before `sim` and the base-workspace variables are the same; nothing in the model does this.

---

## K. How experiments are run from MATLAB

### K.1 One execution of the model

```matlab
assignin('base', 'controlDep', actionVector(1));
assignin('base', 'pumpDep',    actionVector(2));
assignin('base', 'sensorDep',  actionVector(3));
assignin('base', 'controlRec', actionVector(4));
assignin('base', 'pumpRec',    actionVector(5));
assignin('base', 'sensorRec',  actionVector(6));
simOut = sim(mdl, 'StopTime', stopTime, 'FastRestart', 'off');     % mdl = 'mine_pump_system_GA', stopTime = '1500'
reward = simOut.get('Reward').Data(end);
```

So one execution = one 1500 s simulation (15001 samples at 0.1 s) of `mine_pump_system_GA` with six integers written to the base workspace, everything else taken from the base workspace as it happens to be (`initWaterLevel`, `initMethaneLevel`, `Hs`, `Dia`, `Ln` must already exist, e.g. from `init.m`), fault injectors configured by the block masks only, MATLAB's global random generator in whatever state the caller left it. Result: the final accumulated reward plus ten time series.

### K.2 `dse/runBOSingleSeed.m` (one search run)

- Arguments and defaults: `seed = 1`, `maxEvaluations = 150`, `outputFolder = pwd`, `targetReward = Inf`, `plateauWindow = 50`, `relativePlateauTol = 0.01`, `acquisitionName = 'lower-confidence-bound'`.
- `rng(seed, 'twister')` once; `mdl = 'mine_pump_system_GA'`; `stopTime = '1500'`.
- Six `optimizableVariable(..., [1, 10], 'Type', 'integer')`.
- `bayesopt(objectiveFcn, vars, 'MaxObjectiveEvaluations', maxEvaluations, 'NumSeedPoints', min(20, maxEvaluations), 'IsObjectiveDeterministic', false, 'AcquisitionFunctionName', acquisitionName, 'OutputFcn', @boStopFunction, 'Verbose', 0, 'PlotFcn', [])`; objective = `-reward`.
- Each evaluation: one execution (K.1), **no repetition of a design**; record + trace written by `EvaluationLogger`; for the first evaluation a listing of the output variables (`simout_inspection_eval001.csv`).
- Stop inside the run: `bestReward >= targetReward`, or after more than `plateauWindow` evaluations when `abs(currentBest − previousBest) / max(1, abs(previousBest)) < relativePlateauTol` (comparing with the best `plateauWindow` evaluations earlier).
- Saves `boResults.mat` and four figures.

### K.3 `dse/runBOBatch.m` (many search runs)

- `load_system(mdl)`; all Scope blocks: `OpenAtSimulationStart = 'off'`, closed.
- Settings: `minRuns = 100; maxRuns = 150; targetRelativeCI = 0.10; maxEvaluations = 50; targetReward = Inf; plateauWindow = 25; relativePlateauTol = 0.01; acquisitionName = 'lower-confidence-bound'`.
- Output: `test_runs/BO_mine_pump_eval_records_<timestamp>/` with `metadata.json` (from `createMinePumpMetadata`), `runs/run_XX_seed_S/`, `producer_artifacts/` (log, CSV summaries, `.mat`, `provenance.json`, figures).
- Loop: run index = seed = 1, 2, …; each calls `runBOSingleSeed(seed, 50, runFolder, Inf, 25, 0.01, 'lower-confidence-bound')`. After at least 100 runs it stops when `1.96 * std(bestRewards) / sqrt(n) / abs(mean(bestRewards)) <= 0.10`; otherwise at 150 runs.
- So a batch is 100–150 search runs × up to 50 executions (the stored batch: 100 runs, stop reason `relativeCI_BestReward`).
- It does not call `init.m`, does not set initial levels or pipe variables, does not configure faults.

### K.4 `dse/runCandidateValidation.m`

- Inputs: path to `counterfactual_candidates.json`, `nRepeats` (default 3), output folder, metadata path, optional list of candidate ids.
- Collects the candidate design vectors not yet evaluated (rounded to integers, duplicates merged).
- `load_system`, scopes closed as above. For `r = 1:nRepeats`: `rng(r, 'twister')`, new `EvaluationLogger` in `runs/run_%02d_rep_%d`; for each candidate: set the six variables, one execution (K.1), record `minepump_CF_cand%02d_rep%02d`.
- Summary per candidate: observed rewards, mean, standard deviation, `prediction_error = observed_mean − predicted_reward`, `abs_error_in_sigmas`, `within_2_sigma`; written to `results/validation_results.json` and `.csv`.

### K.5 Reinforcement-learning scripts (not used with `mine_pump_system_GA`)

- `dse/agent_create.m`: model `mine_pump_system_retrain`, block `/RLAgent`; `TsPlant = 1.0; ActionHoldSteps = 30; TsAgent = 30; Tf = 1500`; DDPG agent (actor with tanh and scaling `Scale 4.5`, `Bias 5.5`); `env.ResetFcn = @(in)localResetFcn(in)`; `MaxEpisodes = 1`, `MaxStepsPerEpisode = ceil(Tf / TsAgent)` = 50, `StopTrainingValue = 200000`.
- `dse/agent_noQ.m`: model `mine_pump_system_mid`; agent sample time 1.0; `MaxEpisodes = 50`, `MaxStepsPerEpisode = 1500`, `StopTrainingValue = 3000`, critic learning rate 0.0.
- `localResetFcn.m`: `rng('shuffle')`; sets `Hs = 10`, `Dia = 2`, `Ln = 500`, `initWaterLevel = 3.3 + randn * 0.3`, `initMethaneLevel = 0.1 + randn * 0.1` on the simulation input; rebuilds the global `finjectors` (see G.4).

### K.6 Other run scripts seen but not inventoried

`WP3_project/test_runs/mine_pump_rerun_mprv_*`, `mine_pump_egls_*` (September 2026) contain further MATLAB drivers for `mine_pump_system_GA`. One of them (`rerun_mine_pump_validation.m`) declares two deviations from the scripts above: `rng(seed,'twister')` re-set before every simulation, and `initWaterLevel`/`initMethaneLevel` set explicitly per seed; another fixes `initWaterLevel = 3.3`, `initMethaneLevel = 0.1`. They are outside the list of scripts given for this inventory and were only glanced at.

---

## L. Differences between variants

Overview (all saved with R2024b; all share the same configuration set except `MinePumpTS`):

| File | Model version | Last saved (UTC) | What it is |
|---|---|---|---|
| `mine_pump_system_GA.slx` | 1.729 | 2026-09-04 | design variables from workspace constants, accumulated reward, To Workspace outputs; no agent block |
| `mine_pump_system_slide.slx` | 1.699 | 2026-10-20 | the agent-in-the-loop model regrouped into subsystems with large bold fonts |
| `mine_pump_system.slx` | 1.697 | 2025-06-25 | agent-in-the-loop model with all displays and scopes |
| `mine_pump_system_mid.slx` | 1.702 | 2026-06-07 | agent-in-the-loop model with running-mean displays of the six actions |
| `mine_pump_system_train.slx` | 1.695 | 2025-06-25 | `mine_pump_system` with displays and scopes removed |
| `mine_pump_system_retrain.slx` | 1.747 | 2026-06-10 | `mine_pump_system_train` with a different per-step reward |
| `MinePumpTS.slx` | 1.54 | 2025-05-19 | early stand-alone trial of the controller chart |

Identical in all `mine_pump_system*` variants and `mine_pump_system_GA` (checked mechanically): the controller chart (id 76), the monitor code (id 60), all plant constants and random-block parameters, the Simscape parameters, the four fault-injector masks (names 1–4, types, values, probabilities 0.0008/0.0008/0.005/0.001, durations 1/5/1/5, sample-time override 0.1), the solver settings (fixed step 0.1, stop time 1500).

### L.1 `mine_pump_system_slide.slx` versus `mine_pump_system_GA.slx`

Structure: the top level is reduced to the controller, the sensor-side and command-side injectors with their Dep/Rec circuits, the agent, and four new subsystems:

| Subsystem | Contains |
|---|---|
| `Methane Physics` (1 output) | all methane blocks of E.3 |
| `Water Inflow` (1 output) | all water-intake blocks of E.1 |
| `Water Pump` (1 output, 1 physical port) | the Simscape network, the flow path, `FaultyWaterPump` with its Dep/Rec circuit, plus displays (power, efficiency, total head) |
| `Reward Calculation` (no ports) | `Properties for verification`, `Reward calculation`, their clocks, From blocks and scopes |

Added relative to GA: `RLAgent` (`rllib/RL Agent`, `Agent = agentObj`), `Bus Creator`, MATLAB Function `unpackAction` (code in L.5), `Goto`/`From` pairs for the six action elements, pump-performance displays (`1-D Lookup Table` of the power table, `Divide`, `Divide1`, `Pa to bar` gain 0.000102, displays `Power (W)`, `Efficiency`, `Total Head`, `cu m/s`), a second `PS-Simulink Converter` on the pressure sensor output, a commented-out constant `InitialMethaneLevel = 0.017`, two extra scopes. Removed relative to GA: the eight workspace-variable constants (`Constant1`, `13`, `14`, `17`, `18`, `19`, `20`, `21`), `Constant12`, the ten To Workspace blocks, `Round` (the schedule switch is driven by `Clock1` directly), two scopes (`FaultyMethaneSensor`, `Scope13`). Parameter changes: none in the plant; scopes are not commented out; `Clock1` has `DisplayTime = on`; block/annotation/line default fonts set to Aptos 18/18/16 bold. The reward function is the older per-step one (L.5, same as `mine_pump_system`), not the accumulated one.

No `Goto` in this file stores a tag visibility, so all tags have local visibility *(default)*; several `From` blocks now sit in a different subsystem from their `Goto` (for example tag `B` is defined inside `Methane Physics` and read at the top level; tag `pumpRec` is defined at the top level and read inside `Water Pump`). By Simulink's scoping rule for local tags these pairs would not resolve, so as saved this variant appears to be an arrangement for figures rather than a runnable model (inference from the file; not tested).

Mechanical comparison by block name:

```
Blocks (matched by name, ignoring which subsystem they sit in) present only in mine_pump_system_GA:
  - / | Constant1 | {'BlockType': 'Constant', 'Value': 'pumpDep'}
  - / | Constant12 | {'BlockType': 'Constant', 'Value': '2'}
  - / | Constant13 | {'BlockType': 'Constant', 'Value': 'sensorDep'}
  - / | Constant14 | {'BlockType': 'Constant', 'Value': 'controlDep'}
  - / | Constant17 | {'BlockType': 'Constant', 'Value': 'controlRec'}
  - / | Constant18 | {'BlockType': 'Constant', 'Value': 'pumpRec'}
  - / | Constant19 | {'BlockType': 'Constant', 'Value': 'sensorRec'}
  - / | Constant20 | {'BlockType': 'Constant', 'Value': 'pumpDep'}
  - / | Constant21 | {'BlockType': 'Constant', 'Value': 'pumpRec'}
  - / | FaultyMethaneSensor | {'BlockType': 'Scope', 'Commented': 'on', 'Scope.DataLoggingVariableName': 'ScopeData5', 'Scope.LineNames': "'Integrator1','Constant12','BiasedSignalFault/error_data'", 'NumInputPorts': '3'}
  - / | Round | {'BlockType': 'Rounding', 'Operator': 'round'}
  - / | Scope13 | {'BlockType': 'Scope', 'Commented': 'on', 'Scope.DataLoggingVariableName': 'ScopeData3', 'Scope.LineNames': "'Integrator1','Data Type Conversion'", 'NumInputPorts': '2'}
  - / | To Workspace | {'BlockType': 'ToWorkspace', 'VariableName': 'Reward', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace1 | {'BlockType': 'ToWorkspace', 'VariableName': 'sp1', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace2 | {'BlockType': 'ToWorkspace', 'VariableName': 'sp2', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace3 | {'BlockType': 'ToWorkspace', 'VariableName': 'sp3', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace4 | {'BlockType': 'ToWorkspace', 'VariableName': 'sp4', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace5 | {'BlockType': 'ToWorkspace', 'VariableName': 'sp5', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace6 | {'BlockType': 'ToWorkspace', 'VariableName': 'pumpOn', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace7 | {'BlockType': 'ToWorkspace', 'VariableName': 'actualMethaneLevel', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace8 | {'BlockType': 'ToWorkspace', 'VariableName': 'waterLevel', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace9 | {'BlockType': 'ToWorkspace', 'VariableName': 'stuckFlag', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}

Blocks present only in mine_pump_system_slide:
  + /Water Pump | 1-D Lookup Table | {'BlockType': 'Lookup_n-D', 'InputPortMap': 'u0', 'NumberOfTableDimensions': '1', 'BreakpointsForDimension1': '[ 0.002, 0.004, 0.006, 0.008, 0.01, 0.012, 0.014, 0.016, 0.018, 0.02, 0.022, 0.024, 0.026\n]', 'Table': '[2256, 3335, 3926, 4225, 4608, 4941, 5215, 5473, 5721, 6079, 6235, 6463,6800]', 'InternalRulePriority': 'Speed', 'RndMeth': 'Simplest'}
  + / | Bus Creator | {'BlockType': 'BusCreator', 'Inputs': '2', 'DisplayOption': 'bar', 'InheritFromInputs': 'on'}
  + /Water Pump | Conn1 | {'BlockType': 'PMIOPort', 'Side': 'Right'}
  + /Water Pump | Divide | {'BlockType': 'Product', 'Inputs': '**'}
  + /Water Pump | Divide1 | {'BlockType': 'Product', 'Inputs': '*/'}
  + /Water Pump | Efficiency | {'BlockType': 'Display', 'Decimation': '1'}
  + / | From10 | {'BlockType': 'From', 'GotoTag': 'methSensorDepend'}
  + / | From11 | {'BlockType': 'From', 'GotoTag': 'Reward'}
  + /Reward Calculation | From13 | {'BlockType': 'From', 'GotoTag': 'controllerDep'}
  + /Reward Calculation | From14 | {'BlockType': 'From', 'GotoTag': 'pumpDepend'}
  + /Reward Calculation | From15 | {'BlockType': 'From', 'GotoTag': 'methSensorRec'}
  + / | From16 | {'BlockType': 'From', 'GotoTag': 'methSensorRec'}
  + /Reward Calculation | From17 | {'BlockType': 'From', 'GotoTag': 'pumpRec'}
  + /Reward Calculation | From18 | {'BlockType': 'From', 'GotoTag': 'controllerRec'}
  + / | From19 | {'BlockType': 'From', 'GotoTag': 'controllerRec'}
  + /Water Pump | From20 | {'BlockType': 'From', 'GotoTag': 'pumpRec'}
  + / | From5 | {'BlockType': 'From', 'GotoTag': 'B'}
  + / | From6 | {'BlockType': 'From', 'GotoTag': 'D'}
  + /Reward Calculation | From7 | {'BlockType': 'From', 'GotoTag': 'methSensorDepend'}
  + / | From8 | {'BlockType': 'From', 'GotoTag': 'controllerDep'}
  + /Water Pump | From9 | {'BlockType': 'From', 'GotoTag': 'pumpDepend'}
  + / | Goto14 | {'BlockType': 'Goto', 'GotoTag': 'controllerRec'}
  + / | Goto15 | {'BlockType': 'Goto', 'GotoTag': 'pumpRec'}
  + / | Goto16 | {'BlockType': 'Goto', 'GotoTag': 'methSensorRec'}
  + / | Goto5 | {'BlockType': 'Goto', 'GotoTag': 'controllerDep'}
  + / | Goto6 | {'BlockType': 'Goto', 'GotoTag': 'pumpDepend'}
  + / | Goto7 | {'BlockType': 'Goto', 'GotoTag': 'methSensorDepend'}
  + /Methane Physics | InitialMethaneLevel | {'BlockType': 'Constant', 'Commented': 'on', 'Value': '0.017'}
  + / | MATLAB Function | {'BlockType': 'SubSystem', 'ErrorFcn': 'Stateflow.Translate.translate', 'PermitHierarchicalResolution': 'ExplicitOnly', 'TreatAsAtomicUnit': 'on', 'SFBlockType': 'MATLAB Function'}
  + / | Methane Physics | {'BlockType': 'SubSystem'}
  + /Methane Physics | Out1 | {'BlockType': 'Outport'}
  + /Water Inflow | Out1 | {'BlockType': 'Outport'}
  + /Water Pump | Out1 | {'BlockType': 'Outport'}
  + /Water Pump | PS-Simulink Converter | {'BlockType': 'Reference', 'SourceBlock': 'nesl_utility/PS-Simulink\nConverter', 'SourceType': 'PS-Simulink\nConverter', 'I.PhysicalDomain': 'network_engine_domain', 'I.SubClassName': 'ps_output', 'I.LeftPortType': 'input', 'I.RightPortType': 'output', 'I.PseudoPeriodic': 'off', 'I.Frequencies': '[]', 'I.VectorFormat': 'inherit', 'I.Unit': 'inherit', 'I.AffineConversion': 'off'}
  + /Water Pump | Pa to bar | {'BlockType': 'Gain', 'Gain': '0.000102'}
  + /Water Pump | Power (W) | {'BlockType': 'Display', 'Decimation': '1'}
  + / | RLAgent | {'BlockType': 'Reference', 'SourceBlock': 'rllib/RL Agent', 'SourceType': 'RL Agent', 'I.Agent': 'agentObj', 'I.ExternalActionAsInput': 'off', 'I.ProvideLastAction': 'off', 'I.ProvideCumRwd': 'off', 'I.TreatAsDirectFeedthrough': 'on', 'I.UseStrictObservationDataTypes': 'off'}
  + / | Reward Calculation | {'BlockType': 'SubSystem'}
  + /Water Inflow | Scope18 | {'BlockType': 'Scope', 'Scope.DataLoggingVariableName': 'ScopeData2', 'Scope.LineNames': "'InitWaterLevel'", 'NumInputPorts': '1'}
  + /Water Pump | Scope7 | {'BlockType': 'Scope', 'Scope.DataLoggingVariableName': 'ScopeData2', 'Scope.LineNames': "'FaultyWaterPump/2'", 'NumInputPorts': '1'}
  + /Water Pump | Total Head | {'BlockType': 'Display', 'Decimation': '1'}
  + / | Water Inflow | {'BlockType': 'SubSystem'}
  + / | Water Pump | {'BlockType': 'SubSystem'}
  + /MATLAB Function | action | {'BlockType': 'Inport'}
  + /Water Pump | cu m/s | {'BlockType': 'Display', 'Decimation': '1'}

Blocks with the same name: moved to another subsystem and/or changed parameters:
  * ActualMethaneLevel : GA in / -> slide in /Methane Physics
  * Centrifugal Pump : GA in / -> slide in /Water Pump
  * Clock1 : GA in / -> slide in /Methane Physics
       DisplayTime: GA='(default)' | slide='on'
  * Clock2 : GA in / -> slide in /Water Inflow
  * Clock3 : GA in / -> slide in /Reward Calculation
  * Clock4 : GA in / -> slide in /Reward Calculation
  * Clock5 : GA in / -> slide in /Methane Physics
  * Constant : GA in / -> slide in /Water Pump
  * Constant10 : GA in / -> slide in /Water Inflow
  * Constant15 : GA in / -> slide in /Methane Physics
  * Constant16 : GA in / -> slide in /Methane Physics
  * Constant3 : GA in / -> slide in /Methane Physics
  * Constant4 : GA in / -> slide in /Methane Physics
  * Constant5 : GA in / -> slide in /Methane Physics
  * Constant6 : GA in / -> slide in /Methane Physics
  * Constant7 : GA in / -> slide in /Methane Physics
  * Constant8 : GA in / -> slide in /Methane Physics
  * Constant9 : GA in / -> slide in /Water Inflow
  * CurrentWaterLevel : GA in / -> slide in /
       Commented: GA='on' | slide='(default)'
  * FaultyWaterPump : GA in / -> slide in /Water Pump
  * From : GA in / -> slide in /Reward Calculation
  * From1 : GA in / -> slide in /Reward Calculation
  * From12 : GA in / -> slide in /Reward Calculation
  * From2 : GA in / -> slide in /Reward Calculation
  * From3 : GA in / -> slide in /Reward Calculation
  * From4 : GA in / -> slide in /Reward Calculation
  * Gain2 : GA in / -> slide in /Water Pump
  * Goto1 : GA in / -> slide in /Methane Physics
  * Goto8 : GA in / -> slide in /Reward Calculation
  * Hydraulic Flow Rate Sensor : GA in / -> slide in /Water Pump
  * Hydraulic Fluid : GA in / -> slide in /Water Pump
  * Hydraulic Pressure Sensor : GA in / -> slide in /Water Pump
  * Hydraulic Reference : GA in / -> slide in /Water Pump
  * Ideal Angular Velocity Source : GA in / -> slide in /Water Pump
  * InitMethLevel : GA in / -> slide in /Methane Physics
  * InitWaterLevel : GA in / -> slide in /Water Inflow
  * Integrator1 : GA in / -> slide in /Methane Physics
  * Mechanical Rotational Reference : GA in / -> slide in /Water Pump
  * MethaneDecayRate : GA in / -> slide in /Methane Physics
  * MethaneExceed : GA in / -> slide in /Methane Physics
  * MethaneInflowRate : GA in / -> slide in /Methane Physics
  * Multiport Switch : GA in / -> slide in /Methane Physics
  * PS-Simulink Converter1 : GA in / -> slide in /Water Pump
  * Product2 : GA in / -> slide in /Water Pump
  * Properties for verification : GA in / -> slide in /Reward Calculation
  * Rate Transition : GA in / -> slide in /Water Pump
  * Resistive Pipe LP : GA in / -> slide in /Water Pump
  * Reward : GA in /Reward calculation -> slide in /Reward Calculation/Reward calculation
  * Reward calculation : GA in / -> slide in /Reward Calculation
  * Scope1 : GA in / -> slide in /Reward Calculation
       Commented: GA='on' | slide='(default)'
  * Scope14 : GA in / -> slide in /
       Commented: GA='on' | slide='(default)'
  * Scope2 : GA in / -> slide in /Reward Calculation
       Commented: GA='on' | slide='(default)'
  * Scope20 : GA in / -> slide in /
       Commented: GA='on' | slide='(default)'
  * Scope21 : GA in / -> slide in /
       Commented: GA='on' | slide='(default)'
  * Scope3 : GA in / -> slide in /Reward Calculation
       Commented: GA='on' | slide='(default)'
  * Scope4 : GA in / -> slide in /Reward Calculation
       Commented: GA='on' | slide='(default)'
  * Scope5 : GA in / -> slide in /Reward Calculation
       Commented: GA='on' | slide='(default)'
  * Scope6 : GA in / -> slide in /
       Commented: GA='on' | slide='(default)'
  * Scope8 : GA in / -> slide in /
       Commented: GA='on' | slide='(default)'
  * Scope9 : GA in / -> slide in /Reward Calculation
       Commented: GA='on' | slide='(default)'
  * Simulink-PS Converter : GA in / -> slide in /Water Pump
  * Solver Configuration : GA in / -> slide in /Water Pump
  * Sum : GA in / -> slide in /Methane Physics
  * Sum1 : GA in / -> slide in /Methane Physics
  * Sum2 : GA in / -> slide in /Water Inflow
  * Sum3 : GA in / -> slide in /Water Pump
  * Sum4 : GA in / -> slide in /Methane Physics
  * Switch2 : GA in / -> slide in /Water Pump
  * Uniform Random Number : GA in / -> slide in /Methane Physics
  * Uniform Random Number1 : GA in / -> slide in /Methane Physics
  * Uniform Random Number2 : GA in / -> slide in /Water Inflow
  * Uniform Random Number3 : GA in / -> slide in /Methane Physics
  * Uniform Random Number4 : GA in / -> slide in /Methane Physics
  * Uniform Random Number8 : GA in / -> slide in /Water Inflow
  * Uniform Random Number9 : GA in / -> slide in /Water Pump
  * WaterIntake : GA in / -> slide in /Water Inflow
  * WaterIntakeRate : GA in / -> slide in /Water Inflow
  * actualMethaneLevel : GA in /Properties for verification -> slide in /Reward Calculation/Properties for verification
  * cu m / s : GA in / -> slide in /Water Pump
  * erroneousMethaneLevel : GA in /Properties for verification -> slide in /Reward Calculation/Properties for verification
  * md_rate1 : GA in / -> slide in /Methane Physics
  * md_rate2 : GA in / -> slide in /Methane Physics
  * mi_rate1 : GA in / -> slide in /Methane Physics
  * mi_rate2 : GA in / -> slide in /Methane Physics
  * mi_rate3 : GA in / -> slide in /Water Inflow
  * mi_rate4 : GA in / -> slide in /Water Inflow
  * pumpOn : GA in /Properties for verification -> slide in /Reward Calculation/Properties for verification
  * pumpUsage : GA in /Reward calculation -> slide in /Reward Calculation/Reward calculation
  * stuckFlag : GA in /Properties for verification -> slide in /Reward Calculation/Properties for verification
```

### L.2 `mine_pump_system.slx` versus `mine_pump_system_GA.slx`

Same flat layout as GA. It is the agent-in-the-loop version: design variables come from the `RLAgent` action through `unpackAction` and `Goto`/`From` tags (the three constants `Constant1 = 6`, `Constant13 = 7`, `Constant14 = 5` with their `Goto10/11/12` are commented out); no To Workspace blocks; per-step (not accumulated) reward with different shaping (L.5); pump-performance displays present; scopes active; two commented-out dashboard gauges. Mechanical comparison (lines cut at 420 characters):

```
### mine_pump_system  versus  mine_pump_system_GA

Blocks only in mine_pump_system_GA (16):
  - / | Constant17 | {'BlockType': 'Constant', 'Value': 'controlRec'}
  - / | Constant18 | {'BlockType': 'Constant', 'Value': 'pumpRec'}
  - / | Constant19 | {'BlockType': 'Constant', 'Value': 'sensorRec'}
  - / | Constant20 | {'BlockType': 'Constant', 'Value': 'pumpDep'}
  - / | Constant21 | {'BlockType': 'Constant', 'Value': 'pumpRec'}
  - / | Round | {'BlockType': 'Rounding', 'Operator': 'round'}
  - / | To Workspace | {'BlockType': 'ToWorkspace', 'VariableName': 'Reward', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace1 | {'BlockType': 'ToWorkspace', 'VariableName': 'sp1', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace2 | {'BlockType': 'ToWorkspace', 'VariableName': 'sp2', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace3 | {'BlockType': 'ToWorkspace', 'VariableName': 'sp3', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace4 | {'BlockType': 'ToWorkspace', 'VariableName': 'sp4', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace5 | {'BlockType': 'ToWorkspace', 'VariableName': 'sp5', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace6 | {'BlockType': 'ToWorkspace', 'VariableName': 'pumpOn', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace7 | {'BlockType': 'ToWorkspace', 'VariableName': 'actualMethaneLevel', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace8 | {'BlockType': 'ToWorkspace', 'VariableName': 'waterLevel', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}
  - / | To Workspace9 | {'BlockType': 'ToWorkspace', 'VariableName': 'stuckFlag', 'MaxDataPoints': 'inf', 'SaveFormat': 'Timeseries', 'FixptAsFi': 'on', 'SampleTime': '-1'}

Blocks only in mine_pump_system (59):
  + / | 1-D Lookup Table | {'BlockType': 'Lookup_n-D', 'InputPortMap': 'u0', 'NumberOfTableDimensions': '1', 'BreakpointsForDimension1': '[ 0.002, 0.004, 0.006, 0.008, 0.01, 0.012, 0.014, 0.016, 0.018, 0.02, 0.022, 0.024, 0.026\n]', 'Table': '[2256, 3335, 3926, 4225, 4608, 4941, 5215, 5473, 5721, 6079, 6235, 6463,6800]', 'InternalRulePriority': 'Speed', 'RndMeth': 'Simplest'}
  + / | Bus Creator | {'BlockType': 'BusCreator', 'Inputs': '2', 'DisplayOption': 'bar', 'InheritFromInputs': 'on'}
  + / | Divide | {'BlockType': 'Product', 'Inputs': '**'}
  + / | Divide1 | {'BlockType': 'Product', 'Inputs': '*/'}
  + / | Efficiency | {'BlockType': 'Display', 'Decimation': '1'}
  + / | From10 | {'BlockType': 'From', 'GotoTag': 'methSensorDepend'}
  + / | From11 | {'BlockType': 'From', 'GotoTag': 'Reward'}
  + / | From13 | {'BlockType': 'From', 'GotoTag': 'controllerDep'}
  + / | From14 | {'BlockType': 'From', 'GotoTag': 'pumpDepend'}
  + / | From15 | {'BlockType': 'From', 'GotoTag': 'methSensorRec'}
  + / | From16 | {'BlockType': 'From', 'GotoTag': 'methSensorRec'}
  + / | From17 | {'BlockType': 'From', 'GotoTag': 'pumpRec'}
  + / | From18 | {'BlockType': 'From', 'GotoTag': 'controllerRec'}
  + / | From19 | {'BlockType': 'From', 'GotoTag': 'controllerRec'}
  + / | From20 | {'BlockType': 'From', 'GotoTag': 'pumpRec'}
  + / | From5 | {'BlockType': 'From', 'GotoTag': 'B'}
  + / | From6 | {'BlockType': 'From', 'GotoTag': 'D'}
  + / | From7 | {'BlockType': 'From', 'GotoTag': 'methSensorDepend'}
  + / | From8 | {'BlockType': 'From', 'GotoTag': 'controllerDep'}
  + / | From9 | {'BlockType': 'From', 'GotoTag': 'pumpDepend'}
  + / | Goto10 | {'BlockType': 'Goto', 'Commented': 'on', 'GotoTag': 'controllerDep'}
  + / | Goto11 | {'BlockType': 'Goto', 'Commented': 'on', 'GotoTag': 'pumpDepend'}
  + / | Goto12 | {'BlockType': 'Goto', 'Commented': 'on', 'GotoTag': 'methSensorDepend'}
  + / | Goto14 | {'BlockType': 'Goto', 'GotoTag': 'controllerRec'}
  + / | Goto15 | {'BlockType': 'Goto', 'GotoTag': 'pumpRec'}
  + / | Goto16 | {'BlockType': 'Goto', 'GotoTag': 'methSensorRec'}
  + / | Goto5 | {'BlockType': 'Goto', 'GotoTag': 'controllerDep'}
  + / | Goto6 | {'BlockType': 'Goto', 'GotoTag': 'pumpDepend'}
  + / | Goto7 | {'BlockType': 'Goto', 'GotoTag': 'methSensorDepend'}
  + / | InitialMethaneLevel | {'BlockType': 'Constant', 'Commented': 'on', 'Value': '0.017'}
  + / | MATLAB Function | {'BlockType': 'SubSystem', 'ErrorFcn': 'Stateflow.Translate.translate', 'PermitHierarchicalResolution': 'ExplicitOnly', 'TreatAsAtomicUnit': 'on', 'SFBlockType': 'MATLAB Function'}
  + / | PS-Simulink Converter | {'BlockType': 'Reference', 'SourceBlock': 'nesl_utility/PS-Simulink\nConverter', 'SourceType': 'PS-Simulink\nConverter', 'I.PhysicalDomain': 'network_engine_domain', 'I.SubClassName': 'ps_output', 'I.LeftPortType': 'input', 'I.RightPortType': 'output', 'I.PseudoPeriodic': 'off', 'I.Frequencies': '[]', 'I.VectorFormat': 'inherit', 'I.Unit': 'inherit', 'I.AffineConversion': 'off'}
  + / | Pa to bar | {'BlockType': 'Gain', 'Gain': '0.000102'}
  + / | Power (W) | {'BlockType': 'Display', 'Decimation': '1'}
  + / | RLAgent | {'BlockType': 'Reference', 'SourceBlock': 'rllib/RL Agent', 'SourceType': 'RL Agent', 'I.Agent': 'agentObj', 'I.ExternalActionAsInput': 'off', 'I.ProvideLastAction': 'off', 'I.ProvideCumRwd': 'off', 'I.TreatAsDirectFeedthrough': 'on', 'I.UseStrictObservationDataTypes': 'off'}
  + / | Scope | {'BlockType': 'Scope', 'Scope.DataLoggingVariableName': 'ScopeData1', 'Scope.LineNames': "'<Reward>'", 'NumInputPorts': '1'}
  + / | Scope10 | {'BlockType': 'Scope', 'Scope.DataLoggingVariableName': 'ScopeData5', 'Scope.LineNames': "'RLAgent:1','RLAgent:2','RLAgent:3','RLAgent:4','RLAgent:5','RLAgent:6'", 'NumInputPorts': '1'}
  + / | Scope11 | {'BlockType': 'Scope', 'Scope.DataLoggingVariableName': 'ScopeData1', 'Scope.LineNames': "'MATLAB Function/pumpDep'", 'NumInputPorts': '1'}
  + / | Scope12 | {'BlockType': 'Scope', 'Scope.DataLoggingVariableName': 'ScopeData1', 'Scope.LineNames': "'MATLAB Function/controlDep'", 'NumInputPorts': '1'}
  + / | Scope15 | {'BlockType': 'Scope', 'Scope.DataLoggingVariableName': 'ScopeData2', 'Scope.LineNames': "'MATLAB Function/sensorDep'", 'NumInputPorts': '1'}
  + / | Scope16 | {'BlockType': 'Scope', 'Scope.DataLoggingVariableName': 'ScopeData3', 'Scope.LineNames': "'MATLAB Function/controlRec'", 'NumInputPorts': '1'}
  + / | Scope17 | {'BlockType': 'Scope', 'Scope.DataLoggingVariableName': 'ScopeData4', 'Scope.LineNames': "'MATLAB Function/pumpRec'", 'NumInputPorts': '1'}
  + / | Scope18 | {'BlockType': 'Scope', 'Scope.DataLoggingVariableName': 'ScopeData2', 'Scope.LineNames': "'InitWaterLevel'", 'NumInputPorts': '1'}
  + / | Scope19 | {'BlockType': 'Scope', 'Scope.DataLoggingVariableName': 'ScopeData5', 'Scope.LineNames': "'MATLAB Function/sensorRec'", 'NumInputPorts': '1'}
  + / | Scope7 | {'BlockType': 'Scope', 'Scope.DataLoggingVariableName': 'ScopeData2', 'Scope.LineNames': "'FaultyWaterPump/2'", 'NumInputPorts': '1'}
  + / | Total Head | {'BlockType': 'Display', 'Decimation': '1'}
  + / | Vertical Gauge | {'BlockType': 'CustomWebBlock', 'Commented': 'on', 'LabelPosition': 'Hide', 'BindingPersistence': 'Ref=bdmxdata:BindingPersistence_132', 'ShowInitialText': 'on', 'CustomBackgroundColor': '{"color":[0,0,0],"show":true}'}
  + / | Vertical Gauge1 | {'BlockType': 'CustomWebBlock', 'Commented': 'on', 'LabelPosition': 'Hide', 'BindingPersistence': 'Ref=bdmxdata:BindingPersistence_133', 'ShowInitialText': 'on', 'CustomBackgroundColor': '{"color":[0,0,0],"show":true}'}
  + / | cu m/s | {'BlockType': 'Display', 'Decimation': '1'}
  + /MATLAB Function |  Demux  | {'BlockType': 'Demux', 'Outputs': '1'}
  + /MATLAB Function |  SFunction  | {'BlockType': 'S-Function', 'Tag': 'Stateflow S-Function 4', 'FunctionName': 'sf_sfun', 'SFunctionDeploymentMode': 'off', 'EnableBusSupport': 'on', 'SFcnIsStateOwnerBlock': 'off'}
  + /MATLAB Function |  Terminator  | {'BlockType': 'Terminator'}
  + /MATLAB Function | action | {'BlockType': 'Inport'}
  + /MATLAB Function | controlDep | {'BlockType': 'Outport'}
  + /MATLAB Function | controlRec | {'BlockType': 'Outport', 'Port': '4'}
  + /MATLAB Function | pumpDep | {'BlockType': 'Outport', 'Port': '2'}
  + /MATLAB Function | pumpRec | {'BlockType': 'Outport', 'Port': '5'}
  + /MATLAB Function | sensorDep | {'BlockType': 'Outport', 'Port': '3'}
  + /MATLAB Function | sensorRec | {'BlockType': 'Outport', 'Port': '6'}

Blocks in both with different parameters:
  * / | Clock1
      DisplayTime: mine_pump_system_GA = '(not stored = default)'   |   mine_pump_system = 'on'
  * / | Constant1
      Commented: mine_pump_system_GA = '(not stored = default)'   |   mine_pump_system = 'on'
      Value: mine_pump_system_GA = 'pumpDep'   |   mine_pump_system = '6'
  * / | Constant13
      Commented: mine_pump_system_GA = '(not stored = default)'   |   mine_pump_system = 'on'
      Value: mine_pump_system_GA = 'sensorDep'   |   mine_pump_system = '7'
  * / | Constant14
      Commented: mine_pump_system_GA = '(not stored = default)'   |   mine_pump_system = 'on'
      Value: mine_pump_system_GA = 'controlDep'   |   mine_pump_system = '5'
  * / | CurrentWaterLevel
      Commented: mine_pump_system_GA = 'on'   |   mine_pump_system = '(not stored = default)'
  * / | FaultyMethaneSensor
      Commented: mine_pump_system_GA = 'on'   |   mine_pump_system = '(not stored = default)'
  * / | Scope1
      Commented: mine_pump_system_GA = 'on'   |   mine_pump_system = '(not stored = default)'
  * / | Scope13
      Commented: mine_pump_system_GA = 'on'   |   mine_pump_system = '(not stored = default)'
  * / | Scope14
      Commented: mine_pump_system_GA = 'on'   |   mine_pump_system = '(not stored = default)'
  * / | Scope2
      Commented: mine_pump_system_GA = 'on'   |   mine_pump_system = '(not stored = default)'
  * / | Scope20
      Commented: mine_pump_system_GA = 'on'   |   mine_pump_system = '(not stored = default)'
  * / | Scope21
      Commented: mine_pump_system_GA = 'on'   |   mine_pump_system = '(not stored = default)'
  * / | Scope3
      Commented: mine_pump_system_GA = 'on'   |   mine_pump_system = '(not stored = default)'
  * / | Scope4
      Commented: mine_pump_system_GA = 'on'   |   mine_pump_system = '(not stored = default)'
  * / | Scope5
      Commented: mine_pump_system_GA = 'on'   |   mine_pump_system = '(not stored = default)'
  * / | Scope6
      Commented: mine_pump_system_GA = 'on'   |   mine_pump_system = '(not stored = default)'
  * / | Scope8
      Commented: mine_pump_system_GA = 'on'   |   mine_pump_system = '(not stored = default)'
  * / | Scope9
      Commented: mine_pump_system_GA = 'on'   |   mine_pump_system = '(not stored = default)'

Connections only in mine_pump_system_GA (27):
  - [/] Clock1:out1 -> Round:in1 
  - [/] Constant13:out1 -> Reward calculation:in3 
  - [/] Constant13:out1 -> Switch:in3 
  - [/] Constant14:out1 -> Reward calculation:in1 
  - [/] Constant14:out1 -> Switch1:in3 
  - [/] Constant17:out1 -> Product1:in1 
  - [/] Constant17:out1 -> Reward calculation:in11 
  - [/] Constant18:out1 -> Reward calculation:in12 
  - [/] Constant19:out1 -> Product:in1 
  - [/] Constant19:out1 -> Reward calculation:in13 
  - [/] Constant1:out1 -> Reward calculation:in2 
  - [/] Constant20:out1 -> Switch2:in3 
  - [/] Constant21:out1 -> Product2:in1 
  - [/] From1:out1 -> To Workspace7:in1 
  - [/] From3:out1 -> To Workspace8:in1 
  - [/] From4:out1 -> To Workspace9:in1 
  - [/] From:out1 -> To Workspace6:in1 
  - [/] PHYSICAL NODE -> Hydraulic Flow Rate Sensor:lconn1 -- Resistive Pipe LP:rconn1 -- Hydraulic Pressure Sensor:rconn1 
  - [/] PHYSICAL NODE -> Hydraulic Fluid:rconn1 -- Hydraulic Reference:lconn1 -- Hydraulic Flow Rate Sensor:rconn2 -- Centrifugal Pump:rconn2 -- Solver Configuration:rconn1 
  - [/] PHYSICAL NODE -> Hydraulic Pressure Sensor:rconn2 -- (open end, nothing attached) 
  - [/] Properties for verification:out1 -> To Workspace1:in1 
  - [/] Properties for verification:out2 -> To Workspace2:in1 
  - [/] Properties for verification:out3 -> To Workspace3:in1 
  - [/] Properties for verification:out4 -> To Workspace4:in1 
  - [/] Properties for verification:out5 -> To Workspace5:in1 
  - [/] Reward calculation:out1 -> To Workspace:in1 
  - [/] Round:out1 -> Multiport Switch:in1 

Connections only in mine_pump_system (59):
  + [/] 1-D Lookup Table:out1 -> Divide1:in2 w
  + [/] 1-D Lookup Table:out1 -> Power (W):in1 w
  + [/] Bus Creator:out1 -> RLAgent:in1 
  + [/] Clock1:out1 -> Multiport Switch:in1 
  + [/] Constant13:out1 -> Goto11:in1 
  + [/] Constant14:out1 -> Goto12:in1 
  + [/] Constant1:out1 -> Goto10:in1 
  + [/] Divide1:out1 -> Efficiency:in1 
  + [/] Divide:out1 -> Divide1:in1 
  + [/] FaultyWaterPump:out1 -> cu m/s:in1 
  + [/] FaultyWaterPump:out2 -> Scope7:in1 
  + [/] From10:out1 -> Switch:in3 
  + [/] From11:out1 -> RLAgent:in2 
  + [/] From11:out1 -> Scope:in1 
  + [/] From13:out1 -> Reward calculation:in1 
  + [/] From14:out1 -> Reward calculation:in2 
  + [/] From15:out1 -> Reward calculation:in13 
  + [/] From16:out1 -> Product:in1 
  + [/] From17:out1 -> Reward calculation:in12 
  + [/] From18:out1 -> Reward calculation:in11 
  + [/] From19:out1 -> Product1:in1 
  + [/] From20:out1 -> Product2:in1 
  + [/] From5:out1 -> Bus Creator:in1 
  + [/] From6:out1 -> Bus Creator:in2 
  + [/] From7:out1 -> Reward calculation:in3 
  + [/] From8:out1 -> Switch1:in3 
  + [/] From9:out1 -> Switch2:in3 
  + [/] InitWaterLevel:out1 -> Scope18:in1 
  + [/] MATLAB Function:out1 -> Goto5:in1 
  + [/] MATLAB Function:out1 -> Scope12:in1 
  + [/] MATLAB Function:out2 -> Goto6:in1 
  + [/] MATLAB Function:out2 -> Scope11:in1 
  + [/] MATLAB Function:out3 -> Goto7:in1 
  + [/] MATLAB Function:out3 -> Scope15:in1 
  + [/] MATLAB Function:out4 -> Goto14:in1 
  + [/] MATLAB Function:out4 -> Scope16:in1 
  + [/] MATLAB Function:out5 -> Goto15:in1 
  + [/] MATLAB Function:out5 -> Scope17:in1 
  + [/] MATLAB Function:out6 -> Goto16:in1 
  + [/] MATLAB Function:out6 -> Scope19:in1 
  + [/] PHYSICAL NODE -> Hydraulic Flow Rate Sensor:lconn1 -- Hydraulic Pressure Sensor:rconn1 -- Resistive Pipe LP:rconn1 
  + [/] PHYSICAL NODE -> Hydraulic Fluid:rconn1 -- Hydraulic Reference:lconn1 -- Hydraulic Flow Rate Sensor:rconn2 -- Solver Configuration:rconn1 -- Centrifugal Pump:rconn2 
  + [/] PHYSICAL NODE -> Hydraulic Pressure Sensor:rconn2 -- PS-Simulink Converter:lconn1 
  + [/] PS-Simulink Converter1:out1 -> 1-D Lookup Table:in1 
  + [/] PS-Simulink Converter1:out1 -> Divide:in2 
  + [/] PS-Simulink Converter:out1 -> Divide:in1 
  + [/] PS-Simulink Converter:out1 -> Pa to bar:in1 
  + [/] Pa to bar:out1 -> Total Head:in1 
  + [/] RLAgent:out1 -> MATLAB Function:in1 
  + [/] RLAgent:out1 -> Scope10:in1 
  + [/MATLAB Function]  Demux :out1 ->  Terminator :in1 
  + [/MATLAB Function]  SFunction :out1 ->  Demux :in1 
  + [/MATLAB Function]  SFunction :out2 -> controlDep:in1 controlDep
  + [/MATLAB Function]  SFunction :out3 -> pumpDep:in1 pumpDep
  + [/MATLAB Function]  SFunction :out4 -> sensorDep:in1 sensorDep
  + [/MATLAB Function]  SFunction :out5 -> controlRec:in1 controlRec
  + [/MATLAB Function]  SFunction :out6 -> pumpRec:in1 pumpRec
  + [/MATLAB Function]  SFunction :out7 -> sensorRec:in1 sensorRec
  + [/MATLAB Function] action:out1 ->  SFunction :in1 
```

### L.3 `mine_pump_system_mid.slx`

Agent-in-the-loop model, flat, saved 2026-06-07 and used by `dse/agent_noQ.m`. Relative to `mine_pump_system`: the pump-performance displays, the second pressure converter and the gauges are removed; six `Mean` blocks (`dspstat3/Mean`, DSP System Toolbox) with scopes show running means of the six action elements; a `Round` block sits between `Clock1` and the schedule switch (as in GA); the reward code is an intermediate version (Gaussian budget fit with `budgetSigma = 10`, `rewardBudgetFitMax = 4.5`, survival bonus 1.0, clipping at −20, per-step output; verbatim in L.5).

### L.4 `mine_pump_system_train.slx`, `mine_pump_system_retrain.slx`, `MinePumpTS.slx`

`mine_pump_system_train.slx` (saved 2025-06-25): block-for-block `mine_pump_system` with all 25 scopes, the displays and their arithmetic, the gauges, the commented-out constants with their `Goto` blocks, the threshold constants that fed scopes and the `MethaneExceed` comparison removed (46 blocks fewer, none added, no parameter changed); charts and reward code identical to `mine_pump_system`. A lean copy for agent training.

`mine_pump_system_retrain.slx` (saved 2026-06-10): the same blocks and connections as `mine_pump_system_train` (no block or parameter difference); only the reward code differs: the per-step reward of the GA version (same parameters: `rewardBudgetFitMax = 6.0`, `budgetSigma = 5`, `survivalBonus = 1.0`) multiplied by 0.02, plus a term that rewards closeness of the action to a fixed target design (controlDep 10, pumpDep 2, sensorDep 10, controlRec 10, pumpRec 10, sensorRec 2): `actionBonus = 200 * exp(-actionDistance / (2 * 0.5^2))`, `actionPenalty = 20 * actionDistance`; output is the step reward, not the running total. Used by `dse/agent_create.m`. Its stored schedule lists an additional sample period of 75.0 s (the agent rate at the time of saving), whereas `agent_create.m` sets 30 s.

`MinePumpTS.slx` (saved 2025-05-19, version 1.54): a separate five-block trial model, not a variant of the plant: two `Sine Wave` sources (amplitude 1 and 2, sample time 0.1) feed `methaneLevel` and `waterLevel` of a chart `MinePumpStateflow` (sample time 0.1) and two scopes. The chart is an early form of the controller: constants `methaneThreshold = 0.8`, `waterThreshold = 0.5` (single water threshold, no band), no `time` input, no `stuck` output, `pumpRunning` local; default transition sets `systemOnline = false`; state actions are mostly `disp(...)` calls; `MethaneHighStopped` contains `during: pumpRunning = true` (apparently a slip). Configuration: `FixedStepDiscrete`, stop time 10.0, multitasking on.

### L.5 Code that differs in the variants (verbatim)

`unpackAction` (MATLAB Function block `MATLAB Function`, chart id 107; identical in `mine_pump_system`, `_slide`, `_mid`, `_train`, `_retrain`):

```matlab
function [controlDep, pumpDep, sensorDep, controlRec, pumpRec, sensorRec] = unpackAction(action)
    % Round to nearest integer in range [1,10]
    %controlDep = round(min(max(action(1), 1), 10));
    %pumpDep    = round(min(max(action(2), 1), 10));
    %sensorDep  = round(min(max(action(3), 1), 10));

    %disp(action(3));
    sensorDep  = round(action(3));
    %disp(sensorDep);
    sensorDep    = min(max(sensorDep, 1), 10);
    %disp(sensorDep);

    controlDep  = round(action(1));
    controlDep = min(max(controlDep, 1), 10);

    pumpDep  = round(action(2));
    pumpDep    = min(max(pumpDep, 1), 10);

    controlRec  = round(action(4));
    controlRec = min(max(controlRec, 1), 10);

    pumpRec  = round(action(5));
    pumpRec    = min(max(pumpRec, 1), 10);

    sensorRec  = round(action(6));
    sensorRec = min(max(sensorRec, 1), 10);

    %sensorDep  = min(max(action(3), 1), 10);
    % 
    % scaledControlAction = 5.5 + 4.5 * tanh(action(1));  % Maps output to [1, 10]
    % controlDep = round(scaledControlAction);  % optional rounding for discrete levels
    % 
    % scaledPumpAction = 5.5 + 4.5 * tanh(action(2));  % Maps output to [1, 10]
    % pumpDep = round(controlDep);  % optional rounding for discrete levels
    % 
    % scaledSensorAction = 5.5 + 4.5 * tanh(action(3));  % Maps output to [1, 10]
    % sensorDep = round(scaledSensorAction);  % optional rounding for discrete levels
    %disp(sensorDep);
    %disp(action(3));
end
```

Reward function of `mine_pump_system`, `mine_pump_system_train` and `mine_pump_system_slide` (chart id 41):

```matlab
function Reward = fcn(controlDep, pumpDep, sensorDep, simTime, ...
                      sp1, sp2, sp3, sp4, sp5, pumpUsage, ...
                      controlRec, pumpRec, sensorRec)
% Reward Function for CPS Design Optimization via RL with additional Recoverability inputs

% === Parameters ===
overallBudget = 100;
recBudget = 100; % Additional budget for Recoverability signals
budgetCooldown = 1.0;
penaltyBudgetOver = 0.005;
penaltyBudgetUnder = 0.002;
penaltyRecBudgetOver = 0.005;     % Same penalties for Recoverability inputs
penaltyRecBudgetUnder = 0.002;
minDesignThreshold = 40;
penaltyLazyDesign = 2.0;
rewardBudgetFitMax = 4.5;
finalPumpBonus = 10;
usageThreshold = 10;
propertyPenalties = [5.0, 1.5, 4.2, 1.0, 1.8];
imbalanceWeight = 0.01;
complianceReward = 2.0;
complianceCooldown = 10;
scaleFactor = 10;

% === Persistent Cooldowns ===
persistent lastBudgetCheckTime
persistent lastPropPenaltyTime
persistent lastComplianceTime

if isempty(lastBudgetCheckTime)
    lastBudgetCheckTime = -Inf;
end
if isempty(lastPropPenaltyTime)
    lastPropPenaltyTime = -Inf(1, 5);
end
if isempty(lastComplianceTime)
    lastComplianceTime = -Inf;
end

% === Cost Evaluation: Design ===
componentLevels = [controlDep, pumpDep, sensorDep];
componentCosts = 1.2 * ((11 - componentLevels).^2);
totalCost = sum(componentCosts);
costVariance = var(componentCosts);

% === Cost Evaluation: Recoverability ===
recComponentLevels = [controlRec, pumpRec, sensorRec];
recComponentCosts = 1.2 * ((11 - recComponentLevels).^2);
recTotalCost = sum(recComponentCosts);

% === Budget Handling ===
BudgetPenalty = 0;
BudgetReward = 0;
RecBudgetPenalty = 0;
RecBudgetReward = 0;

% --- Main design cost ---
if totalCost > overallBudget
    over = totalCost - overallBudget;
    BudgetPenalty = penaltyBudgetOver * over^2;
else
    under = overallBudget - totalCost;
    BudgetPenalty = penaltyBudgetUnder * under;

    closeness = 1 - (under / overallBudget);
    BudgetReward = rewardBudgetFitMax * (closeness^2);

    if totalCost < minDesignThreshold
        BudgetPenalty = BudgetPenalty + penaltyLazyDesign;
    end
end

% --- Recoverability cost ---
if recTotalCost > recBudget
    over = recTotalCost - recBudget;
    RecBudgetPenalty = penaltyRecBudgetOver * over^2;
else
    under = recBudget - recTotalCost;
    RecBudgetPenalty = penaltyRecBudgetUnder * under;

    closeness = 1 - (under / recBudget);
    RecBudgetReward = rewardBudgetFitMax * (closeness^2);

    if recTotalCost < minDesignThreshold
        RecBudgetPenalty = RecBudgetPenalty + penaltyLazyDesign;
    end
end

lastBudgetCheckTime = simTime;

% === Property Violation Penalty ===
systemProperties = [sp1, sp2, sp3, sp4, sp5];
PropPenalty = 0;
for i = 1:5
    if systemProperties(i) == 1 && (simTime - lastPropPenaltyTime(i)) >= budgetCooldown
        PropPenalty = PropPenalty + propertyPenalties(i);
        lastPropPenaltyTime(i) = simTime;
    end
end

% === Compliance Reward ===
if all(systemProperties == 0) && (simTime - lastComplianceTime) >= complianceCooldown
    BudgetReward = BudgetReward + complianceReward;
    lastComplianceTime = simTime;
end

% === Efficiency Bonus ===
PumpBonus = 0;
if abs(simTime - 1499.9) < 1e-3 && pumpUsage < usageThreshold
    PumpBonus = finalPumpBonus;
end

% === Final Reward ===
Reward = BudgetReward - BudgetPenalty ...
       + RecBudgetReward - RecBudgetPenalty ...
       - PropPenalty + PumpBonus;
end
```

Reward function of `mine_pump_system_mid` (chart id 41):

```matlab
function Reward = fcn(controlDep, pumpDep, sensorDep, simTime, ...
                      sp1, sp2, sp3, sp4, sp5, pumpUsage, ...
                      controlRec, pumpRec, sensorRec)
% Reward Function for CPS Design Optimization via RL with budget-centered shaping

% === Parameters ===
overallBudget = 100;
recBudget = 100;
budgetCooldown = 1.0;
penaltyBudgetOver = 0.005;
penaltyBudgetUnder = 0.002;
penaltyRecBudgetOver = 0.005;
penaltyRecBudgetUnder = 0.002;
minDesignThreshold = 40;
penaltyLazyDesign = 2.0;
rewardBudgetFitMax = 4.5;
finalPumpBonus = 10;
usageThreshold = 10;
propertyPenalties = [5.0, 1.5, 4.2, 1.0, 1.8];
imbalanceWeight = 0.01;
complianceReward = 2.0;
complianceCooldown = 10;
scaleFactor = 10;
maxPenaltyCap = 10;
survivalBonus = 1.0;
budgetSigma = 10; % Gaussian reward shaping

% === Persistent Cooldowns ===
persistent lastBudgetCheckTime
persistent lastPropPenaltyTime
persistent lastComplianceTime

if isempty(lastBudgetCheckTime)
    lastBudgetCheckTime = -Inf;
end
if isempty(lastPropPenaltyTime)
    lastPropPenaltyTime = -Inf(1, 5);
end
if isempty(lastComplianceTime)
    lastComplianceTime = -Inf;
end

% === Cost Evaluation: Design ===
componentLevels = [controlDep, pumpDep, sensorDep];
componentCosts = 1.2 * ((11 - componentLevels).^2);
totalCost = sum(componentCosts);

% === Cost Evaluation: Recommendation ===
recComponentLevels = [controlRec, pumpRec, sensorRec];
recComponentCosts = 1.2 * ((11 - recComponentLevels).^2);
recTotalCost = sum(recComponentCosts);

% === Budget Handling ===
BudgetPenalty = 0;
BudgetReward = 0;
RecBudgetPenalty = 0;
RecBudgetReward = 0;

% --- Main design budget ---
if totalCost > overallBudget
    over = totalCost - overallBudget;
    BudgetPenalty = min(maxPenaltyCap, penaltyBudgetOver * over^2);
else
    under = overallBudget - totalCost;

    % Gaussian peak centered at budget
    BudgetReward = rewardBudgetFitMax * exp(-(under^2) / (2 * budgetSigma^2));

    % Additional reward for higher utilization
    designUtilization = min(totalCost / overallBudget, 1.0);
    BudgetReward = BudgetReward + 0.5 * designUtilization;

    % Lazy design penalty if way under budget
    if totalCost < 0.7 * overallBudget
        BudgetPenalty = BudgetPenalty + 1.5;
    end
end

% --- Recommendation budget ---
if recTotalCost > recBudget
    over = recTotalCost - recBudget;
    RecBudgetPenalty = min(maxPenaltyCap, penaltyRecBudgetOver * over^2);
else
    under = recBudget - recTotalCost;

    RecBudgetReward = rewardBudgetFitMax * exp(-(under^2) / (2 * budgetSigma^2));
    recUtilization = min(recTotalCost / recBudget, 1.0);
    RecBudgetReward = RecBudgetReward + 0.5 * recUtilization;

    if recTotalCost < 0.7 * recBudget
        RecBudgetPenalty = RecBudgetPenalty + 1.5;
    end
end

lastBudgetCheckTime = simTime;

% === Property Violation Penalty ===
systemProperties = [sp1, sp2, sp3, sp4, sp5];
PropPenalty = 0;
for i = 1:5
    if systemProperties(i) == 1 && (simTime - lastPropPenaltyTime(i)) >= budgetCooldown
        PropPenalty = PropPenalty + propertyPenalties(i);
        lastPropPenaltyTime(i) = simTime;
    end
end

% === Compliance Reward ===
if all(systemProperties == 0) && (simTime - lastComplianceTime) >= complianceCooldown
    BudgetReward = BudgetReward + complianceReward;
    lastComplianceTime = simTime;
end

% === Efficiency Bonus ===
PumpBonus = 0;
if abs(simTime - 1499.9) < 1e-3 && pumpUsage < usageThreshold
    PumpBonus = finalPumpBonus;
end

% === Final Reward Computation ===
Reward = BudgetReward - BudgetPenalty ...
       + RecBudgetReward - RecBudgetPenalty ...
       - PropPenalty + PumpBonus;

% === Encourage Agent Progress ===
Reward = Reward + survivalBonus;

% === Clip to prevent exploding losses
Reward = max(Reward, -20);
end
```

Reward function of `mine_pump_system_retrain` (chart id 41):

```matlab
function Reward = fcn(controlDep, pumpDep, sensorDep, simTime, ...
                      sp1, sp2, sp3, sp4, sp5, pumpUsage, ...
                      controlRec, pumpRec, sensorRec)
% Step-wise reward function for RL training.
% This mirrors the GA/BO reward logic but outputs stepReward, not accumulated totalReward.
% The RL toolbox accumulates step rewards internally into EpisodeReward.
% === Persistent State ===
persistent lastBudgetCheckTime lastPropPenaltyTime lastComplianceTime
if isempty(lastBudgetCheckTime)
    lastBudgetCheckTime = -Inf;
end
if isempty(lastPropPenaltyTime)
    lastPropPenaltyTime = -Inf(1, 5);
end
if isempty(lastComplianceTime)
    lastComplianceTime = -Inf;
end
% === Reset persistent cooldowns at simulation start ===
if simTime == 0
    lastBudgetCheckTime = -Inf;
    lastPropPenaltyTime = -Inf(1, 5);
    lastComplianceTime = -Inf;
end
% === Parameters: same as GA/BO step reward ===
overallBudget = 100;
recBudget = 100;
budgetCooldown = 1.0;
penaltyBudgetOver = 0.005;
penaltyBudgetUnder = 0.002; %#ok<NASGU>
penaltyRecBudgetOver = 0.005;
penaltyRecBudgetUnder = 0.002; %#ok<NASGU>
rewardBudgetFitMax = 6.0;
finalPumpBonus = 10;
usageThreshold = 10;
propertyPenalties = [5.0, 1.5, 4.2, 1.0, 1.8];
complianceReward = 2.0;
complianceCooldown = 10;
maxPenaltyCap = 10;
survivalBonus = 1.0;
budgetSigma = 5;
% === Cost Evaluation ===
componentLevels = [controlDep, pumpDep, sensorDep];
componentCosts = 1.2 * ((11 - componentLevels).^2);
totalCost = sum(componentCosts);
recComponentLevels = [controlRec, pumpRec, sensorRec];
recComponentCosts = 1.2 * ((11 - recComponentLevels).^2);
recTotalCost = sum(recComponentCosts);
% === Budget Handling ===
BudgetPenalty = 0;
BudgetReward = 0;
RecBudgetPenalty = 0;
RecBudgetReward = 0;
if totalCost > overallBudget
    over = totalCost - overallBudget;
    BudgetPenalty = min(maxPenaltyCap, penaltyBudgetOver * over^2);
else
    under = overallBudget - totalCost;
    BudgetReward = rewardBudgetFitMax * exp(-(under^2) / (2 * budgetSigma^2));
    BudgetReward = BudgetReward + 0.5 * min(totalCost / overallBudget, 1.0);
    if totalCost < 0.7 * overallBudget
        BudgetPenalty = BudgetPenalty + 1.5;
    end
end
if recTotalCost > recBudget
    over = recTotalCost - recBudget;
    RecBudgetPenalty = min(maxPenaltyCap, penaltyRecBudgetOver * over^2);
else
    under = recBudget - recTotalCost;
    RecBudgetReward = rewardBudgetFitMax * exp(-(under^2) / (2 * budgetSigma^2));
    RecBudgetReward = RecBudgetReward + 0.5 * min(recTotalCost / recBudget, 1.0);
    if recTotalCost < 0.7 * recBudget
        RecBudgetPenalty = RecBudgetPenalty + 1.5;
    end
end
lastBudgetCheckTime = simTime;
% === Property Violation Penalty ===
systemProperties = [sp1, sp2, sp3, sp4, sp5];
PropPenalty = 0;
for i = 1:5
    if systemProperties(i) == 1 && (simTime - lastPropPenaltyTime(i)) >= budgetCooldown
        PropPenalty = PropPenalty + propertyPenalties(i);
        lastPropPenaltyTime(i) = simTime;
    end
end
% === Compliance Reward ===
if all(systemProperties == 0) && (simTime - lastComplianceTime) >= complianceCooldown
    BudgetReward = BudgetReward + complianceReward;
    lastComplianceTime = simTime;
end
% === Efficiency Bonus ===
PumpBonus = 0;
if abs(simTime - 1499.9) < 1e-3 && pumpUsage < usageThreshold
    PumpBonus = finalPumpBonus;
end


% === Action Target Reward/Penalty ===
% Diagnostic shaping: strongly rewards proximity to the known high-reward design.
% This is not the final fair GA/BO-comparable reward, but a test of whether
% the RL setup can learn toward the target region.

e1 = (controlDep - 10) / 9;
e2 = (pumpDep    -  2) / 9;
e3 = (sensorDep  - 10) / 9;
e4 = (controlRec - 10) / 9;
e5 = (pumpRec    - 10) / 9;
e6 = (sensorRec  -  2) / 9;


actionDistance = e1^2 + e2^2 + e3^2 + e4^2 + e5^2 + e6^2;

%disp(actionDistance);

targetRewardScale = 200;
targetSigma = 0.5;
actionPenaltyScale = 20;

actionBonus = targetRewardScale * exp(-actionDistance / (2 * targetSigma^2));
actionPenalty = actionPenaltyScale * actionDistance;

% === Base reward from original GA/BO-compatible logic ===
baseReward = BudgetReward - BudgetPenalty ...
           + RecBudgetReward - RecBudgetPenalty ...
           - PropPenalty + PumpBonus + survivalBonus;

% === Step-wise Reward Calculation ===
% Target proximity dominates. The original reward remains only as weak context.
stepReward = 0.02 * baseReward + actionBonus - actionPenalty;

%stepReward = max(stepReward, -20);

Reward = stepReward;
```

### L.6 Committed revision of `mine_pump_system_GA.slx` (1.726, git `b320d30`) versus the working copy (1.729)

Charts and code identical; fault-injector masks identical; plant identical. Differences: in 1.726 the six fault-injector inputs came from `From8` (`controllerDep`), `From9` (`pumpDepend`), `From10` (`methSensorDepend`), `From19` (`controllerRec`), `From20` (`pumpRec`), `From16` (`methSensorRec`), none of which had a `Goto`; in 1.729 these are replaced by `Constant14`, `Constant20` (new), `Constant13`, `Constant17`, `Constant21` (new), `Constant19`. In 1.726 the scopes were not commented out. Revision 1.724 (git `d070176`) has the same blocks and connections as 1.726.

```
### GA_committed_b320d30  versus  mine_pump_system_GA

Blocks only in mine_pump_system_GA (2):
  - / | Constant20 | {'BlockType': 'Constant', 'Value': 'pumpDep'}
  - / | Constant21 | {'BlockType': 'Constant', 'Value': 'pumpRec'}

Blocks only in GA_committed_b320d30 (6):
  + / | From10 | {'BlockType': 'From', 'GotoTag': 'methSensorDepend'}
  + / | From16 | {'BlockType': 'From', 'GotoTag': 'methSensorRec'}
  + / | From19 | {'BlockType': 'From', 'GotoTag': 'controllerRec'}
  + / | From20 | {'BlockType': 'From', 'GotoTag': 'pumpRec'}
  + / | From8 | {'BlockType': 'From', 'GotoTag': 'controllerDep'}
  + / | From9 | {'BlockType': 'From', 'GotoTag': 'pumpDepend'}

Blocks in both with different parameters:
  * / | CurrentWaterLevel
      Commented: mine_pump_system_GA = 'on'   |   GA_committed_b320d30 = '(not stored = default)'
  * / | FaultyMethaneSensor
      Commented: mine_pump_system_GA = 'on'   |   GA_committed_b320d30 = '(not stored = default)'
  * / | Scope1
      Commented: mine_pump_system_GA = 'on'   |   GA_committed_b320d30 = '(not stored = default)'
  * / | Scope13
      Commented: mine_pump_system_GA = 'on'   |   GA_committed_b320d30 = '(not stored = default)'
  * / | Scope14
      Commented: mine_pump_system_GA = 'on'   |   GA_committed_b320d30 = '(not stored = default)'
  * / | Scope2
      Commented: mine_pump_system_GA = 'on'   |   GA_committed_b320d30 = '(not stored = default)'
  * / | Scope20
      Commented: mine_pump_system_GA = 'on'   |   GA_committed_b320d30 = '(not stored = default)'
  * / | Scope21
      Commented: mine_pump_system_GA = 'on'   |   GA_committed_b320d30 = '(not stored = default)'
  * / | Scope3
      Commented: mine_pump_system_GA = 'on'   |   GA_committed_b320d30 = '(not stored = default)'
  * / | Scope4
      Commented: mine_pump_system_GA = 'on'   |   GA_committed_b320d30 = '(not stored = default)'
  * / | Scope5
      Commented: mine_pump_system_GA = 'on'   |   GA_committed_b320d30 = '(not stored = default)'
  * / | Scope6
      Commented: mine_pump_system_GA = 'on'   |   GA_committed_b320d30 = '(not stored = default)'
  * / | Scope8
      Commented: mine_pump_system_GA = 'on'   |   GA_committed_b320d30 = '(not stored = default)'
  * / | Scope9
      Commented: mine_pump_system_GA = 'on'   |   GA_committed_b320d30 = '(not stored = default)'

Connections only in mine_pump_system_GA (6):
  - [/] Constant13:out1 -> Switch:in3 
  - [/] Constant14:out1 -> Switch1:in3 
  - [/] Constant17:out1 -> Product1:in1 
  - [/] Constant19:out1 -> Product:in1 
  - [/] Constant20:out1 -> Switch2:in3 
  - [/] Constant21:out1 -> Product2:in1 

Connections only in GA_committed_b320d30 (6):
  + [/] From10:out1 -> Switch:in3 
  + [/] From16:out1 -> Product:in1 
  + [/] From19:out1 -> Product1:in1 
  + [/] From20:out1 -> Product2:in1 
  + [/] From8:out1 -> Switch1:in3 
  + [/] From9:out1 -> Switch2:in3 
```

Table of fault episodes found in stored traces of the 2026-07-12 batch (search runs 1–3, 150 traces; method: at each time step the level increment is identical across runs unless a pump-side fault is active, so deviations from the across-run median mark episodes; episodes are visible only while the pump command is 1; short fragments are assigned to the first group, which inflates its counts somewhat):

```
traces loaded: 150
water level at t=1.0 s across traces: min 2.787697 max 2.793280
pump commanded off: steps compared 6432, largest across-run spread of the level increment 0

== constant-offset (command dropped to 0; design variables controlDep / controlRec) episodes (observable only while the pump command is 1) ==
 level of the Dep variable -> episodes per second of pump-on time (and per 0.1 s step)
   Dep= 1:   40 episodes in     1929 s  -> 0.02074 per s, 0.002074 per step
   Dep= 2:  175 episodes in     8714 s  -> 0.02008 per s, 0.002008 per step
   Dep= 3:  167 episodes in     8652 s  -> 0.01930 per s, 0.001930 per step
   Dep= 4:  149 episodes in     6877 s  -> 0.02167 per s, 0.002167 per step
   Dep= 5:   67 episodes in     2960 s  -> 0.02263 per s, 0.002263 per step
   Dep= 6:  256 episodes in    11724 s  -> 0.02184 per s, 0.002184 per step
   Dep= 7:  354 episodes in    16521 s  -> 0.02143 per s, 0.002143 per step
   Dep= 8:  330 episodes in    16426 s  -> 0.02009 per s, 0.002009 per step
   Dep= 9:  554 episodes in    26530 s  -> 0.02088 per s, 0.002088 per step
   Dep=10:  979 episodes in    45894 s  -> 0.02133 per s, 0.002133 per step
 level of the Rec variable -> observed episode length in s (count, mean, sd, min, max, share exactly 5.0 s, share exactly 1.0 s)
   Rec= 1: n= 119 mean=4.46 sd=1.54 min=0.1 max=6.1  ==5.0: 0.70  ==1.0: 0.00  ==1.1: 0.03
   Rec= 2: n= 265 mean=4.60 sd=1.48 min=0.1 max=10.0  ==5.0: 0.68  ==1.0: 0.00  ==1.1: 0.00
   Rec= 3: n= 230 mean=4.38 sd=1.61 min=0.1 max=6.0  ==5.0: 0.71  ==1.0: 0.00  ==1.1: 0.00
   Rec= 4: n= 354 mean=4.70 sd=1.23 min=0.1 max=6.6  ==5.0: 0.74  ==1.0: 0.00  ==1.1: 0.00
   Rec= 5: n= 440 mean=4.66 sd=1.38 min=0.1 max=10.0  ==5.0: 0.70  ==1.0: 0.00  ==1.1: 0.01
   Rec= 6: n= 531 mean=4.55 sd=1.49 min=0.1 max=10.0  ==5.0: 0.68  ==1.0: 0.00  ==1.1: 0.02
   Rec= 7: n= 349 mean=4.50 sd=1.51 min=0.1 max=6.0  ==5.0: 0.66  ==1.0: 0.01  ==1.1: 0.01
   Rec= 8: n= 280 mean=4.69 sd=1.28 min=0.1 max=10.5  ==5.0: 0.75  ==1.0: 0.00  ==1.1: 0.01
   Rec= 9: n= 307 mean=4.57 sd=1.41 min=0.1 max=6.7  ==5.0: 0.76  ==1.0: 0.00  ==1.1: 0.01
   Rec=10: n= 196 mean=4.39 sd=1.56 min=0.1 max=5.9  ==5.0: 0.67  ==1.0: 0.00  ==1.1: 0.01

== fast-varying (noise on pump flow; design variables pumpDep / pumpRec) episodes (observable only while the pump command is 1) ==
 level of the Dep variable -> episodes per second of pump-on time (and per 0.1 s step)
   Dep= 1:  607 episodes in     7900 s  -> 0.07684 per s, 0.007684 per step
   Dep= 2:  938 episodes in    11714 s  -> 0.08008 per s, 0.008008 per step
   Dep= 3: 1794 episodes in    22307 s  -> 0.08042 per s, 0.008042 per step
   Dep= 4: 1434 episodes in    17690 s  -> 0.08106 per s, 0.008106 per step
   Dep= 5:  741 episodes in     9725 s  -> 0.07619 per s, 0.007619 per step
   Dep= 6:  913 episodes in    10704 s  -> 0.08529 per s, 0.008529 per step
   Dep= 7: 1172 episodes in    14638 s  -> 0.08006 per s, 0.008006 per step
   Dep= 8: 1195 episodes in    14343 s  -> 0.08332 per s, 0.008332 per step
   Dep= 9: 1400 episodes in    17699 s  -> 0.07910 per s, 0.007910 per step
   Dep=10: 1559 episodes in    19508 s  -> 0.07991 per s, 0.007991 per step
 level of the Rec variable -> observed episode length in s (count, mean, sd, min, max, share exactly 5.0 s, share exactly 1.0 s)
   Rec= 1: n= 152 mean=0.98 sd=0.09 min=0.3 max=1.0  ==5.0: 0.00  ==1.0: 0.97  ==1.1: 0.00
   Rec= 2: n= 626 mean=0.99 sd=0.10 min=0.3 max=2.0  ==5.0: 0.00  ==1.0: 0.97  ==1.1: 0.00
   Rec= 3: n= 455 mean=1.00 sd=0.11 min=0.3 max=2.0  ==5.0: 0.00  ==1.0: 0.97  ==1.1: 0.00
   Rec= 4: n= 873 mean=1.00 sd=0.09 min=0.3 max=2.0  ==5.0: 0.00  ==1.0: 0.97  ==1.1: 0.00
   Rec= 5: n= 309 mean=1.00 sd=0.09 min=0.3 max=2.0  ==5.0: 0.00  ==1.0: 0.98  ==1.1: 0.00
   Rec= 6: n= 692 mean=0.99 sd=0.10 min=0.3 max=2.0  ==5.0: 0.00  ==1.0: 0.97  ==1.1: 0.00
   Rec= 7: n=1537 mean=1.00 sd=0.10 min=0.3 max=2.0  ==5.0: 0.00  ==1.0: 0.97  ==1.1: 0.00
   Rec= 8: n=2844 mean=0.99 sd=0.10 min=0.3 max=2.0  ==5.0: 0.00  ==1.0: 0.97  ==1.1: 0.00
   Rec= 9: n=2397 mean=0.99 sd=0.10 min=0.3 max=2.1  ==5.0: 0.00  ==1.0: 0.97  ==1.1: 0.00
   Rec=10: n=1868 mean=0.99 sd=0.08 min=0.3 max=2.0  ==5.0: 0.00  ==1.0: 0.97  ==1.1: 0.00

lengths of noise episodes (n=11753): <=0.2 s: 0 | 0.3-0.9 s: 282 | 1.0 s: 11411 | 1.1-4.9 s: 60 | 5.0 s: 0 | 5.1-9.9 s: 0 | 10.0 s: 0 | >10 s: 0

lengths of drop_or_short episodes (n=3071): <=0.2 s: 145 | 0.3-0.9 s: 71 | 1.0 s: 7 | 1.1-4.9 s: 217 | 5.0 s: 2166 | 5.1-9.9 s: 461 | 10.0 s: 3 | >10 s: 1
```

---

## M. Unfinished, disabled, inconsistent or surprising

1. **Design variables did not reach the fault injectors in the committed revisions (1.724, 1.726).** Their `From` blocks had no `Goto`. The stored 2026-07-12 batch shows fault rates and durations independent of the design vector (H.1, L.6). Only the uncommitted working copy 1.729 wires them through constants. No stored result that I could tie to revision 1.729 was found.
2. **Direction of the Dep/Rec scale.** Higher `*Dep` → higher fault probability (`0.0001 × level`); higher `*Rec` → longer repair (`level` seconds). The names ("dependability", "recoverability") suggest the opposite; the cost function (level 10 cheapest) is consistent with "10 = worst".
3. **`Rec = 1` is a special case**: `100 × 1 = 100` satisfies neither `f < 100` nor `f > 100` in `wrapper.m`, so the repair model is not switched and the mask's constant duration (5 s command, 1 s pump, 1 s delay) stays in force. Rec = 1 is therefore not "repair in about 1 s" for the command drop.
4. **Cross-wiring on the sensor side.** `sensorRec` reaches `SignalDelayFault` only while `BiasedSignalFault` is active; `BiasedSignalFault` receives the 0/1 flag of `SignalDelayFault` as if it were a Dep level (probability drops from 0.0008 to 0.0001 after the first delay fault) and is otherwise governed by no design variable.
5. **Feedback without delay around each fault injector** (flag → Product → Gain → Switch → flag input) and the `Multiport Switch` fed by its own output are algebraic loops; the diagnostic is switched off. Number of injector executions per step is undetermined; stored traces suggest about two (G.3).
6. **Mask probabilities are overridden** after the first call (`EventValue` 0.0008 / 0.005 / 0.001 → `0.0001 × Dep`), so the mask values of injectors 1, 3, 4 are almost irrelevant in revision 1.729; `FaultValue = 10` of the delay injector is unused.
7. **"Time delay" fault** behaves as a freeze followed by a permanent, accumulating lag (G.1), not as described in the mask text ("During the delay the value is zero"). The library's own help says "Bit flips, Time delay, and Noise faults may have some bugs".
8. **The physical pump never stops.** The Simscape pump runs at 1750 rpm throughout; the controller only gates the integration of the flow. Pump start/stop transients do not exist.
9. **Units do not match.** Flow in m³/s is multiplied by 6 (block named `cu m / s`) and integrated as "level"; there is no sump area or volume. Thresholds 1 and 2 are in the same undefined level unit.
10. **Pump-flow noise larger than the flow.** `Uniform Random Number9` ∈ [−0.04, 0.02] is added to `6Q ≈ 0.018`; the pumped-out rate is negative for part of the time and its mean is less than half of `6Q`.
11. **Negative "inflow"** possible (rate ∈ [−0.011, 0.021]); integrators have no limits, so water level and methane are unbounded in both directions; `initMethaneLevel = 0.1 + 0.1·randn` is negative in about 16 % of draws.
12. **Initial conditions are ramps**: both levels start at 0 and are driven to their initial values during the first second; the controller and monitor run during that second (the stored traces show the pump commanded on at t = 0.9 s).
13. **Plant randomness is not random across runs**: fixed seeds, several blocks sharing a seed (J). Methane is the same trajectory in every run and is independent of the pump.
14. **Methane has no removal mechanism tied to the system** (no ventilation, no effect of pumping). The pump–methane interaction exists only in the property definitions.
15. **Controller/monitor threshold mismatch.** The controller stops the pump at reading > 2.0; property sp3 requires the pump off within 20 s whenever actual methane > 1.0. Between 1.0 and 2.0 the controller keeps pumping by design, so sp3 reports regularly whatever the faults. sp1 uses the same limit (2.0) as the controller, so every upward crossing with the pump on yields at least one violating sample because of the chart's one-step output delay (stored traces show 163–297 violating samples of sp1 per run in the three runs looked at, methane hovering around 2.0 between about 470 s and 1000 s).
16. **`pumpOn` is the command before the command-fault injector**; monitor and logs do not see dropped commands. A dropped command can only stop pumping.
17. **Return from `WaterLowStopped` ignores methane**; `MethaneHighStopped` → `Running` ignores the water level.
18. **Dead elements in the chart**: all `[systemOnline == false]` transitions, the inputs `systemOnlineSignal`/`allowRestartSignal` (constants 1), the `allowRestart` flag (reset one step after being cleared).
19. **`stuck`** only reports "more than 1000 s in one state"; it is not a frozen-execution detector and triggers nothing. With the methane schedule and thresholds a 1000 s stay is possible but not typical (sp5 count was 0 in the traces looked at).
20. **Reward dominated by cost terms accumulated every 0.1 s** (I.4); unused parameters in the reward code; `survivalBonus` flagged in the metadata as absent from the paper's equation; the pump bonus tests `abs(simTime − 1499.9) < 1e-3`, i.e. one specific sample.
21. **Persistent variables in the monitor are never reset in code** (`triggerP2Time`, … rely on being cleared at the start of each simulation); the reward code resets its total explicitly at `simTime == 0`.
22. **Leftovers**: `Goto8` (tag `Reward`) has no `From`; `Constant2`, `Constant11`, `Constant12` feed only commented-out scopes; 14 of 15 scopes commented out; the pressure sensor output is open; `Multiport Switch` stores `Inputs = 5` with six indices; `ScheduleCore.xml` lists root ports that do not exist; the Reward port keeps the logging name `RewardOut`; two-dimensional pump tables and polynomial coefficients are stored but unused.
23. **Scripts rely on unrecorded workspace state**: `runBOBatch`/`runBOSingleSeed`/`runCandidateValidation` never set `initWaterLevel`, `initMethaneLevel`, `Hs`, `Dia`, `Ln`; `init.m` draws the initial levels after `rng('shuffle')` and does not store them. One design is simulated once per search evaluation (no repetitions).
24. **`localResetFcn.m` fault definitions do not match the masks** (key `'5'` for the noise injector whose block name is 3; key `'1'` defined as stuck-at while block 1 is a time delay; all probabilities 0.0008) and are replaced at model initialisation anyway.
25. **README statements versus files**: `README.md` says the MATLAB files are unchanged and byte-identical since the move, but the working copy of `mine_pump_system_GA.slx` differs from the committed one (modified 2026-09-04) and `mine_pump_system_slide.slx` (2026-10-20) is not under version control.
26. **The model depends on uncommitted library code**: the Dep/Rec override exists only in the working copies of `wrapper.m` and `FaultInjector.m` (G.4), not in the committed fault-injection library.
27. **`init.m`** contains an empty triple loop over single-element lists, an unused `results = []`, and large commented-out sections (old threshold variables `methaneThreshold = 10`, `waterThreshold = 10`, a commented `finjectors` set-up).

---

## UNDETERMINED items (collected)

1. Which integration method `FixedStepAuto` selects (traces are consistent with an implicit, end-of-step method).
2. How Simulink resolves the delay-free feedback loops around the fault injectors and the self-fed `Multiport Switch`; in particular the number of executions of each injector function (and of `rand`) per 0.1 s step. Traces of an earlier revision suggest about two.
3. Therefore the exact per-step fault probability and the exact length of the first fault episode of each injector in revision 1.729.
4. Whether mask initialisation (`FIInit`) is executed before every simulation in all calling contexts (assumed from documented behaviour), and hence whether any injector state carries over between consecutive simulations.
5. What an unmatched `From` block delivered in revisions 1.724/1.726 (traces show the design vector had no effect on faults there; the exact value fed is not known).
6. Whether revision 1.729 has ever been run, and with what results (no stored output could be tied to it); what revisions 1.727/1.728 contained.
7. Which fluid `SelFluid = 24` denotes; the option labels behind the indices `mdl_type = 2`, `interp_method = 2`, `extrap_method = 1`, `cs_type = 1` (meanings given are from knowledge of the library, not from the file).
8. The pump operating point (flow Q) — a simulation result; estimated from traces as Q ≈ 0.0030 m³/s (`6Q ≈ 0.018` per s).
9. Exact value reached by the first-second ramps of the initial levels for an arbitrary solver (traces: factor 1.0).
10. Built-in default values of parameters not stored in the file (marked *(default, not stored)*): taken from knowledge of R2024b, not from the file.
11. The values of `initWaterLevel`, `initMethaneLevel` in force during any past batch (not recorded; ≈ 2.79 inferred for the 2026-07-12 batch).
12. Whether `mine_pump_system_slide.slx` can run as saved (cross-subsystem local tags suggest not; not tested).
13. Equations inside the Simscape library components (pump, pipe, fluid) — defined by the installed library, not by the model file.
