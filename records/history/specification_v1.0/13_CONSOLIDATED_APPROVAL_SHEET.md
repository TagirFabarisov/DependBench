# 13 — One-page researcher approval sheet

**This is the only scientific sign-off needed before the complete implementation instruction may authorize new physics.** It is not a request for Claude to answer these questions. All numbers below are **proposed illustrative values**, not measurements or standard-mandated settings. Read `01`–`04` for full consequences before approving. A single approval of version 1.0 authorizes exactly the listed proposals, not later extrapolations.

| ID | Proposed resolution | Approve / amend |
|---|---|---|
| S02 | One station volume `V=300 m³`; fresh ventilation `Q=0.9 m³/s`; background methane `q=0.0045 m³/s`; initial methane N(0.5%,0.1%^2) truncated/rejected to physical range; all illustrative | ☐ |
| S03 | Temporary source-flow methane releases; continuous-time Poisson onsets, existing nominal/high rates; 120 s rectangular duration; total event methane `min(Exponential(scale 1.5m³), 4.5m³)`; overlapping rates sum; no safety tuning | ☐ |
| S04 | First-class ventilation component: request/actual airflow, measurable and FIBlock-injectable; zero passive flow; instantaneous default response, optional finite response time; no autonomous ventilation supervisor | ☐ |
| S05 | Replace legacy full-flow coast-down by rotor speed first-order response, simple pump/system-head curve and explicit electrical energy; propose H0=12m, Hs=4m as illustrative, `tau_up=5/8s`, `tau_down=5/8s` for standard/large, rated 0.02/0.03m³/s and 5/8kW; legacy profile archived | ☐ |
| S06 | Message ages explicitly tracked; new illustrative fail-safe timeouts: methane 25s, water 30s (default hold-last water), pump command 25s; historic hold-last alternative selectable; missing is not numeric zero | ☐ |
| S07 | Independent local interlock sensor and injectable gate; own clock/age/faults; proposed inhibit at 0.9%, release 0.2 percentage points below; fail-safe stale input; documented illustrative independence | ☐ |
| S08 | Configurable physics dt; exact methane constant-step update; physical-time inflow correlation; FIBlock fixed polling on physics grid with t=0 advance; matched runs share sources not downstream concentration | ☐ |
| S09/S10 | Core independent of P1–P5/reward/qualification; monitors optional; variants are current topology, interlock, component choices, ventilation, timeout policy; **no** new redundancy/standby pump/multizone CFD for v1 | ☐ |
| S12 | 1.0% is RiskCPS benchmark safety threshold, not blanket claim of US regulatory compliance; model called illustrative / equations verified, not empirically validated | ☐ |
| S11 | Preferred Apache-2.0 license for RiskCPS, **owner authorization required before adding/distributing** | ☐ |

### Approval record

Researcher-approved decision version: `________`  
Amendments to table (if any): `________`  
License approved separately: `yes / no / deferred`  
**Exact authorization text to send to Claude after reviewing:**

> I approve the scientific/modeling decisions in RiskCPS_Implementation_Spec version 1.0, with the amendments recorded in 13_CONSOLIDATED_APPROVAL_SHEET.md. Implement the approved specification using 11_CLAUDE_MASTER_INSTRUCTION.md. The numeric values are illustrative benchmark assumptions, not validated mine parameters. Do not push or publish without my authorization.

If any row is not approved, record the replacement choice explicitly in this file and update affected `01`–`10` documents before executing new physics. No silent substitution by Claude.
