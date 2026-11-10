# Documentation

**Current** (describe the code as it is):

- `PHYSICAL_MODEL.md`, `REFERENCE_TABLES.md`, `API.md`, `FIBLOCK_QUICKSTART.md`, `SCENARIOS_AND_FAULTS.md`,
  `LIMITATIONS.md`, `MIGRATION.md`
- `spec/`: the implementation specification, version 1.0, with the decision record
- `verification/`: measured evidence (baseline logs, benchmark, exposure of the default conditions, installation proof)

**Evidence of earlier states** (kept unchanged; not descriptions of the current code):

- `audits/RISKCPS_AUDIT_2026-11-10.md`, `audits/PHYSICAL_MODEL_REFERENCES_2026-11-10.md`: the state at commit `3089a32`
- `ARCHITECTURE.md`, `OLD_MODEL_MAPPING.md`: the first runnable slice (September 2026)
- `SEAMS_CASE_STUDY.md`, `SEAMS_REQUIREMENTS_SPECIFICATION.md`, `SEAMS_REQUIREMENTS_ADVERSARIAL_VERIFICATION.md`:
  the SEAMS 2027 study and its requirements (October 2026). The requirement definitions remain those in force for the
  optional monitor set `seams_p1_p5`; module paths and the physics they mention are those of that time.
