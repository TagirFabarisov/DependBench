# RiskCPS — Comparative SEAMS Artifact Readiness Audit

Date of the audit: 2026-11-10. Audited state of RiskCPS: branch `SEAMS2027`, commit `c84ea94`, package 0.3.0, model
`minepump_v2_illustrative` 2.0, plus the working tree (two untracked folders: `paper/`, `RiskCPS_Implementation_Spec/`).

This was an inspection. Nothing in RiskCPS, FIBlock-Python or Attention-DSE was changed, committed or pushed. The only
file created is this report.

**How to read the evidence labels.** *Confirmed* = I, or a reader I instructed, read it in the named file or paper, or I
measured it. *Interpretation* = my judgement from that evidence. *Not verified* = a claim I could not check.

**What was and was not executed.** RiskCPS was installed and exercised in an empty environment (Part III). The three
reference artifacts were inspected by reading their files and history; **none of them was built or run**. Reasons:
FactorySim's recommended route needs Docker (not installed on this machine) and image files of 300–630 MB; the Dynamic
Agent Generation artifact needs paid language-model keys and separately downloaded data; iFogSim-Placement needs a Maven
build that pulls dependencies from external servers; and I do not execute third-party code on your machine unless you
ask for exactly that. All statements about how those artifacts behave when run are therefore *not verified*.

**The call.** The SEAMS 2027 Artifact Track call was read on 2026-11-10 at
`https://conf.researchr.org/track/seams-2027/seams-2027-artifact-track`. Dates (anywhere on Earth): abstract
**1 December 2026**, submission **7 December 2026**, notification 15 January 2027, camera-ready 29 January 2027.
Submission through `https://seams27artifact.hotcrp.com`. Conference 26–27 April 2027, Dublin.

---

## Part VII first — Executive summary

RiskCPS as software is, on the evidence below, **ahead of all three accepted artifacts** in structure, configurability,
tests, reproducibility of single executions, error reporting, documentation of limitations and installation effort
(two commands, 21 seconds measured, three packages). None of that needs rework.

It is **not yet submittable**, for reasons that have nothing to do with the simulator:

| # | What blocks submission | Kind |
|---|---|---|
| 1 | **No licence.** The call requires an open-source licence; `README.md` states that none is granted. | your decision, then a small change |
| 2 | **Reviewers cannot reach it.** The GitHub repository is private, and its default branch `main` still holds the September state, not the benchmark. | small |
| 3 | **Not anonymised.** The call uses a lightweight double-anonymous process; your name and account appear in seven tracked places and in the install command for FIBlock-Python. | small to medium |
| 4 | **Only one platform is verified.** The call asks for Mac, Windows and Linux; everything so far ran on one Mac with Python 3.9.6. | small to medium, outcome unknown |

Beyond the blockers, the highest-value remaining work is about **what the paper demonstrates**, not about the software:

5. Both accepted standalone papers showed their artifact being *used by decision methods* (seven placement algorithms;
   two schedulers). RiskCPS currently shows a random search in one example. Whether and how to close that gap is a
   scientific decision for you; the options are compared in Part I-B.
6. Neither accepted standalone paper lets a reader regenerate its figures from the repository. RiskCPS can exceed that
   cheaply by keeping every figure of the paper regenerable by one command, with the expected numbers stored.

With 27 days to the deadline, items 1–4 are a few days of work once you have decided on the licence and on how the
reviewers receive the package. Items 5–6 depend on your decisions about the paper's demonstrations.

I make no statement about acceptance or badges. Part IV lists the evidence a reviewer would be able to inspect.

---

## Part I — What the three accepted artifacts actually provide

SEAMS 2026 took place on 13–14 April 2026 (printed in the papers), so artifact evaluation fell roughly in December
2025 – January 2026. For each artifact I separate the state reviewers could have seen from today's state.

### A. iFogSim-Placement (standalone paper; primary comparison)

- **Inspected:** `https://github.com/DawnSpider96/iFogSim-Placement`, commit `296008e` (2025-12-15), branch `main`, no
  tags. No commit after 2025-12-15, so the reviewed state equals today's (*confirmed* from `git log`).
- **Organisation** (*confirmed*): 1,022 tracked files, about 130 MB. Source in `src/org/fog` (186 files, about 40,000
  lines) beside a full copy of CloudSim in `src/org/cloudbus` (207 files). Examples in `src/org/fog/test/perfeval/`,
  unit tests in `src/org/fog/test/unit/` (same source tree as the code). Configuration and data together in `dataset/`.
  No `docs/` folder. Committed by-products: 482 compiled `.class` files and two console logs of 49.8 MB each in
  `output/` (a folder that `.gitignore` excludes), IDE settings, two map files of 7.5 and 3.5 MB in the root, eight
  `.jar` files.
- **First contact** (*confirmed*): `README.md` (267 lines) states the purpose in the first paragraph. Sections: how to
  run, scenarios, configuration options, output and metrics, customisation, troubleshooting, references. No diagram,
  no screenshot, no tutorial.
- **Installation** (*confirmed* from `README.md`; not executed): needs JDK 11; Maven comes through the included
  wrapper. Four commands: `git clone …`, `chmod +x ./mvnw`, `./mvnw clean install`, `./mvnw exec:java`. The clone
  address in the README is still the anonymised review link (`anonymous.4open.science/r/iFogSim-Placement-C94E`),
  which shows how they handled anonymous review. No Docker or virtual machine.
- **Simplest demonstration** (*confirmed*): three entry points are offered; none is marked as the simplest. The
  default run reads `dataset/SPPExperimentShortConfigs.yaml` (14 simulations) while the README names another file
  (63 simulations). No expected output, no run time, no "you should see".
