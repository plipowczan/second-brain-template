#!/usr/bin/env python3
"""Update sources for brain-upgrade (design D3), standard library only.

A source is one template tree held in memory as {posix path: bytes}:

- a plain directory (an unpacked release), used as is;
- a git working copy, read with `git archive <ref>` so that untracked and ignored files
  never leak in; the ref defaults to the tag `v<version>`, else HEAD with a warning. It is
  read through a private copy (`clean_copy`), so its own settings take no part;
- a release `.zip`: one top-level folder is stripped, the commit comes from the zip
  comment that `git archive` writes;
- a download of `https://github.com/<repo>/archive/refs/tags/v<version>.zip`, saved to
  the temp directory so it can be reused offline.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import stat
import tarfile
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import kbtemplate as kt

API = "https://api.github.com/repos/{repo}/releases/latest"
ARCHIVE = "https://github.com/{repo}/archive/refs/tags/v{version}.zip"
_SHA = re.compile(r"[0-9a-f]{40}\Z")


class OfflineError(kt.TemplateError):
    """The network was needed and could not be reached."""


TEMP_PREFIX = "kb-upgrade-"
_created: list[tuple[Path, str]] = []


def private_dir(purpose: str = "") -> Path:
    """A new directory under the OS temp dir that only this user can read or write
    (`mkdtemp`: unpredictable name, mode 0700), for archives, plans and unpacked trees.
    Each one is recorded with its purpose, so that `plan` and `fetch` can say which
    folders they created."""
    folder = Path(tempfile.mkdtemp(prefix=TEMP_PREFIX))
    _created.append((folder, purpose))
    return folder


def created_count() -> int:
    return len(_created)


def created_since(mark: int) -> list[tuple[Path, str]]:
    """The folders `private_dir` made since `created_count()` returned `mark`."""
    return list(_created[mark:])


def temp_folder_problem(path) -> str | None:
    """Why `path` is not one of brain-upgrade's own temporary folders, or None when it
    is: a folder (or nothing, when it is already gone) directly in the system temp
    directory, named kb-upgrade-..., and not itself a link or junction. Nothing else is
    ever deleted, because the paths come from a plan file or from the agent, and a plan
    file sits in the temp directory, where anyone could have written it.

    The path is taken as given (made absolute, `..` folded), not resolved: resolving
    first would look through a link. Only its parent is resolved, as is the temp
    directory, so a Windows short name (RUNNER~1) or a temp directory reached through a
    symbolic link (/var -> /private/var on macOS) compares equal to its long form."""
    p = Path(os.path.abspath(path))
    if kt.is_link(p):
        return "it is a link or junction"
    if not p.name.startswith(TEMP_PREFIX):
        return f"its name does not start with {TEMP_PREFIX}"
    temp = Path(tempfile.gettempdir()).resolve()
    if os.path.normcase(str(p.parent.resolve())) != os.path.normcase(str(temp)):
        return f"it is not directly in the temp directory {temp}"
    if os.path.lexists(p) and not p.is_dir():
        return "it is not a folder"
    return None


def remove_temp_folder(path) -> bool:
    """Delete one of brain-upgrade's own temporary folders, after the checks of
    `temp_folder_problem`. Returns False when it was already gone. Raises TemplateError
    naming the folder when a check fails, OSError when the deletion fails."""
    why = temp_folder_problem(path)
    if why:
        raise kt.TemplateError(f"{path} is not one of brain-upgrade's temporary folders "
                               f"({why}), so it was not deleted")
    p = Path(os.path.abspath(path))
    folder = Path(tempfile.gettempdir()).resolve() / p.name
    if not os.path.lexists(folder):
        return False
    shutil.rmtree(folder)  # no onexc: that needs Python 3.12
    return True




class Source:
    """One template tree. `manifest` is None for an old release without one (a base)."""

    def __init__(self, kind: str, location: str, files: dict[str, bytes], *,
                 commit: str | None = None, ref: str | None = None,
                 release: bool | None = None, warnings: list[str] | None = None,
                 archive: str | None = None, require_manifest: bool = True):
        kt.check_paths(files, location)
        self.kind, self.location, self.files = kind, location, files
        self.commit, self.ref, self.release = commit, ref, release
        self.warnings = list(warnings or [])
        self.archive = archive
        # Set only for a download: the repository whose GitHub archive URL was fetched
        # over HTTPS. A tree's own manifest only claims a repository.
        self.origin_repository: str | None = None
        self.origin_url: str | None = None
        raw = files.get(kt.MANIFEST)
        if raw is None and require_manifest:
            raise kt.TemplateError(
                f"{location} has no {kt.MANIFEST}: it is not a template release that "
                "brain-upgrade can install (0.2.0 or newer)")
        self.manifest = kt.Manifest.from_bytes(raw) if raw is not None else None
        self.version = self.manifest.version if self.manifest else None
        self.index = kt.HistoryIndex.from_bytes(files.get(kt.INDEX))
        self._hashes: dict[str, str] = {}

    def hash(self, path: str) -> str | None:
        if path not in self.files:
            return None
        if path not in self._hashes:
            self._hashes[path] = kt.content_hash(self.files[path])
        return self._hashes[path]

    def by_class(self, manifest: kt.Manifest | None = None) -> dict[str, list[str]]:
        """Paths of this tree per class (by `manifest`, default its own); None = ignored."""
        manifest = manifest or self.manifest
        out: dict = {c: [] for c in kt.CLASS_ORDER}
        out[None] = []
        for path in sorted(self.files):
            out[manifest.classify(path)].append(path)
        return out

    def owned(self, manifest: kt.Manifest | None = None) -> dict[str, str]:
        paths = self.by_class(manifest)["owned"]
        for p in paths:
            if kt.protected(p):
                raise kt.TemplateError(
                    f"{self.location}: its manifest makes {p!r} a template file, but notes, "
                    "README.md and brain-upgrade's own files always belong to the base. "
                    "Nothing was changed.")
        return {p: self.hash(p) for p in paths}

    def indexed(self, manifest: kt.Manifest | None = None) -> dict[str, str]:
        """Owned files as the history index sees them: without the index itself."""
        return {p: h for p, h in self.owned(manifest).items() if p != kt.INDEX}

    def matches_state(self, index: kt.HistoryIndex, state: int, manifest: kt.Manifest) -> bool:
        """True when this tree's owned files are exactly those of an indexed state."""
        want = {p: h for p, h in index.release_files(state).items()
                if manifest.classify(p) == "owned"}
        return want == self.indexed(manifest)

    def proven_release(self, version: str, index: kt.HistoryIndex | None = None,
                       manifest: kt.Manifest | None = None) -> bool:
        """Is this tree the release `version` itself (not just a tree carrying its number)?"""
        if self.release is not None and self.version == version:
            return self.release
        index = index or self.index
        manifest = manifest or self.manifest
        state = index.releases().get(version)
        if state is None or manifest is None:
            return False
        return self.matches_state(index, state, manifest)

    def holds_release(self, version: str, source: "Source") -> bool:
        """Are this tree's template files exactly those `source` knows for its release
        `version`: the ones its history index lists, or its own when that is its version?
        Unlike proven_release, no tag of this tree counts."""
        man, state = source.manifest, source.index.releases().get(version)
        return (state is not None and self.matches_state(source.index, state, man)
                or version == source.version and self.indexed(man) == source.indexed(man))

    def describe(self) -> dict:
        return {"kind": self.kind, "location": self.location, "version": self.version,
                "commit": self.commit, "ref": self.ref, "release": self.release,
                "archive": self.archive,
                "repository": self.manifest.repository if self.manifest else None}

    def materialize(self, dest: Path) -> Path:
        """Write the tree to `dest` (for running its engine). Returns `dest`."""
        dest.mkdir(parents=True, exist_ok=True)
        for path, data in self.files.items():
            target = dest / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        return dest


