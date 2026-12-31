---
name: brain-refactor
description: 'Use when the user says "rename note", "move note", "merge notes", "split note", or "refactor [[Note]]". Renames, moves, merges, or splits notes while repairing every wikilink, rebuilds the indexes and writes one row to the operation log. Do NOT use for finding notes to retire or merge (use `/b:curate`).'
---

This skill's instructions are in `.claude/skills/brain-refactor/SKILL.md`. Read that file and
follow it. Its folder, `.claude/skills/brain-refactor/`, is this skill's base directory.
If that file does not exist, tell the user that this skill was removed from this base,
and stop.
