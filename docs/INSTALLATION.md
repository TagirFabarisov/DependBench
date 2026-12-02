# Installation

## Requirements

| | |
|---|---|
| Python | 3.9 or later |
| Required packages | NumPy ≥ 1.22 and FIBlock-Python ≥ 0.3 (both installed by the commands below) |
| Optional packages | only for the parts that name them: Gymnasium, Matplotlib and ipywidgets, pandas and NetworkX, and the libraries of three examples |
| Operating system | any on which Python and NumPy run; see "What has been tested" for what was actually checked |
| For the Simulink implementation only | MATLAB R2024b with Simulink and Stateflow, and the MATLAB FIBlock toolbox; see [`../simulink/README.md`](../simulink/README.md) |

`import dependbench` needs NumPy and FIBlock-Python and nothing else; no optional package is ever imported by the simulator.

## Install

FIBlock-Python is not on the Python Package Index, so it is installed from its public repository first. Then DependBench
is installed from a copy of this repository (the folder that contains `pyproject.toml`).

```bash
python -m venv .venv                      # a separate environment is recommended
source .venv/bin/activate                 # Windows: .venv\Scripts\activate
python -m pip install "fiblock @ git+https://github.com/TagirFabarisov/FIBlock-Py"
python -m pip install .
```

The first command needs `git`. Without it, download or clone FIBlock-Python and install it from its folder:
`python -m pip install /path/to/FIBlock-Py`.

DependBench requires FIBlock-Python 0.3 or later: version 0.3.0 corrected how randomly timed faults are sampled, so results
with randomly timed faults are not comparable with those of FIBlock-Python 0.2. Every result records the versions of
both packages that produced it (`result.provenance`).

## Check that it worked

```bash
python scripts/check_installation.py
```

prints the versions and ends with `installation check: passed`. It runs one execution and compares it with its
documented value (48.574655 m³ of water removed for seed 1), runs four executions in this process and in two worker
processes, saves and loads a result, and stores and reuses a small sweep. It takes a few seconds.

By hand, the same first check:

```python
import dependbench as dbench
result = dbench.simulate(seed=1)
print(result.metrics["water_removed_m3"])           # 48.574655...
```

**A number you can verify with a pocket calculator.** With station volume `V = 300 m³`, fresh-air flow `Q = 0.9 m³/s`,
background methane `q = 0.0045 m³/s`, no release events and an initial concentration of zero, the methane
concentration follows `V dc/dt = q − (Q + q) c`, so `c(t) = q/(Q+q) · (1 − exp(−(Q+q) t / V))`. At `t = 600 s` this
is **0.41601 %** by volume; the equilibrium is 0.49751 %.

```python
r = dbench.simulate(conditions=dbench.Conditions(horizon_s=600.0, stochastic_releases=False, initial_methane_pct=0.0),
                seed=1, record=["methane.concentration_pct"])
print(r.signal("methane.concentration_pct")[1][-1])  # 0.41601...
```

## Optional packages

| Extra | Installs | Needed for |
|---|---|---|
| `test` | pytest | running the test suite |
| `gym` | Gymnasium | `dependbench.adapters.gym` (design selection as an environment); `examples/06` |
| `viz` | Matplotlib, ipywidgets | `dependbench.viz` (plots, schematic, notebook panel); `examples/12`, `examples/viewer.ipynb` (the panel also needs a Jupyter front end) |
| `tables` | pandas, NetworkX | `dbench.to_frame`, `dbench.to_networkx`; `examples/16` |
| `rl` | Gymnasium, Stable-Baselines3 (which installs PyTorch) | `examples/13` |
| `optuna` | Optuna | `examples/14` |
| `stl` | RTAMT | `examples/15` |

```bash
python -m pip install ".[gym,viz,tables]"         # several at once
python -m pip install ".[rl,optuna,stl]"          # the libraries of examples 13 to 15
```

An example or function whose package is missing says which package to install and does nothing else. Installing a
library by its own name (`python -m pip install optuna`) is equivalent to installing the extra.

The notebook `examples/viewer.ipynb` additionally needs a Jupyter front end, which no extra installs:
`python -m pip install ".[viz]" jupyterlab`, then `jupyter lab examples/viewer.ipynb`.

## The tests

```bash
python -m pip install ".[test]"
python -m pytest
```

Tests of optional parts are skipped when their packages are absent. The code blocks of `README.md`,
`docs/HOW_TO_USE.md`, `docs/RESEARCH_WORKFLOWS.md` and `docs/INTEGRATIONS.md` are executed by the tests, as are the
numbered examples.

## What has been tested

Three different statements, kept apart:

**Executed and passed** (clean environment, package built and installed as a wheel, tests run from a folder outside
the source tree):

