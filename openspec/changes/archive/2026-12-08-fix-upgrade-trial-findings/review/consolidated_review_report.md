# Consolidated review report (EGM)

All findings of the plan review of `fix-upgrade-trial-findings`, by stage, with their
resolution. The reasons are in `goldfish_review_report.md`; the findings in full are in
the stage reports.

| Stage | Report | Reviewers | Blocker | Major | Nit |
|---|---|---|---:|---:|---:|
| 5 | `zoom_out_report.md` | zoom-out, inventive catalyst | 0 | 3 | 9 |
| 6 | `comprehension_report.md` | comprehension | 0 | 8 | 10 |
| 7 | `critic_report.md` | design, structure, style | 0 | 17 | 34 |
| 8 | `intermediate_zoom_out_report.md` | zoom-out | 0 | 3 | 4 |
| 9 | `implementation_readiness_report.md` | readiness, codebase details, plan style | 1 | 20 | 31 |
| | **Total** | | **1** | **51** | **88** |

Outcome: 140 findings. The one Blocker (CD-B1) was already fixed in the revised design.
Of the 51 Major findings, 43 are fixed, 3 are fixed in part (IZ-1, IR-M7, CD-M5), and 5
are contested, 3 of them as questions for the maintainer (ZO-1 → Q3, IC-1 → Q1, DE-M4 →
Q4; PS-M3 and PS-M5 concern finished tasks). The Nits are mostly fixed; the contested ones
are listed below. Code or tests changed for ZO-2, ZO-4 and DE-N3 (in the first code
commit) and for DE-M3, DE-N4 = CD-M3, DE-N7, CD-M4, CD-N4 and CD-N5 (after stage 7); each
change of behaviour started with a test that failed.

Open questions for the maintainer: Q1-Q4 in `design.md` and `goldfish_review_report.md`.

## Traceability matrix

FIX = changed in this change; CONTEST = kept as is, with the reason in the resolution;
→ Qn = left to the maintainer's answer.

| ID | Sev. | Resolution | Where |
|---|---|---|---|
| ZO-1 | Major | CONTEST → Q3 | D5 narrowed; Q3 |
| ZO-2 | Major | FIX | D4; `finish`; `test_apply.py` (3.8) |
| ZO-3 | Nit | FIX | D1; `SKILL.md` Phase 1 |
| ZO-4 | Nit | FIX | `dev/check_manifest.py` |
| ZO-5 | Nit | CONTEST | D6; Q2 |
| ZO-6 | Nit | FIX | D3 route step 2 |
| ZO-7 | Nit | FIX | D1, D3, D5 |
| IC-1 | Major | → Q1 | D3 alternatives B, C; Q1 |
| IC-2 | Nit | CONTEST → Q4 | D1 alternative C; Q4 |
| IC-3 | Nit | FIX | `render_inputs_warning` |
| IC-4 | Nit | FIX | `SKILL.md` Phase 7 |
| IC-5 | Nit | FIX | Risks; `dev/test_check_manifest.py` |
| C-1 to C-8 | Major | FIX | Context, Terms, trace table, D1, D3 |
| C-9 to C-18 | Nit | FIX | Terms, Facts, D1, D3, D5, Q1 |
| DE-M1 | Major | FIX, alt. → Q1 | `SKILL.md` Rules; D3; Risks; Q1 |
| DE-M2 | Major | FIX | D6; Risks; `CHANGELOG.md`; manifest delta |
| DE-M3 | Major | FIX | warning text; spec delta; Goals; `test_planner.py` |
| DE-M4 | Major | CONTEST → Q4 | D1 alternative C |
| DE-M5 | Major | FIX | D4 alternatives |
| DE-N1 | Nit | FIX | D2 alternative; Risks |
| DE-N2 | Nit | FIX | D3 alternative A |
| DE-N3 | Nit | FIX | `flags`; `SKILL.md` Phase 4 |
| DE-N4 | Nit | FIX | `plan_adopt`; `test_adopt.py` |
| DE-N5 | Nit | CONTEST | Risks |
| DE-N6 | Nit | FIX | warning text |
| DE-N7 | Nit | FIX | `cmd_commit`; `test_apply.py` |
| DE-N8 | Nit | FIX | Migration Plan |
| DE-N9 | Nit | FIX | D1 Bootstrap; `SKILL.md` Bootstrap |
| ST-M1 to ST-M5 | Major | FIX | Context, D2, Risks, D3 route, spec delta |
| ST-N1 | Nit | FIX in part | Goals (release check) |
| ST-N2 to ST-N8 | Nit | FIX | throughout |
| SY-M1 to SY-M7 | Major | FIX | D1, D3, D5, Risks, Migration Plan |
| SY-N1 to SY-N17 | Nit | FIX | rewrite of `design.md` |
| IZ-1 | Major | CONTEST in part | D4; `tasks.md` |
| IZ-2 | Major | FIX | Context finding 4; Goals |
| IZ-3 | Major | FIX | D3 route; D4 |
| IZ-4 | Nit | CONTEST | Risks |
| IZ-5 | Nit | FIX | Migration Plan |
| IZ-6 | Nit | FIX | `dev/test_check_manifest.py`; Risks |
| IZ-7 | Nit | FIX | D5; `SKILL.md` Rules |
| IR-M1 | Major | FIX | D1; `SKILL.md` Phase 1, Bootstrap |
| IR-M2 | Major | FIX | `SKILL.md` Phases 3, 4 |
| IR-M3 | Major | FIX (= ZO-2) | D4 |
| IR-M4 | Major | FIX (= DE-N3) | D3 |
| IR-M5 | Major | FIX | D5 |
| IR-M6 | Major | FIX | `dev/test_check_manifest.py` |
| IR-M7 | Major | FIX in part | `tasks.md`; `proposal.md` Impact |
| IR-M8 | Major | FIX | `tasks.md` preamble |
| IR-N1 to IR-N9 | Nit | FIX | `tasks.md`; docstrings; `SKILL.md` |
| CD-B1 | Blocker | FIX | Context (the skill) |
| CD-M1 | Major | FIX | D4; Risks |
| CD-M2 | Major | FIX | D5 |
| CD-M3 | Major | FIX (= DE-N4) | `plan_adopt` |
| CD-M4 | Major | FIX | `stale_warnings`; `SKILL.md` Phases 4, 7; `test_planner.py` |
| CD-M5 | Major | FIX in part | `tasks.md` |
| CD-M6 | Major | FIX | D3, D5 |
| CD-M7 | Major | FIX | spec delta (MODIFIED); task 3.8 |
| CD-N1, N2, N4-N7, N9-N11 | Nit | FIX | `tasks.md`; tests; `SKILL.md`; Risks |
| CD-N3 | Nit | CONTEST | `test_adopt.py` covers it |
| CD-N8 | Nit | CONTEST | resolution |
| PS-M1, PS-M2, PS-M4 | Major | FIX | `tasks.md`; design D6 |
| PS-M3, PS-M5 | Major | CONTEST | tasks done |
| PS-N1, N2, N10, N11 | Nit | FIX | `tasks.md` |
| PS-N3 to N9 | Nit | CONTEST | tasks done |