- **Changing things** (*confirmed*): parameter values are edited in commented YAML files. Choosing a different YAML
  file requires editing a constant in `src/org/fog/test/perfeval/SPPExperiment.java:57` and rebuilding. Adding one's own
  placement method means extending `src/org/fog/placement/SPPHeuristic.java` (four abstract methods) and adding a case
  in `PlacementLogicFactory.java`; the README says only "Implement custom placement algorithms". The paper says a
  researcher implements "a single method"; in the code that method is `final` and cannot be overridden.
- **Reproducibility** (*confirmed*): four seeds per experiment in the YAML; dependency versions fixed in `pom.xml`. One
  unseeded random generator remains (`PoissonDistribution.java:27`; whether it is reached is *not verified*). No
  script, stored output or plotting code for any figure of the paper.
- **Tests** (*confirmed*): 77 unit tests in four files (the accompanying note claims 85). No automated test runs on a
  hosted machine.
- **Licence and citation** (*confirmed*): MIT. No citation instructions, no archive identifier, no limitations
  section. Four troubleshooting items.

### B. FactorySim (standalone paper; primary comparison)

- **Inspected:** `https://github.com/AliTrb/FactorySim`, commit `c730f39` (2026-05-01); tag `v1.0.0` points to
  `d11206b` (2025-12-15). No commits between 15 December 2025 and 1 May 2026, so reviewers saw the December state: one
  factory layout with four workstations. The May commit added further layouts and a new screen (*confirmed*).
- **Organisation** (*confirmed*): 104 tracked files; 79 Java files (4,575 lines) under `java/FactorySim/`, one Python
  file `python/scheduler/scheduler.py` (698 lines), four plain-text instruction files in `docs/`. No tests, no figures.
- **First contact** (*confirmed*): `readme.md` (101 lines of plain text) opens with a welcome and a recommendation to
  use Docker and the pre-built program files. It never says what FactorySim is.
- **Installation** (*confirmed* from the docs; not executed): Docker Desktop and Java 21. Three commands
  (`docker load -i scheduler_amd64.tar`, `docker run -p 8000:8000 scheduler-amd64:latest`,
  `java -jar FactorySim-linux.jar`), then operation by hand in a graphical interface. Program files exist for Linux,
  Windows, Mac (Intel) and Mac (Apple silicon). They are not in the repository; they are attached to the GitHub
  release `v1.0.0`, **published 2026-04-08**: four program files of 17–19 MB, two Docker images of 302 and 631 MB, and
  one archive of 994 MB (*confirmed* through the public GitHub interface). The docs say "If you downloaded the project
  as zip you already have them", which suggests reviewers received the large archive (*interpretation*).
- **Simplest demonstration** (*confirmed*): no scripted example. The demonstration is a sequence of clicks. The only
  success check is "open `http://localhost:8000/plan`; if the page loads, the scheduler is running"; that address
  accepts only a different kind of request, so a browser would probably show an error (*interpretation*).
- **Changing things** (*confirmed*): layout, recipes and task queue are read from inside the program file, so a new
  scenario means editing resources and rebuilding; the same data are duplicated as constants in the Python file. The
  planner always assumes four workstations (`scheduler.py:402`). Replacing the scheduler is possible by serving the
  same web address (hard-coded in `PythonConnection.java:24`); there is no documented interface, and
  `SchedulerInterface.java` is empty. No headless mode: every experiment needs the graphical interface.
- **Reproducibility** (*confirmed*): no random seed anywhere in the optimiser; dependency versions fixed. No scenario
  file, log, calculation or script for the paper's only results table.
- **Tests**: none. **Licence**: Apache-2.0. No citation instructions, no archive identifier, no limitations section.

### C. Dynamic Agent Generation (companion to a research paper; secondary comparison; Artifact Award)

- **Inspected, reviewed state:** the Zenodo record `10.5281/zenodo.18302941` (licence shown: CC BY 4.0), file
  `agentfactory.tar.xz` (315 MB), listed and partly unpacked (README, dependency file, run script only).
  **Inspected, later state:** `https://github.com/brellsanwouo/Aware`, commit `f3032fd` (2026-09-16). The first commit
  of that repository is from 2026-04-14, after the conference; it is a different implementation (Google ADK and OpenAI
  only) and contains none of the files the artifact paper describes. It is therefore **not** evidence of what reviewers
  rewarded (*confirmed*).
- **The archived package** (*confirmed* from its listing): 39,174 entries, of which 39,102 are a complete Python
  virtual environment that was packed along (`agentfactory_v2/.venv`). The package's own content is about 70 files:
  21 under `src/`, a `README.md` of 343 lines with an architecture picture, `pyproject.toml`, a lock file, a database,
  three result files, logs. It also contains compiled caches, lock files of a database, an empty `tests/` folder, an
  empty `data/` folder and a `.env` file (116 bytes; I did not open it). There is **no licence file**; the README
  carries an MIT badge and the paper states MIT for code and CC BY-NC-SA for data and documentation.
- **README** (*confirmed*): states the purpose in the first paragraph, shows the architecture figure, has a table of
  contents with 13 sections including a quick start that needs no code changes, dataset download, installation,
  evaluation of stored predictions, a table on which model back-ends are reproducible locally, and five "extension
  points" with numbered steps. This README is the strongest part of the artifact.
- **Installation** (*confirmed*; not executed): Python 3.10–3.13, `pip install uv`, `uv pip install -r pyproject.toml`;
  then download data from a Google Drive folder (a kind of host the 2027 call asks authors to avoid), then either a
  local model server or a paid key. The supplied `script.sh` assumes Ubuntu with administrator rights.
- **Reproducibility strategy** (*confirmed* from the 2-page artifact paper and the README): stored predictions can be
  re-scored with one command without running any model; a local model is offered so that a reviewer needs no paid key;
  the README states openly that results vary between runs and models. The artifact paper names no table, no model and
  no duration, and says nothing about run-to-run variation. Baseline methods of the study are cited, not shipped.

### What I take from Part I (*interpretation*)

