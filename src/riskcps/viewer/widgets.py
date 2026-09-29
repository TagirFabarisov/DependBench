"""Notebook controls for the viewer (ipywidgets).

Three panels: the fault-injection campaign builder (where, what, when, how
long, parameters), the experiment panel (run, then Overview / Signals /
Fault propagation / Properties / Event & trace log) and the statistics panel
(the same campaign over many seeds). Everything the user sees goes through
``labels``; internal identifiers appear only when the advanced view is on.
Nothing here changes the model.
"""
from __future__ import annotations

import ast
import html
from typing import Any, Dict, List, Optional

import ipywidgets as w
import matplotlib.pyplot as plt
import pandas as pd
from IPython.display import clear_output, display

from ..station import StationConfig
from .campaign_builder import FaultSpec, catalogue
from .experiment import Experiment, run_experiment
from .labels import (ACTIVATION_MODES, DURATION_MODES, FAULT_TYPES, PROPERTIES, TARGETS, ParamLabel, component_label,
                     option_label, param_label, property_label, target_label, targets_by_group)
from .plots import plot_reach, plot_signals
from .propagation import format_chain
from .schematic import plot_schematic
from .signals import signal_table
from .stats import multi_seed

CARD = ("<div style='border:1px solid #cfd8dc;border-radius:6px;padding:6px 10px;margin:3px 0;background:#fafafa;"
        "font-size:13px'>{}</div>")
STEP = "<div style='font-weight:bold;color:#37474f;margin-top:6px'>{}</div>"
NOTE = "<div style='color:#607d8b;font-size:12px;margin:0 0 4px 0'>{}</div>"


def _show(box, fallback: str) -> None:
    """Display a widget; where widgets cannot render (PDF or LaTeX export) show ``fallback`` instead of its repr."""
    bundle = box._repr_mimebundle_()
    bundle["text/plain"] = fallback
    display(bundle, raw=True)


def _parse(text: str):
    text = text.strip()
    if text == "":
        return None
    try:
        return ast.literal_eval(text)
    except Exception:
        return text


