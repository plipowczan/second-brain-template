# Review record — add-okf-export

## Round 1 — 2026-12-28 — reviewed 8f71792

| id | sev | where | finding | outcome |
|---|---|---|---|---|
| R1-1 | P2 | .claude/skills/brain-export/scripts/okf_export.py:223-224 | `[[1]](References.md)` is read as a wikilink, so a Markdown link with a local target loses its link | rejected: design D4 makes the exception only for a target with a scheme, a citation like `[[1]](https://…)`; any other `[[…]](…)` is read as `graph.md` and lint read it, a wikilink followed by text, which the test `[[Mint]](2024)` pins |
| R1-2 | P2 | .claude/skills/brain-export/scripts/okf_export.py:244-246 | A code span that runs over two lines is not taken for code, so a wikilink in it is converted | rejected: design D4 defines a code span as one within one line, as lint's `strip_code` does, so the copy links what the base's own graph counts as a link, and the check of D10 uses the same definition |
| R1-3 | P2 | .claude/skills/brain-export/scripts/okf_export.py:161-163 | An indented `---` inside a YAML block scalar is taken for the end of the header, so a note with a valid header is left out | fixed in 652d048 |

Test changes:
- `.claude/skills/brain-export/scripts/test_okf_export.py` — R1-3: a new test that a note with an indented `---` in a block scalar is exported, with its header unchanged but for `description`

Checks: `python tests/run_tests.py` — ALL PASS; `python tests/run_skill_tests.py` — ALL PASS,
2 skipped (Linux and macOS only); `python dev/build_codex_files.py --check`,
`python dev/check_manifest.py` and `openspec validate add-okf-export --strict` pass (Windows,
local)

Follow-up to R1-3, outside the Codex review: an automated security check of 652d048 found
that the fix let `publish: false` followed by an indented `---` through as the value
`false ---`, so a held-back note would be copied. An indented `---` is now accepted only inside
a block scalar or a quoted value; anywhere else the header is unreadable and the note stays
home. A new test covers both cases. Fixed in 4b9f567.