1. Accepted artifacts are **not** engineering exemplars. Committed build outputs, missing tests, unreproducible
   figures and a packed virtual environment all passed review, one of them with the award.
2. What the reviewers evidently could do in all three cases: find out quickly what to run, run something, and see a
   result. The award-winning artifact differs from the other two mainly by a README that leads a newcomer step by step
   and by a way to check results without the expensive part.
3. All three were reachable without an account and carried a licence statement. Those two things RiskCPS lacks today.

---

## Part I-B — How Accepted Artifacts Demonstrated Research Usefulness

### 1. Methods applied in the papers

| | iFogSim-Placement | FactorySim | Dynamic Agent Generation |
|---|---|---|---|
| Methods run on the artifact | Seven placement methods: three greedy rules (BestFit, ClosestFit, MaxFit), a constraint solver ("ILP"), a multi-objective heuristic, simulated annealing, ant-colony optimisation | Two schedulers: first-in-first-out with greedy station choice; NSGA-II tuning three weights of a dispatching rule | The artifact *is* the method of the research paper |
| Origin | "adapted from the literature" (one earlier paper by a co-author); none claimed as new | NSGA-II is an established method used through the library `pymoo`; the paper states the focus is "not the scientific novelty of the provided scheduling algorithms" | new contribution of the main paper |
| In the repository? | Yes: ten files, 2,339 lines in `src/org/fog/placement/` (about 7 % of the framework code; about a third of what the present authors added). The solver comes from an external library | Yes: `Scheduler.java` (433 lines) and `python/scheduler/scheduler.py` (698 lines), about 21 % of all code | Yes |
| Only discussed | Reinforcement learning, language-model agents | The MAPE-K loop is a framing of the architecture, not separate components; three further dispatching rules exist in code but are unused | Baselines of the study are cited, not shipped |

All entries *confirmed* by reading paper and files, except the percentage shares, which are line counts.

### 2. What the experiments showed

**iFogSim-Placement** — three result figures (*confirmed*; numbers of runs or seeds are not stated anywhere):

| Figure | Varied | Measured | Finding | What kind of evidence |
|---|---|---|---|---|
| Fig. 2 | seven methods, user types | mean latency, utilisation | ranking of the methods agrees with reference results from another simulator: rank correlation ≥ 0.82 (latency), ≥ 0.89 (utilisation) | **validation** of the simulator |
| Fig. 3 | service size, four values × seven methods | latency | greedy methods degrade as services grow; the simulator "captures" the delay between decision and execution | **behaviour** of the simulator (sensitivity) |
| Fig. 4 | network size, three values, one method | wall-clock time | "linear scaling" from three points; memory "stable" without numbers | **performance** |

The paper draws **no conclusion about which method is best**. The methods are the workload that makes the simulator's
behaviour visible; the paper calls them a "control group".

**FactorySim** — one results table, Table 3 (*confirmed*): two schedulers × two scenarios (no failure; one workstation
lost for one hour and another for three hours). Makespan and energy were read from single-batch logs; shift and daily
figures are arithmetic extrapolations, not simulated. No repetition, no variance. The paper concludes without
qualification that the multi-objective scheduler outperforms the baseline and "validate[s] the usefulness of our system
by comparing two adaptive schedulers in an example scenario". This is an **algorithm comparison serving as an example of
use**. There is no validation of the testbed and no sensitivity study. The text and the table disagree on one number
(52 parts in the table, 50 in the text).

**Dynamic Agent Generation** — the 2-page artifact paper reports no experiment of its own; it points to the main paper.

### 3. Can the demonstrations be reproduced from the repositories?

| Demonstration | Implementation | Configuration | Command or script | Seeds | Stored expected output |
|---|---|---|---|---|---|
| iFogSim Fig. 2 | present | two candidate files, neither matches the figure's legend; the paper does not say which was used | none | one seed set | reference data present (`dataset/scenario_2_aggregated_results_without_maaco.csv`, 1,260 rows); the correlation computation and the simulator's own output are absent |
| iFogSim Fig. 3 | present | absent; the varied quantity is not a configuration key, values are hard-coded with a "TODO change back" note | none | – | none |
| iFogSim Fig. 4 | present | present but in an older format that the current loader rejects | none | – | none |
| FactorySim Table 3 | present | scenario file absent (only a short example) | none; manual operation of the interface | none | none; logs and the shift calculation are absent |
| Dyn. Agent Gen. | present | present | one command to re-score stored predictions | not applicable; variation acknowledged | three stored result files |

All *confirmed* by reading; "rejects" for Fig. 4 is read from the loader's code, not observed in a run. In short:
**neither standalone paper's results can be regenerated from its repository.** Only the companion artifact offers a
check of stored results.

### 4. Validation