class CampaignBuilder:
    """Build a fault-injection campaign step by step; the result is ``specs`` (a list of FaultSpec)."""

    def __init__(self, config: Optional[StationConfig] = None, advanced: bool = False):
        self.cat = catalogue(config)
        self.specs: List[FaultSpec] = []
        self.advanced = w.Checkbox(value=advanced, description="Advanced view (internal identifiers, all options)",
                                   indent=False, layout=w.Layout(width="420px"))
        self.groups = targets_by_group(self.cat["points"])
        self.group = w.Dropdown(options=list(self.groups), description="Domain")
        self.target = w.Dropdown(description="Target")
        self.target_note = w.HTML()
        self.ftype = w.Dropdown(description="Fault")
        self.ftype_note = w.HTML()
        self.event = w.Dropdown(description="Activation")
        self.event_note = w.HTML()
        self.effect = w.Dropdown(description="Duration")
        self.effect_note = w.HTML()
        self.fparams, self.eparams, self.xparams = w.VBox(), w.VBox(), w.VBox()
        self.name = w.Text(value="", description="Name", placeholder="optional; F1, F2, ... otherwise")
        self.add = w.Button(description="Add to campaign", button_style="primary", icon="plus")
        self.clear = w.Button(description="Clear campaign")
        self.cards = w.VBox()
        self.group.observe(lambda c: self._fill_targets(), names="value")
        self.target.observe(lambda c: self._fill_types(), names="value")
        self.ftype.observe(lambda c: self._fill_params(self.fparams, FAULT_TYPES, self.cat["types"], self.ftype, self.ftype_note), names="value")
        self.event.observe(lambda c: self._fill_params(self.eparams, ACTIVATION_MODES, self.cat["events"], self.event, self.event_note), names="value")
        self.effect.observe(lambda c: self._fill_params(self.xparams, DURATION_MODES, self.cat["effects"], self.effect, self.effect_note), names="value")
        self.advanced.observe(lambda c: self._refresh(), names="value")
        self.add.on_click(self._on_add)
        self.clear.on_click(self._on_clear)
        self._fill_targets()
        self._fill_modes()
        self.box = w.VBox([
            w.HTML("<h3 style='margin:4px 0'>Fault Injection (FI) Campaign</h3>"),
            w.HTML(NOTE.format("A campaign is one or more faults injected into the station during a run. Build each "
                               "fault in five steps and add it; an empty campaign is a fault-free run.")),
            self.advanced,
            w.HTML(STEP.format("1. Where?")), w.HBox([self.group, self.target]), self.target_note,
            w.HTML(STEP.format("2. What fault?")), self.ftype, self.ftype_note,
            w.HTML(STEP.format("3. When does it activate?")), self.event, self.event_note,
            w.HTML(STEP.format("4. How long does it last?")), self.effect, self.effect_note,
            w.HTML(STEP.format("5. Fault-specific parameters")),
            w.HBox([self.fparams, self.eparams, self.xparams]),
            w.HBox([self.name, self.add, self.clear]),
            w.HTML(STEP.format("Campaign")), self.cards])
        self._show()

    # ------------------------------------------------------------------ filling the steps
    def _opt(self, table, key: str) -> str:
        return f"{option_label(table, key)}  [{key}]" if self.advanced.value else option_label(table, key)

    def _fill_targets(self):
        pts = self.groups.get(self.group.value, [])
        self.target.options = [((f"{target_label(p)}  [{p}]" if self.advanced.value else target_label(p)), p) for p in pts]
        if pts:
            self.target.value = pts[0]              # a replaced option list does not select anything by itself
        self._fill_types()

    def _fill_types(self):
        p = self.target.value
        t = TARGETS.get(p)
        self.target_note.value = NOTE.format(html.escape(t.description) + (f" Units: {t.units}." if t.units else "")) if t else ""
        allowed = list(self.cat["types"]) if (self.advanced.value or not t) else [k for k in t.fault_types if k in self.cat["types"]]
        current = self.ftype.value
        self.ftype.options = [(self._opt(FAULT_TYPES, k), k) for k in allowed]
        if allowed:
            self.ftype.value = current if current in allowed else allowed[0]
        self._fill_params(self.fparams, FAULT_TYPES, self.cat["types"], self.ftype, self.ftype_note)

    def _fill_modes(self):
        for dd, table, cat in [(self.event, ACTIVATION_MODES, self.cat["events"]), (self.effect, DURATION_MODES, self.cat["effects"])]:
            keys = [k for k in cat if self.advanced.value or not (k in table and table[k].advanced)]
            keys.sort(key=lambda k: (k in table and table[k].advanced, list(table).index(k) if k in table else 99))
            current = dd.value
            dd.options = [(self._opt(table, k), k) for k in keys]
            dd.value = current if current in keys else keys[0]
        self._fill_params(self.eparams, ACTIVATION_MODES, self.cat["events"], self.event, self.event_note)
        self._fill_params(self.xparams, DURATION_MODES, self.cat["effects"], self.effect, self.effect_note)

    def _fill_params(self, box, table, cat: Dict[str, Dict[str, Any]], dropdown, note):
        key = dropdown.value
        if key is None:
            box.children = []
            note.value = ""
            return
        o = table.get(key)
        note.value = NOTE.format(html.escape(o.description)) if o else ""
        children = []
        for pname, default in cat.get(key, {}).items():
            pl = param_label(table, key, pname)
            if pl.advanced and not self.advanced.value:
                continue
            desc = f"{pl.label}  [{pname}]" if self.advanced.value else pl.label
            layout = w.Layout(width="330px")
            style = {"description_width": "170px"}
            if pl.kind == "bool":
                wd = w.Checkbox(value=bool(default), description=desc, indent=False, layout=layout)
            elif pl.kind == "choice" and pl.choices:
                wd = w.Dropdown(options=[(lbl, val) for val, lbl in pl.choices.items()], value=default, description=desc,
                                layout=layout, style=style)
            elif pl.kind == "int" and (default is not None or not pl.advanced):
                wd = w.IntText(value=0 if default is None else int(default), description=desc, layout=layout, style=style)
            elif pl.kind == "float" and (default is not None or not pl.advanced):
                wd = w.FloatText(value=0.0 if default is None else float(default), description=desc, layout=layout, style=style)
            else:
                wd = w.Text(value="" if default is None else repr(default), description=desc, layout=layout, style=style,
                            placeholder="empty = default")
            wd.param_name = pname
            wd.param_label = pl
            if pl.description:
                children.append(w.VBox([wd, w.HTML(NOTE.format(html.escape(pl.description)))]))
            else:
                children.append(wd)
        box.children = children

    def _refresh(self):
        self._fill_targets()
        self._fill_modes()
        self._show()

    # ------------------------------------------------------------------ reading the form
    @staticmethod
    def _read(box) -> Dict[str, Any]:
        out = {}
        for child in box.children:
            wd = child.children[0] if isinstance(child, w.VBox) else child
            pl: ParamLabel = wd.param_label
            v = _parse(wd.value) if isinstance(wd, w.Text) else wd.value
            if v is None:
                continue
            out[wd.param_name] = v
        return out

    def _on_add(self, _):
        self.specs.append(FaultSpec(self.target.value, self.ftype.value, self._read(self.fparams), self.event.value,
                                    self._read(self.eparams), self.effect.value, self._read(self.xparams),
                                    self.name.value.strip() or None))
        self.name.value = ""
        self._show()

    def _on_clear(self, _):
        self.specs = []
        self._show()

    def _remove(self, index: int):
        del self.specs[index]
        self._show()

    def _card(self, i: int, sp: FaultSpec) -> w.Widget:
        name = sp.name or f"F{i + 1}"
        text = sp.describe()
        if sp.name:
            text = text[len(sp.name) + 2:]
        text = text.replace(". Activation:", "<br><span style='color:#607d8b'>Activation:").replace(". Duration:",
                                                                                                    " · Duration:") + "</span>"
        body = f"<b>{html.escape(name)}</b> &nbsp;·&nbsp; {text}"
        if self.advanced.value:
            body += f"<br><code style='color:#607d8b'>{html.escape(sp.describe(raw=True))}</code>"
        btn = w.Button(description="remove", layout=w.Layout(width="80px"))
        btn.on_click(lambda _, i=i: self._remove(i))
        return w.HBox([w.HTML(CARD.format(body), layout=w.Layout(width="820px")), btn])

    def _show(self):
        if not self.specs:
            self.cards.children = [w.HTML(NOTE.format("(empty campaign: the run will be fault-free)"))]
        else:
            self.cards.children = [self._card(i, sp) for i, sp in enumerate(self.specs)]

    def display(self):
        _show(self.box, "[interactive campaign builder: open the notebook in JupyterLab]")


