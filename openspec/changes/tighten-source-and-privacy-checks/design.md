# Design

Only the decisions that had more than one reasonable answer. The rest is in `proposal.md`.

## Context

`brain-upgrade` installs releases of the template into a base. Its *source* is a download, a
release `.zip`, a folder or a git clone. Only a download counts as verified: the engine
fetched it itself over HTTPS. Any other source needs the owner's consent
(`--allow-repository`), first at `fetch`, which runs from the base's own copy of the engine,
and again at `plan`, which runs from the source's engine.

*Adoption* (`plan --adopt`) stamps a base made before stamps existed. It finds the release
**R** that the base matches best and needs R's own files. When the source is a newer release,
R's files come from the clone's tag, from `--base` or from a download. The source carries a
*history index* (`known-hashes.json`): the hash of every template file in every release.

`render.py` is the template's small renderer for `CLAUDE.md` and similar files. The planner
runs R's `render.py` to see whether the base's `CLAUDE.md` is still what R rendered.

## D1. A clone is read through a copy that git makes

Reading a clone means `git show`, `git rev-parse` and `git archive`. Run inside the clone,
these follow the clone's own configuration, and `fetch` has to read the clone before it can
show the owner what they would agree to. So the reading itself must not depend on the clone's
configuration.

`sources.py` makes a bare copy with `git clone --no-local --mirror` into a private temporary
folder, runs every read there, and deletes the copy before the function returns. Git's
documentation names this as the way to look into a repository one does not trust: the serving
side ignores the settings that could start something, and the copy gets objects and refs but
no configuration and no hooks. `--mirror` keeps every ref, so `--ref origin/main` still works.
The refs of `git replace` come along too, so the copy is told not to use them
(`core.useReplaceRefs=false`): the files are those of the commit the owner is shown.

Two questions still go to the clone itself: whether the folder is the top of a working tree
(`git rev-parse --show-toplevel`), and where its configuration file is
(`git rev-parse --git-common-dir`), from which the origin URL is read with
`git config --file`. Neither reads an object.

Alternatives:

- *Turning settings off one by one with `-c`.* The names of filters are free, so the list
  could never be complete.
- *Reading objects without attributes (`git cat-file`).* It leaves out filters, but a clone
  that lacks objects would still fetch them by its own settings, and the result would differ
  from GitHub's archive where the template uses `export-ignore`.

Cost: one local clone per read, well under a second for this repository. What no longer works:
a `--ref` that only the reflog or a stash of the clone knows, and a clone made without all its
objects (`--filter`). Both stop with a message that says so.

The manual steps in `SKILL.md` (*Bootstrap*) do the same with one `git clone` command.

## D2. `--base` is proven by content, never by its own tag

Before, a tree given as `--base` was R when its files matched the source's history index, or
when it was a clone with a tag `v<R>` on the commit read. The second test proves nothing: the
tag comes with the clone. It is dropped. The tree must have exactly the template files the
index lists for R, no file missing, changed or added. When R is the source's own version, equality with the
source's files counts as well, because a release does not always stand in its own index.

`find_render_py` takes `render.py` only from the tree's template files (class `owned`), the
set the comparison covers. A file the manifest excludes or classes otherwise is never run.
Together the two rules mean that code from `--base` runs only when it is, byte for byte apart
from line ends, code of a release the accepted source lists.

The tag `v<R>` in a clone that is itself the **source** is still taken without this test. The
owner accepted that clone, and its engine is already the one running.

Not covered: the history index inside `--base`, which cannot list its own hash. It is data
that is never run, and the upgrade that follows an adoption replaces it.

## D3. Programs come from absolute folders of `PATH`

On Windows both Python's `shutil.which` and the system's own search look in the current
folder first, and the scripts run with a base as the current folder. Each script gets a small
function that walks the absolute folders of `PATH` (and the endings in `PATHEXT` on Windows),
and passes the full path it found to `subprocess`. An empty or relative entry of `PATH` is
skipped, on every system.

yt-dlp starts helpers of its own, such as ffmpeg, by name. So the ingest runs it in an empty
temporary folder instead of the base. A `YT_DLP_CMD` the owner sets still runs in the current
folder, because it may be a relative path.

The function is repeated in the scripts that need it (`kbtemplate.py`, `metrics.py`,
`review_data.py`, `watch.py`, `yt_fetch.py`) instead of living in one module. A skill can be
upgraded or kept by its owner on its own, so a script must not import from another skill. This
is the rule the repository already follows for the header checks. A test compares the copies.

Setting `NoDefaultCurrentDirectoryInExePath` for the scripts was the alternative. Python
reads it only from 3.12 on, and it does not reach a program started by its bare name.

## D4. Which first lines keep a note at home

The OKF export refuses a first line that starts with `---` but is not exactly that, because
lint and the index builder read a header below it and the owner may have put `publish: false`
there. The same line below a blank line, a space or a byte-order mark passed as ordinary text.
Now the rule applies to the first line that is not empty, wherever it is.

A note without a header that opens with blank lines and then a `----` rule stays at home too,
although nothing is wrong with it. The other error is worse: the note that stays home is
listed in the preview with its line, while a note that leaves by mistake is not listed
anywhere. The same choice was made for line 1 before.

Lint needs no change for these: it names such a note under `missing_frontmatter`.

## D5. Repeated values are counted before the header is loaded

An alias (`*x`) stands for the whole value it names, so nested aliases multiply. PyYAML's
parser keeps them as references, but its loader copies the pairs of a merge (`<<`), and
writing or printing a value expands the rest. The check therefore runs on the parsed nodes,
before the loader: it walks the header with aliases followed and stops once it has met 10,000
more values than the header has. A text counts once more for every 100 characters, because a
long text repeated often takes the same room. The walk itself is bounded by the same number. A
header without aliases never reaches the limit, however long it is.

A value that holds itself is found first, as before, and is then not loaded by the export and
lint. The index builder keeps reading such a header, except when a mapping merges one that it
lies in: PyYAML's loader can then copy pairs without end.

The check is one function, repeated in the four scripts for the reason given in D3, and a test
compares the copies.

## Risks

- **A clone source takes longer to read**, and needs room for a copy in the temporary folder.
- **A base whose log lost its privacy script** gets rows with `[private]` instead of paths. The
  counts stay. The notice on stderr names the missing script.
- **An owner whose `gh` or `git` is only in the current folder** loses it. `PATH` is the place
  the documentation names.
