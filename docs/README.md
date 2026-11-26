# RiskCPS documentation

Everything a user of RiskCPS needs is in this folder. Start with the guide.

| Document | What it is |
|---|---|
| [HOW_TO_USE.md](HOW_TO_USE.md) | **Start here.** The developer guide: installation, architecture, conditions, running simulations, fault injection, results and signals, your own evaluation, connecting a search method, reproducibility, errors and limitations, a complete example. Every code block in it is executed by the tests. |
| [RESEARCH_WORKFLOWS.md](RESEARCH_WORKFLOWS.md) | the structure graph and the one vocabulary of component names, fault scenarios as plain data, sweeps, comparison of two executions, signals on one time grid, tables and files, a controller of your own. Every code block in it is executed by the tests. |
| [VISUALISATION.md](VISUALISATION.md) | optional: plots, a schematic of the built architecture, a notebook panel |
| [INTEGRATIONS.md](INTEGRATIONS.md) | optional: connecting reinforcement-learning, optimisation and temporal-logic monitoring libraries, pandas and NetworkX |
| [SIMULINK_PYTHON_CORRESPONDENCE.md](SIMULINK_PYTHON_CORRESPONDENCE.md) | the MATLAB/Simulink implementation of the same exemplar (`../simulink/`): what the two implementations have in common and where they legitimately differ |
| [API.md](API.md) | the public interface in compact form: functions, classes, result structure, errors |
| [REFERENCE_TABLES.md](REFERENCE_TABLES.md) | every model parameter with unit and status, operating scenarios, architecture decisions, the 27 injection points, all signals, all metrics. Generated from the code (`python scripts/make_reference_tables.py`). |
| [PHYSICAL_MODEL.md](PHYSICAL_MODEL.md) | the equations, the timing of events and samples, the assumptions |
| [FIBLOCK_QUICKSTART.md](FIBLOCK_QUICKSTART.md) | fault injection with FIBlock-Python in two pages |
| [SCENARIOS_AND_FAULTS.md](SCENARIOS_AND_FAULTS.md) | operating scenarios and sample fault configurations to copy |
| [LIMITATIONS.md](LIMITATIONS.md) | what the model is not: illustrative parameters, simplifications, no validation, no regulatory claim |

Runnable programs are in `../examples/` (`01` … `16`, and a notebook); `09` and later cover the functions added in
version 0.4.0, and `12` … `16` need optional packages.

Not documentation of the software: `../records/` holds development records (the historical version 1.0 specification,
an audit of an earlier state, earlier reports) and measured evidence (benchmark, behaviour digests, installation
check, test logs). Where a record differs from the documents above, the documents above describe the software.