# --- readers -------------------------------------------------------------------------

def scan_dir(root: Path) -> tuple[list[str], list[str]]:
    """(files, links) under `root` as POSIX relative paths, skipping `.git` (a folder, or the
    file a submodule or worktree has in its place). A symbolic link or a junction, to a file
    or a folder, is listed as a link and never followed: before Python 3.12 os.walk goes
    into a junction by itself."""
    files, links = [], []
    for dirpath, dirnames, filenames in os.walk(root):
        inside = []
        for name in dirnames + filenames:
            path = Path(dirpath) / name
            if name == ".git":
                continue
            if kt.is_link(path):
                links.append(path.relative_to(root).as_posix())
            elif name in dirnames:
                inside.append(name)
            else:
                files.append(path.relative_to(root).as_posix())
        dirnames[:] = inside
    return sorted(files), sorted(links)


def read_dir_paths(root: Path) -> list[str]:
    """Every file under `root`, a link to a file too, but nothing below a linked folder."""
    files, links = scan_dir(root)
    return sorted(files + [p for p in links if (root / p).is_file()])


def read_dir(root: Path) -> dict[str, bytes]:
    """The files of a source folder. A link is not one of them, because what it leads to is
    not the source's; at a path the folder's manifest ships, that is an error."""
    files, links = scan_dir(root)
    out = {p: (root / p).read_bytes() for p in files}
    if links and kt.MANIFEST in out:
        man = kt.Manifest.from_bytes(out[kt.MANIFEST])
        for link in links:
            if man.ships(link):
                raise kt.TemplateError(
                    f"{root}: {link} is a link or junction. brain-upgrade does not follow "
                    "links in a source folder, and the template ships files there. Nothing was "
                    "changed. Replace the link with the real file or folder, or pass the "
                    "release .zip.")
    return out


