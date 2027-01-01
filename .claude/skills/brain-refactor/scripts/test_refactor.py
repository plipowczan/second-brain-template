import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import refactor  # noqa: E402


def write(p: Path, text: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


class TestRewriteText(unittest.TestCase):
    def rewritten(self, text):
        return refactor.rewrite_text(text, {"Old": "New", "FOLDER/Old": "FOLDER/New"}.get)

    def test_plain(self):
        self.assertEqual(self.rewritten("see [[Old]] here"), "see [[New]] here")

    def test_alias_preserved(self):
        self.assertEqual(self.rewritten("[[Old|label]]"), "[[New|label]]")

    def test_heading_preserved(self):
        self.assertEqual(self.rewritten("[[Old#sec]]"), "[[New#sec]]")

    def test_path_form(self):
        self.assertEqual(self.rewritten("[[FOLDER/Old]]"), "[[FOLDER/New]]")

    def test_unrelated_untouched(self):
        self.assertEqual(self.rewritten("[[Other]] [[#Old]] [[|Old]]"),
                         "[[Other]] [[#Old]] [[|Old]]")


class TestRename(unittest.TestCase):
    def _vault(self, d):
        root = Path(d) / "content"
        write(root / "A" / "Old.md", '---\ntitle: "Old"\n---\n# Old\nbody\n')
        write(root / "A" / "Ref.md", 'links [[Old]] and [[Old|alias]] and [[A/Old#h]]\n')
        return str(root)

    def test_rename_moves_file_and_rewrites(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = self._vault(d)
            res = refactor.rename("Old", "New", root=root)
            self.assertFalse((Path(root) / "A" / "Old.md").exists())
            self.assertTrue((Path(root) / "A" / "New.md").exists())
            ref = (Path(root) / "A" / "Ref.md").read_text(encoding="utf-8")
            self.assertIn("[[New]]", ref)
            self.assertIn("[[New|alias]]", ref)
            self.assertIn("[[A/New#h]]", ref)
            self.assertNotIn("[[Old", ref)
            moved = (Path(root) / "A" / "New.md").read_text(encoding="utf-8")
            self.assertIn('title: "New"', moved)

    def test_missing_raises(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = self._vault(d)
            with self.assertRaises(refactor.RefactorError):
                refactor.rename("Nope", "X", root=root)

    def test_target_exists_raises(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = self._vault(d)
            write(Path(root) / "A" / "New.md", "x")
            with self.assertRaises(refactor.RefactorError):
                refactor.rename("Old", "New", root=root)


class TestRelink(unittest.TestCase):
    def test_relink_rewrites_without_renaming(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "content"
            write(root / "A" / "Ref.md", "see [[B]] twice [[B]]\n")
            res = refactor.relink("B", "A", root=str(root))
            ref = (root / "A" / "Ref.md").read_text(encoding="utf-8")
            self.assertEqual(ref.count("[[A]]"), 2)
            self.assertNotIn("[[B]]", ref)


class Base(unittest.TestCase):
    """A base in a temporary folder. The notes are written and compared as bytes: whatever
    the script does to a note it should not touch is then seen, line ends included."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.root = self.home / "content"

    def put(self, notes):
        for path, data in notes.items():
            file = self.root / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)

    def files(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file()}

    def refused(self, action, *args):
        """The message of the RefactorError, after a check that no file changed."""
        before = self.files()
        with self.assertRaises(refactor.RefactorError) as caught:
            action(*args, root=str(self.root))
        self.assertEqual(self.files(), before)
        return str(caught.exception)


GOOD = {
    "AI/Aaa.md": b"see [[Old]]\n",
    "AI/Old.md": b'---\ntitle: "Old"\n---\n# Old\n',
    "AI/Zzz.md": b"see [[Old|it]]\n",
}


class NotesThatCannotBeRead(Base):
    """Such a note may link to the renamed one, and nobody could tell. Nothing is written."""

    NOTE = "# Note\n\nZa\u017c\u00f3\u0142\u0107 [[Old]]\n"
    BAD = {
        "AI/CodePage.md": NOTE.encode("cp1250"),
        "AI/Wide.md": NOTE.encode("utf-16"),
        "DEV/Stray.md": NOTE.encode("utf-8") + b"one bad byte: \xff\n",
    }
    LINES = {"AI/CodePage.md": 3, "AI/Wide.md": 1, "DEV/Stray.md": 4}

    def test_rename_and_relink_change_nothing_and_name_every_one(self):
        self.put({**GOOD, **self.BAD})
        for action in (refactor.rename, refactor.relink):
            with self.subTest(action.__name__):
                message = self.refused(action, "Old", "New")
                for path, line in self.LINES.items():
                    self.assertIn(f"content/{path}: not UTF-8 (line {line})", message)
                self.assertNotIn("Aaa.md", message)

    def test_the_renamed_note_itself(self):
        self.put({**GOOD, "AI/Old.md": self.BAD["AI/CodePage.md"]})
        self.assertIn("content/AI/Old.md: not UTF-8 (line 3)",
                      self.refused(refactor.rename, "Old", "New"))

    def test_a_note_the_system_does_not_open(self):
        self.put(GOOD)
        gone = str(self.root / "AI" / "Gone.md")
        notes = [*refactor.iter_notes(str(self.root)), gone]
        with mock.patch.object(refactor, "iter_notes", lambda root: iter(notes)):
            self.assertIn("content/AI/Gone.md: ", self.refused(refactor.rename, "Old", "New"))

    def test_a_file_that_is_no_note_does_not_matter(self):
        self.put({**GOOD, "_raw/inbox/Wide.md": self.BAD["AI/Wide.md"]})
        refactor.rename("Old", "New", root=str(self.root))
        self.assertEqual(self.files()["AI/Aaa.md"], b"see [[New]]\n")

    def test_the_command_names_it_whatever_the_terminal_shows(self):
        """A Windows console and a pipe may use a code page without the letters of the name."""
        name = "Za\u017c\u00f3\u0142\u0107"
        self.put({**GOOD, f"AI/{name}.md": self.BAD["AI/Wide.md"]})
        run = subprocess.run(
            [sys.executable, refactor.__file__, "rename", "--old", "Old", "--new", "New"],
            cwd=self.home, capture_output=True, env={**os.environ, "PYTHONIOENCODING": "ascii"})
        self.assertEqual((run.returncode, run.stdout), (2, b""))
        printed = run.stderr.decode("utf-8")
        self.assertIn(f"content/AI/{name}.md: not UTF-8 (line 1)", printed)
        self.assertNotIn("Traceback", printed)

    def test_the_command_names_it_when_the_name_is_no_valid_text(self):
        """Linux gives a name in an old code page as half a character, which UTF-8 cannot hold."""
        try:
            self.put({**GOOD, "AI/Bad\udce9.md": self.BAD["AI/Wide.md"]})
        except OSError as error:
            self.skipTest(f"this system refuses the name: {error}")
        run = subprocess.run(
            [sys.executable, refactor.__file__, "rename", "--old", "Old", "--new", "New"],
            cwd=self.home, capture_output=True)
        printed = run.stderr.decode("utf-8")
        self.assertEqual((run.returncode, run.stdout), (2, b""), printed)
        self.assertIn("NOT READ content/AI/Bad\\udce9.md: not UTF-8 (line 1)", printed)


class NewNamesThatArePaths(Base):
    """A new name is the name of a file. What one system reads as a folder or a drive is refused
    on every system, because a base moves between them."""

    NOTES = {**GOOD, "AI/Sub/Note.md": b"x\n", "DEV/Note.md": b"x\n"}    # the folders exist

    def setUp(self):
        super().setUp()
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.home)                        # "C: notes" is a file in the current folder

    def start_again(self):
        shutil.rmtree(self.root, ignore_errors=True)
        self.put(self.NOTES)

    def refused_names(self, action, names):
        for name, sign in names.items():
            self.start_again()
            with self.subTest(action=action.__name__, name=name):
                message = self.refused(action, "Old", name)
                self.assertIn(f'nothing was changed: the new name "{name}" holds {sign}', message)
                self.assertEqual(os.listdir(self.home), ["content"])

    def test_rename(self):
        self.refused_names(refactor.rename, {
            "C: notes": ":", "C:notes": ":", "Book: part": ":",
            "Sub/New": "/", "../DEV/New": "/", "Sub\\New": "\\", "..\\DEV\\New": "\\",
            "C:Sub\\New": "\\ :"})

    def test_the_command(self):
        for name in ("C: notes", "Sub/New", "Sub\\New"):
            self.start_again()
            with self.subTest(name):
                run = subprocess.run(
                    [sys.executable, refactor.__file__, "rename", "--old", "Old", "--new", name],
                    cwd=self.home, capture_output=True)
                printed = run.stderr.decode("utf-8")
                self.assertEqual((run.returncode, run.stdout), (2, b""), printed)
                self.assertIn(f'the new name "{name}" holds', printed)
                self.assertNotIn("Traceback", printed)
                self.assertEqual(self.files(), self.NOTES)
                self.assertEqual(os.listdir(self.home), ["content"])


class TheNoteALinkGets(Base):
    """`relink` points links to a note that exists somewhere. Two notes may share a name, and a
    link to the wrong one looks right: lint does not see it, and a merge deletes the old note."""

    LINKS = b"[[Old]] [[AI/Old]] [[Old#h|it]] ![[AI/Old#h]] [[Other]]\n"
    TWO = {"AI/Aaa.md": LINKS, "AI/Old.md": b"x\n", "AI/New.md": b"x\n", "DEV/New.md": b"x\n"}

    def linked(self, notes, old, new):
        """The note AI/Aaa.md after a relink that changes no other file."""
        shutil.rmtree(self.root, ignore_errors=True)
        self.put(notes)
        refactor.relink(old, new, root=str(self.root))
        after = self.files()
        self.assertEqual({**after, "AI/Aaa.md": b""}, {**notes, "AI/Aaa.md": b""})
        return after["AI/Aaa.md"]

    def test_one_of_two_with_its_folder(self):
        self.assertEqual(self.linked(self.TWO, "Old", "DEV/New"),
                         b"[[DEV/New]] [[DEV/New]] [[DEV/New#h|it]] ![[DEV/New#h]] [[Other]]\n")
        self.assertEqual(self.linked(self.TWO, "Old", "AI/New"),
                         b"[[AI/New]] [[AI/New]] [[AI/New#h|it]] ![[AI/New#h]] [[Other]]\n")

    def test_a_name_that_two_notes_have(self):
        self.put(self.TWO)
        message = self.refused(refactor.relink, "Old", "New")
        self.assertIn('nothing was changed: 2 notes have the name "New"', message)
        self.assertIn("AI/New or DEV/New", message)

    def test_one_of_the_two_merged_into_the_other(self):
        notes = {"AI/Aaa.md": b"[[New]] [[AI/New]] [[DEV/New]]\n",
                 "AI/New.md": b"x\n", "DEV/New.md": b"x\n"}
        self.assertEqual(self.linked(notes, "AI/New", "DEV/New"),
                         b"[[DEV/New]] [[DEV/New]] [[DEV/New]]\n")

    def test_one_of_two_in_no_folder(self):
        """`[[New]]` means the note in content/ itself. The name alone may be a mistake."""
        notes = {"AI/Aaa.md": self.LINKS, "New.md": b"x\n", "AI/New.md": b"x\n"}
        self.put(notes)
        self.assertIn("./New or AI/New", self.refused(refactor.relink, "Old", "New"))
        self.assertEqual(self.linked(notes, "Old", "./New"),
                         b"[[New]] [[New]] [[New#h|it]] ![[New#h]] [[Other]]\n")

    def test_the_folder_of_the_old_note_goes(self):
        """`[[AI/New]]` would name a note that is not there."""
        notes = {"AI/Aaa.md": self.LINKS, "AI/Old.md": b"x\n", "DEV/New.md": b"x\n"}
        self.assertEqual(self.linked(notes, "Old", "New"),
                         b"[[New]] [[New]] [[New#h|it]] ![[New#h]] [[Other]]\n")

    def test_a_path_that_leads_to_no_note(self):
        """Compared with the notes as text, so a system that takes `dev/new` or `..` for the
        folder does not matter."""
        self.put({**self.TWO, "AI/Sub/Note.md": b"x\n"})
        for path in ("DEV/Nope", "Nope/New", "DEV/New.md", "content/DEV/New", "../DEV/New",
                     "AI/../DEV/New", "/DEV/New", "./DEV/New", "DEV//New", "DEV/", "./New",
                     "Sub/Note", "dev/new", "DEV\\New", ".\\DEV\\New"):
            with self.subTest(path):
                self.assertIn(f'nothing was changed: no note has the path "{path}"',
                              self.refused(refactor.relink, "Old", path))
        self.assertIn("AI/New or DEV/New", self.refused(refactor.relink, "Old", "DEV\\New"))

    def test_a_retired_note_does_not_count(self):
        """The indexes and lint leave _graveyard/ out, so no link may lead there."""
        notes = {"AI/Aaa.md": b"[[Old]]\n", "AI/New.md": b"x\n", "_graveyard/New.md": b"x\n"}
        self.assertEqual(self.linked(notes, "Old", "New"), b"[[New]]\n")
        self.put(notes)
        message = self.refused(refactor.relink, "New", "_graveyard/New")
        self.assertIn('no note has the path "_graveyard/New"', message)

    def test_a_name_with_a_colon(self):
        """Linux and macOS allow such a file, and a merge may go into it."""
        self.assertEqual(self.linked({"AI/Aaa.md": b"[[Old]]\n"}, "Old", "Book: part"),
                         b"[[Book: part]]\n")

    def test_the_command(self):
        self.put(self.TWO)

        def run(new):
            return subprocess.run(
                [sys.executable, refactor.__file__, "relink", "--old", "Old", "--new", new],
                cwd=self.home, capture_output=True, encoding="utf-8")
        refused = run("New")
        self.assertEqual((refused.returncode, refused.stdout), (2, ""), refused.stderr)
        self.assertIn("AI/New or DEV/New", refused.stderr)
        self.assertEqual(self.files(), self.TWO)
        done = run("DEV/New")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertIn(b"[[DEV/New]] [[DEV/New]]", self.files()["AI/Aaa.md"])


class Graph(Base):
    """Where a link leads is what `graph.md` says after a rebuild. Lint looks at the last part of
    a link only, so it takes one that leads to another note with the same name."""

    BUILD = Path(refactor.__file__).parents[2] / "brain-reindex" / "scripts" / "build_indexes.py"

    def start(self, links, *notes):
        """A base with these notes and one note for each link: which one changed is then seen."""
        shutil.rmtree(self.root, ignore_errors=True)
        self.links = [f"Links/{i:02}" for i in range(len(links))]
        self.put({**{f"{n}.md": b"x\n" for n in notes},
                  **{f"{n}.md": link.encode() for n, link in zip(self.links, links)}})

    def now(self):
        """[(link, the note it leads to)]"""
        run = subprocess.run([sys.executable, str(self.BUILD)], cwd=self.home, capture_output=True,
                             encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, 0, run.stderr)
        graph = (self.root / "_indexes" / "graph.md").read_text(encoding="utf-8")
        leads = dict(line.split(" -> ") for line in graph.split("## Incoming")[0].splitlines()
                     if " -> " in line)
        files = self.files()
        return [(files[f"{n}.md"].decode(), leads.get(n)) for n in self.links]

    def kept(self, action, old, new, want):
        """The result of a rename or a move after which the links are `want`, each leading to the
        note it led to before."""
        before = self.now()
        result = action(old, new, root=str(self.root))
        src, dst = (p.split("/content/")[1][:-3] for p in next(iter(result.values())))
        after = self.now()
        self.assertEqual([link for link, _ in after], want)
        self.assertEqual([note for _, note in after],
                         [dst if note == src else note for _, note in before])
        return result


class ANameThatAnotherNoteHas(Graph):
    """Two notes may share a name, in two folders. After a rename every link leads to the note it
    led to before, also a link to the other one."""

    def renamed(self, old, new, want):
        return self.kept(refactor.rename, old, new, want)

    def test_the_links_get_the_folder(self):
        self.start(["[[Old]]", "[[DEV/Old]]", "[[Old#h|it]]", "[[New]]", "[[AI/New]]"],
                   "DEV/Old", "AI/New")
        result = self.renamed("Old", "New", ["[[DEV/New]]", "[[DEV/New]]", "[[DEV/New#h|it]]",
                                             "[[New]]", "[[AI/New]]"])
        self.assertEqual(result["same_name"], ["AI/New"])

    def test_the_links_to_the_other_note_get_its_folder(self):
        """`AI/New` comes before `DEV/New`, so `[[New]]` would lead to it from now on."""
        self.start(["[[Old]]", "[[New]]", "[[New|it]]", "[[DEV/New]]"], "AI/Old", "DEV/New")
        self.renamed("Old", "New", ["[[AI/New]]", "[[DEV/New]]", "[[DEV/New|it]]", "[[DEV/New]]"])

    def test_a_note_in_no_folder(self):
        self.start(["[[Old]]", "[[New]]", "[[AI/New]]"], "Old", "AI/New")
        result = self.renamed("Old", "New", ["[[New]]", "[[AI/New]]", "[[AI/New]]"])
        self.assertEqual(result["same_name"], ["AI/New"])
        self.start(["[[Old]]", "[[New]]"], "AI/Old", "New")
        result = self.renamed("Old", "New", ["[[AI/New]]", "[[New]]"])
        self.assertEqual(result["same_name"], ["./New"])

    def test_a_link_with_the_folder_a_note_was_moved_from(self):
        """`[[DEV/New]]` leads to the only note with the name, until there is a DEV/New."""
        self.start(["[[DEV/New]]"], "DEV/Old", "AI/New")
        self.renamed("Old", "New", ["[[AI/New]]"])

    def test_a_retired_note_does_not_count(self):
        self.start(["[[Old]]"], "DEV/Old", "_graveyard/New", "AI/templates/New")
        self.assertNotIn("same_name", self.renamed("Old", "New", ["[[New]]"]))

    def test_a_link_that_names_a_retired_note(self):
        """`graph.md` does not know that note and takes AI/Old. The link says what it means."""
        self.start(["[[_graveyard/Old]]", "[[Old]]"], "AI/Old", "_graveyard/Old")
        refactor.rename("AI/Old", "New", root=str(self.root))
        refactor.relink("AI/New", "Other", root=str(self.root))
        self.assertEqual([link for link, _ in self.now()], ["[[_graveyard/Old]]", "[[Other]]"])

    def test_the_name_of_a_retired_note(self):
        """`[[Old]]` leads to no note of the indexes. No link is pointed at a retired note, so it
        stays, and leads to the note that has the name from now on."""
        self.start(["[[Old]]", "[[Fresh]]"], "DEV/Fresh", "_graveyard/Old")
        refactor.rename("Fresh", "Old", root=str(self.root))
        self.assertEqual(self.now(), [("[[Old]]", "DEV/Old")] * 2)

    def test_two_retired_notes(self):
        """The indexes know neither. `[[Old]]` led to the renamed one, and gets its folder."""
        self.start(["[[Old]]"], "_graveyard/Old", "_graveyard/A/New")
        refactor.rename("Old", "New", root=str(self.root))
        self.assertEqual(self.now()[0][0], "[[_graveyard/New]]")

    def test_a_name_no_other_note_has(self):
        self.start(["[[Old]]", "[[DEV/Old]]"], "DEV/Old")
        self.assertNotIn("same_name", self.renamed("Old", "New", ["[[New]]", "[[DEV/New]]"]))

    def test_one_of_two_with_the_old_name(self):
        links = ["[[Old]]", "[[AI/Old]]", "[[DEV/Old]]"]
        self.start(links, "AI/Old", "DEV/Old")
        message = self.refused(refactor.rename, "Old", "New")
        self.assertIn('nothing was changed: 2 notes have the name "Old"', message)
        self.assertIn("AI/Old or DEV/Old", message)
        self.renamed("DEV/Old", "New", ["[[Old]]", "[[AI/Old]]", "[[DEV/New]]"])
        self.start(links, "AI/Old", "DEV/Old")
        self.renamed("AI/Old", "New", ["[[New]]", "[[AI/New]]", "[[DEV/Old]]"])


class ANoteInAnotherFolder(Graph):
    """With two notes of one name, the folder decides which of them `[[New]]` leads to. So a note
    that moves can lose its links to the other one, or take the links of the other one."""

    def moved(self, old, to, want):
        return self.kept(refactor.move, old, to, want)

    def test_the_links_to_the_note_get_its_folder(self):
        """`[[New]]` and `[[AI/New]]` would lead to DEV/New, the first one from now on."""
        self.start(["[[New]]", "[[AI/New]]", "[[AI/New#h|it]]", "| [[New\\|it]] |", "[[DEV/New]]"],
                   "AI/New", "DEV/New", "ZED/Note")
        result = self.moved("AI/New", "ZED", ["[[ZED/New]]", "[[ZED/New]]", "[[ZED/New#h|it]]",
                                              "| [[ZED/New\\|it]] |", "[[DEV/New]]"])
        self.assertEqual(result["same_name"], ["DEV/New"])
        self.assertEqual([p.split("/content/")[1] for p in result["moved"]],
                         ["AI/New.md", "ZED/New.md"])

    def test_the_links_to_the_other_note_get_the_other_folder(self):
        """`AI/New` comes before `DEV/New`, so `[[New]]` would lead to it from now on."""
        self.start(["[[New]]", "[[ZED/New]]", "[[DEV/New]]"], "ZED/New", "DEV/New", "AI/Note")
        self.moved("ZED/New", "AI", ["[[DEV/New]]", "[[AI/New]]", "[[DEV/New]]"])

    def test_a_link_with_the_folder_the_note_gets(self):
        """`[[ZED/New]]` leads to AI/New, the first one, until there is a ZED/New."""
        self.start(["[[ZED/New]]", "[[New]]"], "AI/New", "DEV/New", "ZED/Note")
        self.moved("DEV/New", "ZED", ["[[AI/New]]", "[[New]]"])

    def test_the_only_note_with_the_name(self):
        """A link without a folder stays. One with a folder names the folder the note is in."""
        self.start(["[[New]]", "[[AI/New]]", "[[Gone/New|it]]"], "AI/New", "ZED/Note")
        result = self.moved("New", "ZED", ["[[New]]", "[[ZED/New]]", "[[ZED/New|it]]"])
        self.assertNotIn("same_name", result)
        self.assertEqual(len(result["changed"]), 2)

    def test_into_and_out_of_no_folder(self):
        self.start(["[[New]]", "[[AI/New]]", "[[DEV/New]]"], "AI/New", "DEV/New")
        self.moved("AI/New", ".", ["[[New]]", "[[New]]", "[[DEV/New]]"])
        self.moved("./New", "AI", ["[[AI/New]]", "[[AI/New]]", "[[DEV/New]]"])

    def test_a_folder_in_a_folder(self):
        self.start(["[[New]]"], "AI/New", "DEV/New", "ZED/Sub/Note")
        self.moved("AI/New", "ZED/Sub", ["[[ZED/Sub/New]]"])

    def test_a_folder_without_notes(self):
        self.start(["[[New]]"], "AI/New", "DEV/New")
        (self.root / "ZED").mkdir()
        self.moved("AI/New", "ZED", ["[[ZED/New]]"])

    def test_a_retired_note_comes_back(self):
        """`[[Old]]` led to DEV/Old while the other one was retired, and still does."""
        self.start(["[[Old]]", "[[DEV/Old]]"], "_graveyard/Old", "DEV/Old", "AI/Note")
        self.moved("_graveyard/Old", "AI", ["[[DEV/Old]]", "[[DEV/Old]]"])
        self.start(["[[Old]]", "[[_graveyard/Old]]"], "_graveyard/Old", "AI/Note")
        refactor.move("Old", "AI", root=str(self.root))
        self.assertEqual(self.now(), [("[[Old]]", "AI/Old"), ("[[AI/Old]]", "AI/Old")])

    def test_a_folder_that_is_none(self):
        """Compared with the folders as text: Windows takes `zed` for ZED, a link does not."""
        self.start(["[[New]]"], "AI/New", "DEV/New", "ZED/Note")
        for to in ("zed", "Nope", "ZED/", "ZED\\", "./ZED", "../content/ZED", "AI/../ZED", "..",
                   "", "content/ZED", str(self.root / "ZED")):
            with self.subTest(to):
                message = self.refused(refactor.move, "AI/New", to)
                self.assertIn(f'nothing was changed: no folder for notes has the path "{to}"',
                              message)
                self.assertIn("AI, DEV, Links, ZED", message)

    def test_a_folder_the_indexes_leave_out(self):
        """No link could lead to the note there, and those it has would lead to the other one."""
        self.start(["[[New]]"], "AI/New", "DEV/New", "_graveyard/Note", "_raw/inbox/Note",
                   "AI/templates/Note", "ATTACHMENTS/Note", ".obsidian/Note")
        for to in ("_graveyard", "_raw", "_raw/inbox", "AI/templates", "ATTACHMENTS", ".obsidian"):
            with self.subTest(to):
                self.assertIn(f'no folder for notes has the path "{to}"',
                              self.refused(refactor.move, "AI/New", to))

    def test_a_folder_that_has_such_a_note(self):
        self.start(["[[New]]"], "AI/New", "DEV/New")
        for to in ("DEV", "AI"):
            with self.subTest(to):
                self.assertIn("already exists", self.refused(refactor.move, "AI/New", to))

    def test_which_note_is_meant(self):
        self.start(["[[New]]"], "AI/New", "DEV/New", "ZED/Note")
        self.assertIn("AI/New or DEV/New", self.refused(refactor.move, "New", "ZED"))
        self.assertIn('no note has the path "Gone/New"',
                      self.refused(refactor.move, "Gone/New", "ZED"))
        self.assertIn("no note titled 'Nope'", self.refused(refactor.move, "Nope", "ZED"))

    def test_the_note_itself(self):
        """Its own links are changed like any other, and its title stays."""
        self.put({"AI/New.md": b'---\r\ntitle: "New"\r\n---\r\n[[New]] [[Other]]\r\n',
                  "DEV/New.md": b"x\n", "ZED/Note.md": b"x\n"})
        refactor.move("AI/New", "ZED", root=str(self.root))
        self.assertEqual(self.files(), {
            "ZED/New.md": b'---\r\ntitle: "New"\r\n---\r\n[[ZED/New]] [[Other]]\r\n',
            "DEV/New.md": b"x\n", "ZED/Note.md": b"x\n"})

    @unittest.skipIf(os.sep == "\\", "a file name cannot hold a backslash here")
    def test_a_name_with_a_backslash(self):
        self.put({"AI/A\\1.md": b'title: "A\\1"\n', "ZED/Note.md": b"x\n"})
        refactor.move("A\\1", "ZED", root=str(self.root))
        self.assertEqual(self.files()["ZED/A\\1.md"], b'title: "A\\1"\n')

    def test_a_write_that_fails(self):
        """All or nothing, as for a rename: the note is back in its folder."""
        self.start(["[[New]]", "[[New]]"], "AI/New", "DEV/New", "ZED/Note")
        real = refactor.put

        def put(f, data):
            if Path(f.name).name == "01.md" and b"ZED" in data:
                raise OSError(28, "No space left on device")
            real(f, data)
        with mock.patch.object(refactor, "put", put):
            self.assertIn("nothing was changed: cannot write",
                          self.refused(refactor.move, "AI/New", "ZED"))

    def test_a_note_that_cannot_be_read(self):
        self.start(["[[New]]"], "AI/New", "DEV/New", "ZED/Note")
        self.put({"AI/Wide.md": "[[New]]".encode("utf-16")})
        self.assertIn("content/AI/Wide.md: not UTF-8 (line 1)",
                      self.refused(refactor.move, "AI/New", "ZED"))

    def test_the_command(self):
        self.start(["[[New]]"], "AI/New", "DEV/New", "ZED/Note")

        def run(to):
            return subprocess.run(
                [sys.executable, refactor.__file__, "move", "--old", "AI/New", "--to", to],
                cwd=self.home, capture_output=True, encoding="utf-8")
        refused = run("Nope")
        self.assertEqual((refused.returncode, refused.stdout), (2, ""), refused.stderr)
        self.assertIn("nothing was changed", refused.stderr)
        done = run("ZED")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(json.loads(done.stdout), {
            "moved": ["content/AI/New.md", "content/ZED/New.md"],
            "changed": ["content/Links/00.md"], "same_name": ["DEV/New"]})


class AFolderALinkCannotHold(Graph):
    """`[[C#/New]]` is a heading in the note `C`. A note in such a folder can be linked by its name
    alone, as long as that leads to it."""

    def test_the_name_is_enough(self):
        self.start(["[[New]]", "[[AI/New]]"], "AI/New", "C#/Note")
        self.kept(refactor.move, "AI/New", "C#", ["[[New]]", "[[New]]"])
        self.start(["[[Old]]", "[[AI/Old]]"], "C#/Old")
        self.kept(refactor.rename, "Old", "New", ["[[New]]", "[[New]]"])

    def test_signs_that_do_not_end_a_link(self):
        """A new name may not hold `^` or `[`, but a note may have one, and `graph.md` reads links
        to it. Such a link must not stop a change, and neither must such a folder."""
        links = ["[[A^b]]", "[[DEV/A[b]]", "[[Old]]"]
        self.start(links, "DEV/A^b", "DEV/A[b", "AI/Old")
        self.kept(refactor.rename, "Old", "New", [*links[:2], "[[New]]"])
        self.kept(refactor.move, "A^b", "AI", [*links[:2], "[[New]]"])
        self.start(["[[New]]"], "AI/New", "DEV/New", "C^/Note")
        self.kept(refactor.move, "AI/New", "C^", ["[[C^/New]]"])

    def test_the_folder_is_needed(self):
        for action, old, new, notes in (
                (refactor.move, "DEV/New", "C#", ("DEV/New", "AI/New", "C#/Note")),
                (refactor.move, "DEV/New", "AI", ("DEV/New", "C#/New", "AI/Note")),
                (refactor.rename, "Old", "New", ("C#/Old", "AI/New"))):
            with self.subTest(action=action.__name__, notes=notes):
                self.start(["[[Old]]", "[[New]]", "[[DEV/New]]"], *notes)
                self.assertIn('nothing was changed: no link can lead to "C#/New"',
                              self.refused(action, old, new))


class TheLinksToANote(Base):
    """`/b:curate` turns the links to a note into text before the note is retired. `graph.md` does
    not name all of them: it reads no frontmatter and no note that is not UTF-8."""

    NOTES = {"AI/Old.md": b"[[Old]]\n", "DEV/Old.md": b"x\n",
             "L/Body.md": b"[[DEV/Old]] [[Old]]\n\n| [[AI/Old#h\\|it]] |\n[[Old]]\n",
             "L/Head.md": b'---\nrelated: "[[AI/Old]]"\n---\nx\n',
             "L/Other.md": b"[[DEV/Old]] [[New]] Old\n",
             "_graveyard/Gone.md": b"[[AI/Old]]\n"}

    def links(self, old):
        before = self.files()
        result = refactor.links(old, root=str(self.root))
        self.assertEqual(self.files(), before)
        return {p.split("/content/")[1]: found for p, found in result["links"].items()}

    def test_every_note_with_one(self):
        """Not the note itself: its own links go with it."""
        self.put(self.NOTES)
        self.assertEqual(self.links("AI/Old"), {
            "L/Body.md": ["[[Old]]", "[[AI/Old#h\\|it]]", "[[Old]]"],
            "L/Head.md": ["[[AI/Old]]"], "_graveyard/Gone.md": ["[[AI/Old]]"]})
        self.assertEqual(self.links("DEV/Old"),
                         {"L/Body.md": ["[[DEV/Old]]"], "L/Other.md": ["[[DEV/Old]]"]})

    def test_none(self):
        self.put({"AI/Old.md": b"[[Old]]\n", "L/Other.md": b"Old\n"})
        self.assertEqual(self.links("Old"), {})

    def test_the_same_links_as_relink_changes(self):
        """Once they are changed there is nothing left, whichever of the two did it."""
        self.put(self.NOTES)
        found = self.links("AI/Old")
        changed = refactor.relink("AI/Old", "New", root=str(self.root))["changed"]
        self.assertEqual({p.split("/content/")[1] for p in changed}, {*found, "AI/Old.md"})
        self.assertEqual(self.links("AI/Old"), {})

    def test_a_note_that_cannot_be_read(self):
        self.put({**self.NOTES, "L/CodePage.md": "\u017c [[AI/Old]]".encode("cp1250")})
        self.assertIn("content/L/CodePage.md: not UTF-8 (line 1)",
                      self.refused(refactor.links, "AI/Old"))

    def test_which_note_is_meant(self):
        self.put(self.NOTES)
        self.assertIn("AI/Old or DEV/Old", self.refused(refactor.links, "Old"))
        self.assertIn('no note has the path "Gone/Old"', self.refused(refactor.links, "Gone/Old"))
        self.assertIn("no note titled 'Nope'", self.refused(refactor.links, "Nope"))

    def test_the_command(self):
        self.put(self.NOTES)

        def run(old):
            return subprocess.run([sys.executable, refactor.__file__, "links", "--old", old],
                                  cwd=self.home, capture_output=True, encoding="utf-8")
        done = run("DEV/Old")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(json.loads(done.stdout), {"links": {
            "content/L/Body.md": ["[[DEV/Old]]"], "content/L/Other.md": ["[[DEV/Old]]"]}})
        refused = run("Old")
        self.assertEqual((refused.returncode, refused.stdout), (2, ""))


class TheNoteThatIsMerged(Graph):
    """`relink` changes the links that lead to one note. A merge deletes that note next, so a link
    left out is broken, and one to another note with the same name has lost its note."""

    LINKS = ["[[Old]]", "[[AI/Old]]", "[[DEV/Old]]", "[[DEV/Old#h|it]]", "[[Gone/Old]]"]

    def relinked(self, old, new="New"):
        refactor.relink(old, new, root=str(self.root))
        return self.now()

    def test_a_name_that_two_notes_have(self):
        self.start(self.LINKS, "AI/Old", "DEV/Old", "AI/New")
        message = self.refused(refactor.relink, "Old", "New")
        self.assertIn('nothing was changed: 2 notes have the name "Old"', message)
        self.assertIn("AI/Old or DEV/Old", message)

    def test_one_of_two_with_its_folder(self):
        """`[[Old]]` leads to AI/Old, the first of the two, and so does a folder without the note."""
        self.start(self.LINKS, "AI/Old", "DEV/Old", "AI/New")
        self.assertEqual(self.relinked("AI/Old"), [
            ("[[New]]", "AI/New"), ("[[New]]", "AI/New"), ("[[DEV/Old]]", "DEV/Old"),
            ("[[DEV/Old#h|it]]", "DEV/Old"), ("[[New]]", "AI/New")])
        self.start(self.LINKS, "AI/Old", "DEV/Old", "AI/New")
        self.assertEqual(self.relinked("DEV/Old"), [
            ("[[Old]]", "AI/Old"), ("[[AI/Old]]", "AI/Old"), ("[[New]]", "AI/New"),
            ("[[New#h|it]]", "AI/New"), ("[[Gone/Old]]", "AI/Old")])

    def test_one_of_two_in_no_folder(self):
        self.start(["[[Old]]", "[[AI/Old]]", "[[Gone/Old]]"], "Old", "AI/Old", "AI/New")
        self.assertIn("./Old or AI/Old", self.refused(refactor.relink, "Old", "New"))
        self.assertEqual(self.relinked("./Old"), [
            ("[[New]]", "AI/New"), ("[[AI/Old]]", "AI/Old"), ("[[Gone/Old]]", "AI/Old")])

    def test_the_only_one_with_its_folder(self):
        self.start(["[[Old]]", "[[AI/Old]]", "[[Gone/Old]]"], "AI/Old", "AI/New")
        self.assertEqual(self.relinked("AI/Old"), [("[[New]]", "AI/New")] * 3)

    def test_a_path_that_leads_to_no_note(self):
        self.start(self.LINKS, "AI/Old", "DEV/Old", "AI/New")
        for action in (refactor.relink, refactor.rename):
            for path in ("Gone/Old", "ai/Old", "content/AI/Old", "./Old", "AI\\Old", "AI/Old.md"):
                with self.subTest(action=action.__name__, path=path):
                    message = self.refused(action, path, "New2")
                    self.assertIn(f'nothing was changed: no note has the path "{path}"', message)
                    if not path.endswith(".md"):       # then the name is another one
                        self.assertIn("AI/Old or DEV/Old", message)

    def test_a_note_that_is_gone(self):
        """The links that lead nowhere since a note was deleted by hand can still be repaired."""
        self.start(["[[Old]]", "[[AI/Old|it]]", "[[Other]]"], "AI/New")
        self.assertEqual(self.relinked("Old"), [
            ("[[New]]", "AI/New"), ("[[New|it]]", "AI/New"), ("[[Other]]", "Other")])
        self.assertIn("the name alone", self.refused(refactor.relink, "AI/Old", "New"))

    def test_a_retired_note_with_the_name(self):
        """Its links may be the ones to change, when it was moved there a moment ago."""
        self.start(["[[Old]]", "[[DEV/Old]]"], "DEV/Old", "_graveyard/Old", "AI/New")
        self.assertIn("DEV/Old or _graveyard/Old", self.refused(refactor.relink, "Old", "New"))
        self.assertEqual(self.relinked("DEV/Old"), [("[[New]]", "AI/New")] * 2)
        self.start(["[[Old]]", "[[DEV/Old]]"], "_graveyard/Old", "AI/New")
        self.assertEqual(self.relinked("Old"), [("[[New]]", "AI/New")] * 2)

    def test_two_retired_notes_with_the_name(self):
        """A link with the path of one of them, as it was or as it is, is left to that one."""
        links = ["[[AI/Old]]", "[[DEV/Old|it]]", "[[_graveyard/AI/Old]]", "[[_graveyard/DEV/Old]]"]
        self.start(links, "_graveyard/AI/Old", "_graveyard/DEV/Old", "AI/NewA", "DEV/NewB")
        self.assertIn("_graveyard/AI/Old or _graveyard/DEV/Old",
                      self.refused(refactor.relink, "Old", "NewA"))
        self.assertEqual([link for link, _ in self.relinked("_graveyard/DEV/Old", "NewB")],
                         [links[0], "[[NewB|it]]", links[2], "[[NewB]]"])
        self.assertEqual(self.relinked("_graveyard/AI/Old", "NewA"), [
            ("[[NewA]]", "AI/NewA"), ("[[NewB|it]]", "DEV/NewB"), ("[[NewA]]", "AI/NewA"),
            ("[[NewB]]", "DEV/NewB")])

    def test_a_link_that_may_mean_either_of_two_retired_notes(self):
        self.start(["[[Old]]", "[[Gone/Old]]", "[[TOOLS/Old]]"],
                   "_graveyard/Old", "_graveyard/TOOLS/Old", "AI/New")
        message = self.refused(refactor.relink, "_graveyard/TOOLS/Old", "New")
        self.assertIn('mean "_graveyard/TOOLS/Old" or _graveyard/Old: [[Gone/Old]], [[Old]]. ', message)
        # what the message says: undo the move, and then the links first
        (self.root / "TOOLS").mkdir()
        (self.root / "_graveyard/TOOLS/Old.md").rename(self.root / "TOOLS/Old.md")
        self.assertEqual(self.relinked("TOOLS/Old"), [("[[New]]", "AI/New")] * 3)

    def test_a_retired_note_whose_links_lead_to_another_one(self):
        """Its file went to `_graveyard/` first. Nothing tells `[[Old]]` from a link to DEV/Old, and
        "nothing changed" would read as if there were none."""
        links = ["[[Old]]", "[[AI/Old|it]]", "[[DEV/Old]]"]
        self.start(links, "_graveyard/AI/Old", "DEV/Old", "AI/New")
        message = self.refused(refactor.relink, "_graveyard/AI/Old", "New")
        self.assertIn('mean "_graveyard/AI/Old" or DEV/Old: [[Old]]. ', message)
        self.assertIn("not with `move`", message)
        (self.root / "_graveyard/AI/Old.md").rename(self.root / "AI/Old.md")
        self.assertEqual(self.relinked("AI/Old"), [
            ("[[New]]", "AI/New"), ("[[New|it]]", "AI/New"), ("[[DEV/Old]]", "DEV/Old")])
        # the others say which one they mean
        self.start(links[1:], "_graveyard/AI/Old", "DEV/Old", "AI/New")
        self.assertEqual(self.relinked("_graveyard/AI/Old"),
                         [("[[New|it]]", "AI/New"), ("[[DEV/Old]]", "DEV/Old")])

    def test_a_retired_note_brought_back_with_move(self):
        """Why the message says so: `move` leaves each link at the note it leads to now."""
        self.start(["[[Old]]"], "_graveyard/AI/Old", "DEV/Old", "AI/New")
        refactor.move("_graveyard/AI/Old", "AI", root=str(self.root))
        self.assertEqual(self.now(), [("[[DEV/Old]]", "DEV/Old")])

    def test_a_retired_note_merged_into_the_one_its_links_lead_to(self):
        self.start(["[[Old]]", "[[AI/Old]]"], "_graveyard/AI/Old", "DEV/Old")
        self.assertEqual(self.relinked("_graveyard/AI/Old", "DEV/Old"),
                         [("[[DEV/Old]]", "DEV/Old")] * 2)

    def test_a_retired_note_without_such_links(self):
        """A link with the path of a note says which one it means."""
        self.start(["[[DEV/Old]]", "[[Other]]"], "_graveyard/AI/Old", "DEV/Old", "AI/New")
        before = self.now()
        self.assertEqual(self.relinked("_graveyard/AI/Old"), before)
        self.start(["[[DEV/Old]]", "[[_graveyard/AI/Old]]"], "_graveyard/AI/Old", "DEV/Old",
                   "AI/New")
        self.assertEqual(self.relinked("_graveyard/AI/Old"),
                         [("[[DEV/Old]]", "DEV/Old"), ("[[New]]", "AI/New")])

    def test_the_command(self):
        self.start(self.LINKS, "AI/Old", "DEV/Old", "AI/New")
        run = subprocess.run(
            [sys.executable, refactor.__file__, "relink", "--old", "AI/Old", "--new", "New"],
            cwd=self.home, capture_output=True, encoding="utf-8")
        self.assertEqual((run.returncode, run.stderr), (0, ""))
        self.assertEqual(json.loads(run.stdout), {"changed": [
            "content/Links/00.md", "content/Links/01.md", "content/Links/04.md"]})


class HowALinkIsWritten(Graph):
    """`graph.md` and lint read `\\|` as `|`, for a link in a table, and drop the blanks around
    the target. A link they read must not be left behind. All but the target stays as it is."""

    LINKS = ["| [[Old\\|it]] |", "| [[AI/Old\\|it]] |", "| [[Old#h\\|it]] |", "| [[Old \\| it]] |",
             "[[ Old ]]", "[[Old |it]]", "[[Old #h]]", "[[Old|a#b]]"]

    def test_rename(self):
        self.start(self.LINKS, "AI/Old")
        refactor.rename("Old", "New", root=str(self.root))
        self.assertEqual(self.now(), [(x.replace("Old", "New"), "AI/New") for x in self.LINKS])

    def test_relink(self):
        self.start(self.LINKS, "AI/Old", "AI/New", "DEV/New")
        refactor.relink("Old", "DEV/New", root=str(self.root))
        self.assertEqual(self.now(), [(x.replace("AI/", "").replace("Old", "DEV/New"), "DEV/New")
                                      for x in self.LINKS])


class LinksToFilesThatAreNoNotes(Base):
    """A template, a source or a saved answer may have the name of a note. `graph.md` shows a link
    to it as it is written, so what counts here is that it stays like that."""

    LINKS = ("Template: [[templates/tool]]", "[[_raw/articles/tool|it]]", "[[_outputs/answers/tool#h]]",
             "| [[_outputs/tool\\|it]] |", "[[ATTACHMENTS/tool]]", "[[../templates/tool]]")

    def links_after(self, action, old, new, *notes):
        self.put({**{f"{n}.md": b"x\n" for n in notes}, "templates/tool.md": b"x\n",
                  "Links.md": "\n".join([*self.LINKS, "[[tool]]"]).encode()})
        action(old, new, root=str(self.root))
        *links, last = self.files()["Links.md"].decode().split("\n")
        self.assertEqual(links, list(self.LINKS))
        return last

    def test_the_new_name_of_a_note(self):
        self.assertEqual(self.links_after(refactor.rename, "Old", "tool", "AI/Old", "DEV/tool"),
                         "[[DEV/tool]]")

    def test_the_old_name_of_a_note(self):
        self.assertEqual(self.links_after(refactor.rename, "tool", "New", "DEV/tool"),
                         "[[New]]")

    def test_a_note_that_is_merged(self):
        self.assertEqual(self.links_after(refactor.relink, "tool", "New", "DEV/tool", "AI/New"),
                         "[[New]]")

    def test_a_note_that_is_gone(self):
        self.assertEqual(self.links_after(refactor.relink, "tool", "New", "AI/New"), "[[New]]")

    def test_a_link_to_a_note_that_starts_like_one(self):
        """`.` and `..` are no hidden folders, and `templates` alone is a name."""
        self.put({"AI/templates.md": b"[[./Old]] [[../DEV/Old]]\n", "DEV/Old.md": b"[[templates]]\n"})
        refactor.relink("Old", "New", root=str(self.root))
        refactor.rename("templates", "Forms", root=str(self.root))
        self.assertEqual(self.files()["AI/Forms.md"], b"[[New]] [[New]]\n")
        self.assertEqual(self.files()["DEV/Old.md"], b"[[Forms]]\n")


class LinksToNotesInSuchAFolder(Base):
    """`AI/templates/` is no folder of templates for this script: it reads the notes in it. A link
    may name one with a part of its path, or as seen from its own folder. `graph.md` has none of
    them, so what counts here is how the link is written."""

    LINKS = {"AI/Q": "[[templates/Invoice]]", "AI/Sub/R": "[[../templates/Invoice|it]]",
             "AI/S": "[[./templates/Invoice]]", "DEV/T": "[[templates/Invoice#h]]"}
    OTHER = {"DEV/U": "[[../templates/Invoice]]", "V": "[[./templates/Invoice]]"}  # content/templates/

    def start(self, *notes):
        shutil.rmtree(self.root, ignore_errors=True)
        self.put({**{f"{n}.md": b"x\n" for n in ("AI/templates/Invoice", *notes)},
                  **{f"{n}.md": x.encode() for n, x in {**self.LINKS, **self.OTHER}.items()}})

    def check(self, links):
        files = self.files()
        want = {**self.LINKS, **self.OTHER, **links}
        self.assertEqual({n: files[f"{n}.md"].decode() for n in want}, want)

    def test_every_command(self):
        for action, new, target in ((refactor.rename, "Bill", "AI/templates/Bill"),
                                    (refactor.move, "DEV", "DEV/Invoice"),
                                    (refactor.relink, "New", "New")):
            with self.subTest(action.__name__):
                self.start("AI/New")
                links = refactor.links("Invoice", root=str(self.root))["links"]
                self.assertEqual({p.split("/content/")[1][:-3]: x for p, x in links.items()},
                                 {n: [x] for n, x in self.LINKS.items()})
                action("Invoice", new, root=str(self.root))
                self.check({"AI/Q": f"[[{target}]]", "AI/Sub/R": f"[[{target}|it]]",
                            "AI/S": f"[[{target}]]", "DEV/T": f"[[{target}#h]]"})

    def test_a_template_with_the_same_path(self):
        """A path that starts at `content/` comes first, and then the folder of the link."""
        self.start("templates/Invoice", "AI/New")
        refactor.relink("AI/templates/Invoice", "New", root=str(self.root))
        self.check({"AI/Sub/R": "[[New|it]]", "AI/S": "[[New]]"})
        self.start("ABC/templates/Invoice", "AI/New")
        refactor.relink("AI/templates/Invoice", "New", root=str(self.root))
        self.check({"AI/Q": "[[New]]", "AI/Sub/R": "[[New|it]]", "AI/S": "[[New]]"})

    def test_the_note_with_the_link_is_moved(self):
        """Its links started at its folder, and would name another note or none from the new one."""
        for links, moved in ((self.LINKS, ("AI/Q", "AI/Sub/R", "AI/S")), (self.OTHER, ("DEV/U",))):
            for at in moved:
                with self.subTest(at):
                    self.start("ABC/templates/Invoice", "ZED/x")
                    refactor.move(at, "ZED", root=str(self.root))
                    now = self.files()[f"ZED/{at.split('/')[-1]}.md"].decode()
                    self.assertEqual(now, links[at] if links is self.OTHER else
                                     links[at].replace("../", "").replace("./", "")
                                     .replace("templates", "AI/templates"))

    def test_a_note_that_comes_first_now(self):
        self.start("ABC/templates/Bill")
        refactor.rename("Bill", "Invoice", root=str(self.root))
        self.check({"DEV/T": "[[AI/templates/Invoice#h]]"})

    def test_a_folder_a_link_cannot_hold(self):
        """The name alone is enough, unless another note has it."""
        self.start("ZED/x")
        self.put({"C#/templates/Bill.md": b"x\n", "C#/Q.md": b"[[./templates/Bill]]", "AI/Bill.md": b"x\n"})
        self.assertIn('no link can lead to "C#/templates/Bill"',
                      self.refused(refactor.move, "C#/Q", "ZED"))
        (self.root / "AI/Bill.md").unlink()
        refactor.move("C#/Q", "ZED", root=str(self.root))
        self.assertEqual(self.files()["ZED/Q.md"], b"[[Bill]]")

    def test_a_link_is_no_path_on_the_disk(self):
        """`\\\\host\\share` in a note would make Windows ask another computer."""
        self.start()
        self.put({"Ref.md": rb"[[templates/\\host\share\x]] [[templates/../../x]] [[_raw/C:\x]]"})
        with mock.patch.object(refactor.os.path, "exists", side_effect=AssertionError):
            refactor.links("Invoice", root=str(self.root))

    def test_another_note(self):
        self.start("AI/Old", "DEV/Invoice")
        refactor.rename("Old", "New", root=str(self.root))
        refactor.rename("DEV/Invoice", "Bill", root=str(self.root))
        self.check({})


class TheRelativeLinksOfAMovedNote(Base):
    """A link with `./` or `../` starts at the folder of its note. From another folder the same
    text names another file or none, so it gets the path below `content/`."""

    FILES = ("AI/Other.md", "DEV/Far.md", "_raw/src.md", "_raw/talk.pdf", "templates/tool.md",
             "ATTACHMENTS/pic.png", "AI/near.png", "C#/deep.png", "DEV/Sub/x.md", "ZED/x.md")
    LINKS = {"[[./Other]]": "[[AI/Other]]", "[[../DEV/Far|it]]": "[[DEV/Far|it]]",
             "[[../_raw/src#h]]": "[[_raw/src#h]]", "[[../_raw/src.md]]": "[[_raw/src.md]]",
             "[[../_raw/talk.pdf]]": "[[_raw/talk.pdf]]", "![[./near.png]]": "![[AI/near.png]]",
             "![[../ATTACHMENTS/pic.png\\|9]]": "![[ATTACHMENTS/pic.png\\|9]]",
             "[[../templates/tool]]": "[[templates/tool]]", "[[./other]]": "[[AI/Other]]"}
    STAY = ("[[Other]]", "[[DEV/Far]]", "[[_raw/src]]", "[[./Gone]]", "[[../_raw/gone]]",
            "[[../DEV/Other]]", "[[../../outside]]")  # the last but one names no file: read by name

    def after(self, action, new, links, *notes, src="AI/Main"):
        """The links of the note `src` after this, one by one."""
        shutil.rmtree(self.root, ignore_errors=True)
        self.put({**{f: b"x\n" for f in self.FILES}, **{f"{n}.md": b"x\n" for n in notes},
                  f"{src}.md": "\n".join(links).encode(), "DEV/Q.md": b"[[../_raw/src]] [[./Far]]"})
        result = action(src, new, root=str(self.root))
        files = self.files()
        self.assertEqual(files["DEV/Q.md"], b"[[../_raw/src]] [[./Far]]")
        return files[next(iter(result.values()))[1].split("/content/")[1]].decode().split("\n")

    def test_into_a_deeper_folder(self):
        links = [*self.LINKS, *self.STAY]
        self.assertEqual(self.after(refactor.move, "DEV/Sub", links),
                         [*self.LINKS.values(), *self.STAY])

    def test_into_a_folder_next_to_it(self):
        """What starts with `../` names the same file as before, and stays."""
        want = [x if "../" in x else new for x, new in self.LINKS.items()]
        self.assertEqual(self.after(refactor.move, "ZED", list(self.LINKS)), want)

    def test_out_of_content_itself(self):
        self.assertEqual(self.after(refactor.move, "AI", ["[[./Top]]", "[[./DEV/Far]]", "[[./_raw/src]]"],
                                    "Top", src="Main"), ["[[Top]]", "[[DEV/Far]]", "[[_raw/src]]"])

    def test_a_rename_changes_none(self):
        links = [*self.LINKS, *self.STAY]
        self.assertEqual(self.after(refactor.rename, "New", links), links)

    def test_a_retired_note(self):
        self.assertEqual(self.after(refactor.move, "DEV/Sub", ["[[../_graveyard/Old]]"], "_graveyard/Old"),
                         ["[[_graveyard/Old]]"])

    def test_a_name_that_two_notes_have(self):
        self.assertEqual(self.after(refactor.move, "DEV/Sub", ["[[./New]]", "[[../DEV/New]]"],
                                    "AI/New", "DEV/New"), ["[[AI/New]]", "[[DEV/New]]"])

    def test_a_folder_a_link_cannot_hold(self):
        self.assertEqual(self.after(refactor.move, "DEV", ["[[./Best]]", "![[./deep.png]]"],
                                    "C#/Best", src="C#/Main"), ["[[Best]]", "![[deep.png]]"])


class ARelativeLinkAndTwoNotesWithTheName(Base):
    """`[[../DEV/New]]` in a note in `AI/` leads to `DEV/New`, also when there is an `AI/New`, which
    comes first for the name alone. So `graph.md` shows it."""

    PAIR = {"AI/New.md": b"x\n", "DEV/New.md": b"x\n", "AI/Target.md": b"x\n",
            "AI/Q.md": b"[[../DEV/New]] [[./New|it]] [[New]]", "DEV/Q.md": b"[[./New#h]] [[../AI/New]]",
            "ZED/x.md": b"x\n", "Top.md": b"[[./DEV/New]] [[./AI/New]]"}

    def after(self, action, old, new, notes=None):
        """The links of every note that has some, without the brackets, after this."""
        shutil.rmtree(self.root, ignore_errors=True)
        self.put(notes or self.PAIR)
        action(old, new, root=str(self.root))
        return {p: re.findall(r"\[\[(.*?)\]\]", data.decode()) for p, data in self.files().items()
                if b"[[" in data}

    def test_the_first_of_the_two_is_renamed(self):
        self.assertEqual(self.after(refactor.rename, "AI/New", "Fresh"), {
            "AI/Q.md": ["../DEV/New", "AI/Fresh|it", "Fresh"], "DEV/Q.md": ["./New#h", "AI/Fresh"],
            "Top.md": ["./DEV/New", "AI/Fresh"]})

    def test_the_other_one_is_renamed(self):
        self.assertEqual(self.after(refactor.rename, "DEV/New", "Fresh"), {
            "AI/Q.md": ["DEV/Fresh", "./New|it", "New"], "DEV/Q.md": ["DEV/Fresh#h", "../AI/New"],
            "Top.md": ["DEV/Fresh", "./AI/New"]})

    def test_a_merge(self):
        self.assertEqual(self.after(refactor.relink, "AI/New", "Target"), {
            "AI/Q.md": ["../DEV/New", "Target|it", "Target"], "DEV/Q.md": ["./New#h", "Target"],
            "Top.md": ["./DEV/New", "Target"]})
        self.assertEqual(self.after(refactor.relink, "DEV/New", "Target"), {
            "AI/Q.md": ["Target", "./New|it", "New"], "DEV/Q.md": ["Target#h", "../AI/New"],
            "Top.md": ["Target", "./AI/New"]})

    def test_a_move(self):
        self.assertEqual(self.after(refactor.move, "DEV/New", "ZED"), {
            "AI/Q.md": ["ZED/New", "./New|it", "New"], "DEV/Q.md": ["ZED/New#h", "../AI/New"],
            "Top.md": ["ZED/New", "./AI/New"]})

    def test_the_list(self):
        self.put(self.PAIR)
        found = refactor.links("DEV/New", root=str(self.root))["links"]
        self.assertEqual(sorted(found.values()), [["[[../DEV/New]]"], ["[[./DEV/New]]"], ["[[./New#h]]"]])

    def test_another_note_gets_the_path(self):
        """No note had that path, so the link was read by its name. It still leads to that note."""
        for action, old, new, x in (refactor.rename, "X", "New", "DEV/X"), (refactor.move, "ZED/New", "DEV", "ZED/New"):
            with self.subTest(action.__name__):
                got = self.after(action, old, new, {
                    "AI/New.md": b"x\n", f"{x}.md": b"x\n", "DEV/y.md": b"x\n",
                    "AI/Q.md": b"[[../DEV/New]] [[./New]]", "DEV/Q.md": b"[[./New]]"})
                self.assertEqual(got, {"AI/Q.md": ["AI/New", "./New"], "DEV/Q.md": ["AI/New"]})

    def test_a_note_that_was_retired(self):
        """`[[./Old]]` in `DEV/` has the path that note had, so a merge of it means that link. Another
        one may mean either."""
        notes = {"_graveyard/DEV/Old.md": b"x\n", "AI/Old.md": b"x\n", "AI/Target.md": b"x\n",
                 "DEV/Q.md": b"[[./Old]]", "AI/Q.md": b"[[../DEV/Old]] [[./Old]]"}
        self.assertEqual(self.after(refactor.relink, "_graveyard/DEV/Old", "Target", notes),
                         {"DEV/Q.md": ["Target"], "AI/Q.md": ["Target", "./Old"]})
        with self.assertRaisesRegex(refactor.RefactorError, r"\[\[\./Old\]\]"):
            self.after(refactor.relink, "_graveyard/DEV/Old", "Target", {**notes, "ZED/Q.md": b"[[./Old]]"})

    def test_a_retired_note_that_comes_back(self):
        """Its links were written in the folder it was in. From `_graveyard/` they name no note, and
        the name alone gives the first of the two."""
        for src, to, links in (("_graveyard/Q", "DEV", ["./New", "./Sub/Deep", "./pic.png"]),
                               ("_graveyard/Q", "DEV/Sub", ["../New", "./Deep", "../pic.png"]),
                               ("_graveyard/DEV/Q", "DEV", ["./New", "../AI/New"]),
                               ("_graveyard/Q", "DEV", ["./new", "../ai/NEW", "./PIC.png"]),
                               ("_graveyard/AI/Q", "AI", ["../DEV/New", "./New"])):
            with self.subTest(src):
                got = self.after(refactor.move, src, to, {
                    "AI/New.md": b"x\n", "DEV/New.md": b"x\n", "AI/Deep.md": b"x\n", "DEV/Sub/Deep.md": b"x\n",
                    "New.md": b"x\n", "pic.png": b"x", "DEV/pic.png": b"x",
                    f"{src}.md": " ".join(f"[[{x}]]" for x in links).encode()})
                self.assertEqual(got, {f"{to}/Q.md": links})
        # Nothing has that path from the new folder, so the link gets the one it has now.
        got = self.after(refactor.move, "_graveyard/Q", "DEV", {
            "AI/New.md": b"x\n", "DEV/y.md": b"x\n", "_graveyard/Old.md": b"x\n", "_graveyard/Q.md": b"[[./Old]] [[./New]]"})
        self.assertEqual(got, {"DEV/Q.md": ["_graveyard/Old", "./New"]})
        # The link does not go to the note itself when that gets the name.
        got = self.after(refactor.rename, "_graveyard/Q", "New", {
            "AI/New.md": b"x\n", "_graveyard/Q.md": b"[[./New]] [[../ZED/New]]"})
        self.assertEqual(got, {"_graveyard/New.md": ["AI/New", "../ZED/New"]})

    def test_a_note_that_was_retired_and_the_path_of_the_other_one(self):
        """In other letters too the path says which of the two is meant, as `[[ai/old]]` does."""
        notes = {"_graveyard/DEV/old.md": b"x\n", "AI/Old.md": b"x\n", "AI/Target.md": b"x\n",
                 "DEV/Q.md": b"[[../ai/old]] [[ai/old]] [[./old]]"}
        self.assertEqual(self.after(refactor.relink, "_graveyard/DEV/old", "Target", notes),
                         {"DEV/Q.md": ["../ai/old", "ai/old", "Target"]})

    def test_letter_case(self):
        """It counts for the path when a note has the name as it is written, as for `[[dev/New]]`."""
        got = self.after(refactor.rename, "AI/New", "Fresh", {
            **self.PAIR, "AI/Q.md": b"[[../dev/New]] [[../dev/new]]", "ZED/Q.md": b"[[dev/New]] [[dev/new]]"})
        self.assertEqual(got["AI/Q.md"], ["AI/Fresh", "../dev/new"])
        self.assertEqual(got["ZED/Q.md"], ["AI/Fresh", "dev/new"])


class LetterCase(Base):
    """Lint and Obsidian take `[[old]]` for a link to `Old`. `graph.md` shows no note for it, so
    what counts here is how the link is written, and that lint finds none broken."""

    LINT = Path(refactor.__file__).parents[2] / "brain-lint" / "scripts" / "lint_links.py"

    def after(self, action, old, new, links, *notes):
        shutil.rmtree(self.root, ignore_errors=True)
        self.put({**{f"{n}.md": b"x\n" for n in notes}, "Links.md": " ".join(links).encode()})
        action(old, new, root=str(self.root))
        run = subprocess.run([sys.executable, str(self.LINT)], cwd=self.home, capture_output=True,
                             encoding="utf-8")
        self.assertEqual(json.loads(run.stdout)["broken"], {})
        return self.files()["Links.md"].decode().split(" ")

    LINKS = ["[[old]]", "[[OLD|x]]", "[[ai/old#h]]", "[[AI/old]]", "[[Old]]"]

    def test_a_rename(self):
        self.assertEqual(self.after(refactor.rename, "Old", "New", self.LINKS, "AI/Old"),
                         ["[[New]]", "[[New|x]]", "[[AI/New#h]]", "[[AI/New]]", "[[New]]"])

    def test_the_list(self):
        self.put({"AI/Old.md": b"x\n", "Links.md": " ".join([*self.LINKS, "[[older]]"]).encode()})
        found = refactor.links("Old", root=str(self.root))["links"]
        self.assertEqual(list(found.values()), [self.LINKS])

    def test_a_move(self):
        """The name alone still leads to the note, so such a link stays."""
        self.assertEqual(self.after(refactor.move, "Old", "ZED", self.LINKS, "AI/Old", "ZED/x"),
                         ["[[old]]", "[[OLD|x]]", "[[ZED/Old#h]]", "[[ZED/Old]]", "[[Old]]"])

    def test_a_merge(self):
        self.assertEqual(self.after(refactor.relink, "Old", "New", self.LINKS, "AI/Old", "DEV/New"),
                         ["[[New]]", "[[New|x]]", "[[New#h]]", "[[New]]", "[[New]]"])

    def test_a_merge_of_a_note_that_is_gone(self):
        self.assertEqual(self.after(refactor.relink, "Old", "New", self.LINKS, "DEV/New"),
                         ["[[New]]", "[[New|x]]", "[[New#h]]", "[[New]]", "[[New]]"])

    def test_the_note_written_like_the_link_comes_first(self):
        links = ["[[old]]", "[[Old]]", "[[DEV/old]]", "[[ai/Old]]"]
        self.assertEqual(self.after(refactor.rename, "Old", "New", links, "AI/Old", "DEV/old"),
                         ["[[old]]", "[[New]]", "[[DEV/old]]", "[[AI/New]]"])

    def test_the_folder_counts_when_two_notes_have_the_name(self):
        for old, want in (("AI/Old", ["[[dev/old]]", "[[AI/New]]"]),
                          ("DEV/Old", ["[[DEV/New]]", "[[ai/old]]"])):
            with self.subTest(old):
                self.assertEqual(self.after(refactor.rename, old, "New", ["[[dev/old]]", "[[ai/old]]"],
                                            "AI/Old", "DEV/Old"), want)

    def test_another_note_gets_the_name_as_the_link_writes_it(self):
        self.assertEqual(self.after(refactor.rename, "X", "old", ["[[X]]", "[[old]]"], "AI/Old", "DEV/X"),
                         ["[[old]]", "[[AI/Old]]"])

    def test_a_retired_note_does_not_stand_in_the_way(self):
        """Lint takes the links for ones to the note that is not retired."""
        self.assertEqual(self.after(refactor.rename, "AI/old", "New", ["[[Old]]", "[[DEV/Old]]", "[[old]]"],
                                    "AI/old", "_graveyard/Old"), ["[[New]]", "[[AI/New]]", "[[New]]"])
        links = ["[[Old]]", "[[old]]"]
        self.assertEqual(self.after(refactor.rename, "_graveyard/Old", "New", links,
                                    "AI/old", "_graveyard/Old"), links)

    def test_a_note_in_a_folder_called_templates(self):
        links = ["[[./AI/templates/invoice]]", "[[templates/INVOICE]]", "[[ai/templates/Invoice]]"]
        self.assertEqual(self.after(refactor.rename, "Invoice", "Bill", links, "AI/templates/Invoice"),
                         ["[[AI/templates/Bill]]"] * 3)
        links = ["[[templates/invoice]]", "[[./templates/INVOICE]]"]
        self.assertEqual(self.after(refactor.rename, "Invoice", "Bill", links, "AI/templates/Invoice",
                                    "templates/Invoice"), links)

    def test_a_retired_note(self):
        """Merged after it was retired, when no other note has the name."""
        links = ["[[old]]", "[[Old]]", "[[_graveyard/old]]", "[[_graveyard/Old]]"]
        self.assertEqual(self.after(refactor.relink, "_graveyard/Old", "New", links, "_graveyard/Old",
                                    "AI/New"), ["[[New]]"] * 4)

    def test_a_retired_note_and_another_one(self):
        """`[[old]]` leads to the other note and stays. A path says which one is meant."""
        for other in ("AI/Old", "AI/old"):
            with self.subTest(other):
                links = ["[[old]]", "[[_graveyard/Old]]"]
                self.assertEqual(self.after(refactor.relink, "_graveyard/Old", "New", links,
                                            "_graveyard/Old", other, "DEV/New"), ["[[old]]", "[[New]]"])
        self.assertEqual(self.after(refactor.relink, "_graveyard/Old", "New", ["[[_graveyard/old]]"],
                                    "_graveyard/Old", "AI/Old", "DEV/New"), ["[[New]]"])

    def test_a_retired_note_and_one_that_lint_takes_the_link_for(self):
        """`[[Old]]` has the letters of the retired note, and `links` lists it for the other one. So
        nothing tells which of them it means, as when both are named `Old`."""
        notes = "_graveyard/Old", "AI/old", "DEV/New"
        with self.assertRaisesRegex(refactor.RefactorError, r'mean "_graveyard/Old" or AI/old: \[\[Old\]\]\. '):
            self.after(refactor.relink, "_graveyard/Old", "New", ["[[Old]]", "[[old]]"], *notes)
        self.assertEqual(self.files()["Links.md"], b"[[Old]] [[old]]")
        self.assertEqual(self.after(refactor.relink, "_graveyard/Old", "AI/old", ["[[Old]]", "[[old]]"],
                                    *notes), ["[[AI/old]]", "[[old]]"])

    def test_a_folder_of_files_in_other_letters(self):
        """No command takes the name without regard to letter case from such a path: it names a
        source or a template, and only the folder is not written as it is."""
        links = ["[[_RAW/articles/old]]", "[[../Templates/OLD|x]]", "[[Attachments/old#h]]"]
        for action, new in (refactor.rename, "New"), (refactor.move, "DEV"), (refactor.relink, "DEV/X"):
            with self.subTest(action.__name__):
                self.put({"AI/Old.md": b"x\n", "DEV/X.md": b"x\n", "AI/Links.md": " ".join(links).encode()})
                self.assertEqual(refactor.links("AI/Old", root=str(self.root)), {"links": {}})
                action("AI/Old", new, root=str(self.root))
                self.assertEqual(self.files()["AI/Links.md"].decode().split(" "), links)
                shutil.rmtree(self.root)


class NewNamesALinkCannotHold(Base):
    """`[[C# notes]]` is the heading ` notes` of the note `C`, whichever notes there are. So a
    note with that name does not make it a link that `relink` may write."""

    NAMES = {"C# notes": "#", "A]] b": "]", "A]b": "]", "A[b": "[", "A^b": "^", "A|b": "|",
             "A [x] | b": "| [ ]"}

    def test_the_signs_of_a_link(self):
        self.put(GOOD)
        for action in (refactor.rename, refactor.relink):
            for name, signs in self.NAMES.items():
                with self.subTest(action=action.__name__, name=name):
                    self.assertIn(f'nothing was changed: the new name "{name}" holds {signs}. ',
                                  self.refused(action, "Old", name))

    def test_a_note_that_has_such_a_name(self):
        """It can be renamed, and then be merged into."""
        self.put({**GOOD, "DEV/C# notes.md": b"x\n"})
        for name in ("C# notes", "DEV/C# notes"):
            with self.subTest(name):
                self.assertIn(f'the new name "{name}" holds #.',
                              self.refused(refactor.relink, "Old", name))
        refactor.rename("C# notes", "C sharp notes", root=str(self.root))
        refactor.relink("Old", "C sharp notes", root=str(self.root))
        self.assertEqual(self.files()["AI/Aaa.md"], b"see [[C sharp notes]]\n")

    def test_blanks_at_the_ends(self):
        """They are dropped when a link is read, so it would name another note, or none."""
        self.put(GOOD)
        for action in (refactor.rename, refactor.relink):
            for name in ("", " ", " New", "New ", "New\t"):
                with self.subTest(action=action.__name__, name=name):
                    self.assertIn(f'nothing was changed: the new name "{name}" is empty or has a '
                                  "blank at an end", self.refused(action, "Old", name))


class WritesThatFail(Base):
    """The disk can refuse after the notes were read. What was done is then undone."""

    def setUp(self):
        super().setUp()
        self.put(GOOD)
        self.note = self.root / "AI" / "Zzz.md"

    def breaks_at(self, path, error, times=1):
        """Writing to path stops half-way with the error, the first `times` times."""
        real, left = refactor.put, [times]

        def put(f, data):
            if Path(f.name) == path and left[0]:
                left[0] -= 1
                f.seek(0)
                f.write(data[:3])
                f.truncate()
                raise error
            real(f, data)
        return mock.patch.object(refactor, "put", put)

    def test_a_name_the_system_refuses(self):
        name = "N" * 300                           # longer than any of the systems allows
        self.assertIn(f"cannot write {refactor.shown(str(self.root))}/AI/{name}.md: ",
                      self.refused(refactor.rename, "Old", name))

    def test_a_note_that_cannot_be_opened_for_writing(self):
        def locked(path, mode="r", *args, **kwargs):
            if Path(path) == self.note and mode != "rb":
                raise PermissionError(13, "Permission denied", str(path))
            return open(path, mode, *args, **kwargs)
        for action in (refactor.rename, refactor.relink):
            with self.subTest(action.__name__), \
                    mock.patch.object(refactor, "open", locked, create=True):
                message = self.refused(action, "Old", "New")
                self.assertIn("content/AI/Zzz.md: Permission denied", message)
                self.assertIn("nothing was changed", message)

    def test_a_write_that_stops_half_way(self):
        for action in (refactor.rename, refactor.relink):
            with self.subTest(action.__name__), \
                    self.breaks_at(self.note, OSError(28, "No space left on device")):
                message = self.refused(action, "Old", "New")
                self.assertIn("content/AI/Zzz.md: No space left on device", message)

    def test_an_interrupt(self):
        before = self.files()
        with self.breaks_at(self.note, KeyboardInterrupt()), \
                self.assertRaises(KeyboardInterrupt):
            refactor.rename("Old", "New", root=str(self.root))
        self.assertEqual(self.files(), before)

    def test_a_note_that_cannot_be_put_back_is_named(self):
        before = self.files()
        with self.breaks_at(self.note, OSError(5, "Input/output error"), times=2), \
                self.assertRaises(refactor.RefactorError) as caught:
            refactor.rename("Old", "New", root=str(self.root))
        message = str(caught.exception)
        self.assertNotIn("nothing was changed", message)
        self.assertRegex(message, r"NOT PUT BACK .*content/AI/Zzz\.md")
        after = self.files()
        self.assertEqual({p for p in before if after.get(p) != before[p]}, {"AI/Zzz.md"})

    def test_the_renamed_note_that_cannot_be_put_back_is_named_as_it_is_on_the_disk(self):
        new = self.root / "AI" / "New.md"
        with self.breaks_at(new, OSError(5, "Input/output error"), times=2), \
                self.assertRaises(refactor.RefactorError) as caught:
            refactor.rename("Old", "New", root=str(self.root))
        message = str(caught.exception)
        self.assertEqual(self.files(), {**GOOD, "AI/Old.md": b"---"})
        self.assertRegex(message, r"NOT PUT BACK .*content/AI/Old\.md")
        self.assertNotIn("New.md", message)

    def test_a_file_name_that_cannot_be_put_back(self):
        real, calls = os.rename, []

        def rename(a, b):
            calls.append(a)
            if len(calls) == 2:
                raise PermissionError(13, "Permission denied", a, None, b)
            real(a, b)
        with self.breaks_at(self.note, OSError(28, "No space left on device")), \
                mock.patch.object(refactor.os, "rename", rename), \
                self.assertRaises(refactor.RefactorError) as caught:
            refactor.rename("Old", "New", root=str(self.root))
        self.assertRegex(str(caught.exception),
                         r"NOT PUT BACK .*content/AI/New\.md: .*content/AI/Old\.md")
        self.assertEqual(self.files(), {"AI/Aaa.md": GOOD["AI/Aaa.md"], "AI/New.md":
                                        GOOD["AI/Old.md"], "AI/Zzz.md": GOOD["AI/Zzz.md"]})


class NotesSavedMeanwhile(Base):
    """An editor saves on its own. What it saves while the script runs is never lost."""

    MINE = b"see [[Old]]\n\nA paragraph of mine.\n"

    def setUp(self):
        super().setUp()
        self.put(GOOD)
        notes = sorted(refactor.iter_notes(str(self.root)))    # the order on disk may differ
        patch = mock.patch.object(refactor, "iter_notes", lambda root: iter(notes))
        patch.start()
        self.addCleanup(patch.stop)

    def test_between_reading_and_writing(self):
        real = refactor.plan
        for action in (refactor.rename, refactor.relink):
            for path in GOOD:
                def plan(*args):
                    changes = real(*args)
                    self.put({path: self.MINE})
                    return changes
                if action is refactor.relink and path == "AI/Old.md":
                    continue                       # it has no link, so relink does not write it
                self.put(GOOD)
                with self.subTest(action=action.__name__, path=path), \
                        mock.patch.object(refactor, "plan", plan):
                    with self.assertRaises(refactor.RefactorError) as caught:
                        action("Old", "New", root=str(self.root))
                    self.assertEqual(self.files(), {**GOOD, path: self.MINE})
                    self.assertIn(f"content/{path}: another program saved it",
                                  str(caught.exception))

    def fails_after(self, notes):
        """The message of a rename that fails at the last note, just after an editor saved these."""
        real = refactor.put

        def put(f, data):
            if Path(f.name).name == "Zzz.md" and b"New" in data:
                self.put(notes)
                raise OSError(28, "No space left on device")
            real(f, data)
        with mock.patch.object(refactor, "put", put), \
                self.assertRaises(refactor.RefactorError) as caught:
            refactor.rename("Old", "New", root=str(self.root))
        return str(caught.exception)

    def test_between_writing_and_undoing(self):
        message = self.fails_after({"AI/Aaa.md": self.MINE})
        self.assertEqual(self.files(), {**GOOD, "AI/Aaa.md": self.MINE})
        self.assertRegex(message, r"NOT PUT BACK .*content/AI/Aaa\.md: another program saved it")

    def test_a_note_made_meanwhile_under_the_new_name(self):
        real = refactor.plan

        def plan(*args):
            changes = real(*args)
            self.put({"AI/New.md": self.MINE})
            return changes
        # os.replace is what os.rename does on Linux and macOS: it replaces the other file.
        with mock.patch.object(refactor, "plan", plan), \
                mock.patch.object(refactor.os, "rename", os.replace), \
                self.assertRaises(refactor.RefactorError) as caught:
            refactor.rename("Old", "New", root=str(self.root))
        self.assertEqual(self.files(), {**GOOD, "AI/New.md": self.MINE})
        self.assertRegex(str(caught.exception), r"content/AI/New\.md exists")

    def test_a_note_saved_again_under_its_old_name(self):
        with mock.patch.object(refactor.os, "rename", os.replace):
            message = self.fails_after({"AI/Old.md": self.MINE})
        self.assertEqual(self.files(), {**GOOD, "AI/Old.md": self.MINE,
                                        "AI/New.md": GOOD["AI/Old.md"]})
        self.assertRegex(message, r"NOT PUT BACK .*content/AI/New\.md: .*content/AI/Old\.md")


class WhatStaysAsItWas(Base):
    """Only the links and the title change, not another byte of the note."""

    def test_line_ends_and_the_byte_order_mark(self):
        self.put({
            "A/Lf.md": b"[[Old]]\nx\n",
            "A/CrLf.md": b"\xef\xbb\xbf[[Old]]\r\nx\r\n",
            "A/Mixed.md": b"[[Old]]\r\nx\ny\rz",
            "A/Old.md": b'---\r\ntitle: "Old"\r\n---\r\n',
            "A/Other.md": b"x\r\n",
        })
        refactor.rename("Old", "New", root=str(self.root))
        self.assertEqual(self.files(), {
            "A/Lf.md": b"[[New]]\nx\n",
            "A/CrLf.md": b"\xef\xbb\xbf[[New]]\r\nx\r\n",
            "A/Mixed.md": b"[[New]]\r\nx\ny\rz",
            "A/New.md": b'---\r\ntitle: "New"\r\n---\r\n',
            "A/Other.md": b"x\r\n",
        })
        refactor.relink("New", "Next", root=str(self.root))
        self.assertEqual(self.files()["A/Mixed.md"], b"[[Next]]\r\nx\ny\rz")

    def test_the_title_after_an_old_mac_line_end(self):
        self.put({"A/Old.md": b'---\rtitle: "Old"\r---\r'})
        refactor.rename("Old", "New", root=str(self.root))
        self.assertEqual(self.files(), {"A/New.md": b'---\rtitle: "New"\r---\r'})


if __name__ == "__main__":
    unittest.main()
