# Contributing

## Setting up

```bash
python -m venv .venv
.venv/bin/pip install -e /path/to/FIBlock-Py
.venv/bin/pip install -e ".[test,gym,study]"
.venv/bin/python -m pytest
```

The tests run against the installed packages; no import path is added anywhere.

## Rules that keep the benchmark what it is

1. **The core stays independent.** Nothing under `riskcps/` outside `requirements/`, `studies/`, `adapters/`, `viewer*/`
   may import those packages, an optimiser, a learning library or a reward. `simulate` evaluates no requirement.
2. **One simulation path.** New front ends call `simulate`, `simulate_pair` or `simulate_many`; they do not build systems.
3. **FIBlock does the faults.** No fault type, event or effect is defined in RiskCPS. New behaviour of a component under
   a fault belongs to the component; new kinds of fault belong upstream in FIBlock.
4. **No hidden numbers.** A quantity that influences dynamics has a name, a unit, a status and a rule in
   `riskcps/profiles.py` (or is a field of `Architecture` / `Conditions`), and appears in `docs/REFERENCE_TABLES.md`
   (regenerate with `python scripts/make_reference_tables.py`).
5. **A change of an equation, a stochastic law or a parameter value is a new physical-model version.** Bump the
   profile's `version`, say so in `CHANGELOG.md`, and do not relabel earlier results. Parameter values are scientific
   decisions of the project's researchers, not implementation details; do not choose them to make an architecture pass.
6. **Tests state what they verify.** Reference values are computed independently of the code under test. A test is not
   weakened to make it pass.
7. **Claims follow evidence.** Documentation says "verified" only for what a test or a measurement in this repository
   shows, and never "validated" for the physical parameters.

## Useful commands

```bash
python -m pytest tests/test_physics.py            # PHY-01 .. PHY-09
python -m pytest -k "FI0 or scenario"             # fault connection
python scripts/benchmark.py --quick               # performance
python scripts/make_reference_tables.py --check   # are the generated tables up to date?
```
