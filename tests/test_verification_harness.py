"""The adversarial harness runs on the unchanged monitors without exceptions and
its hand-computed formal expectations agree with the monitors (disagreements are
findings and are listed explicitly in the report, never silenced here)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verification.adversarial_requirements import S, run_all   # noqa: E402


def test_harness_runs_and_formal_expectations_match_the_monitors():
    res = run_all()
    assert len(res) == len(S) == len({s.id for s in S})
    assert not [r["id"] for r in res if r["error"]]
    assert [r["id"] for r in res if r["formal_agrees"] is False] == []
