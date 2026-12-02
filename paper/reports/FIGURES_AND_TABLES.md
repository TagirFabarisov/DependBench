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
| **`figures/generated/fig_python_simulink_final.pdf`** (Figure 2 of Section 4.3), panel (a) | `make_final_figures.py`, `structure_graph()` | `data/matched_executions/selected_F4__A2__graph.json` (the structure graph of A2 as exported by `dependbench.graph`) | `experiments/run_matched.py` |
| the same, panel (b) | `make_final_figures.py`, `read_simulink_model()` and `simulink_structure()` | `simulink/dependbench_minepump.slx` (the model file itself: subsystems, blocks, connections, variant subsystems and their choices, FIBlock fault-injection blocks, the Stateflow chart); `data/simulink/transfer_F0.json` (the decisions of A2 as exported to Simulink, which select the two variant choices); `data/simulink/parameters_A2.json` (the parameters the Simulink side resolved for A2) | `simulink/build_dependbench_model.m` (the model), `experiments/export_for_simulink.py`, `experiments/run_simulink_transfer.m` |
| `tables/experimental_settings.{csv,tex}` | `main()` | `configs/campaign.json` | — |
| `tables/selected_architectures.{csv,tex}` | `main()` | `data/reevaluation/selection.json` | `experiments/run_reevaluation.py` |
| `tables/reevaluation_overall.{csv,tex}`, `reevaluation_by_scenario.csv`, `temporal_properties.{csv,tex}`, `paired_differences.csv`, `exploration_vs_reevaluation.csv` | `main()` | `data/reevaluation/evaluations/*.json.gz` | `experiments/run_reevaluation.py` |
| `tables/controlled_comparisons.csv` | `main()` | the same store and `data/reevaluation/comparisons.json` | `experiments/run_comparisons.py` |
| `tables/additional_faults.csv` | `main()` | `data/additional_faults/` | `experiments/run_comparisons.py` |
| `tables/simulink_transfer.csv`, `simulink_transfer_executions.csv` | `main()` | `data/simulink/transfer_*.json` (Python side), `results_*.json` (Simulink side) | `experiments/export_for_simulink.py`, `experiments/run_simulink_transfer.m` |

Compact data sets written for readers who do not want to open the per-architecture files:
`data/exploration/architectures.csv` (one row per explored architecture) and `data/reevaluation/executions.csv.gz`
(one row per execution of every re-evaluated architecture and comparison variant).

The Simulink diagrams themselves are not exported as figures by a script: the model is `simulink/dependbench_minepump.slx`,
instantiated for each transferred architecture from `data/simulink/transfer_*.json`; the parameters it resolved for
each are in `data/simulink/parameters_<label>.json`.

**How the Simulink panel of the second figure is made.** It is drawn by the script from the model file, not taken as a
screenshot: an `.slx` file is a zip archive of XML, and `read_simulink_model()` reads from it the seven top-level
subsystems, the blocks inside each, every connection (followed through the ports of the subsystems), the two variant
subsystems with all their choices, the number of FIBlock fault-injection blocks inside each block, and which block
contains the Stateflow chart. The choices that are active for A2 are taken from the architecture exported to Simulink
(`shared`, `local`), exactly as `run_dependbench` selects them for an execution; the model file itself stores the default
choices. The positions of the frames, boxes and lines are chosen by the script; the content is not: the script stops
with an error if the subsystems, blocks or connections it draws differ from those in the model file. Block names are
the model's, with underscores written as spaces; the two blocks of the interlock are shown as "interlock sensor" and
"interlock gate" (`methane_interlock_sensor`, `methane_interlock_gate`). No MATLAB is needed and nothing is simulated.

Both final figures are 3.33 in wide and are vector graphics throughout; PNG previews are written beside them.
