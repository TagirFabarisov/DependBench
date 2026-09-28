"""The runtime trace: every recorded state value, reading, message and
decision, with its time, its component and the fault tags it carries."""
from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from typing import Any, Dict, FrozenSet, Iterable, List, Optional, Tuple


@dataclass(frozen=True)
class TraceRecord:
    t: float
    component: str
    domain: str
    variable: str
    value: Any
    tags: FrozenSet[str]

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["tags"] = sorted(self.tags)
        return d


class Trace:
    def __init__(self):
        self.records: List[TraceRecord] = []

    def record(self, t, component, domain, variable, value, tags=frozenset()) -> None:
        self.records.append(TraceRecord(float(t), component, domain, variable, value, frozenset(tags)))

    # ----------------------------------------------------------------- queries
    def series(self, component: str, variable: str) -> List[Tuple[float, Any]]:
        return [(r.t, r.value) for r in self.records if r.component == component and r.variable == variable]

    def select(self, component: Optional[str] = None, variable: Optional[str] = None,
               tagged: Optional[str] = None, domain: Optional[str] = None) -> List[TraceRecord]:
        out = []
        for r in self.records:
            if component is not None and r.component != component:
                continue
            if variable is not None and r.variable != variable:
                continue
            if domain is not None and r.domain != domain:
                continue
            if tagged is not None and tagged not in r.tags:
                continue
            out.append(r)
        return out

    def first_tagged(self, tag: str) -> Dict[str, TraceRecord]:
        """For each component, the first record carrying ``tag``: the propagation path in time order."""
        first: Dict[str, TraceRecord] = {}
        for r in self.records:
            if tag in r.tags and r.component not in first:
                first[r.component] = r
        return dict(sorted(first.items(), key=lambda kv: kv[1].t))

    def components(self) -> List[str]:
        seen = []
        for r in self.records:
            if r.component not in seen:
                seen.append(r.component)
        return seen

    # ------------------------------------------------------------------ export
    def to_dicts(self) -> List[Dict[str, Any]]:
        return [r.to_dict() for r in self.records]

    def to_csv(self, path) -> None:
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["t", "component", "domain", "variable", "value", "tags"])
            for r in self.records:
                w.writerow([r.t, r.component, r.domain, r.variable, r.value, ";".join(sorted(r.tags))])

    def to_json(self, path, **kw) -> None:
        with open(path, "w") as f:
            json.dump(self.to_dicts(), f, default=str, **kw)

    def __len__(self):
        return len(self.records)
