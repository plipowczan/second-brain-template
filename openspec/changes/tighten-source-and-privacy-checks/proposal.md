# Proposal

## Why

A review of 0.8.0 and of the changes merged after it found places where a script relies on
something it has not checked. None of them loses notes, and each needs input that did not
come from the owner. All of them are cheap to close, and closing them makes the promises the
documentation already makes hold without exceptions:

- `brain-upgrade` says that nothing of a source runs before the owner agreed to it, and that
  untracked files, tags and settings of a clone prove nothing. Three places fall short:
  reading a clone, accepting `--base`, and following links in a folder. A base without a
  stamp gets a weaker check of `--repo` than one with a stamp.
- `oplog.py` says that private terms never reach the log. When the script that knows the
  terms is missing, paths are written as they are.
- `/b:export --okf` leaves out linked notes and notes whose header it cannot trust;
  `/b:export` does not leave out linked notes, and two kinds of first line still pass the
  OKF export.
- A script that starts `git`, `gh`, `yt-dlp` or `ffmpeg` means the installed program. On
  Windows the current folder comes first in that search.
- A few short header lines can stand for a very large value. The scripts that load headers
  then do not finish.
- The report of `/b:watch` shows text from outside as text, with one exception.

## What Changes

- **A clone is read through a private copy** that git makes of it. The clone's own settings
  do not take part in reading its files. The same goes for a clone given as `--base`.
- **`--base` is accepted by content.** Its template files must be those of the release the
  adoption needs, by the history index of the source. A version number or a tag in the tree
  given is not enough. The renderer of a tree is one of its template files, or there is none.
- **A folder source is read without following links.** A link where the template ships a file
  stops the command; other links are ignored.
- **A base without a stamp follows the template's own repository**: `fetch` from another one
  needs `--allow-repository`, as on a base with a stamp.
- **The log masks when it cannot check.** Without the privacy script, and unless the privacy
  files are missing or list nothing, every path is written as `[private]` and a slug is
  `private`. The notice says so.
- **Bundles hold no linked notes.** `bundle.py pack` leaves them out and lists them under
  `skipped_links`; a path that leaves `content/` is refused.
- **Programs are looked up in the folders of `PATH` only**, never in the current folder.
- **Headers whose aliases repeat more than 10,000 values** are not loaded: the OKF export
  keeps the note at home, lint names it under `invalid_yaml`, and the index builder and
  `/b:watch` read the note as one without a header.
- **A header that YAML parses but cannot build**, such as one with a date that does not exist,
  costs only its own note: the index builder and `/b:watch` read the note as one without a
  header, and the OKF export keeps it at home.
- **First lines**: lint's `frontmatter_end` names every first line that starts with `---` but
  is not exactly that. The OKF export keeps a note at home when its first line that is not
  empty starts with `---`, also below blank lines or after a byte-order mark.
- **`/b:watch`** escapes the reason of an entry it held back.
- Two defects found on the way: the session hook writes the vault map in UTF-8 whatever the
  console uses, and `README.md` names the research skills by their current names.

## Non-goals

- A sandbox for the engine of a source the owner accepted: it still runs with the owner's
  rights. The consent step stays the boundary.
- Signatures for releases. The proof stays the HTTPS download from the repository.
- Tools that are not the scripts': what an agent runs itself, and the owner's own git
  settings, stay the owner's.
- `build_indexes.py` still ends when a note's `title:` is a list. That is an older defect of
  its own.

## Capabilities

### New Capabilities

- `export-bundle`: which notes `bundle.py pack` puts in a bundle.
- `external-programs`: how scripts find the programs they start.

### Modified Capabilities

- `template-upgrade`: reading a clone and a folder; the repository of a base without a stamp.
- `template-adoption`: what `--base` has to be.
- `operation-log`: what is written when the privacy script is missing.
- `okf-export`: first lines below blank lines; aliases that repeat too much.
- `lint-report`: the first line in `frontmatter_end`; aliases that repeat too much.
- `vault-indexes`: aliases that repeat too much.

## Impact

- `.claude/skills/brain-upgrade/` (`sources.py`, `kbtemplate.py`, `planner.py`, `upgrade.py`,
  `SKILL.md`), `brain-reindex/` (`oplog.py`, `build_indexes.py`), `brain-export/`
  (`bundle.py`, `okf_export.py`, `SKILL.md`, `okf.md`), `brain-lint/` (`lint_scan.py`,
  `metrics.py`, `SKILL.md`), `brain-watch/scripts/watch.py`, `brain-ingest/scripts/yt_fetch.py`,
  `brain-review/scripts/`, `brain-learn/SKILL.md`, `.claude/hooks/load_vault_map.py`,
  `README.md`, their tests, and `CHANGELOG.md`.
- An existing base needs no step of its own. Its next lint may name a first line it passed
  over before, and the next OKF export may keep a note at home that it copied before.
- No new dependency, no new manifest class, no change to the format of the stamp, the plan,
  the log or the bundle.