- **iFogSim-Placement:** one comparison with an independent simulator (Simonstrator), on the *ranking* of seven
  methods only; absolute values are acknowledged to differ. The reference data are in the repository; who produced
  them is not stated, and one author is common to both studies. No empirical data. (*Confirmed*; "independent
  simulator but not an independent team" is my *interpretation*.)
- **FactorySim:** none. The paper mentions no physical plant, gives no source for its step times and energy values and
  states the belt speed as an assumption (*confirmed*).
- **Dynamic Agent Generation:** not applicable to a simulator; public datasets are used.

So one of the two accepted standalone exemplars had no validation of any kind, and the other had a rank agreement
with one other simulator. RiskCPS states that its parameters are illustrative and unvalidated, and verifies its
equations against closed forms. That is a *different* kind of evidence (mathematical consistency, not empirical
validity), and it must not be presented as validation; but an absence of empirical validation was evidently not
disqualifying in 2026.

### 5. What role did the baseline methods play?

*Confirmed:* in both standalone papers, **every result** was produced by running decision methods on the artifact.
iFogSim devotes one paragraph of text to them; FactorySim about a third of its content pages.

*Interpretation:*

- The methods were not the contribution, and reviewers did not require novelty or state of the art: three greedy rules
  and one library call were sufficient.
- They did materially strengthen the papers, because they answer the reviewer's question "has anyone actually connected
  a method to this, and does the artifact respond differently to different methods?". Without them, iFogSim would have
  had no workload for any figure and no validation; FactorySim would have had no result at all.
- The claims about architecture and configurability would stand without them. The evidence of *usefulness for research*
  would not.
- The implementation effort was modest in both cases (about 2,300 and 1,100 lines), and in FactorySim the established
  method came from a library.

### 6. Implications for the RiskCPS paper

Three possibilities, as you framed them. Effort is my estimate, not a measurement.

| | (a) RiskCPS's own behaviour: architecture alternatives, operating conditions, FIBlock faults | (b) Integration with a simple external baseline | (c) Integration with a published optimisation, learning or self-adaptation method |
|---|---|---|---|
| What it shows | the system responds in distinct, explainable ways to design choices and faults; matched pairs isolate the effect of one fault | the loop "method proposes → RiskCPS executes → method reads" closes through the public interface without touching RiskCPS | the same, with a method the community recognises; RiskCPS discriminates between methods or settings |
| Precedent | iFogSim Fig. 3 (sensitivity) and Fig. 4 (performance) | FactorySim's first-in-first-out baseline; iFogSim's greedy rules | FactorySim's NSGA-II via a library; iFogSim's metaheuristics |
| Scientific value | moderate: characterises the benchmark; no claim about any method | low in itself; value is as a reference point | potentially higher, but the paper is not about the method, and a weak comparison invites criticism |
| Relevance to SEAMS | necessary, not sufficient: by itself it does not show a use by the community's methods | direct evidence for "can other researchers readily use it" | strongest link to what SEAMS readers do |
| Effort | small: executions and matched pairs already work; draft material exists untracked in `paper/` | small: `examples/05_external_dse.py` already runs a random search with an objective defined in the example | small if an established optimiser is called from a library (the FactorySim route); medium to substantial if a method must be re-implemented from a paper |
| Strength as evidence of usefulness | weak alone | moderate; stronger if compared with a full enumeration of the categorical architectures (1,280), which is feasible here and gives the true best as a reference | strong, if it stays a demonstration and does not become a method evaluation |
| Needs a scientific decision from you | which faults and conditions to show | **an objective** (what is to be minimised or traded off) defined in the demonstration, outside RiskCPS | the objective, **and** the choice of method |
| Risk | reviewer asks "useful for what?" | reviewer finds a random search trivial | drifts toward comparing methods; overlap with your separately developed attention-based method; time before 7 December |

*Interpretation, for your decision:*

- (a) alone is weaker than what both accepted standalone papers offered, since both ran decision methods on the artifact.
- (a) + (b) matches FactorySim's level of evidence and, if every figure is regenerable and repeated over seeds, exceeds
  both accepted papers in rigour.
- (c) in its light form — an established optimiser taken from an existing library, kept in a separate example with its
  own optional dependency, outside the simulator — is the FactorySim route and would match iFogSim's "control group"
  idea. A re-implementation of a recent method from a paper is not something the precedents required.
- Nothing here calls for state-of-the-art algorithms, and nothing requires your attention-based method to appear.
- One observation that bears on the choice, from an exploratory run that I made earlier today and that you have not
  yet reviewed (`paper/data/exploration.json`, untracked): under the three single faults I happened to pick, one group
  of architectures is best on both quantities I happened to read. A search with an obvious answer is a weak
  demonstration. Which quantities and faults make the demonstration meaningful is a scientific question for you; I
  flag it and propose nothing.
- A positioning point to consider for the paper: the call describes exemplars as systems that "pose … challenges for
  self-adaptive and autonomous systems". RiskCPS evaluates design-time choices of a system whose run-time behaviour
  (controller, interlock, behaviour on expired messages) reacts to faults. How the paper connects this to
  self-adaptation is yours to argue; a reviewer may ask.

Whatever is chosen stays outside RiskCPS: the objective, the method and any verdict live in the demonstration.

---

## Part II — Comparison with RiskCPS

Classification: **exceeds** = RiskCPS already satisfies or exceeds the relevant practice; **comparable**; **gap** =
concrete gap; **n/c** = not directly comparable; **n/v** = not verified.

| Dimension | iFogSim-Placement | FactorySim | Dyn. Agent Gen. (Zenodo) | RiskCPS 0.3.0 | Class |
|---|---|---|---|---|---|
| **A. Structure** — separation of code, examples, tests, docs | tests and examples inside the source tree; no docs folder | source and four text files; no tests | flat folder | `src/`, `tests/`, `examples/`, `docs/`, `scripts/`, `records/` | exceeds |
| A. By-products in the repository | 482 compiled files, 100 MB of logs, IDE settings | none | a whole virtual environment, caches, a `.env` | none tracked | exceeds |
| A. Internal development records visible to a visitor | two stray notes | none | none | `records/` (29 files) and `STANDALONE_BENCHMARK_CLEANUP_REPORT.md` at the top level | comparable (harmless, mildly distracting) |
| **B. First contact** — purpose on the first screen | yes | no | yes | yes, with a text diagram | exceeds / comparable |
| B. Commands to a first useful result | 4, incl. a Maven build (time n/v) | 3 + clicking; 300–630 MB image | 3 + data download + model server or key | 2 install commands + 1 line of Python; 21 s measured | exceeds |
| B. How to obtain the code | clone command given | "if you downloaded the zip" | Zenodo link | **no step; repository private; default branch is the old state** | gap |
| B. "How do I know it worked" | not given | a check that probably fails | "stops with a clear error message" | given in the guide (a number to compare, with an assertion); **not in `README.md`** | comparable; small gap in README |
| **C. Packaging** | Maven project with wrapper | program files for four platforms + Docker images | archive on Zenodo | installable Python package (`pyproject.toml`; install verified); depends on FIBlock-Python, which is **not on PyPI** | comparable; gap for FIBlock |
| C. Container or virtual machine | none | Docker for the scheduler | none | none | comparable (needed only if native use fails, see IV) |
| **D. Changing scenarios and parameters** | YAML; choosing a file needs a code edit | inside the program file; rebuild | YAML and code edits | `Architecture`, `Conditions` objects with checked values; `design_space()`; every parameter listed with unit | exceeds |
| D. Plugging in one's own method | subclass + edit a factory; no walkthrough | replace a web service at a hard-coded address | numbered extension steps | two documented plain-data entry points, eight examples, a guide whose code blocks are executed by the tests | exceeds |
| **E. Seeds, versions, provenance** | four seeds per experiment; versions fixed | no seeds | lock file; variation acknowledged | one seed gives one result in any process; each result carries versions, identifiers and a digest; 60 stored reference executions | exceeds |
| E. Regenerating the paper's results | not possible | not possible | stored predictions re-scored by one command | **no paper demonstrations in the repository yet** (drafts untracked) | gap (but so is the standard set by the two exemplars) |
| E. Platforms on which results were checked | n/v | four program files provided | n/v | **one** (macOS, Apple silicon, Python 3.9.6) | gap |
| **F. Automated tests** | 77 unit tests in 4 files | none | empty `tests/` folder | 130 tests, 21 s; physics against closed forms, conservation, timing, fault activation, saving, examples and guide executed | exceeds |
| F. Tests run automatically on a hosted machine | no | no | no | workflow file exists, **never run** | comparable; gap against the call's three-platform requirement |
| F. Independent validation of the model | rank agreement with one other simulator | none | n/c | none; stated openly as illustrative | n/c (see I-B §4) |
| F. Demonstration with external decision methods | seven | two | n/c | one random search (`examples/05`), one random-action Gymnasium example (`examples/06`) | gap, subject to your decision |
| **G. Presentation** — diagram | in the paper only | in the paper only | picture in the README | text diagram in `README.md`; a drawn schematic exists as an untracked draft | comparable |
| G. Sample output, plots | none | none | stored result files | examples print tables; no plot, no stored sample output | comparable |
| G. Walkthrough | none | text guide to the interface | quick start + extension points | `docs/HOW_TO_USE.md` (1,086 lines, 13 sections, complete example) | exceeds |
| **H. Licence** | MIT | Apache-2.0 | stated MIT, no licence file | **none** | **gap (blocker)** |
| H. Public and reachable without an account | yes | yes | yes | **no (private)** | **gap (blocker)** |
| H. Archive with permanent identifier | no | no | Zenodo DOI | no | gap (needed after acceptance) |
| H. Citation instructions | none | none | in the later repository only | `CITATION.cff` | exceeds |
| H. Limitations stated | no | no | no | `docs/LIMITATIONS.md` (15 items) and a prominent notice | exceeds |
| H. Dependencies | JDK 11, Maven, several libraries, vendored CloudSim | Java 21, Docker, Python libraries | a large agent framework, model server or paid keys | Python ≥ 3.9, NumPy, FIBlock-Python | exceeds |

---

## Part III — Reviewer walkthrough (measured)

Machine: Apple M4, macOS, system Python 3.9.6. Everything ran in a new, empty folder with a new virtual environment;
nothing from your development environment was used. Because the GitHub repository is private, "what a reviewer
receives" was imitated by a fresh `git clone` of branch `SEAMS2027` from your local repository (tracked files only,
3.8 MB). FIBlock-Python was installed from its public GitHub repository exactly as `README.md` instructs.

