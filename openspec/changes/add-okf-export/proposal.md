# Proposal

## Why

`README.md` says that a base is portable because it follows the Open Knowledge Format
(OKF), and that wikilinks do not carry over: OKF 0.3 states that `[[wikilinks]]` are not
links (§6.1). Another OKF reader therefore sees none of the connections between the notes,
and none of the sources, because it ignores a `sources` entry without a `resource` (§5.1,
§11.2) and the template writes plain strings.

The notes should stay as they are: wikilinks are what Obsidian, the indexes, lint and
`/b:refactor` work with. So a copy is converted, not the base.

## What Changes

- **`/b:export --okf [FOLDER ...]`** writes a copy of the whole base, or of the folders the
  owner names, as a new folder outside the base. The copy conforms to OKF 0.3 (§11.1).
  - A wikilink to a note in the copy becomes `[text](relative/path.md)`. Any other wikilink
    becomes its visible text.
  - `summary` becomes `description`. `source` and `sources` become one `sources` list in
    which every entry has a `resource`: something a reader can follow, or a description.
  - Each folder has an `index.md`; the one at the top declares `okf_version: "0.3"`.
- **The copy is for its owner.** Titles and text are in it unchanged. The question before
  the export, the closing message and the top `index.md` say so, and say not to send it on.
- **A preview first.** It writes nothing and gives the counts the owner decides on.
- Notes the owner marked (`draft`, `private`, `publish: false`), notes in a folder named
  `private` and notes whose header cannot be read are left out and listed with the reason.
- The folder appears only after its content was read back and checked.
- `brain-export` gets a description, a `## Calibration` section and an output shape in the
  form `skill-descriptions` asks of a skill whose behaviour changes.

Nothing here is **BREAKING**. `/b:export` without `--okf`, with or without `--public`,
works as before.

Not in this version, all for one reason: a copy meant for other people needs a privacy
layer that three independent reviews found leaking.

- `--public --okf`: it is refused, with that reason.
- Sweeping the export for private terms, and letting single notes through.
- Copying images and other files: an embed becomes the file's name.

Not in this version because they are not needed to see the connections:

- Selecting by tag or by note.
- Links to headings: they would need the reader's own rule for heading anchors.
- Asking for a title, a description or a licence: the title is the name of the base, and a
  copy that is not given to anybody needs no licence.
- Importing or updating an OKF folder.

## Capabilities

### New Capabilities

- `okf-export`: what the copy holds and leaves out, how links, headers and sources are
  converted, the index files, the preview, and the checks before the folder appears.

### Modified Capabilities

None. `skill-descriptions` already covers the new description of `brain-export`.

## Impact

- New: `.claude/skills/brain-export/scripts/okf_export.py` with its tests, and
  `.claude/skills/brain-export/okf.md`, the procedure, read only when `--okf` is asked for.
- Changed: `.claude/skills/brain-export/SKILL.md`, its stub in `.agents/skills/`,
  `.claude/commands/b/export.md`, `AGENTS.template.md` (the EXPORT line), `README.md`,
  `tests/run_tests.py`, `CHANGELOG.md`.
- Not touched: `bundle.py`, `privacy_sweep.py`.
- Existing bases: nothing to do; the option arrives with `/b:upgrade`. No new dependency
  (PyYAML is already required). No release in this change.
