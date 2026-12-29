# Tasks

The rules of `CONTRIBUTING.md` apply. Public repository: no names, paths, note titles, topic
names or numbers of any real base in files, commits or the pull request. No release: the
manifest version and `known-hashes.json` stay as they are.

The branch stood on `change/lint-okf-checks`. After `add-okf-lint-checks` was released in
0.8.0, it was moved onto `origin/main` before the pull request.

## 1. Plan

- [x] 1.1 Three independent reviews of the earlier plan. All found its privacy layer leaking.
- [x] 1.2 The maintainer decides (2026-12-23): the first version is for the owner only. This
      plan is cut to that.

## 2. The converter, tests first

- [x] 2.1 `brain-export/scripts/test_okf_export.py` on a fictional base the test writes: what is
      left out (D2) and unreadable headers (D3), a CRLF note, code (D4), names against a
      `graph.md` built by `build_indexes.py` for the same base (D5), every row of the table of
      links (D6), headers and sources (D7), index files (D8). The counts add up: the kinds give
      the number of wikilinks found, and `after` minus `before` gives `to_note`.
- [x] 2.2 `brain-export/scripts/okf_export.py`: D2 to D8 and the preview. Python 3.11, standard
      library and PyYAML, no network.

## 3. Writing and checks, tests first

- [x] 3.1 Tests: target exists, target inside the base, missing parent folder, `--public`, a
      name that is no folder, a failing check, an exception while writing, Ctrl+C and a
      temporary folder that cannot be removed. Each gives its exit code (D11) and leaves no
      folder. Every file of the base has the same bytes after each test.
- [x] 3.2 The temporary folder (D9), the checks (D10), the exit codes and the report (D11).

## 4. The skill and the documents

- [x] 4.1 `brain-export/okf.md`: preview, the one question, the export, the closing message.
- [x] 4.2 `SKILL.md`: when to read `okf.md`; the refusal of `--public --okf`; a description in
      the pattern of `skill-descriptions`, within 500 characters; `## Calibration`; the output
      shape. The workflow of the zip is not touched. `/b:export` command text.
- [x] 4.3 `AGENTS.template.md` (EXPORT line), `README.md` (the sentence on wikilinks and OKF, a
      row for `/b:export`), `python dev/build_codex_files.py`.
- [x] 4.4 `CHANGELOG.md`, `Added`, in the commit that brings the option.
- [x] 4.5 `tests/run_tests.py`: a preview and an export of the fictional base from the command
      line.

## 5. Proof

- [x] 5.1 `python tests/run_tests.py`, `python tests/run_skill_tests.py`,
      `python dev/build_codex_files.py --check` and
      `openspec validate add-okf-export --strict` pass. `bundle.py` and `privacy_sweep.py` have
      no difference to the base of the branch.
- [x] 5.2 On a large real base: the preview, then one export outside this repository, deleted
      afterwards. Recorded here without figures, because this repository is public: whether the
      links became visible, whether every converted link leads to a file, and whether the base
      kept its bytes. Done 2026-12-23: before the export a CommonMark parser found no link to
      a note, in the copy it found them, and every one led to a file; another OKF 0.3
      validator found no error; the preview and the export gave the same numbers; the base
      kept its bytes; the folder was deleted.

## 6. Pull request

- [x] 6.1 Push and pull request to `main` after the maintainer says so; the maintainer merges.
      Done 2026-12-29: PR #58, squash-merged on the maintainer's word after three Codex review
      rounds (`review.md`).
