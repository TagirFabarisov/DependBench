# Records

Development records and measured evidence. **Nothing in this folder is documentation of the current software**; that
is in `../docs/` (start with `../docs/HOW_TO_USE.md`). Paths mentioned inside historical documents are those of their
time.

## `verification/` — evidence for the current version (0.3.0)

| File | What it is |
|---|---|
| `behaviour_before_cleanup.json`, `behaviour_after_cleanup.json` | digests of 272 executions before and after the removal of the legacy parts (identical) |
| `benchmark_v0.3.0.json` | performance measurements (`python scripts/benchmark.py`) |
| `exposure_v0.3.0.json` | how often the default conditions reach given methane levels, 400 seeds (`python scripts/exposure.py`) |
| `clean_install_v0.3.0.txt` | installation from wheels into an empty environment, tests and examples there |
| `tests_riskcps_v0.3.0.txt` | test-suite log |

## `history/` — how the benchmark came about

| Folder / file | What it is | Status |
|---|---|---|
| `history/specification_v1.0/` | implementation specification, version 1.0 (10 November 2026), with the decision record | historical. Its physical model (decisions S02–S08) is the model in use. Its requirements for a legacy profile, optional monitors, a study package, compatibility wrappers and viewers were dropped in version 0.3.0. |
| `history/audits/RISKCPS_AUDIT_2026-11-10.md` | audit of the repository at commit `3089a32` | describes code that no longer exists |
| `history/audits/PHYSICAL_MODEL_REFERENCES_2026-11-10.md` | how MFIRE and CONTAM treat gas balance, compared with the model of that time | background for the form of the methane equation; the compared model was replaced |
| `history/IMPLEMENTATION_COMPLIANCE_REPORT_v0.2.0.md` | report on package version 0.2.0 | superseded by `../STANDALONE_BENCHMARK_CLEANUP_REPORT.md` for everything that was removed |
| `history/verification_v0.2.0/` | benchmark, exposure, installation and test logs of version 0.2.0 | reference measurements before the removal |

Code that was removed (requirement monitors, the study package, the legacy model, viewers, earlier interfaces) is
in the Git history: the last commit containing it is `a57109d`.
