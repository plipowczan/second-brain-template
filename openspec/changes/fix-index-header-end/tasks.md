# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. Public repository: no names, paths or numbers of
any real base in files, commits or the pull request. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: there is one decision, which end the builder follows. `proposal.md` states it,
with the table of headers it was made on.

## 1. The index builder

- [x] 1.1 Tests (`test_build_indexes.py`), failing before 1.2. The script runs in a
      temporary base. The note with a `|` block that holds an indented `---` keeps its title,
      tags and date in `catalog.md` and its tag in `vault-map.md`, and a `[[link]]` in a key
      after the block is no edge of `graph.md`. On one table of headers (valid ones, an
      indented `---` in a `|`, `>` or quoted value, a plain value continued by one, an end
      typed with a space in front, first and closing lines with more after the dashes, no
      closing line, an empty header, CRLF), the title, type and tags in `catalog.md` are those
      of `lint_scan.split_fm` followed by PyYAML.
- [x] 1.2 `build_indexes.parse_frontmatter`: the end `split_fm` takes.

## 2. CHANGELOG and checks

- [x] 2.1 `CHANGELOG.md`: an entry under `Fixed` that says what an existing base has to do.
- [x] 2.2 Both test suites pass; `openspec validate fix-index-header-end --strict` passes;
      `build_indexes.py` from the repository root changes nothing in `content/_indexes` but
      `updated:` lines.
