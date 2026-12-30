# Review record — tighten-source-and-privacy-checks

## Round 1 — 2026-12-29 — reviewed 9af195e

| id | sev | where | finding | outcome |
|---|---|---|---|---|
| R1-1 | P2 | .claude/skills/brain-reindex/scripts/build_indexes.py:96-103 | A header that YAML parses but cannot build, such as one with an impossible date, ends the whole build | fixed in eff0170 |
| R1-2 | P2 | .claude/skills/brain-reindex/scripts/oplog.py:129-130 | The look for listed terms ends a line only at a line feed, the term reader at every line break | fixed in eff0170 |

R1-1 was there before for a header that opens with `---`; the wider reading of first lines
since then added headers such as `--- # c`. `parse_fm` of brain-watch and `read_header` of the
OKF export had the same gap and are fixed with it: the export already caught an impossible
date, but not a value that does not fit its tag.

Test changes:
- `.claude/skills/brain-reindex/scripts/test_build_indexes.py` — R1-1: new class, no existing test changed
- `.claude/skills/brain-watch/scripts/test_watch.py` — R1-1: new test, no existing test changed
- `.claude/skills/brain-export/scripts/test_okf_export.py` — R1-1: three more headers in the table of those that stay home
- `.claude/skills/brain-reindex/scripts/test_oplog.py` — R1-2: new test, no existing test changed

Codex reviewed the local branch against `50bb616`, so the changes merged since then and this
change, without a review policy (the repository has no `REVIEW.md`).

Checks, on the tree with the fixes: `python tests/run_tests.py`: ALL PASS;
`python tests/run_skill_tests.py`: ALL PASS (986 run, 2 skipped: they need the executable bit,
which only Linux and macOS keep on disk).

## Round 2 — 2026-12-30 — reviewed bab0480

| id | sev | where | finding | outcome |
|---|---|---|---|---|
| R2-1 | P3 | .claude/skills/brain-lint/scripts/lint_scan.py:137-140 | The limit on repeated values counts the header's own mapping as one value too many, so a header one over the limit is still loaded | fixed in b4b8d62 |
| R2-2 | P3 | .claude/skills/brain-upgrade/scripts/sources.py:295 | The private copy of a clone keeps the refs of `git replace`, so its files need not be those of the commit shown | fixed in b4b8d62 |

R2-1 is Codex's only finding of this round. It is fixed in all four copies of the function.
R2-2 is not from Codex: it was found while the fixes of round 1 were read again. D1 stays as it
is, the copy gets one more setting.

Test changes:
- `.claude/skills/brain-lint/scripts/test_alias_limit.py` — R2-1: new test, no existing test changed
- `.claude/skills/brain-upgrade/scripts/test_sources.py` — R2-2: new test, no existing test changed

Codex reviewed the local branch against `a33c137`, again without a review policy.

Checks, on the tree with the fixes: every test and check of `python tests/run_tests.py` (67
checks) and `python tests/run_skill_tests.py` (988 run, 2 skipped: they need the executable bit,
which only Linux and macOS keep on disk) passes, run in parallel parts.
