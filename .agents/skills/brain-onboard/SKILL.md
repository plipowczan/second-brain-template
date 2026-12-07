---
name: brain-onboard
description: 'Use when starting a fresh knowledge base from this template, or when the user says "onboard", "set up my KB", "initialize", "rozpocznij". Interviews the owner and personalizes the brain: renders CLAUDE.md, AGENTS.md and WRITING_STYLE.md, writes the note types with their templates and folders into schema.yml, scaffolds topic folders and builds the indexes. Do NOT use for pulling a newer template release into a base (use `/b:upgrade`).'
---

This skill's instructions are in `.claude/skills/brain-onboard/SKILL.md`. Read that file and
follow it. Its folder, `.claude/skills/brain-onboard/`, is this skill's base directory.
If that file does not exist, tell the user that this skill was removed from this base,
and stop.
