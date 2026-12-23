# add-engine-mismatch-warning

`plan` compares the files of the engine that runs it with the same files in the source it plans from, and warns, naming each file, when one differs or is missing: the one guard that also covers hand runs, an old copy of the skill and a tag moved between `fetch` and `plan` (question Q4 of `fix-upgrade-trial-findings`, decided 2026-12-08: yes, as a warning, in a change of its own); merged in PR #47 and released in 0.7.0
