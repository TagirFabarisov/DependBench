# Examples

Every script runs on its own from a clean process (`python examples/01_nominal.py`) and accepts `--quick` for a
shorter run. They are meant to be read in this order; each group builds on the one before.

All examples import the package as `import dependbench as dbench` and call it through that short name
(`dbench.simulate(...)`, `dbench.Architecture(...)`); the short name is only a convention.

**Every objective, reward and requirement that appears in an example is defined inside that example file** and is only
an illustration. DependBench defines none.

## 1. First steps (NumPy and FIBlock-Python only)

| Script | What it shows | Look at |
|---|---|---|
| `01_nominal.py` | one execution: architecture, conditions, signals, metrics, versions | the metrics table; the water and methane balance residuals are zero |
| `02_fiblock_fault.py` | the injection points; a sensor fault; the difference between configured, activated and effective | the two lines of fault evidence (one fault effective, one activated without effect); the two refused faults at the end |
| `03_ventilation_fault.py` | a fault on a physical process: degraded air flow | the same methane source in both executions, different concentration |
| `04_matched_pair.py` | the same environment with and without a fault, for two expiry policies | the columns "nominal" and "faulty" per seed |
| `08_batch_and_save.py` | many seeds, serially and in parallel; saving and loading a result | "identical results per seed: True" |

## 2. Research workflows (NumPy and FIBlock-Python only)

| Script | What it shows | Look at |
|---|---|---|
| `07_user_defined_evaluation.py` | quantities and requirements written by the user on returned signals | the two requirements defined in the file |
| `10_sweep_and_export.py` | a sweep over architectures, conditions, fault scenarios and seeds as matched pairs; tables and files | the second call reuses everything from disk |
| `11_compare_executions.py` | fault activation, direct modification, observed difference and structural connectivity, kept apart | the order in which components start to differ |
| `09_custom_controller.py` | decision logic of your own in place of the built-in controller logic | the states recorded for the two controllers |

## 3. Connecting other methods and libraries

| Script | Needs | What it shows |
|---|---|---|
| `05_external_dse.py` | – | a random search through the plain-data interface |
| `06_gym_design.py` | Gymnasium | the design-selection environment with random actions |
| `13_reinforcement_learning_library.py` | Gymnasium, Stable-Baselines3 | the environment checked by Gymnasium and used in a standard training loop |
| `14_optimisation_library.py` | Optuna | the design space declared to an optimisation library; one and two objectives |
| `15_temporal_logic_monitor.py` | RTAMT | a requirement in signal temporal logic evaluated on recorded signals |
| `16_pandas_and_networkx.py` | pandas, NetworkX | sweep tables as data frames; the structure graph |

`05` and `06` are the smallest forms of what `14` and `13` do with established libraries; read the small one first.
A script whose library is missing prints which package to install and stops without an error.

## 4. Seeing executions

| Script | Needs | What it shows |
|---|---|---|
| `12_plots_and_schematic.py` | Matplotlib | plots of one execution and of a matched pair, the schematic at two times, a timeline, a small sweep |
| `viewer.ipynb` | Matplotlib, ipywidgets, Jupyter | the same in a notebook panel: choose architecture, conditions and faults, run, inspect |

Installing the optional packages: `python -m pip install ".[gym,viz,tables]"`, and for the three library examples
`python -m pip install ".[rl,optuna,stl]"` (see [../docs/INSTALLATION.md](../docs/INSTALLATION.md)).