class ExperimentPanel:
    """Run one experiment and inspect it in tabs."""

    def __init__(self, builder: CampaignBuilder, config: Optional[StationConfig] = None):
        self.builder = builder
        self.config = config or StationConfig()
        self.seed = w.IntText(value=1, description="Seed", layout=w.Layout(width="160px"))
        self.hours = w.FloatText(value=2.0, description="Hours", layout=w.Layout(width="160px"))
        self.compare = w.Checkbox(value=True, description="Also run without the faults, for comparison", indent=False,
                                  layout=w.Layout(width="360px"))
        self.run = w.Button(description="Run experiment", button_style="success", icon="play")
        self.status = w.HTML()
        self.fault_pick = w.Dropdown(options=[], description="Fault", layout=w.Layout(width="420px"))
        self.fault_pick.observe(lambda c: self._show_fault(), names="value")
        self.out_overview, self.out_signals, self.out_chain, self.out_props, self.out_table = (w.Output() for _ in range(5))
        self.tbl_component = w.Dropdown(options=[("all components", "")], description="Component")
        self.tbl_variable = w.Text(value="", description="Variable", placeholder="e.g. level, state, command")
        self.tbl_tagged = w.Dropdown(options=[("any", "")], description="Carrying fault")
        self.tbl_from = w.FloatText(value=0.0, description="From [min]")
        self.tbl_to = w.FloatText(value=1e6, description="To [min]")
        self.tbl_show = w.Button(description="Show records")
        self.tbl_show.on_click(lambda _: self._show_table())
        self.run.on_click(self._on_run)
        self.experiment: Optional[Experiment] = None
        self.tabs = w.Tab(children=[
            self.out_overview,
            self.out_signals,
            self.out_chain,
            self.out_props,
            w.VBox([w.HBox([self.tbl_component, self.tbl_variable, self.tbl_tagged]),
                    w.HBox([self.tbl_from, self.tbl_to, self.tbl_show]), self.out_table])])
        for i, t in enumerate(["Overview", "Signals", "Fault propagation", "Properties", "Event & trace log"]):
            self.tabs.set_title(i, t)
        self.box = w.VBox([w.HTML("<h3 style='margin:4px 0'>Run the experiment</h3>"),
                           w.HBox([self.seed, self.hours, self.compare, self.run]), self.status,
                           w.HBox([self.fault_pick, w.HTML(NOTE.format("selects the fault that is highlighted in the "
                                                                       "signals and on the schematic"))]),
                           self.tabs])

    def display(self):
        _show(self.box, "[interactive experiment panel: open the notebook in JupyterLab]")

    # ------------------------------------------------------------------ running
    def _on_run(self, _):
        self.status.value = NOTE.format("running…")
        try:
            self.experiment = run_experiment(list(self.builder.specs), self.seed.value, self.hours.value * 3600.0,
                                             self.config, compare=self.compare.value,
                                             progress=lambda i, n: setattr(self.status, "value", NOTE.format(f"running {i}/{n}…")))
        except Exception as e:                       # show the error in the panel instead of losing it
            self.status.value = f"<span style='color:#c62828'>Error: {html.escape(str(e))}</span>"
            raise
        exp = self.experiment
        self.fault_pick.options = [(f"{f}: {exp.spec_of(f).describe()[len(f) + 2:]}", f) for f in exp.fault_names]
        comps = exp.trace.components()
        self.tbl_component.options = [("all components", "")] + [(component_label(c), c) for c in comps]
        self.tbl_tagged.options = [("any", "")] + [(f, f) for f in exp.fault_names]
        self.status.value = NOTE.format(f"done: {len(exp.trace)} trace records, "
                                        f"{len(exp.campaign.log) if exp.campaign else 0} fault-injection events")
        self._show_static()
        first = exp.fault_names[0] if exp.fault_names else None
        if self.fault_pick.value == first:
            self._show_fault()
        else:
            self.fault_pick.value = first           # its observer renders the fault-dependent tabs
        self._show_table()

    # ------------------------------------------------------------------ tabs
    def _show_static(self):
        exp = self.experiment
        with self.out_props:
            clear_output()
            display(pd.DataFrame(exp.verdict_rows()))
            if self.builder.advanced.value:
                display(pd.DataFrame([v.to_dict() for v in exp.verdicts]))

    def _show_fault(self):
        exp = self.experiment
        if exp is None:
            return
        fault = self.fault_pick.value
        with self.out_overview:
            clear_output(wait=True)
            items = "".join(f"<li>{html.escape(l)}</li>" for l in exp.summary_lines())
            display(w.HTML(f"<ul style='font-size:13px;line-height:1.5'>{items}</ul>"))
            if fault:
                fig = plot_schematic(exp.chains[fault]["status"], title=f"Where fault {fault} went")
                plt.show(); plt.close(fig)
            else:
                fig = plot_schematic(title="The station (fault-free run)")
                plt.show(); plt.close(fig)
        with self.out_signals:
            clear_output(wait=True)
            fig = plot_signals(exp.trace, exp.campaign, exp.nominal, fault, exp.verdicts)
            plt.show(); plt.close(fig)
        with self.out_chain:
            clear_output(wait=True)
            if fault:
                ch = exp.chains[fault]
                fig = plot_schematic(ch["status"], title=f"Propagation of fault {fault}")
                plt.show(); plt.close(fig)
                print(format_chain(ch))
                if not ch["compared_with_nominal"]:
                    print("\n(run with the comparison box ticked to tell 'carried the error' from 'behaved differently')")
                if self.builder.advanced.value and exp.campaign is not None:
                    print("\nfault-injection events:")
                    for rec in exp.campaign.log.filter(injector=fault):
                        print("  ", rec)
            else:
                print("(no fault in this campaign)")

    def _show_table(self):
        exp = self.experiment
        if exp is None:
            return
        rows = signal_table(exp.trace, component=self.tbl_component.value or None, variable=self.tbl_variable.value or None,
                            tagged=self.tbl_tagged.value or None, t_from=self.tbl_from.value * 60, t_to=self.tbl_to.value * 60)
        with self.out_table:
            clear_output()
            if exp.campaign is not None:
                print("fault-injection events:")
                for rec in exp.campaign.log.faults():
                    print(f"  t = {rec.time:8.1f} s  {rec.kind:<12} {rec.injector}  ({target_label(rec.point)})")
                print()
            df = pd.DataFrame(rows)
            if len(df):
                df.insert(1, "component label", [component_label(c) for c in df["component"]])
                if not self.builder.advanced.value:
                    df = df.drop(columns=["component", "domain"])
                df.rename(columns={"t": "t [s]", "tags": "carries fault"}, inplace=True)
            display(df)

    def save(self, folder: str) -> str:
        """Save the experiment into ``folder`` (analysis/ for people, machine/ for data)."""
        return self.experiment.save(folder)


