# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. Public repository: no names, paths or numbers of
any real base in files, commits or the pull request. No release: the manifest version and
`known-hashes.json` stay as they are.

Each task is one commit with its tests, which fail before the change.

## 1. brain-upgrade

- [x] 1.1 A clone is read through a private copy (design D1): `sources.py`, the clone lines of
      *Bootstrap* in `SKILL.md`. Tests: settings, attributes and hooks of a clone used as
      `--source` and as `--base` start nothing, with and without consent; no temporary folder
      is left; a linked working tree and a remote-tracking branch are read; a clone that
      cannot be copied is refused with the reason.
- [x] 1.2 `--base` is proven by content, and a renderer is a template file (design D2):
      `sources.py`, `planner.py`. Tests: a clone with R's files is accepted; a clone or an
      archive with R's version or tag and a changed, missing or added template file is
      refused before its renderer runs; a `render.py` outside the template files is not run.
- [x] 1.3 A folder source is read without following links: `sources.py`. Tests with a
      symbolic link where the system allows one, and with a junction on Windows.
- [x] 1.4 A base without a stamp follows the template's repository: `upgrade.py`.

## 2. Programs

- [x] 2.1 Programs come from absolute folders of `PATH` (design D3): `kbtemplate.py`,
      `metrics.py`, `review_data.py`, `session_digest.py`, `watch.py`, `yt_fetch.py`. Tests: a
      program in the current folder is not found, an empty or relative entry is skipped, the
      copies of the function are the same text.

## 3. Privacy

- [x] 3.1 The log masks when it cannot check: `oplog.py`, brain-learn `SKILL.md`.
- [x] 3.2 A bundle holds no linked notes and no path out of `content/`: `bundle.py`,
      brain-export `SKILL.md`.
- [x] 3.3 The OKF export applies its first-line rule below blank lines and byte-order marks
      (design D4): `okf_export.py`.

## 4. Headers

- [x] 4.1 Aliases that repeat too much are found before loading (design D5):
      `okf_export.py`, `lint_scan.py`, `build_indexes.py`, `watch.py`, `okf.md`.
- [x] 4.2 `frontmatter_end` names every first line that is not exactly `---`:
      `lint_scan.py`, brain-lint `SKILL.md`, `okf.md`.

## 5. Small defects

- [x] 5.1 `watch.py` escapes the reason of a held entry in the report.
- [x] 5.2 `load_vault_map.py` writes UTF-8 whatever the console uses.
- [x] 5.3 `README.md` names the research skills by their current names.
- [x] 5.4 `build_indexes.py`, `watch.py` and `okf_export.py` go on after a header that YAML
      parses but cannot build (found in review).

## 6. Checks

- [x] 6.1 Both test suites pass; `openspec validate tighten-source-and-privacy-checks
      --strict` passes; `build_indexes.py` and `lint_scan.py` from the repository root change
      nothing in `content/_indexes` but `updated:` lines; `dev/check_manifest.py` and
      `dev/build_codex_files.py --check` pass.