### Installation

| Step | Command | Time | Outcome |
|---|---|---|---|
| obtain the code | *(not documented; imitated by a local clone)* | 0.5 s | commit `c84ea94` |
| empty environment | `python3 -m venv env` | 4.2 s | Python 3.9.6, pip 21.2.4 |
| README command 1 | `env/bin/pip install git+https://github.com/TagirFabarisov/FIBlock-Py` | 10.4 s | fiblock 0.2.0, numpy 2.0.2 |
| README command 2 | `env/bin/pip install ./RiskCPS` | 5.2 s | riskcps 0.3.0 |
| **total** | | **21 s** | three packages installed, nothing else |

pip printed two notices about its own age; no error.

### The twelve tasks

Tasks 3–12 were done in one script written from `README.md` alone; it ran in 2.3 s.

| # | Task | What I did | Outcome |
|---|---|---|---|
| 1 | find the installation instructions | `README.md`, section "Install" | found at once; **no instruction for obtaining the code**; paths are written `/path/to/RiskCPS` |
| 2 | install FIBlock-Python and RiskCPS | table above | worked first time |
| 3 | nominal simulation | `rc.simulate(seed=1)` | 0.08 s; water removed 48.5747 m³, as the guide states |
| 4 | change an architecture | `rc.Architecture(methane_interlock="local", pump="large")`; options from `rc.design_space()` | new identifier, peak level 3.17 → 2.38 m; a wrong value gives `InvalidArchitecture: pump='huge' is not one of ['standard', 'large']` |
| 5 | another operating scenario | `rc.Conditions(scenario=…)` for the four scenarios | incoming water 36.0 / 50.8 / 87.6 m³; peak methane 1.94 → 2.13 %; a wrong name lists the known scenarios |
| 6 | configure and inject a fault | the README's sensor-bias example; points from `rc.injection_points()` | 27 points, each with source, unit and allowed fault types |
| 7 | did it activate and have an effect | `result.faults.summary()`, `result.faults.flag("bias")` | configured, activated and effective each reported; active 1800–2399 s; 60 readings modified. An unknown point and a point absent from the architecture each give a specific error naming the remedy |
| 8 | signals and metrics | `result.signal("sump.level_m")`, `result.metrics`, `result.registry` | 7,200 samples, 33 recorded signals, 25 metrics with units; each signal is labelled physical, measured, control, electrical or external; asking for an unrecorded signal says how to record it |
| 9 | matched nominal / faulty pair | `rc.simulate_pair(...)` | both executions carry the same environment identifier |
| 10 | batch over seeds | `rc.simulate_many(..., seeds=range(1, 9))`, then `workers=4` | 0.36 s serially; identical results with four processes |
| 11 | save and reload | `result.save("result_bias")`, `rc.Result.load(...)` | a folder with two files, 2.8 MB; reloaded result identical |
| 12 | external-method integration | `riskcps.adapters.dse.evaluate(...)`; `examples/05_external_dse.py` | plain-data observation with design, runs, metrics, units, versions; the example prints 12 candidates and the best |

