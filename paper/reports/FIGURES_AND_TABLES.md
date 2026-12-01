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
