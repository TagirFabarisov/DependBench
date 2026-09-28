import os
import sys

# fiblock is a sibling clone during development; make it importable when not installed
_sibling = os.path.join(os.path.dirname(__file__), "..", "..", "FIBlock-Py", "src")
if os.path.isdir(_sibling) and _sibling not in sys.path:
    sys.path.insert(0, os.path.abspath(_sibling))
