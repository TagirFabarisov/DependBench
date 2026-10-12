"""SEAMS 2027 case-study layer: configurable architectures of the mine-pump CPS,
controlled simulation campaigns, the five SEAMS properties and evidence records.

Scope: architecture-aware fault experimentation + multi-execution behavioural
requirements + evaluation records for online attention-guided design exploration.
The search and the attention model are not part of this package.
"""
from .design import Design, VARIANTS, PARAMETERS, default_design, design_cost
from .architecture import build_graph, fault_locations, reach, rank_fault_locations, CRITICAL_FUNCTIONS
from .build import build_system
from .scenarios import OperatingScenario, FaultScenario, OPERATING_SCENARIOS, FAULT_CATALOGUE, fault_scenario
from .properties import P1, P2, P3, P4, P5, PropertyOutcome, signals_of
from .evaluate import EvaluationRecord, evaluate, nominal_faulty_pair, workload_pair, stability_pair
from .campaign import qualification_campaign, exploration_fault_plan, qualify

__all__ = [n for n in dir() if not n.startswith("_")]
