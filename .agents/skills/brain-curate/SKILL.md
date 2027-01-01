---
name: brain-curate
description: 'Use when the user says "curate", "prune", "cleanup the vault", "retire stale notes", "wyczyść bazę". Scores notes for staleness, isolation, dead links and duplication, writes a triage report and, on confirmation, retires notes to `_graveyard/`, merges or refreshes them and writes one row to the operation log. Do NOT use for a check that changes nothing (use `/b:lint`) or for notes the user wants renamed, moved or merged (use `/b:refactor`).'
---

This skill's instructions are in `.claude/skills/brain-curate/SKILL.md`. Read that file and
follow it. Its folder, `.claude/skills/brain-curate/`, is this skill's base directory.
If that file does not exist, tell the user that this skill was removed from this base,
and stop.