def read_zip(data: bytes, where: str) -> tuple[dict[str, bytes], str | None]:
    """Files of a zip with a single top-level folder stripped, and the commit comment."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise kt.TemplateError(f"{where} is not a zip archive: {e}") from e
    comment = zf.comment.decode("ascii", "ignore").strip()
    commit = comment if _SHA.match(comment) else None
    members = [i for i in zf.infolist() if not i.is_dir()]
    names = [m.filename for m in members]
    kt.check_paths(names, where)
    tops = {n.split("/", 1)[0] for n in names}
    strip = len(tops) == 1 and all("/" in n for n in names)
    files = {}
    for m in members:
        name = m.filename.split("/", 1)[1] if strip else m.filename
        if name:
            files[name] = zf.read(m)
    return files, commit


def _delete_tree(folder: Path) -> None:
    """Delete a folder that holds a git repository: on Windows its objects are read-only."""
    def writable(func, path, _):
        os.chmod(path, stat.S_IWRITE)
        func(path)
    shutil.rmtree(folder, onerror=writable)  # onexc needs Python 3.12


@contextlib.contextmanager
def clean_copy(root: Path):
    """A bare copy of the clone `root` in a private temporary folder, deleted on the way out.

    A clone is read before the owner has agreed to it, and git run inside a repository
    follows that repository's configuration, attributes and hooks. `git clone --no-local` is
    how git itself says to look into a repository one does not trust: the copy gets its
    objects and refs, none of its settings. `--mirror` keeps every ref, the ones the clone
    only tracks included, but an object that one of them replaces (`git replace`) is read as
    it is, so the files are those of the commit named. Line ends come out as committed, as in
    GitHub's archive, whatever this computer's git is set to."""
    folder = Path(tempfile.mkdtemp(prefix=TEMP_PREFIX))
    try:
        copy = folder / ".git"  # the name git accepts also with safe.bareRepository=explicit
        r = kt.git(folder, "clone", "--quiet", "--no-local", "--mirror",
                   "--config", "core.useReplaceRefs=false",
                   "--config", "core.autocrlf=false", "--config", "core.eol=lf", "--",
                   os.path.abspath(root), str(copy), check=False)
        if r.returncode != 0:
            raise kt.TemplateError(
                f"the clone {root} could not be copied, and it is not read in place: "
                f"{r.stderr.strip()} Nothing was changed. Pass a release .zip or a complete "
                "clone instead.")
        yield copy
    finally:
        _delete_tree(folder)


def origin_of(root: Path) -> str | None:
    """The URL of the clone's origin remote, taken from its configuration file as text."""
    r = kt.git(root, "rev-parse", "--git-common-dir", check=False)
    if r.returncode != 0:
        return None
    config = Path(root) / r.stdout.strip() / "config"
    return kt.git(root, "config", "--file", os.path.abspath(config), "--get",
                  "remote.origin.url", check=False).stdout.strip() or None


def read_git(root: Path, ref: str) -> dict[str, bytes]:
    data = kt.git(root, "archive", "--format=tar", ref, text=False).stdout
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as tf:
        for m in tf.getmembers():
            if m.isfile():
                files[m.name] = tf.extractfile(m).read()
    return files


# --- resolution ----------------------------------------------------------------------

def from_dir(path: Path, require_manifest: bool = True) -> Source:
    return Source("dir", str(path), read_dir(path), require_manifest=require_manifest)


def from_zip(path: Path, require_manifest: bool = True) -> Source:
    files, commit = read_zip(path.read_bytes(), str(path))
    return Source("zip", str(path), files, commit=commit, archive=str(path),
                  require_manifest=require_manifest)


def _manifest_version_at(root: Path, ref: str) -> str | None:
    r = kt.git(root, "show", f"{ref}:{kt.MANIFEST}", check=False)
    if r.returncode != 0:
        return None
    try:
        return json.loads(r.stdout).get("version")
    except json.JSONDecodeError:
        return None