### Supplied examples, tests, performance script

| What | Time | Outcome |
|---|---|---|
| `examples/01` … `08` (default settings) | 0.2–2.4 s each | seven run; `06` stops with a clear message because Gymnasium is optional |
| `pip install "./RiskCPS[test]"`, `python -m pytest` | 7.8 s + 21.3 s | 122 passed, 2 skipped (the Gymnasium tests) |
| `pip install "./RiskCPS[gym]"`, `examples/06`, `python -m pytest` | 7.9 s + 0.7 s + 21.7 s | example runs; 130 passed |
| `python scripts/benchmark.py --quick` | 18 s | 46 ms per two-hour execution (70 ms with all signals), 20 executions/s in one process, 48/s with four; peak memory 85 MB, no growth over 100 executions |

**Machine time for everything above: under two minutes.** A reviewer on a comparable machine reaches a first result
well inside the 20-minute expectation. This is measured on one platform only.

### Problems and undocumented assumptions I ran into

1. **Obtaining the code is not described**, the repository is private, and its default branch is the September state.
2. **Four wrong guesses as a newcomer working from `README.md` only:**
   - `result.registry["sump.level_m"]["unit"]` fails; it is `.unit` (or `result.unit(name)`).
   - `result.recorded` is a method, `result.registry` is not.
   - `result.digest` without parentheses is accepted silently, and comparing two of them gives `False`, which looks
     like "serial and parallel results differ". This one misled me until I checked `docs/API.md`.
   - the name of the environment identifier in `result.provenance`.
   All four are correctly documented in `docs/API.md` and the guide; none is in `README.md`.
3. **Worker processes on macOS.** My first script called `simulate_many(workers=4)` with the earlier steps at the top
   level of the file; each worker process re-ran those steps. The guide warns about this in two places; `README.md`
   does not. The same applies on Windows.
4. `examples/06` without Gymnasium advises `pip install riskcps[gym]`, which cannot work while RiskCPS is not on PyPI
   (`README.md` gives the working form).
5. The install commands in the guide (`.venv/bin/pip`) are written for Mac and Linux only.
6. `examples/04_matched_pair.py` prints "energized ≥ 1 %" as 0 in every row for both policies; the fault's visible
   effect is only in the water-removed column. A reviewer looking for "what did the fault do" finds little there.

None of these stopped me for more than a minute or two. Items 1 and 2 (the silent `digest` case) are the ones a
reviewer is most likely to stumble over.

### Platforms

Verified: macOS on Apple silicon, Python 3.9.6, NumPy 2.0.2 — and nothing else. No other Python version is installed
on this machine, and Docker is absent. RiskCPS is pure Python with NumPy, so native use on Linux and Windows is
plausible, but **not verified**. One specific risk (*interpretation*): the stored reference executions
(`tests/test_reference_executions.py`) and the guide's first check require identifiers of the generated environment to
be exactly equal to values computed on this Mac. Exponential and square-root functions can differ in the last digit
between platforms; if they do, those checks would fail on a reviewer's Linux or Windows machine although nothing is
wrong. Whether this happens is unknown until the tests are run there.

---

## Part IV — SEAMS 2027 compliance

The call names four criteria: community value, insightfulness, timeliness, and usability; under usability it lists
complete, easy to understand, carefully documented, well-structured, executable, easy to download/install/run,
validated, functional and reusable. Your nine headings map onto these.

### Hard requirements (the call says "must", or names desk rejection)

| Requirement in the call | State of RiskCPS | Evidence |
|---|---|---|
| Downloadable **under an open-source licence**; a licence file or statement | **not met** | `README.md`, section "Licence": none chosen, none granted. FIBlock-Python is Apache-2.0 |
| **Available to reviewers** through a link in the paper; avoid hosts that need registration | **not met** | unauthenticated request to the repository returns "Not Found"; benchmark is on a non-default branch |
| **Lightweight double-anonymous** process | **not met** | name or account in `CITATION.cff`, `pyproject.toml`, `README.md` (2 lines), `docs/HOW_TO_USE.md`, `.github/workflows/tests.yml`, one file in `records/`, the commit history, and in FIBlock-Python's own repository. How strictly SEAMS interprets "lightweight" for artifacts is *not verified*; iFogSim used an anonymised copy of its repository |
| **Runs on Mac, Windows and Linux**, natively or by Docker / virtual machine; otherwise "may be desk-rejected" | **partly evidenced** | one Mac verified; nothing else; no container |
| **Setup under 20 minutes** "or it is unlikely to be endorsed" | met on the tested platform | 21 s install, first result in under a minute (Part III) |
| Self-contained documentation: getting started with requirements and limitations; step-by-step download, install, run, configure, **check results**; how to customise and extend; entry point easy to find | largely met | `README.md`, `docs/`; missing: the download step; the result check is in the guide but not on the first page |
| Paper: at most 6 pages + 1 page of references, ACM format | outside this audit | – |
| Not published or submitted elsewhere | for you to confirm | – |
| ACM and IEEE policies on authorship and on disclosure of generative-AI use; fabricated references lead to desk rejection | for you to determine how it applies to the paper and artifact | stated in the call |
| **Permanent availability** with a unique identifier "latest after acceptance and before publication" | not yet needed; nothing prepared | no release, no archive; `CITATION.cff` says no release has been published |

