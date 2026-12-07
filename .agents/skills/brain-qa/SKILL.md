---
name: brain-qa
description: 'Use when user says "research X", "what do my notes say about X", "co mam w notatkach o X". Answers from the vault citing notes, checks every gap before stating it, saves substantive answers to `_outputs/answers/` with their basis and gaps, and offers web research of real gaps, which starts only on the owner''s reply. `--no-save` answers without saving the answer. Do NOT use for researching a topic on the web from scratch (use `/b:research`).'
---

This skill's instructions are in `.claude/skills/brain-qa/SKILL.md`. Read that file and
follow it. Its folder, `.claude/skills/brain-qa/`, is this skill's base directory.
If that file does not exist, tell the user that this skill was removed from this base,
and stop.
