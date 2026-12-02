"""Every Python block of docs/HOW_TO_USE.md is executed, in the order in which it appears, so the guide cannot drift from
the implementation. The complete example of the guide is also run on its own, as a separate program."""
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

GUIDE = Path(__file__).resolve().parents[1] / "docs" / "HOW_TO_USE.md"
if not GUIDE.exists():
    pytest.skip("docs/HOW_TO_USE.md is not next to the tests (running from a copy of tests/ only)", allow_module_level=True)

BLOCKS = re.findall(r"```python\n(.*?)```", GUIDE.read_text(), flags=re.S)
STANDALONE = [b for b in BLOCKS if b.startswith("# end_to_end_example.py")]
HAS_GYM = importlib.util.find_spec("gymnasium") is not None


def test_the_guide_has_code_and_one_complete_example():
    assert len(BLOCKS) >= 25 and len(STANDALONE) == 1
    text = GUIDE.read_text().lower()
    for word in ("legacy", "run_station", "dependbench.seams", "dependbench.requirements", "p1", "qualification campaign"):
        assert word not in text, f"the guide mentions {word!r}"


def test_every_code_block_of_the_guide_runs_in_order():
    namespace = {"__name__": "how_to_use"}
    for number, block in enumerate(BLOCKS, 1):
        if block in STANDALONE:
            continue
        if "adapters.gym" in block and not HAS_GYM:
            continue
        try:
            exec(compile(block, f"HOW_TO_USE.md block {number}", "exec"), namespace)
        except Exception as error:
            raise AssertionError(f"block {number} of HOW_TO_USE.md failed: {type(error).__name__}: {error}\n\n{block}") from error


def test_the_complete_example_runs_as_a_separate_program(tmp_path):
    program = tmp_path / "end_to_end_example.py"
    program.write_text(STANDALONE[0])
    out = subprocess.run([sys.executable, str(program)], capture_output=True, text=True, timeout=600)
    assert out.returncode == 0, out.stderr[-3000:]
    assert "best by this user's figure of merit: a_" in out.stdout and "fault evidence of its first pair" in out.stdout
    assert "6 architectures x 3 seeds x 2 executions = 36 executions" in out.stdout and "Traceback" not in out.stderr
