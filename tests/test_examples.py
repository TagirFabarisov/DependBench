"""The numbered examples 01 to 11 run from a clean process with public imports only, and print the things they are
meant to show (the structure of the output, not stochastic values). Examples 12 to 16 need optional packages and
are exercised by tests/test_viz.py and tests/test_integrations.py."""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
EXPECTED = {
    "01_nominal.py": ["model profile : minepump_v2_illustrative", "sump.level_m", "pump.energized", "pump.discharge_m3_s",
                      "methane.concentration_pct", "water_removed_m3", "pump_electrical_energy_kwh", "DependBench evaluates nothing"],
    "02_fiblock_fault.py": ["methane_sensor.reading_pct", "configured=True activated=True effective=True",
                            "configured=True activated=True effective=False", "fault flag 'methane_bias'", "UnsupportedFaultAtPoint",
                            "UnknownInjectionPoint"],
    "03_ventilation_fault.py": ["exogenous_scenario_id", "source_event_digest", "equal: True", "emission signals identical: True",
                                "concentration paths differ: True", "balance residual"],
    "04_matched_pair.py": ["fail_safe_on_timeout", "hold_last", "what was matched", "fault configuration only", "result schema dependbench-result-1"],
    "05_external_dse.py": ["design space:", "candidate a_", "best of", "run ids", "versions"],
    "06_gym_design.py": ["action space", "observation schema", "step 1", "truncated=True"],
    "07_user_defined_evaluation.py": ["defined in this file", "longest time above 2.5 m", "response delays", "my requirement A",
                                      "my requirement B", "per seed", "DependBench evaluated none of this"],
    "08_batch_and_save.py": ["order preserved: True; identical results per seed: True", "['arrays.npz', 'manifest.json']",
                             "loaded result equals the original: True", "exogenous_scenario_id", "model_profile"],
    "09_custom_controller.py": ["{'logic': 'built-in'}", "'logic': 'user-supplied'", "same environment in both          : True",
                                "'Idle', 'Pumping'", "the interlock is independent of any controller", "defined in this file"],
    "10_sweep_and_export.py": ["Sweep(80 executions, 0 failed", "the same call again runs 0 executions and reuses 80",
                               "a matched pair shares its environment: True", "a description, not a verdict", "executions.csv",
                               "['arrays.npz', 'manifest.json']"],
    "11_compare_executions.py": ["1. fault activation", "2. direct modification", "3. observed difference", "4. structural connectivity",
                                 "samples absent in the faulty execution", "not reachable", "newly delivered: False",
                                 "Deciding what caused what, and whether it matters, is the user's"],
}
NEEDS = {"06_gym_design.py": "gymnasium"}


def test_the_numbered_examples_are_the_expected_ones():
    assert sorted(p.name for p in list(EXAMPLES.glob("0*.py")) + list(EXAMPLES.glob("1[01]_*.py"))) == sorted(EXPECTED)


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_example_runs_and_shows_what_it_should(name):
    if name in NEEDS and importlib.util.find_spec(NEEDS[name]) is None:
        pytest.skip(f"{name} needs the optional package {NEEDS[name]}")
    source = (EXAMPLES / name).read_text()
    assert "sys.path" not in source and "from dependbench.build" not in source and "dependbench.components" not in source, "public imports only"
    out = subprocess.run([sys.executable, str(EXAMPLES / name), "--quick"], capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr[-2000:]
    for text in EXPECTED[name]:
        assert text in out.stdout, f"{name}: {text!r} not in the output"
    assert "Traceback" not in out.stderr


def test_generated_reference_tables_are_up_to_date_and_the_readme_number_is_right():
    root = EXAMPLES.parent
    if not (root / "docs" / "REFERENCE_TABLES.md").exists() or not (root / "README.md").exists():
        pytest.skip("the documentation is not next to the tests (running from a copy of tests/ only)")
    check = subprocess.run([sys.executable, str(root / "scripts" / "make_reference_tables.py"), "--check"], capture_output=True, text=True)
    assert check.returncode == 0, "docs/REFERENCE_TABLES.md is out of date: run python scripts/make_reference_tables.py"
    import math
    value = 100.0 * (0.0045 / 0.9045) * (1.0 - math.exp(-(0.9045 / 300.0) * 600.0))
    readme = (root / "README.md").read_text()
    assert "does not establish" in " ".join(readme.split()) and "illustrative" in readme
    assert f"{value:.5f} %" in (root / "docs" / "INSTALLATION.md").read_text(), "the hand-checkable number of the installation guide"
    tables = (root / "docs" / "REFERENCE_TABLES.md").read_text()
    import dependbench as dbench
    for row in dbench.parameter_table():
        assert f"`{row['parameter']}`" in tables
