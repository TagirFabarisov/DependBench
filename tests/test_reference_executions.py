"""Stored reference executions of the default model profile (specification 09 §9.4): 60 executions summarised by a few
physical quantities and the fault activation table, compared with a small tolerance. A difference means the model's
behaviour changed: either by accident (find it), or on purpose (then the profile gets a new version and
``python scripts/make_reference_executions.py`` writes a new file beside the old one)."""
import importlib.util
import json
from pathlib import Path

import pytest

import dependbench as dbench

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "make_reference_executions.py"
if not SCRIPT.exists():
    pytest.skip("scripts/ is not next to the tests", allow_module_level=True)
spec = importlib.util.spec_from_file_location("make_reference_executions", SCRIPT)
ref = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ref)


def test_reference_executions_of_the_default_profile():
    profile = dbench.get_profile(dbench.DEFAULT_PROFILE)
    path = Path(__file__).parent / "fixtures" / f"reference_{profile.id}_v{profile.version}.json"
    if not path.exists():
        pytest.skip(f"no stored reference executions for {profile.id} version {profile.version}: run scripts/make_reference_executions.py")
    stored = json.loads(path.read_text())
    assert stored["model_profile"]["version"] == profile.version and len(stored["runs"]) == 60
    now = ref.execute(dbench.DEFAULT_PROFILE)
    assert set(now) == set(stored["runs"])
    # The identifiers of the generated environment are digests of floating-point arrays. They are compared only on the
    # kind of machine on which the file was written; elsewhere a difference in the last digit of an exponential or a
    # square root would change a digest without any change of behaviour. The physical quantities are compared
    # everywhere, within a tolerance.
    import platform
    same_machine = platform.machine() == stored.get("machine") and platform.system() == "Darwin"
    for key, old in stored["runs"].items():
        new = now[key]
        if same_machine:
            assert new["exogenous_scenario_id"] == old["exogenous_scenario_id"] and new["source_event_digest"] == old["source_event_digest"], key
        assert new["activations"] == old["activations"], key
        for name, value in old["metrics"].items():
            assert new["metrics"][name] == pytest.approx(value, rel=1e-6, abs=1e-6), f"{key}: {name}"
        assert new["initial"] == pytest.approx(old["initial"], rel=1e-9), key
