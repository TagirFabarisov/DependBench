"""The eight examples run from a clean process with public imports only, and print the things they are meant
to show (the structure of the output, not stochastic values). Acceptance: DOC-01."""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
EXPECTED = {
    "01_nominal.py": ["model profile : minepump_v2_illustrative", "sump.level_m", "pump.energized", "pump.discharge_m3_s",
                      "methane.concentration_pct", "water_removed_m3", "pump_electrical_energy_kwh", "No requirement was evaluated"],
    "02_fiblock_fault.py": ["methane_sensor.reading_pct", "configured=True activated=True effective=True",
                            "configured=True activated=True effective=False", "fault flag 'methane_bias'", "UnsupportedFaultAtPoint",
                            "UnknownInjectionPoint"],
    "03_ventilation_fault.py": ["exogenous_scenario_id", "source_event_digest", "equal: True", "emission signals identical: True",
                                "concentration paths differ: True", "balance residual"],
    "04_matched_pair.py": ["fail_safe_on_timeout", "hold_last", "what was matched", "fault configuration only", "result schema riskcps-result-1"],
    "05_external_dse.py": ["design space:", "candidate a_", "best of", "run ids", "versions"],
    "06_gym_design.py": ["action space", "observation schema", "step 1", "truncated=True"],
    "07_properties_optional.py": ["provenance['requirements'] = None", "P1 [qualification_obligation]", "P2 [qualification_obligation]",
                                  "P4 [relational_characterisation]", "status=not_exercised", "status=undefined"],
    "08_batch_and_save.py": ["order preserved: True; identical results per seed: True", "['arrays.npz', 'manifest.json']",
                             "loaded result equals the original: True", "exogenous_scenario_id", "model_profile"],
}
NEEDS = {"06_gym_design.py": "gymnasium"}


def test_there_are_exactly_the_eight_required_examples():
    assert sorted(p.name for p in EXAMPLES.glob("0*.py")) == sorted(EXPECTED)


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_DOC01_example_runs_and_shows_what_it_should(name):
    if name in NEEDS and importlib.util.find_spec(NEEDS[name]) is None:
        pytest.skip(f"{name} needs the optional package {NEEDS[name]}")
    source = (EXAMPLES / name).read_text()
    assert "sys.path" not in source and "from riskcps.build" not in source and "riskcps.components" not in source, "public imports only"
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
    assert f"{value:.5f} %" in readme and "does not establish" in " ".join(readme.split()) and "illustrative" in readme
    tables = (root / "docs" / "REFERENCE_TABLES.md").read_text()
    import riskcps as rc
    for row in rc.parameter_table() + rc.parameter_table("legacy_2026"):
        assert f"`{row['parameter']}`" in tables
