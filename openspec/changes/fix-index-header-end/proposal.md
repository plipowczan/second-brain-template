# Proposal

## Why

`build_indexes.py` (`/b:reindex`) ends a note's frontmatter at the first line whose `strip()`
is `---`. For YAML, an indented `---` is a line of a value. So in a valid note such as

```yaml
---
type: tool
summary: |
  a
  ---
title: N
---
```

the builder ends the header inside the `|` block. `title`, and every key after the block, is
missing from `catalog.md`, `graph.md` and `vault-map.md`. The rest of the header becomes the
note's body, so a `[[link]]` in a later key becomes an edge of `graph.md`. A quoted value
spread over lines, with such a line in it, loses the whole header, because the part before
the line does not load.

Three readers in this repository disagree on where the header ends:

| Reader | First line | End of the header |
|---|---|---|
| `lint_scan.split_fm` (`/b:lint`) | starts with `---` | the next line that starts with `---` |
| `okf_export.read_header` (`/b:export --okf`, design D3 of `add-okf-export`) | exactly `---` | the next line that is `---` with nothing after it but white space, and it must be exactly `---`; an indented `---` outside a block scalar or quoted value makes the header unreadable |
| `build_indexes.parse_frontmatter` (`/b:reindex`) | `---` once stripped | the next line that is `---` once stripped, indented or not |

## What Changes

- **`parse_frontmatter` takes the header lint takes.** The file starts with `---`, and the
  header ends at the next line that starts with `---`. An indented `---` does not end it.
  The body is the text after the closing line, as before.
- **A new unit suite, `test_build_indexes.py`**, next to the script. The note above keeps its
  title, tags and date in the three indexes. On one table of headers, the builder reads the
  same keys as `lint_scan.split_fm` followed by PyYAML.

### The decision: lint's end, not the export's

In a header that PyYAML loads, no line at column 0 is `---` with only white space after it,
and a block value ends at the first line that is not indented. So for almost every valid note
both rules pick the same line, the `|` example included. The one exception is a quoted value
spread over lines with a line at column 0 such as `----`: lint's end cuts the value there.
The rules mostly differ on ends that are mistyped. For those, this table shows what the
indexes get from each rule:

| Header | Before | Lint's end (chosen) | The export's end | What `/b:lint` says |
|---|---|---|---|---|
| an indented `---` in a `\|` block or a quoted value | keys below lost; all lost in a quoted value | read | read | nothing: the header is valid |
| a plain value continued by an indented `---` (`summary: a`, then `  ---`) | keys below lost | read, `summary: a ---` | refused | `frontmatter_end`¹ |
| an end typed with a space in front (` ---`), no line that starts with `---` after it | read as meant | no frontmatter | refused | `missing_frontmatter` |
| the same, with a `---` rule further down the body | read as meant | lost: the YAML does not load | refused | `invalid_yaml` |
| a closing line `--- ` | read | read | refused | `frontmatter_end`¹ |
| a closing line `----` or `---x` | all lost | read | refused | `frontmatter_end`¹ |
| a first line `--- ` | read | read | refused | nothing |
| a first line `---` with a tab after it | read | lost: the YAML does not load | refused | `invalid_yaml` |
| a first line `----` | all lost | lost: the YAML does not load | no header | `invalid_yaml` |
| a quoted value spread over lines, with a line `----` at column 0 | read | lost: the YAML does not load | read | `invalid_yaml` |

¹ Once `add-frontmatter-end-check` (PR #60) is merged. Before that, lint names nothing.

Lint's end is the smaller choice:

- **One reading inside the base.** Lint's frontmatter classes are about the block `split_fm`
  takes. The description of `invalid_yaml` already says that the index builder loses that
  header. With one end for both, every note whose header the indexes lose is a note that lint
  names. A note that lint passes is indexed as lint read it.
- **Fewer changed entries in existing bases, and lint names each one that loses keys.** With lint's
  end, an entry changes only when a line of the header has white space before its `---`,
  when the closing line has more than white space after its `---`, or when the first line
  has more than spaces after it. The export's end would also drop headers that
  index well today: a closing line `--- `, and a first line `--- `. For that first line, lint
  names nothing, so the owner would not learn why the note turned untyped.
- **The builder cannot refuse a note.** It lists every note. The export can be strict
  because it writes a copy for other tools and has a place for a header it cannot read: the
  note stays home, with the reason `header`. The builder would need a rule for what a refused
  header becomes, and no header loses more than lint's reading.
- **A copy of the rule, not an import.** `lint_scan.py` belongs to another skill. An upgrade
  can leave an owner-edited brain-lint next to a newer brain-reindex. The rule is three
  lines, and a test loads `lint_scan.py` by path and runs both on the same headers.
  `okf_export.py` keeps its copy of `resolve()` in step with `build_indexes.py` in the same
  way (design D5 of `add-okf-export`).

The cost is a note whose end was typed with a space in front. The builder used to read it as
meant. Now the indexes show it as lint reads it: without frontmatter, or with a header that
does not load. In the second case the text down to the next line that starts with `---` is
part of that header, so its links leave `graph.md` until the end is fixed. Lint names each
such note, and the optional pre-commit hook already blocks a commit of the first kind
(`missing_frontmatter`).

Non-goals:

- A change to how lint or the export reads a header.
- A change to a note. The owner fixes what lint names.
- The other faults of `parse_frontmatter`. A value that does not fit its tag
  (`enabled: !!bool maybe`), or a date that does not exist, still raises outside
  `yaml.YAMLError` and stops the whole reindex. That is a follow-up.

## Capabilities

### New Capabilities

- `vault-indexes`: where the index builder takes a note's frontmatter to end, and a test that
  keeps that rule equal to lint's.

### Modified Capabilities

None.

## Impact

- `.claude/skills/brain-reindex/scripts/build_indexes.py`; a new
  `.claude/skills/brain-reindex/scripts/test_build_indexes.py`, which
  `tests/run_skill_tests.py` finds without a change.
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- The next `/b:reindex` of a base changes the entries of notes whose header has a line with
  white space before its `---`, a closing line with more than white space after its `---`,
  or a first line with more than spaces after it. When the
  `kb-maintain` workflow is on, it opens one index-refresh pull request for these entries.
  The indexes of other notes stay as they are.
- No new dependency, placeholder or manifest class; no release.