### Strong recommendations in the call

- Architecture or design diagrams "where useful": a text diagram exists; a drawn one would serve better.
- Automation or a container "if installation has multiple steps": installation is two commands; a container is only
  needed as a fallback if native use on some platform fails.

### Optional

- A demonstration video of at most five minutes.

### Evidence a reviewer could inspect against the badge definitions

| Quality (ACM definitions as quoted in the call) | What exists to inspect |
|---|---|
| Documented | `README.md`; `docs/` with guide, interface, generated reference tables, model, limitations |
| Consistent with the paper | depends on the paper; no paper demonstration is in the repository yet |
| Complete | all components in one package; FIBlock-Python is a separate public repository that must be reachable or bundled |
| Exercisable | eight examples, 130 tests, the twelve tasks of Part III |
| Reusable (careful documentation and structure) | guide for connecting an external method; typed errors; `design_space()`, `injection_points()`, signal registry; two adapters; identifiers and versions in every result |
| Available | not yet: no public archive, no identifier |

---

## Part V — Prioritized improvements

P0 = submission blocker, P1 = strongly recommended, P2 = optional. Scope is my estimate.

### P0

**P0-1. Choose and add a licence.**
- *Issue:* no licence; the call requires an open-source one.
- *Evidence:* `README.md` "Licence"; no `LICENSE` file; `pyproject.toml` has no licence field.
- *Proposed:* your decision on the licence (FIBlock-Python is Apache-2.0; the call mentions GPL only as an example).
  Then add `LICENSE`, the licence field in `pyproject.toml` and `CITATION.cff`, and replace the README section.
- *Files:* `LICENSE` (new), `README.md`, `pyproject.toml`, `CITATION.cff`.
- *Verification:* the built package's metadata shows the licence; the README section names it.
- *Scope:* small, after your decision.

**P0-2. A package reviewers can download without an account, containing the benchmark.**
- *Issue:* private repository; default branch holds the old state; no download step in the instructions.
- *Evidence:* unauthenticated request returns "Not Found"; `origin/HEAD` points to `main`; Part III, problem 1.
- *Proposed:* decide the form: (i) an anonymised archive file of the tracked files plus FIBlock-Python, hosted where no
  registration is needed; or (ii) an anonymised copy of a public repository, as iFogSim did. Either way the instructions
  must begin with how to get it, and the package must be the `SEAMS2027` content. Which branch becomes the main one is
  the open decision you already have.
- *Files:* none inside the simulator; `README.md` (download step).
- *Verification:* on a machine that has never seen the project, follow only the package's README from download to the
  first result.
- *Scope:* small.

**P0-3. Anonymise the reviewer package.**
- *Issue:* identity visible in tracked files, history and the FIBlock install address.
- *Evidence:* Part IV table.
- *Proposed:* for the reviewer package only: neutral author fields; no commit history; FIBlock-Python included as a
  built package or source folder so that no address with your account is needed; leave out `records/` (historical, one
  file carries your name, 25 references to files that no longer exist) and the top-level cleanup report. Your own
  repository stays as it is.
- *Files:* a packaging step outside the simulator; no change to `src/`.
- *Verification:* a search of the package for your name, account and institution returns nothing; the install from the
  package works without network access to GitHub.
- *Scope:* small to medium.

**P0-4. Evidence on Linux and Windows, and on current Python versions.**
- *Issue:* the call asks for three platforms; one is verified, with Python 3.9 only. Reviewers in December 2026 will
  mostly have Python 3.11–3.13.
- *Evidence:* `docs/LIMITATIONS.md` item 13; the workflow file lists `ubuntu-latest` and Python 3.9 only and has never
  run; Part III "Platforms".
- *Proposed:* run the existing test suite on Linux, Windows and macOS for Python 3.9 to 3.13 (the existing workflow
  file extended to those combinations is the cheapest way; FIBlock-Python is public, so it can be fetched). If the
  exact-equality checks named in Part III fail only because of last-digit differences, compare those quantities within
  a tolerance instead; this is in line with your rule against bit-identity as a gate. If native use fails somewhere, add
  a small container description as the fallback the call allows.
- *Files:* `.github/workflows/tests.yml`; possibly `tests/test_reference_executions.py`, the first check in
  `docs/HOW_TO_USE.md`, `docs/LIMITATIONS.md` item 13, the supported-version statement in `README.md`.
- *Verification:* the run shows a pass for each platform and version; the limitation is rewritten to list what was
  tested.
- *Scope:* small if everything passes; medium if tolerances or a container are needed. Outcome unknown until run.

### P1

**P1-1. Decide what the paper demonstrates, and with which external method.** (your scientific decision; see I-B §6)
- *Issue:* both accepted standalone papers ran decision methods on the artifact; RiskCPS shows one random search.
- *Evidence:* Part I-B; `examples/05_external_dse.py`, `examples/06_gym_design.py`.
- *Proposed:* nothing until you decide between (a), (a)+(b), or adding the light form of (c). Each needs an objective
  defined in the demonstration, which only you can set.
- *Files:* a separate demonstration folder; nothing in `src/riskcps/`.
- *Scope:* small for (a)+(b); small to medium for a library optimiser; substantial for a re-implemented method.

**P1-2. Keep every figure and table of the paper regenerable from the package by one command.**
- *Issue:* no paper demonstration is in the repository; draft material sits untracked in `paper/` and has not been
  reviewed by you.
- *Evidence:* `git status`; Part I-B §3 shows the accepted papers fail exactly here.
- *Proposed:* once the demonstrations are decided: one script per figure or table, fixed seeds, the numbers quoted in
  the paper stored beside the script, a statement of run time. No bit-identity requirement; a tolerance suffices.