class StatisticsPanel:
    """The same campaign over many seeds: reach and violation probabilities."""

    def __init__(self, builder: CampaignBuilder, config: Optional[StationConfig] = None):
        self.builder = builder
        self.config = config or StationConfig()
        self.n = w.IntText(value=50, description="Runs", layout=w.Layout(width="160px"))
        self.first_seed = w.IntText(value=100, description="First seed", layout=w.Layout(width="160px"))
        self.hours = w.FloatText(value=2.0, description="Hours", layout=w.Layout(width="160px"))
        self.run = w.Button(description="Run over seeds", button_style="success", icon="play")
        self.progress = w.IntProgress(min=0, max=1, value=0, description="progress")
        self.out = w.Output()
        self.run.on_click(self._on_run)
        self.stats = None
        self.box = w.VBox([w.HTML("<h3 style='margin:4px 0'>Statistics over seeds</h3>"),
                           w.HTML(NOTE.format("Each seed is a different realisation of the inflow, the methane bursts, the "
                                              "initial conditions and any random fault activation.")),
                           w.HBox([self.n, self.first_seed, self.hours, self.run]), self.progress, self.out])

    def display(self):
        _show(self.box, "[interactive statistics panel: open the notebook in JupyterLab]")

    def _on_run(self, _):
        seeds = list(range(self.first_seed.value, self.first_seed.value + self.n.value))
        self.progress.max = len(seeds); self.progress.value = 0

        def prog(i, n):
            self.progress.value = i

        self.stats = multi_seed(list(self.builder.specs), seeds, self.hours.value * 3600.0, self.config, prog)
        s = self.stats
        with self.out:
            clear_output()
            print(f"{s['runs']} runs, seeds {seeds[0]}..{seeds[-1]}")
            if s["faults"]:
                print("\nFraction of runs in which each fault activated / produced a data error:")
                display(pd.DataFrame({"activated": s["activated"], "data error": s["data_error"]}))
                print("\nFraction of runs in which the fault's error reached each component:")
                df = pd.DataFrame(s["reach_probability"]).T
                df.columns = [component_label(c) for c in df.columns]
                display(df)
                fig = plot_reach(s); plt.show(); plt.close(fig)
                print("\nMedian time from activation to reaching the component [s]:")
                med = {f: {component_label(c): (sorted(v)[len(v) // 2] if v else None) for c, v in s["time_to_reach"][f].items()}
                       for f in s["faults"]}
                display(pd.DataFrame(med).T)
            print("\nProbability that each property is violated, and the median margin:")
            display(pd.DataFrame({"P(violated)": {property_label(p): v for p, v in s["violation_probability"].items()},
                                  "median margin": {property_label(p): (sorted(m)[len(m) // 2] if m else None)
                                                    for p, m in s["margins"].items()},
                                  "margin means": {property_label(p): (PROPERTIES[p].margin if p in PROPERTIES else "")
                                                   for p in s["violation_probability"]}}))
