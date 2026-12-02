# Where every figure and table comes from

All figures are written by `paper/figures/scripts/make_figures.py`, all tables by `paper/analysis/build_tables.py`.
Both read stored data only; neither runs a simulation. Settings of every experiment: `paper/configs/campaign.json`.

| Output | Function | Reads | Data produced by |
|---|---|---|---|
| `figures/generated/exploration_scatter.pdf` | `exploration()` | `data/exploration/architectures.csv`, `data/reevaluation/selection.json` | `experiments/run_search.py` (both searches), `experiments/run_reevaluation.py` |
| `figures/generated/search_trajectories.pdf` | `exploration()` | `data/exploration/first_run_logs/{optuna,ppo}_proposals.jsonl` | `experiments/run_search.py` |
| `figures/generated/variability_distributions.pdf` | `variability()` | `data/reevaluation/executions.csv.gz` | `experiments/run_reevaluation.py` |
| `figures/generated/event_frequencies.pdf` | `variability()` | `tables/reevaluation_by_scenario.csv` | same |
| `figures/generated/exploration_vs_reevaluation.pdf` | `variability()` | `tables/exploration_vs_reevaluation.csv` | both of the above |
| `figures/generated/controlled_comparisons.pdf` | `comparisons()` | `tables/controlled_comparisons.csv` | `experiments/run_comparisons.py` |
| `figures/generated/matched_<case>.pdf` (five cases; each with the structure graphs of its two architectures) | `matched()` | `data/matched_executions/` (`matched_executions.json`, `*.npz`, `*__graph.json`) | `experiments/run_matched.py` |
| `figures/generated/performance.pdf` | `performance()` | `data/performance/performance.json` | `experiments/run_performance.py` |
| **`figures/generated/fig_results_final.pdf`** (Figure 1 of Section 4.3), panel (a) | `make_final_figures.py`, `results()` | `data/exploration/architectures.csv` (481 architectures: mean hazardous energization, mean flooding, mean energy, interlock), `data/reevaluation/selection.json` (which five are A1–A5, with their exploration values) | `experiments/run_search.py`, `experiments/run_reevaluation.py` |
| the same, panel (b) | `results()` | `tables/controlled_comparisons.csv`: group "local methane interlock", fault scenario F2, variants `base`, `command_keep_last`, `command_keep_last+interlock` (mean flooding; executions with hazardous energization of 1,024) | `experiments/run_comparisons.py` |
| the same, panel (c) | `results()` | `tables/additional_faults.csv`: group `interlock_architectures`, architectures A2 and A3, scenarios D0–D5 (executions with hazardous energization of 256) | `experiments/run_comparisons.py` |
| **`figures/generated/fig_python_simulink_final.pdf`** (Figure 2 of Section 4.3), panel (a) | `make_final_figures.py`, `structure_graph()` | `data/matched_executions/selected_F4__A2__graph.json` (the structure graph of A2 as exported by `riskcps.graph`) | `experiments/run_matched.py` |
| the same, panel (b) | `python_simulink()` | `data/simulink/diagram_A2/top.pdf`, `sensor_communication_active.pdf`, `methane_interlock_active.pdf`, checked against `diagram_A2.json` | `figures/scripts/export_simulink_diagram.m`, which reads `data/simulink/transfer_F0.json` |
| `tables/experimental_settings.{csv,tex}` | `main()` | `configs/campaign.json` | — |
| `tables/selected_architectures.{csv,tex}` | `main()` | `data/reevaluation/selection.json` | `experiments/run_reevaluation.py` |
| `tables/reevaluation_overall.{csv,tex}`, `reevaluation_by_scenario.csv`, `temporal_properties.{csv,tex}`, `paired_differences.csv`, `exploration_vs_reevaluation.csv` | `main()` | `data/reevaluation/evaluations/*.json.gz` | `experiments/run_reevaluation.py` |
| `tables/controlled_comparisons.csv` | `main()` | the same store and `data/reevaluation/comparisons.json` | `experiments/run_comparisons.py` |
| `tables/additional_faults.csv` | `main()` | `data/additional_faults/` | `experiments/run_comparisons.py` |
| `tables/simulink_transfer.csv`, `simulink_transfer_executions.csv` | `main()` | `data/simulink/transfer_*.json` (Python side), `results_*.json` (Simulink side) | `experiments/export_for_simulink.py`, `experiments/run_simulink_transfer.m` |

Compact data sets written for readers who do not want to open the per-architecture files:
`data/exploration/architectures.csv` (one row per explored architecture) and `data/reevaluation/executions.csv.gz`
(one row per execution of every re-evaluated architecture and comparison variant).

The Simulink diagrams themselves are not exported as figures by a script: the model is `simulink/riskcps_minepump.slx`,
instantiated for each transferred architecture from `data/simulink/transfer_*.json`; the parameters it resolved for
each are in `data/simulink/parameters_<label>.json`.

**How the Simulink diagrams of the second figure were obtained.** `figures/scripts/export_simulink_diagram.m` reads
architecture A2 from the stored transfer file, selects the two variant subsystems from its decisions as an execution
does, puts the parameters resolved for it into the model workspace, updates the diagram (compiled, not simulated) and
prints it. No simulation is run and the model file is not saved. `diagram_A2.json` records the active variants
(`shared`, `local`), the pump's rated flow (0.03 m³/s, the large pump) and that nothing was simulated. Each diagram is
stored twice: `*_as_displayed.pdf` exactly as the model shows it, and `*.pdf` with display settings for print (the
miniature previews of subsystem contents off, port labels on subsystem blocks hidden, names of port blocks hidden
below the top level, larger font for block names, the explanatory note at the top of the top level left out). The
figure uses the second form; structure, variants and parameters are identical in both. The top level is the same
for every architecture; what makes the model that of A2 is the pair of active variants shown beneath it and the
parameters (`data/simulink/parameters_A2.json`).

Both final figures are 3.33 in wide. `fig_python_simulink_final.pdf` is assembled with `pdflatex` from vector files
(`pdfcrop` and `pdfinfo` are used as well); PNG previews are written beside both.