def from_git(root: Path, ref: str | None = None, require_manifest: bool = True) -> Source:
    """The tree of a clone at `ref`, by default at the tag of its manifest's version."""
    with clean_copy(root) as copy:
        return _from_copy(copy, root, ref, require_manifest)


def from_git_tag(root: Path, tag: str) -> Source | None:
    """The tree of a clone at `tag`, or None when the clone has no such tag."""
    with clean_copy(root) as copy:
        if not kt.tag_commit(copy, tag):
            return None
        return _from_copy(copy, root, tag, require_manifest=False)


def _from_copy(copy: Path, root: Path, ref: str | None, require_manifest: bool) -> Source:
    warnings = []
    if ref is None:
        version = _manifest_version_at(copy, "HEAD")
        tag = f"v{version}" if version else None
        if tag and kt.tag_commit(copy, tag) and _manifest_version_at(copy, tag) == version:
            ref = tag
        else:
            ref = "HEAD"
            head = (kt.head_commit(copy) or "")[:12]
            warnings.append(
                f"not a release: {root} HEAD ({head}) is not the tag v{version}; it is "
                f"installed as {version} plus unreleased changes")
    commit = kt.git(copy, "rev-parse", "--verify", f"{ref}^{{commit}}", check=False).stdout.strip()
    if not commit:
        raise kt.TemplateError(f"{root}: no such git ref: {ref}")
    src = Source("git", str(root), read_git(copy, ref), commit=commit, ref=ref,
                 warnings=warnings, require_manifest=require_manifest)
    src.origin_url = origin_of(root)
    version = src.version
    if version is not None:
        src.release = kt.tag_commit(copy, f"v{version}") == commit
    return src


def default_open(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "brain-upgrade",
                                               "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def latest_version(repository: str, opener=default_open) -> str:
    kt.check_repository_name(repository, "download")
    url = API.format(repo=repository)
    try:
        data = json.loads(opener(url).decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise kt.TemplateError(f"{url}: HTTP {e.code}; no published release found") from e
    except (urllib.error.URLError, OSError) as e:
        raise OfflineError(offline_message(repository)) from e
    tag = data.get("tag_name", "")
    kt.parse_version(tag)
    return tag.lstrip("v")


def offline_message(repository: str, version: str | None = None) -> str:
    name = repository.split("/")[-1]
    what = f"v{version}" if version else "the latest release"
    return (f"cannot download {what} of {repository} (no network?). Nothing was changed. "
            f"Pass a release archive or a local clone instead: --source "
            f"<path to {name}-{version or 'X.Y.Z'}.zip> or --source <path to a clone of "
            f"{repository}>.")


def download(repository: str, version: str | None = None, opener=default_open,
             dest: Path | None = None) -> Source:
    """Download a release archive (the latest when `version` is None)."""
    kt.check_repository_name(repository, "download")
    version = version or latest_version(repository, opener)
    url = ARCHIVE.format(repo=repository, version=version)
    try:
        data = opener(url)
    except urllib.error.HTTPError as e:
        raise kt.TemplateError(f"{url}: HTTP {e.code}; is v{version} a published release?") from e
    except (urllib.error.URLError, OSError) as e:
        raise OfflineError(offline_message(repository, version)) from e
    dest = dest or private_dir("download")
    path = dest / f"{repository.split('/')[-1]}-v{version}.zip"
    path.write_bytes(data)
    files, commit = read_zip(data, url)
    src = Source("download", url, files, commit=commit, archive=str(path),
                 release=True, require_manifest=False)
    src.origin_repository = repository
    if src.version not in (None, version):
        raise kt.TemplateError(f"{url} carries version {src.version}, expected {version}")
    return src


def resolve(source: str | None, *, ref: str | None = None, to: str | None = None,
            repository: str | None = None, opener=default_open,
            dest: Path | None = None, require_manifest: bool = True) -> Source:
    """Resolve `--source` (a directory, git clone or zip), else download a release."""
    if source is None:
        src = download(repository or kt.DEFAULT_REPOSITORY, to, opener, dest)
        if src.manifest is None and require_manifest:
            raise kt.TemplateError(
                f"{src.location} has no {kt.MANIFEST}: that release predates brain-upgrade")
        return src
    path = Path(source).expanduser()
    if path.is_dir():
        if kt.is_git_root(path):
            return from_git(path, ref or (f"v{to}" if to else None), require_manifest)
        if ref:
            raise kt.TemplateError(f"--ref needs a git working copy; {path} is not one")
        return from_dir(path, require_manifest)
    if path.is_file():
        return from_zip(path, require_manifest)
    raise kt.TemplateError(f"--source {source}: no such directory or .zip file")