| Python | NumPy | Installed from wheel / from source distribution | Check script | Tests, required packages only | Tests with `gym`, `tables`, `viz` | Examples 13 to 15 with their libraries |
|---|---|---|---|---|---|---|
| 3.9.6 | 2.0.2 | yes / yes | passed | 144 passed, 13 skipped | 192 passed, 6 skipped | in the development environment: all pass (see below) |
| 3.10.22 | 2.2.6 | yes / yes | passed | 144 passed, 13 skipped | 192 passed, 6 skipped | not run |
| 3.11.18 | 2.4.6 | yes / yes | passed | 144 passed, 13 skipped | 192 passed, 6 skipped | not run |
| 3.12.16 | 2.5.5 | yes / yes | passed | 144 passed, 13 skipped | 192 passed, 6 skipped | all pass (13 tests) |
| 3.13.18 | 2.5.5 | yes / yes | passed | 144 passed, 13 skipped | 192 passed, 6 skipped | 13 and 14 pass; 15 cannot be installed (RTAMT) |
| 3.14.10 | 2.5.5 | yes / yes | passed | 144 passed, 13 skipped | 192 passed, 6 skipped | 13 and 14 pass; 15 cannot be installed (RTAMT) |

All on macOS 26.6 (Apple silicon, arm64), 2 December 2026, package 0.5.0 with FIBlock-Python 0.3.1 as installed from
its public repository. Each row is a new environment containing nothing but what the install commands of this page
bring. The skipped tests are those of optional parts whose packages are absent in that column. In every row the
execution of seed 1 gave the same values to the last digit (48.57465536330982 m³ removed, peak methane
1.9429722275228565 %) and the same identifiers. With all optional packages installed (the development environment,
Python 3.9.6) all 198 tests pass. The same runs made the day before, with the package under its former name RiskCPS
and FIBlock-Python 0.3.0, gave the same values and identifiers.

**RTAMT and Python 3.13 or later.** RTAMT 0.4.10, the temporal-logic library of example 15, declares that it needs
Python earlier than 3.13, so `pip install ".[stl]"` fails there, and so does any command that names `stl` together
with other extras. On Python 3.13 and 3.14 use `python -m pip install ".[rl,optuna]"`. Nothing else is affected.

**The Simulink implementation** has been run only with MATLAB R2024b (Update 6) on the same machine, with the MATLAB
FIBlock toolbox of `github.com/TagirFabarisov/FIBlock` (see `../simulink/README.md`). Nothing is claimed for other
MATLAB releases or operating systems.

**Executed on GitHub's machines** (`.github/workflows/tests.yml`, run of 1 December 2026 for commit `cab877c`, when the
package still had its former name): the
same procedure — both packages built, installed into a clean interpreter, tests run from a folder outside the source,
the check script, then the tests with the optional packages — passed on **Linux with Python 3.10 to 3.14** and on
**Windows with Python 3.10 to 3.14**, and the tests of the library examples passed on Linux with Python 3.12. The
check script compares the execution of seed 1 with its documented value to six decimals, so that value was reproduced
on both systems. On GitHub's macOS machines Python 3.14 passed; the Python 3.10 job never obtained a machine (they
are few), which GitHub reports as a failed run although no test failed. macOS is covered by the table above.

**Not tested.** Python implementations other than CPython; 32-bit systems; NumPy 1.x.

What is guaranteed about repeatability: the same arguments give the same result in any process and for any number of
worker processes on one installation (verified). Across the Python and NumPy versions of the table the execution of seed 1 gave the same values to the last digit;
on Linux and Windows the documented value of seed 1 was reproduced to six decimals (digit-for-digit equality across
operating systems was not examined, which is why stored reference values are compared within a tolerance).

## Common problems

| Symptom | Cause and remedy |
|---|---|
| `No matching distribution found for fiblock` | FIBlock-Python was not installed first; run the first install command |
| `BrokenProcessPool`, or the script starts several times, when using `workers=` | on macOS and Windows worker processes import your script: put the call under `if __name__ == "__main__":`, and run the script from a file, not through standard input |
| `InvalidFaultConfiguration ... cannot be sent to worker processes` | the fault configuration, the controller or the function given as `compute` is defined inside another function; define it at the top level of a module, or use `workers=1` |
| `SignalNotRecorded` | signals are kept only on request: run with `record="all"` or `record=[names]` |
| `UnavailableInjectionPoint` | the point does not exist in this architecture (for example a link of the other topology); list them with `dbench.injection_points(architecture)` |
| `MissingOptionalDependency` | install the extra named in the message |
| the notebook panel does not appear | it needs a Jupyter front end with ipywidgets enabled |

## Versions and reproducibility

- The package version is `dependbench.__version__`; the physical model has its own version (`minepump_v2_illustrative` 2.0),
  recorded in every result.
- For a campaign whose results are to be repeated, record the exact environment as `paper/requirements-complete.txt` does,
  not only the ranges of `pyproject.toml`.
