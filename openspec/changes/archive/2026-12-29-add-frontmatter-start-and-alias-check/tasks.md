# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. Public repository: no names, paths or numbers of
any real base in files, commits or the pull request. No release: the manifest version and
`known-hashes.json` stay as they are.

This change builds on `add-frontmatter-end-check` (PR #60, merged, not archived yet): the
three requirements modified here are written from that change's delta. Archive this change
after that one, so that its text of those requirements is the one that stays.

No `design.md`: the decisions are small and stated in `proposal.md` (the first line in
`frontmatter_end`, the export's rule and not a wider one, a new class for the alias, a loop
found on the path).

## 1. The scanner

- [x] 1.1 Tests (`test_lint_scan.py`), failing before 1.2: a first line `--- `, `---  `,
      `---` and a tab, a non-breaking space or a byte-order mark is named with `line=1`, and
      the note's other findings do not change; a first line `---` with CRLF is not named;
      the first line is named when the YAML does not load; a list or a mapping that holds
      itself, directly or further down, is named under `alias_loop` with the line the value
      starts on, once per note; a value repeated through an alias is not named; the walk
      gets through a header nested three times deeper than Python's recursion limit, and
      finds a loop at its bottom; without PyYAML `alias_loop` is in
      `not_checked`; the class is an issue, not a warning; the agreement test with
      `okf_export.read_header` gets the new headers it refuses and reads.
- [x] 1.2 `lint_scan.py`: the first line in `frontmatter_ends`, and `alias_loop` with a walk
      that keeps the nodes it is inside, as the export's `in_itself`, without recursion.

## 2. The hook

- [x] 2.1 `tests/run_tests.py`: with the hook on, a commit whose only new finding is a
      first line `--- `, and one whose only new finding is a value that holds itself, go
      through.

## 3. Skills, CHANGELOG and checks

- [x] 3.1 brain-lint `SKILL.md`: class 17 names the first line, class 18 `alias_loop`, a next
      step for each, the Scripts line, "Fix first".
- [x] 3.2 brain-export `okf.md`: lint lists these two now.
- [x] 3.3 `CHANGELOG.md`: an entry that says what an existing base has to do.
- [x] 3.4 Both test suites pass; `openspec validate add-frontmatter-start-and-alias-check
      --strict` passes; `build_indexes.py` and `lint_scan.py` from the repository root change
      nothing in `content/_indexes` but `updated:` lines.
