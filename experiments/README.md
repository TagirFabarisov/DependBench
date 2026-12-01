# Experiments of the paper

This folder is the entry point for reproducing the experiments reported in the RiskCPS paper.

**Status.** The experiments are being specified. No experiment script and no result is in this folder yet; nothing
here should be read as a result. What exists now is the software environment in which they will be run and the
conventions they will follow, so that the folder can be filled without changing how it is used.

## The software environment

Two files record it, apart from the requirements of the package itself (`pyproject.toml` allows ranges of versions;
these files do not):

- `requirements.txt`: the packages the experiments use directly, with exact versions, and FIBlock-Python at a named
  commit of its public repository;
- `requirements-complete.txt`: those and every package they bring with them (41 in all), as found in a new
  environment built from the first file, with the Python version (3.9.6) and the platform in its heading.

To build the environment and check it, with Python 3.9 (the first two numbers of the Python version must agree):

```bash
python3.9 -m venv .venv-experiments
.venv-experiments/bin/python -m pip install -r experiments/requirements-complete.txt
.venv-experiments/bin/python -m pip install --no-deps .
.venv-experiments/bin/python experiments/check_environment.py
```

`check_environment.py` compares the Python version, the version of every recorded package and the commit of
FIBlock-Python with the record, runs one reference execution, and ends with `environment check: passed` and status 0
only if all of it agrees. On Windows the interpreter is `.venv-experiments\Scripts\python`. The download is about
100 MB (PyTorch) and takes one to two minutes.

The record describes the environment as it is now, before any experiment has been run. If the experiments are run in
another environment (for example a newer Python), both files are renewed from that environment, as the heading of
`requirements-complete.txt` says, and this page is corrected; the results then carry the versions in their own
`provenance` in any case. Operating systems other than macOS on Apple silicon are not excluded, but the record was
made there and some packages (PyTorch in particular) are distributed as different files per system.

## How each experiment will be provided

- one script per experiment, run by one command, with its settings (architectures or design-space restrictions,
  operating conditions, fault scenarios, seeds, budgets) at the top of the script or in a plain-data file beside it;
- results written under `experiments/results/<experiment>/` by `riskcps.run_sweep(out=...)`, so that an interrupted
  run continues and nothing is computed twice;
- one script per figure and table of the paper, reading those results;
- the numbers quoted in the paper stored beside the scripts, with the tolerance within which a repetition is expected
  to agree, and the measured running time.

## What identifies a result

Every execution carries, in its table row and in its stored result: the package version and the model profile with
its version; the FIBlock-Python version; the Python and NumPy versions and the platform; the architecture identifier
and every decision; the conditions and the identifier of the generated environment; the fault scenario as plain data;
the seed and the fault seed; and, if a controller of the user's was used, its name. `result.provenance`,
`result.faults.campaign_spec` and `riskcps.Sweep.table()` are the places to read them.

## The Simulink side

Architectures selected in Python are taken to the Simulink implementation with
`riskcps.adapters.simulink.export_transfer` and `simulink/run_riskcps_transfer.m`
(see `../docs/SIMULINK_PYTHON_CORRESPONDENCE.md`).
