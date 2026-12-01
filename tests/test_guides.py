"""Every Python block of docs/RESEARCH_WORKFLOWS.md and of README.md is executed, in the order in which it appears, so
that neither can drift from the implementation."""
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


README = Path(__file__).resolve().parents[1] / "README.md"


@pytest.mark.skipif(not README.exists(), reason="README.md is not next to the tests")
def test_the_quick_start_of_the_readme_runs_and_prints_what_it_says(capsys):
    blocks = re.findall(r"```python\n(.*?)```", README.read_text(), flags=re.S)
    assert len(blocks) == 1, "the README has one quick-start block; everything else is in docs/"
    exec(compile(blocks[0], "README.md quick start", "exec"), {"__name__": "readme"})
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "48.57 m3" and out[1] == "1800.0 60" and "supervisory_controller" in out[2]
    text = README.read_text()
    # with the whole repository present every link is checked; in a partial copy (tests run against an installed
    # package from another folder) only the links into the folders that every copy has
    whole_repository = (README.parent / "pyproject.toml").exists()
    for link in re.findall(r"\]\(([^)#]+)\)", text):
        if not link.startswith("http") and (whole_repository or link.split("/")[0] in ("docs", "examples")):
            assert (README.parent / link).exists(), f"README links to {link}, which does not exist"
