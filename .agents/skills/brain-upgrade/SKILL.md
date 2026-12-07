---
name: brain-upgrade
description: 'Use when the user says "upgrade", "update the template", "pull template updates", "zaktualizuj szablon", "aktualizacja bazy", or asks which template version this base runs. Pulls a newer template release into this base: dry run, one review table, apply, one commit (an unstamped base is adopted first); then offers a declaration of note types built from the base. Never touches notes in `content/`. Do NOT use for setting up a fresh clone (use `/b:onboard`).'
---

This skill's instructions are in `.claude/skills/brain-upgrade/SKILL.md`. Read that file and
follow it. Its folder, `.claude/skills/brain-upgrade/`, is this skill's base directory.
If that file does not exist, tell the user that this skill was removed from this base,
and stop.
