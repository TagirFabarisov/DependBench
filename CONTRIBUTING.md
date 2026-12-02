# Contributing

## Setting up

```bash
python -m venv .venv
.venv/bin/pip install -e /path/to/FIBlock-Py
.venv/bin/pip install -e ".[test,gym]"
.venv/bin/python -m pytest
```

The tests run against the installed packages; no import path is added anywhere.

## Rules that keep the benchmark what it is

1. **DependBench runs the system and reports what happened; it evaluates nothing.** No requirement, monitor, objective,
   reward, qualification procedure or study protocol belongs in this package, in the adapters included. Such things
   live with the method that uses DependBench. Nothing outside `dependbench/adapters/` may import an adapter, an optimiser or a
   learning library.
2. **One simulation path.** New front ends call `simulate`, `simulate_pair` or `simulate_many`; they do not build systems.
3. **FIBlock does the faults.** No fault type, event or effect is defined in DependBench. New behaviour of a component under
   a fault belongs to the component; new kinds of fault belong upstream in FIBlock.
4. **No hidden numbers.** A quantity that influences dynamics has a name, a unit, a status and a rule in
   `dependbench/profiles.py` (or is a field of `Architecture` / `Conditions`), and appears in `docs/REFERENCE_TABLES.md`
   (regenerate with `python scripts/make_reference_tables.py`).
5. **A change of an equation, a stochastic law or a parameter value is a new physical-model version.** Bump the
   profile's `version`, say so in `CHANGELOG.md`, write new reference executions
   (`python scripts/make_reference_executions.py`), and do not relabel earlier results. There is one maintained model;
   an earlier one is not kept alongside it (it is in the Git history). Parameter values are scientific
   decisions of the project's researchers, not implementation details; do not choose them to make an architecture pass.
6. **Tests state what they verify.** Reference values are computed independently of the code under test. A test is not
   weakened to make it pass.
7. **Claims follow evidence.** Documentation says "verified" only for what a test or a measurement in this repository
   shows, and never "validated" for the physical parameters.
8. **The guide runs.** Every Python block of `docs/HOW_TO_USE.md` is executed by `tests/test_how_to_use.py`, in order.
   When the interface changes, change the guide in the same step; do not mark a block as not to be run.

## Useful commands

```bash
python -m pytest tests/test_physics.py            # PHY-01 .. PHY-09
python -m pytest -k "FI0 or scenario"             # fault connection
python scripts/benchmark.py --quick               # performance
python scripts/make_reference_tables.py --check   # are the generated tables up to date?
python scripts/behaviour_digests.py --out before.json      # before reorganising code ...
python scripts/behaviour_digests.py --compare before.json  # ... and after: must report 0 differences
```
