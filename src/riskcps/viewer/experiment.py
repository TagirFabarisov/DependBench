"""One fault-injection experiment: a run with the campaign, the same run without
faults, and, per fault, the same run with only that fault removed.

The reference run of a fault is what tells "carried the erroneous data" from
"behaved differently because of it": a component whose recorded behaviour is
identical with and without the fault tolerated it. Every fault keeps its own
random stream in FIBlock, so removing one fault does not change the others'
activation times, and the environment (inflow, methane bursts) is driven by
the run's seed, so it is the same in all runs of the experiment.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..core import Trace
from ..station import StationConfig, run_station
from .campaign_builder import FaultSpec, build_campaign, named
from .labels import PROPERTIES, component_label, property_label
from .propagation import propagation_chain


@dataclass
class Experiment:
    config: StationConfig
    seed: int
    until: float
    specs: List[FaultSpec]
    campaign: Any
    sim: Any
    trace: Trace
    verdicts: list
    nominal: Optional[Trace] = None                       # same seed, no faults
    references: Dict[str, Trace] = field(default_factory=dict)   # fault name -> same seed without that fault
    chains: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    @property
    def fault_names(self) -> List[str]:
        return [sp.name for sp in self.specs]

    def spec_of(self, fault: str) -> FaultSpec:
        return next(sp for sp in self.specs if sp.name == fault)

    # ------------------------------------------------------------------ plain-language summary
    def fault_summary(self, fault: str) -> str:
        ch = self.chains[fault]
        sp = self.spec_of(fault)
        head = sp.describe().rstrip(".")
        if ch["activation_time"] is None:
            return f"{head}. It never activated in this run."
        act = f"activated at {ch['activation_time'] / 60:.1f} min"
        if not ch["steps"]:
            return f"{head}. It {act} but changed no value: it stayed dormant."
        carried = [component_label(s["component"]) for s in ch["steps"] if s["status"] != "origin"]
        where = ("; its erroneous data reached " + ", ".join(carried)) if carried else "; nothing downstream received it"
        if ch["reached_physical_state"]:
            outcome = ". The water level followed a different course than without this fault." \
                if ch["compared_with_nominal"] else ". The physical state was affected."
        else:
            outcome = f". {ch['stop'][0].upper() + ch['stop'][1:]}."
        return f"{head}. It {act}{where}{outcome}"

    def summary_lines(self) -> List[str]:
        lines = [f"Run of {self.until / 3600:g} h with seed {self.seed}"
                 + (f", {len(self.specs)} fault(s) injected." if self.specs else ", no faults (nominal run).")]
        for f in self.fault_names:
            lines.append(self.fault_summary(f))
        violated = [v for v in self.verdicts if not v.satisfied]
        if violated:
            lines.append("Violated: " + "; ".join(
                f"{property_label(v.property)} (from {v.first_violation / 60:.1f} min)" for v in violated) + ".")
            lines.append("Satisfied: " + ", ".join(property_label(v.property) for v in self.verdicts if v.satisfied) + ".")
        else:
            lines.append("All properties satisfied: " + ", ".join(property_label(v.property) for v in self.verdicts) + ".")
        pump = self.sim.components["pump"]
        lines.append(f"Pump: ran {pump.running_time / 60:.0f} min, {pump.energy:.2f} kWh.")
        return lines

    def verdict_rows(self) -> List[Dict[str, Any]]:
        rows = []
        for v in self.verdicts:
            pl = PROPERTIES.get(v.property)
            rows.append({"property": property_label(v.property),
                         "requirement": pl.description if pl else "",
                         "result": "satisfied" if v.satisfied else "VIOLATED",
                         "first violation [min]": None if v.first_violation is None else round(v.first_violation / 60, 2),
                         "violation duration [min]": round(v.violation_duration / 60, 2),
                         "margin": None if v.margin is None else round(v.margin, 3),
                         "margin means": pl.margin if pl else ""})
        return rows

    # ------------------------------------------------------------------ saving
    def save(self, folder: str, figures: bool = True) -> str:
        """Write the experiment into ``folder``: ``analysis/`` for people, ``machine/`` for data."""
        analysis, machine = os.path.join(folder, "analysis"), os.path.join(folder, "machine")
        os.makedirs(os.path.join(analysis, "figures"), exist_ok=True)
        os.makedirs(machine, exist_ok=True)
        with open(os.path.join(machine, "run.json"), "w") as f:
            json.dump({"seed": self.seed, "until": self.until, "faults": [sp.to_dict() for sp in self.specs],
                       "campaign": self.campaign.spec() if self.campaign else None,
                       "verdicts": [v.to_dict() for v in self.verdicts],
                       "chains": self.chains}, f, indent=1, default=str)
        self.trace.to_csv(os.path.join(machine, "trace.csv"))
        if self.nominal is not None:
            self.nominal.to_csv(os.path.join(machine, "trace_nominal.csv"))
        lines = ["# Fault-injection experiment", ""] + [f"- {l}" for l in self.summary_lines()] + [""]
        if figures:
            import matplotlib.pyplot as plt
            from .plots import plot_signals
            from .schematic import plot_schematic
            first = self.fault_names[0] if self.fault_names else None
            fig = plot_signals(self.trace, self.campaign, self.nominal, first, self.verdicts)
            fig.savefig(os.path.join(analysis, "figures", "signals.png"), dpi=120); plt.close(fig)
            lines += ["![signals](figures/signals.png)", ""]
            for fname in self.fault_names:
                fig = plot_schematic(self.chains[fname]["status"], title=f"Propagation of fault {fname}")
                fig.savefig(os.path.join(analysis, "figures", f"propagation_{fname}.png"), dpi=120); plt.close(fig)
                lines += [f"![propagation {fname}](figures/propagation_{fname}.png)", ""]
        with open(os.path.join(analysis, "REPORT.md"), "w") as f:
            f.write("\n".join(lines))
        return folder


def run_experiment(specs: List[FaultSpec], seed: int, until: float, config: Optional[StationConfig] = None,
                   compare: bool = True, progress=None) -> Experiment:
    """Run the campaign and, with ``compare``, the reference runs needed to judge tolerance."""
    config = config or StationConfig()
    specs = named(list(specs))
    campaign = build_campaign(specs, seed=seed) if specs else None
    sim, trace, verdicts = run_station(config, seed=seed, until=until, injector=campaign)
    exp = Experiment(config, seed, until, specs, campaign, sim, trace, verdicts)
    total = 1 + (1 + (len(specs) if len(specs) > 1 else 0) if compare and specs else 0)
    done = 1
    if progress:
        progress(done, total)
    if compare and specs:
        exp.nominal = run_station(config, seed=seed, until=until)[1]
        done += 1
        if progress:
            progress(done, total)
        for sp in specs:
            if len(specs) == 1:
                exp.references[sp.name] = exp.nominal
                continue
            others = [o for o in specs if o.name != sp.name]
            exp.references[sp.name] = run_station(config, seed=seed, until=until, injector=build_campaign(others, seed=seed))[1]
            done += 1
            if progress:
                progress(done, total)
    for sp in specs:
        exp.chains[sp.name] = propagation_chain(trace, sp.name, campaign, exp.references.get(sp.name))
    return exp
