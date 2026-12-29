# Design

## Context

See `proposal.md` for the reasons. On 2026-12-23 the maintainer decided that the first
version is for the owner of the base only. Three reviews of the earlier, larger plan agreed
that its privacy layer was most of the work and still let titles and file names through.
This version removes the cause: the copy is not for anybody else.

The target is OKF 0.3
(<https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md>). A
bundle conforms when every header is a YAML mapping between two lines that are exactly
`---`, and every `index.md` has the layout of §8 (§11.1). Everything else below makes the
copy useful, not conformant.

### Measured on a large real base

The decisions below were checked against a large real base on 2026-12-23. Its figures
stay out of this repository, which is public.

## Goals / Non-Goals

**Goals:** one command, one question, one folder in which a reader of plain Markdown links
sees the connections of the base. The base is only read.

**Non-Goals:** as in `proposal.md`.

## Decisions

### D1. One script, one conversion

`okf_export.py` converts everything in memory. The preview prints the report of that
conversion and stops. The export writes the same files, reads them back and prints the same
report. So the two cannot use other names or count in another way.

The procedure for the agent is in `brain-export/okf.md`, which the skill reads only for
this option, as `brain-qa` does with `gap-research.md`.

### D2. What is in the copy

The base's notes are the files `build_indexes.py` puts in `graph.md`: `.md` files outside
`_raw`, `_indexes`, `_outputs`, `_graveyard`, `templates` and `.obsidian`, without
`*.template.md`, the meta files and files that start with `_` (so never `_privacy*.md`).
Anything else is not a note: it is not in the copy and not in the report.

The scope is all of them, or those in the folders the owner names and below. A name that is
no folder with notes stops the run, and so does a folder that cannot be opened.

A note in scope is left out, without a question, and listed with the first reason that fits:

| Reason | When |
|---|---|
| `private folder` | a folder in its path is named `private`, in any letter case |
| `infrastructure` | a folder in its path, or the file, starts with `_` or `.` |
| `template` | a folder in its path is named `templates`, in any letter case |
| `reserved name` | the file is `index.md` or `log.md`, in any letter case (OKF §3.1) |
| `symbolic link` | the file, or a folder between it and `content/`, is a symbolic link or a Windows junction: what it points to may lie outside the base or in a folder that stays home. A linked `content/` is the base itself, as for every other script |
| `unreadable` | the file cannot be opened or is not UTF-8 |
| `header` | the header cannot be read (D3); the detail says why |
| `marked draft`, `marked private` | the header has `draft` or `private` with a value other than no |
| `marked publish: false` | the header has `publish` with the value no |

"No" is `false`, `no`, `n`, `off` or `0`, quoted or not, in any letter case, and the letter
case of the key does not count either. An empty value is the same as no key. `status: draft`
is not a mark: it is OKF's own way to say "not reviewed yet", and the reader sees it.

A note without a `type` is exported and counted: an OKF reader skips it, and lint asks for
one anyway.

### D3. One strict reader for headers

The same function reads the notes and, later, the finished copy. A header:

- starts on the first line of the file, and that line is exactly `---`. A byte order mark,
  a blank line or a space before or after it makes the header unreadable for OKF;
- ends at the next line that starts with `---` followed by nothing but white space, and
  that line is exactly `---` too, so `--- ` makes the header unreadable. An indented `---`
  does not end the header. Inside a block scalar (`|`, `>`) or a quoted value it is a line of
  that value; anywhere else it makes the header unreadable, because it is more likely an end
  typed with a space in front, and a mark like `publish: false` above it would be lost;
- is a YAML mapping, and no key is written twice, at any depth;
- has no list or mapping that holds itself through an alias, as `a: &x [*x]` does: PyYAML
  loads it, but it cannot be written out again.

The end of a line is LF or CRLF and does not count as part of it. Files are read and
written as bytes, so the line endings of a note stay as they are.

