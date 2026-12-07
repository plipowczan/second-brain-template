---
name: brain-lint
description: 'Use when user says "lint", "health check", "audit". Checks the vault for missing frontmatter, unknown types, notes outside the folders their type declares in schema.yml, broken wikilinks, orphans, stubs, inconsistent tags, TODO markers, stale content, source paths that lead nowhere and open contradictions; writes one report to `_outputs/reports/` with a next step per finding and what to fix first. Do NOT use for a look back at what changed (use `/b:review`).'
---

This skill's instructions are in `.claude/skills/brain-lint/SKILL.md`. Read that file and
follow it. Its folder, `.claude/skills/brain-lint/`, is this skill's base directory.
If that file does not exist, tell the user that this skill was removed from this base,
and stop.
