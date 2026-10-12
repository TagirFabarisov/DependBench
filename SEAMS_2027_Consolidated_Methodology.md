# SEAMS 2027 — Consolidated Methodology

**Working title:** *Attention-guided Design Space Exploration for Cyber-Physical Systems*

The central idea is:

> **We explore a configurable CPS design space by learning, online, how architectural decisions influence individual behavioral requirements. Architecture-informed fault experiments and multi-execution temporal properties provide the evidence. The learned relationships guide subsequent global exploration and local design refinement.**

The distinctive aspect is that the system does not merely learn which configurations perform well. It learns to anticipate **what happens to individual requirements when a particular design is modified**, including how those effects depend on architecture and injected faults.

## 1. Design representation and architectural subspaces

We start with a configurable CPS design space:

$$
\mathcal X=\bigcup_{k=1}^{K}\mathcal X_k
$$

Each candidate design $x\in\mathcal X$ is represented by:

$$
x=(G_x,\mathbf d_x)
$$

where $G_x$ is its typed architectural dependency graph, and $\mathbf d_x$ contains its structural choices, component variants, and numerical parameters.

The architectural subspaces $\mathcal X_k$ group designs according to an established partitioning method adopted from the literature.

This allows exploration to proceed in different architectural regions without requiring an exhaustive search or a rigid global-then-local sequence.

**Our contribution is not the graph formalism or partitioning algorithm.** Those are supporting mechanisms that make the design space explorable.

For the mine-pump case study, $G_x$ describes the relationship between sensing, communication, control, and actuation. Design alternatives can affect both component configurations and these relationships.

## 2. Executable evaluation and architecture-aware fault injection

Each candidate architecture is instantiated in the executable CPS model.

An individual execution can be represented as:

$$
\pi=\operatorname{Sim}(x,s,f,\omega)
$$

where $s$ denotes the operating scenario, $f$ an optional injected fault, and $\omega$ the stochastic realization.

Before performing fault experiments, we inspect the candidate's architectural graph to identify relevant injection locations and possible dependency paths.

This gives us a topology-informed selection of fault scenarios.

However, the architecture tells us only what interactions are structurally possible. It does not establish the actual behavioral consequences.

Those consequences are obtained through simulation.

```mermaid
flowchart TD
    A[Candidate architecture<br/>Components, dependencies, configuration choices]
    B[Topology-informed fault selection<br/>Informative injection locations and conditions]
    C[Nominal execution]
    D[Faulty execution]
    E[Behavioral evidence<br/>Trace pairs, property margins, fault-specific outcomes]
    A --> B
    B --> C
    B --> D
    C --> E
    D --> E
```

The crucial feature is that **fault injection produces information useful for subsequent design decisions**, rather than simply a robustness score.

We preserve fault identity, injection location, observed system behavior, and associated property outcomes.

We do **not** train a separate causal fault-propagation model in SEAMS. That remains part of the post-October research direction.

## 3. Quantitative temporal and hyperproperty evaluation

This is where the model obtains its behavioral evidence.

We have five requirements with distinct roles.

| Property | Role | Evaluation |
|---|---|---|
| **P1 — Operational viability** | Qualification | Ordinary STL over nominal executions |
| **P2 — Fault tolerance** | Qualification | Ordinary STL over faulty executions |
| **P3 — Performance scalability** | Design characterization | HyperSTL comparing different workloads |
| **P4 — Fault sensitivity** | Design characterization | HyperSTL comparing paired nominal/faulty executions |
| **P5 — Behavioral stability** | Optional characterization and evaluation | HyperSTL comparing ordinary stochastic variability |

For P1 and P2, we retain quantitative satisfaction margins from the specified qualification campaigns.

For P3–P5, we evaluate relationships between executions of the **same candidate design**.

In particular, for P4 we retain both fault-specific results and a campaign-level summary:

$$
\rho_4(x,f)
=
\min_{(\pi_0,\pi_f)\in\mathcal M_f(x)}
\rho_{P4}(\pi_0,\pi_f)
$$

$$
\rho_4(x;\mathcal F)
=
\operatorname{Agg}_{f\in\mathcal F}\rho_4(x,f)
$$

Here, $\mathcal M_f(x)$ contains eligible matched nominal–faulty trace pairs, and $\operatorname{Agg}$ is an aggregation rule to instantiate for the case study.

This two-level representation matters.

The summary tells us something about the overall design. The individual fault responses tell us **which faults the design handles well or poorly**, and provide more informative evidence for learning relationships between architecture and behavior.