A file that does not start with `---` has no header. That is allowed (§3.2). An empty header
is not a mapping, so it is not written: the copy has a blank line in its place. When another
`---` line follows such a header, the note is left out, because that line would then look
like the start of a header.

`lint_scan.split_fm` is not used: it takes any line that begins with `---` for the end.

### D4. One definition of code

One function says which characters of a body are code. The converter, the check that no
wikilink is left and the counter of ordinary links all use it:

- a fenced block with ``` or `~~~`, also in a quote or after a list bullet. It closes on a
  line of the same character that is at least as long, or where its quote ends; without
  that it runs to the end of the note;
- a code span within one line, with any number of backticks.

A line indented by four spaces is **not** code. Whether it is depends on the lists around
it; lint does not treat it as code either, and such a line can hold links.

A `[[…]]` is a wikilink when it is outside code, on one line and not escaped with `\`.
`[[1]](https://…)` is not one: it is a Markdown link whose text is `[1]`.

### D5. Which note a name means

The rule of `resolve()` in `build_indexes.py`: the exact path, else the file name, and with
several notes of that name the first by path. Where that finds nothing: the name without
regard to letter case, as lint does. The alias, the heading and the block are cut off first.

The script has its own copy of these few lines, because importing `build_indexes.py`
rewrites the indexes. A test builds `graph.md` for a fictional base and compares the two.

The name is looked up among **all** notes of the base, not only the exported ones. So a link
in a copy of one folder never moves to another note of the same name.

### D6. Links

| In the note | In the copy | Counted as |
|---|---|---|
| to a note in the copy, embeds (`![[Note]]`) included | `[text](relative/path.md)` | `to_note` |
| to a note that is not in the copy: another folder, or left out | the text | `not_in_copy` |
| to a name that no note has | the text | `no_such_note` |
| to a heading or block of the same note | the text | `same_note` |
| to a file of the base that is not a note (image, template, raw source), and any embed that is not of a note | the text; for an embed the file name | `file` |

There is one rule for a link without a note in the copy: its visible text stays. The text is
the alias, else the name without folders, else `Name > Heading`. Characters that Markdown
would read as formatting are escaped. A heading or block of another note is dropped: the
link leads to the note.

Targets are relative to the note, and every character but ASCII letters, digits, `/`, `-`,
`_`, `.` and `~` is percent-encoded. Notes keep their paths and names.

**Ordinary links and reference definitions stay as written.** They already are links in OKF,
and because every note keeps its path, one that works in the base works in the copy when its
target is there. One that does not is a broken link, which OKF allows (§6.1). Rewriting them
needs a Markdown parser, and a base made from this template links with wikilinks. The report
counts those to local files as `ordinary`.

**Wikilinks in header values stay as written** and are counted as `in_headers`: OKF knows no
links there.

### D7. The header

Only two things change; every other line keeps its bytes, comments included.

- `summary` becomes `description`, the key OKF readers and the index files use. When the note
  already has a `description`, both stay.
- `source` and `sources` become one `sources` list, in the place of the first of them:

| Value | `resource` | Counted as |
|---|---|---|
| a web address | the address | `url` |
| a text with one web address | the address, and the text as `title` | `url` |
| a note in the copy, as a path or wikilink | `/path/to/note.md`, percent-encoded | `note` |
| any other note or file of the base, also a `_raw/` path that no longer exists | `file of the base, not in this copy: <path>` | `description` |
| other text | the text; one word or a text starting with `/` gets `source as written in the base: ` in front, so that nobody reads it as a path | `description` |
| a mapping | its keys stay; `resource` follows this table, or is made from `title` when it is missing | |

Edits are made at the positions PyYAML gives for the keys and values. A header written in
one pair of braces, or with anchors, is written anew first.

`generated` and `verified` are not written: the base does not record what they claim.

### D8. The index files

Every folder of the copy has an `index.md` with the sections `# Folders` (each subfolder with
its number of notes) and `# Notes` (`* [title](file.md) - description`), without the section
that would be empty. Only the top one has a header: `okf_version: "0.3"`, `title` and
`description`.

The title is the name the skill already works out for `source` in the zip manifest, given
with `--title`; without it, the name of the base's folder. The owner is not asked.

The `description` and the first section of the top index say that the copy is for the owner's
own tools, that titles and text are unchanged, and not to send it on.

### D9. Where the folder goes

Default: next to the base, `<base folder>-okf-YYYY-MM-DD`, with `-2`, `-3` when taken.
`--out` names another place. Refused: a path that exists, a path inside the base, a parent
folder that does not exist.

The script builds in a temporary folder beside the target, `<name>-….unfinished`, and renames
it at the end. Whatever ends the run early, an exception, a failed check or Ctrl+C, the
temporary folder is removed. When it cannot be, the script says so with its path and exits
with 3. Only a killed process can leave one behind without a word; its name says what it is.

### D10. The checks

On what was read back from disk, before the rename:

1. the files are the ones that were built, byte for byte;
2. every header passes D3, no file but `index.md` has a reserved name, and every `index.md`
   has the layout of §8: a header only at the top, and nothing but headings that each have at
   least one entry;
3. no wikilink is left outside code;
4. every link the script wrote, and every `resource` that starts with `/`, leads to a file in
   the copy. An ordinary link that already led nowhere in the note is the author's.

The preview runs 2 to 4 on the files in memory, so it also says whether the export would pass.

### D11. The interface

```
python .claude/skills/brain-export/scripts/okf_export.py
    [--root VAULT] [--preview] [--out FOLDER] [--title TEXT] [FOLDER ...]
```

`--root` is the folder that holds `content/` (default: the current one). `FOLDER` is
relative to `content/`; `content/TOPIC` is taken for `TOPIC` only when `content/` has no
folder `content/TOPIC`. `--public` is accepted only to be refused with its reason.

| Exit code | Meaning |
|---:|---|
| 0 | done; the report is on stdout |
| 1 | refused, or could not run; the reason is on stderr, nothing was written |
| 2 | a check failed; the report names it under `problems`, there is no copy |
| 3 | the run failed and its temporary folder could not be removed; the path is on stderr |
| 130 | interrupted; there is no copy |

The report is one JSON object with the same keys for the preview and the export:

| Key | Value |
|---|---|
| `mode` | `preview` or `export` |
| `title`, `target` | the title, and the folder that would be or was written |
| `folders` | notes in the copy per topic folder (first level; `(root)` for loose ones) |
| `notes` | `in_scope`, `exported`, `without_type`, and `left_out` as reason → number |
| `left_out` | a list of `path`, `reason` and, for `header` and `unreadable`, `detail` |
| `links` | `to_note`, `not_in_copy`, `no_such_note`, `same_note`, `file`, `ordinary`, `in_headers` |
| `sources` | `url`, `note`, `description` |
| `readable_links` | links to a note that a reader of plain Markdown links sees: `before` in the exported notes as they are in the base, `after` in the copy, both found by the same counter |
| `problems` | failed checks; empty when all passed |

### D12. One question

The skill runs the preview, shows the topic folders with their counts, the notes left out by
reason, the links by kind and the target, says that the copy is not to be sent on, and asks
once. The closing message is fixed and uses the names of the report.

## Risks / Trade-offs

- **The owner sends the copy on anyway.** → It says what it is in the question, the closing
  message and its own top `index.md`. The script cannot do more.
- **A folder does not say that it is private.** Most notes carry no mark of their own. → The
  question shows the folders, and the copy stays with the owner.
- **HTML, callouts, Mermaid and formulas pass through as written.** A plain Markdown reader
  shows a callout as a quote.
- **An agent in a sandbox may not write next to the base.** → It asks for permission or
  another folder; the script never falls back to a place inside the base.

## Migration Plan

None: a new option, no new file in `content/`. `/b:upgrade` brings it. Reverting the change
removes it.
