"""Every Python block of docs/RESEARCH_WORKFLOWS.md is executed, in the order in which it appears, so that the guide
cannot drift from the implementation."""
import importlib.util
import re
from pathlib import Path

import pytest

GUIDE = Path(__file__).resolve().parents[1] / "docs" / "RESEARCH_WORKFLOWS.md"
if not GUIDE.exists():
    pytest.skip("docs/RESEARCH_WORKFLOWS.md is not next to the tests (running from a copy of tests/ only)", allow_module_level=True)

BLOCKS = re.findall(r"```python\n(.*?)```", GUIDE.read_text(), flags=re.S)
OPTIONAL = {"to_networkx": "networkx", "to_frame": "pandas"}


def test_every_code_block_of_the_research_workflows_guide_runs_in_order():
    assert len(BLOCKS) >= 9
    namespace = {"__name__": "research_workflows"}
    for number, block in enumerate(BLOCKS, 1):
        missing = [pkg for word, pkg in OPTIONAL.items() if word in block and importlib.util.find_spec(pkg) is None]
        if missing:
            continue
        try:
            exec(compile(block, f"RESEARCH_WORKFLOWS.md block {number}", "exec"), namespace)
        except Exception as error:
            raise AssertionError(f"block {number} of RESEARCH_WORKFLOWS.md failed: {type(error).__name__}: {error}\n\n{block}") from error


def test_the_guide_claims_no_evaluation_and_no_cause():
    text = " ".join(GUIDE.read_text().split())
    assert "Neither is a causal attribution" in text and "None of these functions evaluates anything" in text
    assert "the independent methane interlock" in text
