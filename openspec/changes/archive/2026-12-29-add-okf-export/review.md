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

## Round 2 — 2026-12-29 — reviewed 0ee58b1

| id | sev | where | finding | outcome |
|---|---|---|---|---|
| R2-1 | P1 | .claude/skills/brain-export/scripts/okf_export.py:562-566 | A note that is a symbolic link is read through the link, so `TOPIC/Shared.md` pointing into `private/` or outside the base puts that text in the copy | fixed in 2e6b798 |
| R2-2 | P2 | .claude/skills/brain-export/scripts/okf_export.py:136-138 | `content/` is cut from a folder name before the name is tried as given, so `content/TOPIC` never means a folder `content/content/TOPIC` | fixed in 2e6b798 |
| R2-3 | P2 | .claude/skills/brain-export/scripts/okf_export.py:442-444 | A list or mapping that holds itself through an alias (`source: &s [*s]`) passes the header reader, and writing the header out ends the whole run with a `RecursionError` | fixed in 2e6b798 |

Test changes:
- `.claude/skills/brain-export/scripts/test_okf_export.py` — R2-1: a new test that a note which is a symbolic link stays home with the reason `symbolic link`; no existing test changed
- `.claude/skills/brain-export/scripts/test_okf_export.py` — R2-2: a new test that `content/TOPIC` means `content/content/TOPIC` when that folder exists; no existing test changed
- `.claude/skills/brain-export/scripts/test_okf_export.py` — R2-3: a new test that a value holding itself keeps only its note home; no existing test changed

Checks: `python tests/run_tests.py` — ALL PASS; `python tests/run_skill_tests.py` — ALL PASS,
2 skipped (Linux and macOS only); `python dev/build_codex_files.py --check`,
`python dev/check_manifest.py` and `openspec validate add-okf-export --strict` pass (Windows,
local). The three new tests fail on 0ee58b1 and pass with the fix.

Follow-up to R2-1, outside the Codex review: an automated security check of 2e6b798 found that
only the note itself was tested for a link, while `os.walk` goes into a Windows junction, which
is no symbolic link, so a note below a junction was still read from wherever it leads. Every
part of the path below `content/` is now tested, for a symbolic link and for a junction by its
reparse tag. A new test in `.claude/skills/brain-export/scripts/test_okf_export.py` (Windows
only) covers it; no existing test changed. Fixed in afa054d.

## Round 3 — 2026-12-29 — reviewed db4a5e2 (the fixes since 0ee58b1)

| id | sev | where | finding | outcome |
|---|---|---|---|---|
| R3-1 | P1 | .claude/skills/brain-export/scripts/okf_export.py:635-637 | `through_link()` does not test `content/` itself, so a `content/` that is a link to another folder is exported | rejected: the base is what `content/` leads to, and `build_indexes.py` and lint read the same notes; D2 tests the links between a note and `content/`, and leaving out every note of a base whose `content/` is linked in from elsewhere would refuse its export |
| R3-2 | P2 | .claude/skills/brain-export/scripts/okf_export.py:139-142 | A folder `content/content/TOPIC` without notes does not count, so `content/TOPIC` falls back to `TOPIC`, against D11 | fixed in d6a69ba |

Test changes:
- `.claude/skills/brain-export/scripts/test_okf_export.py` — R3-2: a new test that `content/TOPIC` stops the run when `content/content/TOPIC` exists without notes; no existing test changed

Checks: `python tests/run_tests.py` — ALL PASS; `python tests/run_skill_tests.py` — ALL PASS,
2 skipped (Linux and macOS only); `python dev/build_codex_files.py --check`,
`python dev/check_manifest.py` and `openspec validate add-okf-export --strict` pass (Windows,
local). The new test fails on db4a5e2 and passes with the fix.