- *Verification:* in a clean environment each command reproduces the stored numbers within tolerance.
- *Scope:* small to medium, depending on P1-1.

**P1-3. First page: download step, a check that it worked, and the three pitfalls.**
- *Issue:* the fast path in `README.md` lacks how to get the code, what the first command should print, and the three
  things that tripped me (parentheses on `digest()` and `recorded()`, `.unit`, the `__main__` guard for worker
  processes).
- *Evidence:* Part III, problems 1–3.
- *Proposed:* a short "first five minutes" block at the top of `README.md`: get, install (with the Windows form of the
  commands), run, expected line of output (the 48.5747 m³ already used in the guide), then the existing material. Three
  comment lines in the README's code block cover the pitfalls. No change to the interface.
- *Files:* `README.md`; the Windows form also in `docs/HOW_TO_USE.md` §1.
- *Verification:* a person who has not seen the project reaches the expected line using the first page only.
- *Scope:* small.

**P1-4. FIBlock-Python obtainable without a git address.**
- *Issue:* the only documented way is `pip install git+https://…`, which needs git, network access to GitHub and shows
  your account.
- *Evidence:* `README.md` "Install"; PyPI has no `fiblock` (checked today).
- *Proposed:* for review, bundle it (P0-3). For the published artifact, publish it on PyPI — the reminder you already
  have. After that RiskCPS installs with one command.
- *Scope:* small.

**P1-5. Release and archive plan.**
- *Issue:* permanent availability with an identifier is required after acceptance; nothing is prepared; version 0.3.0
  has no release tag and `CITATION.cff` says no release exists.
- *Proposed:* decide now where it will be archived (Zenodo is named in the call), so that the paper can state it; make
  the release and archive only at camera-ready.
- *Files:* `CITATION.cff`, `README.md` at that time.
- *Scope:* small.

**P1-6. Say in each example what the reader should observe.**
- *Issue:* examples print results but not what to look for; `examples/04` shows no visible difference in its headline
  column.
- *Evidence:* Part III, problem 6; example headers.
- *Proposed:* one or two closing lines per example ("compare column X of the two rows: …"). For `04`, whether to show a
  condition in which the two policies visibly differ is a choice of what to present; I flag it for you.
- *Files:* `examples/*.py`, the table in `README.md`.
- *Scope:* small.

### P2

| # | Issue | Evidence | Proposed | Scope |
|---|---|---|---|---|
| P2-1 | The first page has a text diagram only | `README.md` lines 9–15 | a drawn schematic in `docs/` shown in the README, once you have approved a figure | small |
| P2-2 | No example draws anything | `examples/` | one optional plotting example (water level, methane, fault window) with Matplotlib as an optional extra, or stored sample pictures | small |
| P2-3 | Development records in a visitor's view | `STANDALONE_BENCHMARK_CLEANUP_REPORT.md` at top level; `records/` | move the report into `records/`; keep `records/` out of the reviewer package | small |
| P2-4 | Advice in an error message cannot work yet | `src/riskcps/adapters/gym.py:26` | wording that matches the README until RiskCPS is on PyPI | small |
| P2-5 | The stored reference executions carry a note that they were produced with version 0.2.0 from an uncommitted state | `tests/fixtures/reference_minepump_v2_illustrative_v2.0.json` | regenerate when P0-4 touches that test, not before | small |
| P2-6 | Optional video | the call | a five-minute screen recording of install and two examples | small |

---

## Part VI — What not to change

1. **The package layout** (`src/riskcps/` with components, configuration, execution, faults, results, adapters). It is
   clearer than any of the three references. Do not rearrange it to resemble them.
2. **One execution path and one physical model.** No second profile, no legacy route.
3. **The public interface.** The four wrong guesses in Part III are answered by a few lines of documentation, not by
   renaming methods.
4. **No graphical interface, no built-in objective, no adaptation algorithm inside RiskCPS.** FactorySim's interface
   makes its experiments manual and unrepeatable; RiskCPS's scriptable interface is the better property for a benchmark.
5. **`docs/` as the single place for user documentation,** and `docs/HOW_TO_USE.md` at its present length. It has a
   table of contents, a quick reference and a complete example, and all its code is executed by the tests. The fast
   path belongs in `README.md`; the guide should stay the reference.
6. **`docs/REFERENCE_TABLES.md` generated from the code,** so that it cannot drift.
7. **The error messages.** Every wrong input I tried produced a message naming the remedy. None of the references does
   this.
8. **`docs/LIMITATIONS.md` and the "illustrative, not validated" notice.** They are a strength in review, not a
   weakness; one accepted exemplar had no validation and said nothing about it.
9. **Performance.** 46 ms per execution and 85 MB are far from being a usability concern; no optimisation is warranted.
10. **The examples' numbering and their rule that every objective is defined in the example,** outside RiskCPS.
11. **FIBlock-Python.** Nothing in this audit calls for a change to it.

---

## Open decisions for you (collected)

| Decision | Needed for |
|---|---|
| Licence | P0-1 |
| How reviewers receive the package; which branch becomes the main one | P0-2, P0-3 |
| What the paper demonstrates; the objective of any demonstration; whether an established optimiser from a library is used | P1-1, P1-2 |
| Which contrast `examples/04` should show | P1-6 |
| Where the artifact will be archived | P1-5 |
| How the ACM/IEEE policy on generative-AI disclosure applies | Part IV |
| How the paper relates RiskCPS to self-adaptation | Part I-B §6 |

## Not verified in this audit

- Behaviour of the three reference artifacts when run (none was executed); their installation times.
- RiskCPS on Linux, on Windows, and on any Python other than 3.9.6.
- How strictly "lightweight double-anonymous" is applied to artifacts at SEAMS 2027, and which anonymous hosts the
  chairs accept.
- Who produced the reference data used in iFogSim-Placement's validation, and the correlation values themselves.
- The contents of the 994 MB FactorySim archive and of the Docker images (not downloaded).
