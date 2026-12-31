# Export to OKF (`--okf`)

`/b:export --okf [FOLDER ...]` writes a copy of the base, or of the named folders, as a new
folder outside the base that conforms to
[OKF 0.3](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md).
Wikilinks are not links in OKF. In the copy the links between the notes are ordinary
Markdown links, every source has a `resource`, and every folder an `index.md`.

**The copy is for the owner's own tools and is not to be sent on.** Titles, names and text of
the notes are in it unchanged; a link to a note that stays home still shows that note's name.
Say so in the question and in the closing message, in these plain words. When the owner
wants something to give to other people, that is `/b:export --public` without `--okf`.

The script does all the work and counts everything; the base is only read. Do not convert,
fix or copy anything by hand, and do not add files to the copy.

## 1. What to export

- No folder named: the whole base. Folders: pass them as they are, relative to `content/`.
- A tag or a `[[Note]]`: say that `--okf` takes only the whole base or folders, and stop.
- `--public` or `--level public`: say that this version has no privacy layer for OKF, so
  titles and names would leave with the copy, that `/b:export --public` alone makes a
  redacted zip, and stop.

## 2. Preview

From the root of the base:

```bash
python .claude/skills/brain-export/scripts/okf_export.py --preview --title "<name of the base>" [FOLDER ...]
```

`<name of the base>` is worked out as `source` is for the zip (`SKILL.md`, Bundle format); do
not ask for it. The preview writes nothing and prints one JSON object. Its keys are explained
at the top of the script.

## 3. Ask once

Show the numbers of the preview, leave out the lines that are 0, and ask:

```
OKF copy of <title>: <notes.exported> of <notes.in_scope> notes
Folders: <folder> <n> · <folder> <n> …
Stay home: <reason> <n> · <reason> <n> …            (say the paths when asked)
Links to notes a plain Markdown reader sees: <readable_links.before> now, <readable_links.after> in the copy
Links that become text: note not in the copy <n> · no such note <n> · file or image <n> · same note <n>
Goes to: <target>
The copy is for your own tools: titles and text are in it unchanged. Do not send it on.
Write it? [yes / other folders / other place]
```

A note that stays home for the reason `header` has a mistake in its frontmatter: name the
note and the `detail`, because the owner can fix it. One such mistake is an indented `---`
outside a `|` or `>` block or a quoted value: it is more likely an end line typed with a space
in front, and a mark such as `publish: false` above it would be lost. `/b:lint` lists such a
note too, under `frontmatter_end`, as it lists a first line and a closing line with anything
after their `---`. A value that holds itself through an alias
(`a: &x [*x]`) is under `alias_loop`, a header YAML cannot read under `invalid_yaml`, as is one
whose aliases repeat more than 10,000 values, and a key written twice under `duplicate_key`.
A note that is not UTF-8 stays home for the reason `unreadable`, and `/b:lint` lists it under
the same name.

Another choice of folders needs a new preview. Another place is passed as `--out <folder>`; it
must be new and outside the base.

## 4. Export

The same command without `--preview` and with `--out "<target>"`, the folder the owner
approved. The report has the same keys. When a number differs from the preview, a note
changed in between; say which number.

| Exit code | What to do |
|---:|---|
| 0 | step 5 |
| 1 | nothing was written; pass on the reason from stderr. No permission to write next to the base: ask for it or for another folder, and never choose one inside the base |
| 2 | a check failed and there is no copy; show `problems` and stop. It is a defect of the script or of one note, not something to work around |
| 3 | show the folder that was left behind, with its path, and ask before deleting it |

## 5. Closing message

```
OKF copy: <target>
Notes: <notes.exported> copied, <sum of notes.left_out> stayed home (<reason> <n>, …)
Links to notes a plain Markdown reader sees: <readable_links.before> before, <readable_links.after> in the copy
Links that became text: <not_in_copy + no_such_note + file + same_note>
Checks: passed (OKF 0.3 headers and index files, every converted link leads to a file)
This copy is for your own tools. Titles and text are in it unchanged. Do not send it on.
```

It is a snapshot: a later change in the base needs a new export. Say so only when asked.
