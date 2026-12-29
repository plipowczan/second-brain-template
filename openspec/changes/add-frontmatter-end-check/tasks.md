# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. Public repository: no names, paths or numbers of
any real base in files, commits or the pull request. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: the decisions are small and stated in `proposal.md` (a new class, one class
for both mistakes, a copy of the export's rule with a test that compares the two, the class
needs PyYAML as a whole).

## 1. The scanner

- [x] 1.1 Tests (`test_lint_scan.py`), failing before 1.2: an indented `---` outside a
      written value is named with its line, and one inside a `|`, `>` or quoted value, or in
      a flow list, is not; a closing line `--- `, `---` with a tab, `----`, `--- x` or
      `---x` is named with its line, a CRLF one is not; the closing line is named when the
      YAML does not load, the indented one is not checked then; without PyYAML the class is
      in `not_checked`; the class is an issue, not a warning; on one table of headers,
      `okf_export.read_header` refuses exactly the notes lint lists under the class, at the
      same line.
- [x] 1.2 `lint_scan.py`: `frontmatter_end`, with `in_written_value` as the export has it.

## 2. The hook

- [x] 2.1 `tests/run_tests.py`: with the hook on, a commit whose only new finding is a
      closing line `--- ` goes through.

## 3. Skills, CHANGELOG and checks

- [x] 3.1 brain-lint `SKILL.md`: class 17, a next step for each mistake, the Scripts line,
      "Fix first".
- [x] 3.2 brain-export `okf.md`: lint lists these notes now; name the two headers it still
      does not list.
- [x] 3.3 `CHANGELOG.md`: an entry that says what an existing base has to do.
- [x] 3.4 Both test suites pass; `openspec validate add-frontmatter-end-check --strict`
      passes; `build_indexes.py` and `lint_scan.py` from the repository root change nothing
      in `content/_indexes` but `updated:` lines.
