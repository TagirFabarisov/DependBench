# Experiments of the paper (Section 4)

One engineering investigation of the mine-pump CPS with DependBench: a search over 16 design decisions with two external
libraries that share one evaluation procedure, re-evaluation of selected architectures on independent seeds,
controlled comparisons, additional fault investigations, performance measurements, and transfer to Simulink.
The specification is in `reports/EXPERIMENT_SPECIFICATION.md`; every setting is in `configs/campaign.json`.

The requirements P1 to P4, the objective J and its weights are illustrative choices of this investigation. They are
not part of DependBench, not a general measure of dependability, and not mining-industry requirements. The two searches demonstrate the
integration with two libraries; they are not a comparison of the two methods.

The results are summarised in `reports/EXPERIMENT_REPORT.md`; where each figure and table comes from is in `reports/FIGURES_AND_TABLES.md`.

## Commands (from the repository root)

Software. The experiments were run in the environment recorded in `requirements-complete.txt` (every package with
its exact version, Python 3.9.6, macOS on Apple silicon; `requirements.txt` lists the packages used directly). To
build it and check it (the first two numbers of the Python version must agree; about 100 MB of downloads):

```bash
python3.9 -m venv .venv-paper
.venv-paper/bin/python -m pip install -r paper/requirements-complete.txt
.venv-paper/bin/python -m pip install --no-deps .
.venv-paper/bin/python paper/check_environment.py      # ends with "environment check: passed"
```

Provenance of the stored results. Every stored evaluation records the versions of the packages, the platform, the
commit of this repository and a hash of the experiment scripts. The campaign was run from a working copy of the
repository (package source identical to commit `d885457`; the commits made during the campaign changed tests and the
test procedure only), with FIBlock-Python 0.3.1 installed in place from its repository (library source of commit
`cc4aa1c`). For an environment installed that way `check_environment.py` cannot read the FIBlock-Python commit and
says so.

The exemplar was renamed from RiskCPS to DependBench on 2 December 2026, after the campaign. The stored data were
produced under the former name and are kept as produced: they record the package as `riskcps` 0.5.0, their format
names start with `riskcps-`, and the hash they carry is that of the experiment scripts before the renaming. Nothing
but names changed: DependBench 0.5.0 gives the same executions with the same identifiers, so every stored execution is
reproduced by the present scripts from its architecture, condition, fault scenario and seed.

The tables and figures can be regenerated from the stored data in any environment with DependBench, pandas and
Matplotlib; only repeating the simulations needs the recorded one (and RTAMT needs Python 3.12 or earlier).

```bash
python -m pytest paper/tests -q                       # the temporal-property monitors against hand-calculated traces
python paper/run_all.py --smoke --workers 4           # every implemented stage with a very small budget, under a minute
python paper/run_all.py --workers 10                  # the complete campaign (about two hours on ten cores)
python paper/run_all.py --workers 10                  # the same command again continues an interrupted campaign
```

On macOS, put `caffeinate -i` in front of a long run so that the computer does not go to sleep.

**Resumption.** Each evaluated architecture is one file in `data/<stage>/evaluations/`. A search that is started again
begins from its seed and reads every architecture it already evaluated from those files, so it produces the sequence
of proposals of an uninterrupted run and simulates only what is missing. At most the architecture being evaluated at
the moment of the interruption is lost.

**Progress.** `data/logs/status.json` (stage states), `data/logs/optuna.log`, `ppo.log`, `reevaluation.log`.

## Stages

| Stage | Script | Output |
|---|---|---|
| 1 Exploration: Optuna (TPE) and Stable-Baselines3 (PPO), 256 proposals each, 4 conditions × 5 fault scenarios × seeds 1–16 per architecture | `experiments/run_search.py` | `data/exploration/` |
| 2 Selection of up to 8 architectures and re-evaluation on seeds 1001–1256 | `experiments/run_reevaluation.py` | `data/reevaluation/` |
| 3 Controlled comparisons (17 variants of the default architecture, same panel and seeds) and additional fault investigations (interlock under a second fault; intermittent communication loss) | `experiments/run_comparisons.py` | `data/reevaluation/`, `data/additional_faults/` |
| 4 Matched executions with complete signals, chosen by a documented rule | `experiments/run_matched.py` | `data/matched_executions/` |
| 5 Performance of the evaluation procedure | `experiments/run_performance.py` | `data/performance/` |
| 6 Tables | `analysis/build_tables.py` | `tables/`, `data/exploration/architectures.csv`, `data/reevaluation/executions.csv.gz` |
| 7 Figures | `figures/scripts/make_figures.py` | `figures/generated/` |
| Transfer to Simulink (needs MATLAB R2024b and the MATLAB FIBlock toolbox; not part of `run_all.py`) | `experiments/export_for_simulink.py`, then in MATLAB `experiments/run_simulink_transfer.m` | `data/simulink/` |

The two figures of Section 4.3 are made by `python paper/figures/scripts/make_final_figures.py` from stored data and,
for the Simulink panel, from the model file itself (`figures/generated/fig_results_final.pdf`,
`fig_python_simulink_final.pdf`).

Stages 6 and 7 read stored data only: `python paper/analysis/build_tables.py && python paper/figures/scripts/make_figures.py`
regenerates every table and figure without any simulation.

## Files

| File | What it is |
|---|---|
| `configs/campaign.json` | conditions, fault scenarios, design space and fixed values, requirements, objective, seeds, budgets |
| `experiments/evaluation.py` | **the one evaluation procedure** used by every stage; the store of evaluated architectures |
| `experiments/monitors.py` | P1 to P4 with RTAMT; alignment of the signals; treatment of the finite horizon; what the robustness values mean |
| `tests/test_monitors.py` | the monitors on traces with outcomes known by hand, and against DependBench's own metrics on actual executions |

## What one stored evaluation contains

`data/*/evaluations/<architecture id>.json.gz`: the 16 decisions and the fixed values; the panel (conditions, fault
scenarios, seeds); versions, platform, source commit and a hash of the experiment code; and a table with one row per
execution: condition, fault scenario, seed, execution identifier, environment identifier, the physical quantities,
the outcomes of the four properties (verdict by RTAMT, verdict computed directly, robustness, trigger counts,
vacuity, longest delay), and the fault evidence (resolved injection point, activation interval, number of modified
values). No signals are stored at this stage.