The existing reward remains a separate outcome, incorporating relevant performance and nonfunctional design objectives.

Thus, our complete evaluated evidence is more informative than a single scalar fitness value.

## 4. Online outcome-specific attention learning

**This is the central learning component of the method.**

As simulation results arrive, we train a model that relates design decisions and architectural information to reward and individual property outcomes.

Conceptually:

$$
\hat{\mathbf y}_\theta(x)=
\begin{bmatrix}
\hat R(x)\\
\hat\rho_1(x)\\
\hat\rho_2(x)\\
\hat\rho_3(x)\\
\hat\rho_4(x)\\
\hat\rho_5(x)
\end{bmatrix}
$$

These predictions refer to a defined evaluation context or campaign; we are not treating performance as independent of workload and fault conditions.

For fault-related outcomes, the model can additionally be conditioned on the particular fault scenario, retaining the distinction between individual fault responses and their design-level summary.

The attention mechanism learns relationships between design decisions and outcome channels, conditioned on the current architecture.

This gives us something that the previous EGLS method did not explicitly provide.

### Predicting the effects of proposed modifications

Suppose we have a design $x$, and consider a feasible modification $c$, producing $x'=c(x)$.

We can estimate the effect of this modification across all outcomes:

$$
\boxed{
\widehat{\Delta\mathbf y}(x,c)
=
\hat{\mathbf y}_\theta(c(x))
-
\hat{\mathbf y}_\theta(x)
}
$$

This is a **vector of predicted changes**, not a scalar importance score.

For example, replacing a component might be predicted to improve P4, leave P2 unchanged, and worsen P3.

Changing the communication architecture might improve both P2 and P4 while having a different performance effect.

The same modification can produce different predicted effects in different architectural subspaces.

This is the central capability we want to investigate.

Importantly, our previous feasibility results support the existence of a learnable outcome-specific signal, but do not yet establish accurate signed modification-effect predictions for the new hyperproperties.

That accuracy must be demonstrated experimentally.

### What attention specifically contributes

We should distinguish the attention-based representation from its final steering signal.

Our preliminary experiments showed that raw attention coefficients can be unstable. Predicted outcome sensitivity under controlled changes was more stable.

Consequently, we can extract guidance from model-derived relevance or predicted modification effects without assuming raw attention weights themselves provide reliable explanations.

And we must compare this against a structured multi-output model **without attention**.

Otherwise, we cannot establish that attention contributes anything beyond preserving individual property outcomes.

## 5. Attention-guided design exploration

The learned model influences which modifications are worth investigating.

We retain two complementary search mechanisms, based on the methodological principles established in our previous work.

### Global design-space exploration

Global search explores alternative configurations and architectural subspaces.

Rather than selecting modifications without reference to individual behavioral outcomes, it uses the learned model to identify potentially promising changes or combinations of design decisions.

This remains exploration: predictions guide where simulations are spent, but do not replace executable evaluation.

The search must also retain sufficient exploration of uncertain alternatives so that early, imperfect predictions do not prematurely eliminate useful parts of the design space.

### EGLS-like local refinement

Local refinement starts from an evaluated design and considers feasible nearby modifications.

It combines accumulated evaluation evidence, locally relevant comparisons, and the predicted multi-property effects of proposed changes.

The key difference from the earlier EGLS research is that we now investigate whether the model can anticipate **which individual requirements a change will affect**, not simply whether the resulting complete design will improve reward.

Predicted trade-offs can therefore inform the selection of candidate modifications.

But we preserve the original scientific principle: the proposal is not accepted merely because the predictor likes it. It requires executable validation.

We are not importing the old IECON or EGLS implementations. Their scientific ideas inform a new SEAMS search implementation.

### Global versus local guidance remains an empirical question

We will test whether attention helps:

- Global exploration.
- EGLS-like local refinement.
- Both mechanisms together.

We have **not predetermined which will benefit most**. That's one of the important outcomes of the study.

## 6. Qualification, refinement, and subspace bookkeeping

P1 and P2 determine whether a candidate qualifies under the specified evaluation protocol.

P3–P5 provide additional information about the behavior of that design.

We previously agreed on a deliberately simple policy for unqualified subspaces.

If a sampled candidate fails P1/P2, allow one EGLS-like repair attempt. If the repair also fails, defer that sampled subspace for the current search run.

We do not declare the subspace inherently infeasible.

The resulting search therefore maintains three meaningful classes:

