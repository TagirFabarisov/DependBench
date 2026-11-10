"""SEAMS 2027 study package (optional; nothing in the RiskCPS core imports it).

Study-specific policy: the study's design vector, its fixed qualification campaign, its reward and its
evaluation records. Executions run through :func:`riskcps.simulate`; by default with the ``legacy_2026``
physics the study's results were produced with (pass ``profile=...`` to use another, which gives new,
separately versioned results). Requires NetworkX (``pip install riskcps[study]``).

SEAMS 2027 case-study layer: configurable architectures of the mine-pump CPS,
controlled simulation campaigns, the five SEAMS requirements with quantitative
STL / two-trace HyperSTL margins, the client-side reward and evidence records.

Scope: architecture-aware fault experimentation + multi-execution behavioural
requirements + evaluation records for online attention-guided design exploration.
The search and the attention model are not part of this package.
"""
from .design import Design, VARIANTS, PARAMETERS, PARAMETER_RANGES, default_design, parameter_ranges, random_design
from .architecture import build_graph, fault_locations, reach, rank_fault_locations, CRITICAL_FUNCTIONS
from .scenarios import (OperatingScenario, FaultScenario, ServiceExpectation, OPERATING_SCENARIOS, FAULT_CATALOGUE,
                        fault_scenario)
from ...requirements.seams_p1_p5 import (P1, P2, P3, P4, P5, PropertyOutcome, RequirementParameters, REQUIREMENTS, Signals,
                         signals_of, methane_safety, dewatering_service, response_obligation, accumulation_bound,
                         fault_activation, recovery_observation, ServiceSegment)
from .reward import RewardParameters, REWARD, reward, architecture_cost, service_value, operation_cost
from .evaluate import EvaluationRecord, RECORD_VERSION, STUDY_PROFILE, evaluate, execution_id, nominal_faulty_pair, workload_pair, stability_pair
from .campaign import CAMPAIGN_VERSION, qualification_campaign, exploration_fault_plan, qualify

__all__ = [n for n in dir() if not n.startswith("_")]
