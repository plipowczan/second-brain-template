# Proposal

## Why

`refactor.py` reads a note, writes it, and goes on to the next one. When it stops on the way,
the base is left between two names: some notes link to the new one, the file has the old one.
Four things stop it today, each with a Python error:

| What | Example | What is left |
|---|---|---|
| a note that is not UTF-8 | saved in cp1250 or UTF-16, or one damaged byte | links up to that note rewritten, file not renamed; the error does not name the note |
| a new name the system refuses | `--new "What next?"` on Windows, or a folder that does not exist | **every** link rewritten, file not renamed |
| a note that cannot be written | read-only, or locked by another program | links up to that note rewritten, file not renamed |
| a write that ends early | a full disk | as above, and that note is cut off |

`relink`, which a merge uses before it deletes the merged note, has the first, third and fourth.

Every note it does write also gets the line ends of the system: on Windows LF becomes CRLF, on
Linux and macOS CRLF becomes LF. Git normalizes them in a base that has the template's
`.gitattributes`; a base without git keeps the change.

`gaps.py` stops on a saved answer that is not UTF-8, also without naming it.

## What Changes

- **All notes are read, and all changes computed, before the first write.**
- **A note that cannot be read ends the run with nothing changed.** The message names every
  such note, for UTF-8 with the line of the first byte that is not. Exit code 2, as for the
  other refusals of this script.
- **A write the system refuses is undone.** The file is renamed first, so a refused name
  touches no note. When a later write fails, or the run is interrupted from the keyboard, the
  notes written before it get their bytes back and the file its name. A file that cannot be put
  back is named, by the name it has then.
- **What an editor saves in the meantime is kept.** Reading everything first makes the time
  between reading a note and writing it longer, more than a second in a large base, and Obsidian
  saves on its own. So a note is written, and put back, only while it holds the bytes the script
  knows of. Otherwise the run ends as after a refused write.
- **Line ends stay.** The notes are kept as bytes, because that is what has to be put back, so
  nothing translates line ends any more.
- **`gaps.py` leaves out a saved answer that is not UTF-8** and names it in a new key
  `unreadable`, in the form `/b:lint` uses. The key is there only when there is such an answer.
- **Both name a file whose name is no valid text**, as Linux shows a name in an old code page:
  half a character is printed as its escape, `\udce9`.
- `brain-refactor/SKILL.md` says what to do after a refusal, and takes the pattern of
  `CONTRIBUTING.md` for descriptions, calibration and the closing message, as a skill does the
  next time it is changed.

### The decision: refuse, not skip

`/b:reindex` and `/b:lint` go on past a note they cannot read and name it. `/b:refactor` could
do the same: rename the file, repair the links it can read and list the note. It refuses,
because

- the note may link to the old name. After the change that link is broken, and nothing shows it:
  lint cannot read the note either;
- a merge deletes the old note next, so there is nothing left to go back to;
- the two others can be run again at any time. A rename cannot: the old name is gone, and
  `rename` no longer finds it;
- saving the file as UTF-8 takes the owner a moment.

The price is that one such note blocks every rename in the base, also of notes it does not link
to. The script does not search the bytes for the old name to find out: in an unknown encoding
"not found" proves nothing. It does not guess the encoding for the same reason.

Non-goals:

- A process that is killed, or a power cut, between two writes. That needs a journal on disk.
  In a base with git, `git status` shows what was written.
- A save in the instant between that check and the write of the same note. A lock would close
  it, and editors do not ask for one.
- A link to the old name that an editor adds meanwhile to a note the script has no reason to
  write. `/b:lint` lists it as broken.
- A note in UTF-16 without a byte-order mark and with ASCII letters only. Those bytes are valid
  UTF-8, so no script of the template notices it.
- A folder the system does not let the script list. It is passed over, as before.
- Links in `_raw/`, `_outputs/` and `templates/`, which `refactor.py` does not rewrite.

## Capabilities

### New Capabilities

- `note-refactoring`: a rename or a relink is done completely or not at all.

### Modified Capabilities

- `answer-capture`: the gap listing names a saved answer that is not UTF-8.

## Impact

- `refactor.py` (brain-refactor) and `gaps.py` (brain-gaps), their tests, `tests/run_tests.py`.
- `SKILL.md` of brain-refactor and brain-gaps, and the Codex stub of brain-refactor.
- `CHANGELOG.md`: an entry under `[Unreleased]`.
- On a base in which every note is UTF-8 and can be written, `refactor.py` prints what it
  printed before and changes the same links; only the line ends differ.
- No new dependency, placeholder or manifest class; no release.