| Subspace status | Meaning |
|---|---|
| **Qualified-containing** | At least one empirically qualified design has been discovered |
| **Deferred** | Current evidence and the bounded repair attempt did not justify further search effort |
| **Unexplored** | No sufficient evaluation has yet been performed |

Qualified designs may undergo additional attention-guided refinement to improve their behavioral outcomes.

A subspace containing a qualified design does not imply that all its configurations qualify.

This bookkeeping is useful for describing the resulting exploration, but it is **not a new subspace-management contribution**.

Importantly, exploration and qualification need not run as one rigid sequence. Different subspaces can be evaluated or refined concurrently, and all newly collected evidence can contribute to online learning.

## 7. The full methodology as one feedback loop

The method can now be summarized without introducing another conceptual layer.

```mermaid
flowchart TD
    A[Configurable CPS design space<br/>Architectures, decisions, established subspaces]
    B[Select candidate designs and fault scenarios<br/>Global search, local refinement, topology-informed FI]
    C[Execute stochastic CPS simulations<br/>Nominal, faulty, matched multi-execution campaigns]
    D[Evaluate P1–P5 and reward<br/>Quantitative property margins and fault-specific evidence]
    E[Update online attention model<br/>Learn outcome relationships and modification effects]
    F[Guide the next design modifications<br/>Global DSE, EGLS-like refinement, or both]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> B
```

This is a conceptual feedback loop, not a requirement to execute each stage sequentially.

New evidence can arrive asynchronously from different architectural subspaces.

The resulting method simultaneously accumulates knowledge about the design space and uses that knowledge to decide what to evaluate next.

## 8. How we demonstrate that this is actually better

Our experimental comparison must distinguish **the value of attention** from the value of merely having structured behavioral evidence.

The important comparisons are:

| Comparison | What it establishes |
|---|---|
| Conventional DSE | Baseline search effectiveness |
| Property-aware DSE without attention | Whether structured property outcomes already provide the benefit |
| Attention-guided global DSE | Effect of attention on global exploration |
| Attention-guided local refinement | Effect of attention on local synthesis |
| Combined global + local guidance | Whether the two mechanisms complement one another |
| With and without topology-informed FI | Contribution of architecture-aware experiment selection |

The evaluation should examine qualified design quality, simulations required to discover useful designs, validity of predicted modification effects, coverage of architectural subspaces, and robustness across experimental seeds.

Fault-specific P4 measurements also let us investigate whether the method discovers meaningful architectural improvements rather than merely preferring increasingly expensive or redundant components.

Attention training and fault selection must operate within comparable evaluation budgets, and final design comparisons should use a common validation campaign.

P5 remains optional as a learning outcome and particularly interesting for checking whether learned relevance captures meaningful design effects rather than stochastic variability.

## 9. What we are actually claiming

We organize our contribution around **two connected methodological advances**.

**First: Architecture-informed, multi-execution behavioral evidence for DSE.**

Instead of evaluating candidate CPS designs through isolated reward values, we obtain structured evidence about viability, fault tolerance, workload sensitivity, and responses to deliberately injected faults. Architecture-aware fault selection makes this evidence collection more targeted.

**Second, and most importantly: Online attention-guided design modification.**

We investigate whether an attention model trained on this evidence can anticipate how specific design changes affect individual requirements and use those predictions to improve global exploration and local refinement.

Neither contribution requires inventing a new graph language, a new temporal logic, or a new optimizer.

The scientific novelty is in **how these existing capabilities are combined into an online, property-aware design exploration method, and whether that combination demonstrably improves search**.

We should not claim the improvements until our experiments establish them.

## 10. Scope boundary

The RiskCPS prototype supplies the executable case-study foundation. Claude's `seams-2027` branch adds the required configurable architectures, multi-execution campaigns, monitors, and evidence interfaces.

The DSE and attention implementation is developed independently, drawing on the scientific lessons of IECON and DATE rather than their code or archived experiments.

We leave comprehensive causal propagation learning, fault occurrence modeling, risk-informed synthesis, and new partitioning methods outside this paper.

---

## The methodology in one sentence

**We propose an online attention-guided CPS design-space exploration method that uses architectural structure and selectively collected multi-execution behavioral evidence to learn property-specific effects of design modifications, guiding global exploration and local refinement toward qualified, high-performing configurations.**

This is the coherent scientific backbone to work from.

The scope no longer needs another conceptual revision. What remains is to translate it into a precise mathematical model, implement the search-and-learning loop against the SEAMS RiskCPS case study, and test whether the proposed guidance actually delivers the expected advantages.

**The next step is to specify exactly how the method operates.**
