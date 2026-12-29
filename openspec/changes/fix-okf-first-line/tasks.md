# Tasks

The rules of `CONTRIBUTING.md` apply: the commit that changes behaviour carries its
`CHANGELOG.md` entry under `## [Unreleased]`; `python tests/run_tests.py` and
`python tests/run_skill_tests.py` pass. Public repository: no names, paths or numbers of
any real base in files, commits or the pull request. No release: the manifest version and
`known-hashes.json` stay as they are.

No `design.md`: the decisions are small and stated in `proposal.md` (refuse rather than
read, a literal test of the first line, the existing detail kept, a new requirement).

## 1. The reader

- [x] 1.1 Reproduce with `--preview` on a temporary base: a note with `publish: false` below
      a first line `--- # c`, `----`, `---x` or `--- &x` is in the copy; below `--- ` it is
      not.
- [x] 1.2 Test (`test_okf_export.py`), failing before 1.3: an export with one ordinary note,
      one note without a header that has `----` and `--- # c` further down, and a note with
      `publish: false` below each of the four first lines, with LF and with CRLF, one with
      only CR line ends, plus one below `--- `. Only the ordinary note and the one without a
      header are copied; each of the nine keeps the reason `header` and the detail
      `line 1: the opening line is not exactly ---`; the `--- ` note keeps
      `the first line of the file is not exactly ---`.
- [x] 1.3 `okf_export.py`: in `read_header`, after the existing first-line rule, a first
      line that starts with `---` raises `HeaderError` with the new detail.
- [x] 1.4 Scratch checks, not committed: the seven first-line rows of the lint agreement
      test (`--- `, two spaces, CRLF, a tab, a no-break space, a byte order mark after the
      dashes, both ends with a space) keep the old detail; an export whose header is
      dropped on write, followed by a body line `----`, `---x` or `--- # c`, passes its own
      checks.

## 2. CHANGELOG and checks

- [x] 2.1 `CHANGELOG.md`: the entry of `/b:export --okf` says that a note whose first line
      only starts with `---` stays home.
- [x] 2.2 Both test suites pass; `openspec validate fix-okf-first-line --strict` passes.
