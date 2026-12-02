"""One fault scenario for both implementations of the exemplar (Python with FIBlock-Python, Simulink with the
MATLAB FIBlock toolbox).

The two fault libraries are related but not identical. This module covers only the part in which a fault means the
same thing in both: four kinds of fault, started at a given time and lasting a given time (or until the end), at
the injection points the two implementations share by name.

    {"schema": "dependbench-common-faults-1",
     "faults": [{"name": "readings lost", "point": "methane_link.message", "kind": "absent", "start_s": 600, "duration_s": 300},
                {"name": "reads low", "point": "methane_sensor.reading_pct", "kind": "offset", "value": -0.3, "start_s": 1200, "duration_s": null}]}

kind            meaning                                  FIBlock-Python      MATLAB FIBlock (as used in simulink/)
``offset``      a constant is added to the value         ``Bias(value)``     'Sensor: Offset', value
``forced_value``the value is replaced by a constant      ``StuckAt(value)``  'Network: Package drop', value
``held_value``  the value stays what it was at the start ``Freeze()``        'Sensor: Stuck-at fault'
``absent``      the message, reading or command is       ``PacketLoss(1.0)`` 'Network: Package drop' at a message point;
                missing while the fault lasts                                with the value NaN at a point that may be absent

Left out on purpose, because the libraries differ: noise (other laws), delay (the toolbox leaves a lasting lag),
gain and drift (Python only), bit flips, repetition of messages, and every randomly timed fault (the toolbox draws
per execution of a block, FIBlock-Python per step or per second, and the random generators differ). Use each
library directly for those; see ``docs/SIMULINK_PYTHON_CORRESPONDENCE.md``.

The same file is read by ``simulink/dependbench_common_faults.m``. Start times should be instants at which the Simulink
injector at that point is executed (multiples of the period of the value it sits on); the Python side starts at the
first step at or after the time.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Union

from fiblock import Bias, ConstantTime, Deterministic, FaultInjector, Freeze, InfiniteTime, PacketLoss, StuckAt

from ..errors import InvalidFaultConfiguration
from ..version import same_format

SCHEMA = "dependbench-common-faults-1"
KINDS = ("offset", "forced_value", "held_value", "absent")


def faults_from_common(scenario: Union[Mapping[str, Any], str, Path]) -> Dict[str, List[FaultInjector]]:
    """FIBlock-Python injectors for a common fault scenario (a mapping as above, or the path of a JSON file holding
    one). The result is what :func:`dependbench.simulate` accepts as ``faults``; whether each fault suits its point is
    checked there, as for any fault."""
    if isinstance(scenario, (str, Path)):
        scenario = json.loads(Path(scenario).read_text())
    if not isinstance(scenario, Mapping) or not same_format(scenario.get("schema"), SCHEMA) or not isinstance(scenario.get("faults"), list):
        raise InvalidFaultConfiguration(f'a common fault scenario is {{"schema": "{SCHEMA}", "faults": [...]}}')
    out: Dict[str, List[FaultInjector]] = {}
    names = set()
    for i, f in enumerate(scenario["faults"]):
        missing = [k for k in ("point", "kind", "start_s") if k not in f]
        if missing:
            raise InvalidFaultConfiguration(f"fault {i} of the common scenario lacks {missing}")
        kind, value = f["kind"], f.get("value")
        if kind not in KINDS:
            raise InvalidFaultConfiguration(f"fault {i}: kind {kind!r} is not one of {list(KINDS)} (the kinds that mean the same in both libraries)")
        if kind in ("offset", "forced_value") and (value is None or isinstance(value, str)):
            raise InvalidFaultConfiguration(f"fault {i}: kind {kind!r} needs a numerical (or, for forced_value, Boolean) value")
        fault = {"offset": lambda: Bias(float(value)), "forced_value": lambda: StuckAt(value if isinstance(value, bool) else float(value)),
                 "held_value": Freeze, "absent": lambda: PacketLoss(1.0)}[kind]()
        duration = f.get("duration_s")
        effect = InfiniteTime() if duration is None else ConstantTime(float(duration))
        name = str(f.get("name") or f"{kind}@{f['point']}#{i}")
        if name in names:
            raise InvalidFaultConfiguration(f"two faults of the common scenario are named {name!r}")
        names.add(name)
        out.setdefault(str(f["point"]), []).append(FaultInjector(fault, Deterministic(float(f["start_s"])), effect, name=name))
    return out
