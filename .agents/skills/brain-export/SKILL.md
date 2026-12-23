---
name: brain-export
description: 'Use when the user says "export [[Note]]", "export #tag", "export FOLDER", "export --public", "export --okf", "wyeksportuj notatki", "make a bundle of notes". Packs selected notes into a zip that /b:import reads (verbatim, or redacted with --public), or with --okf writes a copy of the base or of folders in the Open Knowledge Format, for the owner''s own tools only; never changes a note. Do NOT use for a report or summary of notes (use /b:output).'
---

This skill's instructions are in `.claude/skills/brain-export/SKILL.md`. Read that file and
follow it. Its folder, `.claude/skills/brain-export/`, is this skill's base directory.
If that file does not exist, tell the user that this skill was removed from this base,
and stop.
