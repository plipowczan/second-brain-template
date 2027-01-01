"""build_indexes.py ends a note's frontmatter where /b:lint ends it (lint_scan.split_fm), and
neither a value of a frontmatter nor a note that is not UTF-8 stops it.

Run: python -m unittest test_build_indexes (from this folder). The script runs as a
subprocess in a temporary base: importing it would rewrite the indexes of this one."""

import importlib.util
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "build_indexes.py"
LINT_SCAN = HERE.parents[1] / "brain-lint" / "scripts" / "lint_scan.py"
INDEXES = ("catalog.md", "graph.md", "vault-map.md")
# - **title** | type | date | [tags] | summary | → links
ROW = re.compile(r"^- \*\*(.*)\*\* \| (.*?) \| (.*?) \| \[(.*?)\] \| (.*) \| → (.*)$")


def build(notes):
    """The three indexes the script writes for a base of these notes, {path below content/:
    bytes}, as {file name: text}. The notes are written as bytes, so their line ends stay."""
    return build_and_print(notes)[0]


def build_and_print(notes, **env):
    """(the three indexes, what the script printed), with env added to its environment."""
    with tempfile.TemporaryDirectory() as tmp:
        content = Path(tmp) / "content"
        (content / "_indexes").mkdir(parents=True)
        for path, data in notes.items():
            (content / path).parent.mkdir(parents=True, exist_ok=True)
            (content / path).write_bytes(data)
        run = subprocess.run([sys.executable, str(SCRIPT)], cwd=tmp, capture_output=True,
                             text=True, encoding="utf-8", env={**os.environ, **env})
        if run.returncode:
            raise AssertionError(f"build_indexes.py failed:\n{run.stdout}\n{run.stderr}")
        return {name: (content / "_indexes" / name).read_text(encoding="utf-8")
                for name in INDEXES}, run.stdout


def catalog_rows(catalog):
    """{folder: [(title, type, date, tags, summary)]} from catalog.md."""
    rows, folder = {}, None
    for line in catalog.splitlines():
        if line.startswith("## "):
            folder = line[3:]
            rows[folder] = []
        elif folder and ROW.match(line):
            rows[folder].append(ROW.match(line).groups()[:5])
    return rows


class DashesInAValue(unittest.TestCase):
    """The note from the bug report: an indented `---` inside a `|` block."""

    NOTE = ("---\n"
            "type: tool\n"
            "summary: |\n"
            "  a\n"
            "  ---\n"
            "title: N\n"
            "tags: [x]\n"
            "date: 2026-01-02\n"
            'related: "[[Other]]"\n'
            "---\n"
            "See [[Real]].\n")

    @classmethod
    def setUpClass(cls):
        cls.indexes = build({"T/block.md": cls.NOTE.encode("utf-8")})

    def test_catalog_has_every_key(self):
        self.assertEqual(catalog_rows(self.indexes["catalog.md"]),
                         {"T": [("N", "tool", "2026-01-02", "x", "a ---")]})

    def test_vault_map_counts_the_tag(self):
        cloud = self.indexes["vault-map.md"].split("## Tag Cloud\n", 1)[1].split("\n", 1)[0]
        self.assertEqual(cloud, "x:1")

    def test_only_the_body_gives_edges(self):
        graph = self.indexes["graph.md"]
        self.assertIn("T/block -> Real\n", graph)
        self.assertNotIn("Other", graph)


def load_lint_scan():
    spec = importlib.util.spec_from_file_location("lint_scan_for_reindex", LINT_SCAN)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Every header has these keys; {n} is the case's name, so each note's values are its own.
KEYS = "type: tool\ntitle: T-{n}\ntags: [t-{n}]\n"
HEADERS = {
    "plain": "---\n{k}---\nBody\n",
    "pipe": "---\nsummary: |\n  a\n  ---\n{k}---\nBody\n",
    "fold": "---\nsummary: >\n  a\n  ---\n{k}---\nBody\n",
    "double-quoted": '---\nsummary: "a\n  ---\n  b"\n{k}---\nBody\n',
    "single-quoted": "---\nsummary: 'a\n  ---\n  b'\n{k}---\nBody\n",
    "plain-continued": "---\nsummary: a\n  ---\n{k}---\nBody\n",
    "nested-pipe": "---\nmeta:\n  text: |\n    a\n    ---\n{k}---\nBody\n",
    "end-with-space-in-front": "---\n{k}publish: false\n ---\nBody\n",
    "end-with-space-in-front-and-rule": "---\n{k}publish: false\n ---\nBody\n\n---\n\nMore\n",
    "closing-space": "---\n{k}--- \nBody\n",
    "closing-tab": "---\n{k}---\t\nBody\n",
    "closing-four": "---\n{k}----\nBody\n",
    "closing-x": "---\n{k}---x\nBody\n",
    "opening-space": "--- \n{k}---\nBody\n",
    "opening-tab": "---\t\n{k}---\nBody\n",
    "opening-four": "----\n{k}---\nBody\n",
    "quoted-four-at-column-0": '---\n{k}note: "a\n----\n  b"\n---\nBody\n',
    "no-closing-line": "---\n{k}Body\n",
    "empty": "---\n---\nBody\n",
    "none": "Body\n",
}
CRLF = ("pipe", "end-with-space-in-front", "closing-four")


class RepeatedAliases(unittest.TestCase):
    """A header whose aliases repeat too much is one that does not load; it does not hold up
    the build. test_alias_limit.py of brain-lint compares the check with lint's."""

    def test_only_their_note_loses_its_header(self):
        notes = {"plain/Mint.md": b"---\ntype: tool\ntitle: Mint\n---\nBody\n",
                 "twice/Twice.md": b"---\ntype: tool\na: &x [t1]\ntags: *x\n---\nBody\n",
                 "loop/Loop.md": b"---\ntype: tool\nrel: &x [*x]\n---\nBody\n"}
        for name, item in {"list": "[{0}, {0}]", "merge": "{{<<: [{0}, {0}]}}"}.items():
            lines = ["v0: &v0 {k: x}"] + [f"v{i}: &v{i} " + item.format(f"*v{i - 1}")
                                          for i in range(1, 40)]
            for key in ("summary", "tags"):
                text = "---\ntype: tool\n" + "\n".join(lines) + f"\n{key}: *v39\n---\nBody\n"
                notes[f"{name}-{key}/N.md"] = text.encode("utf-8")
        rows = catalog_rows(build(notes)["catalog.md"])
        self.assertEqual({folder: [r[:2] + r[3:4] for r in found] for folder, found in rows.items()},
                         {"plain": [("Mint", "tool", "")], "twice": [("Twice", "tool", "t1")],
                          "loop": [("Loop", "tool", "")],
                          **{f"{name}-{key}": [("N", "untyped", "")]
                             for name in ("list", "merge") for key in ("summary", "tags")}})


class HeaderThatDoesNotLoad(unittest.TestCase):
    """PyYAML raises more than YAMLError: ValueError for an impossible date, KeyError for a
    value that does not fit its tag, RecursionError for deep nesting."""

    def test_only_its_note_loses_its_header(self):
        headers = {"date": "---\ndate: 2026-02-30\n", "tag": "---\nn: !!bool x\n",
                   "comment": "--- # c\ndate: 2026-02-30\n",
                   "deep": "---\nn: " + "[" * 5000 + "]" * 5000 + "\n"}
        notes = {f"{name}/N.md": f"{header}type: tool\n---\nBody\n".encode("utf-8")
                 for name, header in headers.items()}
        notes["plain/Mint.md"] = b"---\ntype: tool\ntitle: Mint\n---\nBody\n"
        rows = catalog_rows(build(notes)["catalog.md"])
        self.assertEqual({folder: [r[:2] for r in found] for folder, found in rows.items()},
                         {"plain": [("Mint", "tool")],
                          **{name: [("N", "untyped")] for name in headers}})


class ValuesThatAreNotText(unittest.TestCase):
    """YAML gives a number, a date, true or a list for a value without quotes. A note called
    2024 has one for its title. Each is shown as its text and stops nothing."""

    HEADERS = {
        "title-int": ("title: 2024", ("2024", "untyped", "")),
        "title-float": ("title: 1.5", ("1.5", "untyped", "")),
        "title-date": ("title: 2026-01-02", ("2026-01-02", "untyped", "")),
        "title-true": ("title: true", ("True", "untyped", "")),
        "title-list": ("title: [a, b]", ("['a', 'b']", "untyped", "")),
        "title-mapping": ("title: {a: b}", ("{'a': 'b'}", "untyped", "")),
        "title-in-itself": ("title: &x [*x]", ("[[...]]", "untyped", "")),
        "type-int": ("type: 5", ("N", "5", "")),
        "type-list": ("type: [a, b]", ("N", "['a', 'b']", "")),
        "type-mapping": ("type: {a: b}", ("N", "{'a': 'b'}", "")),
        "tags-int": ("tags: 5", ("N", "untyped", "5")),
        "tags-date": ("tags: 2026-01-02", ("N", "untyped", "2026-01-02")),
        "tags-true": ("tags: true", ("N", "untyped", "True")),
        "tags-text": ("tags: a", ("N", "untyped", "a")),
        "tags-mapping": ("tags: {a: 1, b: 2}", ("N", "untyped", "a, b")),
        "tags-mixed": ("tags: [a, 5, 2026-01-02]", ("N", "untyped", "a, 5, 2026-01-02")),
    }

    def test_each_is_its_text(self):
        notes = {f"{name}/N.md": f"---\n{header}\n---\nBody\n".encode("utf-8")
                 for name, (header, _) in self.HEADERS.items()}
        rows = catalog_rows(build(notes)["catalog.md"])
        for name, (_, expected) in self.HEADERS.items():
            with self.subTest(header=name):
                self.assertEqual([row[:2] + row[3:4] for row in rows[name]], [expected])

    def test_a_number_too_long_to_write_out(self):
        """Python refuses to turn an integer of more than 4,300 digits into text."""
        long = "0x" + "f" * 5000
        notes = {f"{key}/N.md": f"---\n{key}: {long}\n---\nBody\n".encode("utf-8")
                 for key in ("title", "type", "tags", "date", "summary")}
        self.assertEqual(set(catalog_rows(build(notes)["catalog.md"])), {path.split("/")[0] for path in notes})


class HalvesOfACharacter(unittest.TestCase):
    """JSON writes a character such as an emoji as two escapes, "\\ud83d\\ude00", and YAML
    reads them as two halves (surrogates). UTF-8 cannot hold a half."""

    KEYS = ("title", "type", "tags", "date", "summary")

    def shown(self, escapes):
        """What each key shows for this value, a double-quoted YAML text."""
        notes = {f"{key}/N.md": f'---\n{key}: "{escapes}"\n---\nBody\n'.encode("ascii")
                 for key in self.KEYS}
        rows = catalog_rows(build(notes)["catalog.md"])
        return {key: rows[key][0][at] for at, key in enumerate(
            ("title", "type", "date", "tags", "summary"))}

    def test_two_halves_are_the_character(self):
        self.assertEqual(self.shown(r"a\ud83d\ude00b"), dict.fromkeys(self.KEYS, "a\U0001f600b"))

    def test_a_half_on_its_own_is_the_replacement_character(self):
        self.assertEqual(self.shown(r"a\ud800b"), dict.fromkeys(self.KEYS, "a\ufffdb"))
        self.assertEqual(self.shown(r"a\ude00\ud83d"), dict.fromkeys(self.KEYS, "a\ufffd\ufffd"))


    def test_a_half_in_a_file_name(self):
        """Windows and Linux allow a name that is no valid text. Its note is still listed."""
        name = "T\udc80/N\udc80.md"
        try:
            indexes = build({name: b"---\ntype: tool\n---\nSee [[Real]].\n"})
        except OSError as error:
            self.skipTest(f"this system refuses the name: {error}")
        self.assertEqual({folder: [row[:2] for row in rows] for folder, rows in
                          catalog_rows(indexes["catalog.md"]).items()},
                         {"T\ufffd": [("N\ufffd", "tool")]})
        self.assertIn("T\ufffd/N\ufffd -> Real\n", indexes["graph.md"])


class NotesThatAreNotUtf8(unittest.TestCase):
    """Such a note cannot be read. It stays in the indexes under its file name, so that links
    to it still lead somewhere, and the script names it. The other notes are indexed."""

    NOTE = ("---\ntitle: Title\ntype: tool\ntags: [x]\ndate: 2026-01-02\nsummary: s\n---\n"
            "Zażółć [[Good]]\n")
    NOTES = {
        "T/Good.md": (NOTE.replace("[[Good]]", "[[Old]] [[Wide]] [[Stray]]")).encode("utf-8"),
        "T/Old.md": NOTE.encode("cp1250"),
        "T/Wide.md": NOTE.encode("utf-16"),
        "T/Stray.md": NOTE.encode("utf-8") + b"one bad byte: \xff\n",
    }
    LINES = {"T/Old.md": 8, "T/Wide.md": 1, "T/Stray.md": 9}

    @classmethod
    def setUpClass(cls):
        cls.indexes, cls.printed = build_and_print(cls.NOTES)

    def test_each_is_listed_by_its_file_name(self):
        why = "not read: the file is not UTF-8"
        self.assertEqual(sorted(catalog_rows(self.indexes["catalog.md"])["T"]), [
            ("Old", "untyped", "", "", why), ("Stray", "untyped", "", "", why),
            ("Title", "tool", "2026-01-02", "x", "s"), ("Wide", "untyped", "", "", why)])
        self.assertIn("total_notes: 4\n", self.indexes["vault-map.md"])

    def test_links_to_it_lead_to_it(self):
        self.assertIn("T/Good -> T/Old, T/Wide, T/Stray\n", self.indexes["graph.md"])
        for name in ("Old", "Wide", "Stray"):
            self.assertIn(f"T/{name} <- T/Good\n", self.indexes["graph.md"])

    def test_the_script_names_each_with_the_line(self):
        for path, line in self.LINES.items():
            found = [x for x in self.printed.splitlines() if f"content/{path}" in x]
            self.assertEqual(len(found), 1, self.printed)
            self.assertIn(f"not UTF-8 (line {line})", found[0])
        self.assertNotIn("Good.md", self.printed)
        self.assertTrue(self.printed.startswith("OK notes=4 "), self.printed)

    def test_nothing_more_is_printed_without_such_a_note(self):
        printed = build_and_print({"T/Good.md": self.NOTES["T/Good.md"]})[1]
        self.assertEqual(len(printed.splitlines()), 1, printed)

    def test_a_name_the_terminal_cannot_show(self):
        """A Windows console and a pipe may use a code page without the letters of the name."""
        notes = {"Zażółć/Źdźbło.md": self.NOTE.encode("cp1250")}
        printed = build_and_print(notes, PYTHONIOENCODING="ascii")[1]
        self.assertIn("content/Zażółć/Źdźbło.md", printed)


class WhereTheIndexesGo(unittest.TestCase):
    NOTE = b"---\ntype: tool\ntitle: Mint\n---\nBody\n"

    def run_in(self, tmp):
        return subprocess.run([sys.executable, str(SCRIPT)], cwd=tmp, capture_output=True,
                              text=True, encoding="utf-8")

    def test_a_missing_folder_is_made(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "content" / "T").mkdir(parents=True)
            (Path(tmp) / "content" / "T" / "Mint.md").write_bytes(self.NOTE)
            run = self.run_in(tmp)
            self.assertEqual(run.returncode, 0, run.stderr)
            made = {p.name for p in (Path(tmp) / "content" / "_indexes").iterdir()}
            self.assertEqual(made, set(INDEXES))

    def test_a_folder_that_is_no_base_is_left_alone(self):
        """Without content/ there is nothing to index: most likely the wrong folder."""
        with tempfile.TemporaryDirectory() as tmp:
            run = self.run_in(tmp)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("content/", run.stderr)
            self.assertNotIn("Traceback", run.stderr)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_a_build_that_stops_leaves_the_indexes_as_they_were(self):
        with tempfile.TemporaryDirectory() as tmp:
            indexes = Path(tmp) / "content" / "_indexes"
            indexes.mkdir(parents=True)
            (Path(tmp) / "content" / "Mint.md").write_bytes(self.NOTE)
            old = {"graph.md": b"old graph\n", "catalog.md": b"old catalog\n",
                   "vault-map.md": b"## Recent Changes\n- \xff\n"}     # not UTF-8: cannot be kept
            for name, data in old.items():
                (indexes / name).write_bytes(data)
            self.assertNotEqual(self.run_in(tmp).returncode, 0)
            self.assertEqual({p.name: p.read_bytes() for p in indexes.iterdir()}, old)


class SameKeysAsLint(unittest.TestCase):
    """On one table of headers, catalog.md has the title, type and tags lint reads."""

    @classmethod
    def setUpClass(cls):
        cls.lint = load_lint_scan()
        cls.notes = {}
        for name, header in HEADERS.items():
            text = header.format(k=KEYS.format(n=name))
            cls.notes[name] = text.encode("utf-8")
            if name in CRLF:
                cls.notes[name + "-crlf"] = text.replace("\n", "\r\n").encode("utf-8")
        cls.rows = catalog_rows(build({f"{name}/note.md": data
                                       for name, data in cls.notes.items()})["catalog.md"])

    def read_by_lint(self, data):
        """The header as lint takes it, loaded by PyYAML; {} where lint finds none or it does
        not load. Read in text mode, as both scripts read a note."""
        text = io.TextIOWrapper(io.BytesIO(data), encoding="utf-8").read()
        split = self.lint.split_fm(text)
        if split is None:
            return {}
        try:
            meta = yaml.safe_load(split[0])
        except yaml.YAMLError:
            return {}
        return meta if isinstance(meta, dict) else {}

    def test_title_type_and_tags_are_lints(self):
        for name, data in self.notes.items():
            with self.subTest(header=name):
                meta = self.read_by_lint(data)
                tags = meta.get("tags") or []
                expected = (str(meta.get("title") or "note").strip(),
                            meta.get("type") or "untyped",
                            ", ".join(str(t).strip() for t in tags))
                self.assertEqual([row[:2] + row[3:4] for row in self.rows[name]], [expected])

    def test_the_table_covers_both_kinds_of_reading(self):
        """The table holds headers lint reads and headers it does not, so the test above
        cannot pass with a builder that reads everything or nothing."""
        read = {name for name, data in self.notes.items() if self.read_by_lint(data)}
        self.assertIn("pipe", read)
        self.assertIn("closing-four", read)
        self.assertNotIn("end-with-space-in-front", read)
        self.assertNotIn("quoted-four-at-column-0", read)


class LinksToFilesThatAreNoNotes(unittest.TestCase):
    """A template or a source may have the name of a note. Its path says that it is none."""

    def graph(self, links, *notes):
        """(the targets graph.md shows for these links, the notes it shows links to)"""
        text = " ".join(f"[[{x}]]" for x in links).encode()
        graph = build({**{f"{n}.md": b"x\n" for n in notes}, "DEV/Ref.md": text})["graph.md"]
        outgoing, incoming = graph.split("## Outgoing\n")[1].split("\n## Incoming\n")
        return (outgoing.strip().removeprefix("DEV/Ref -> ").split(", "),
                [line.split(" <- ")[0] for line in incoming.splitlines()])

    def test_they_lead_to_no_note(self):
        links = ["templates/tool", "_raw/articles/tool", "_outputs/tool", "_indexes/tool",
                 "ATTACHMENTS/tool", ".trash/tool", "../templates/tool", "./_raw/tool"]
        self.assertEqual(self.graph(links, "AI/tool", "templates/tool"), (links, []))

    def test_a_link_to_the_note(self):
        """With a folder it is not in too, and that of a retired note: its name is what counts."""
        links = ["tool", "AI/tool", "Gone/tool", "../AI/tool", "_graveyard/tool"]
        self.assertEqual(self.graph(links, "AI/tool", "templates/tool"),
                         (["AI/tool"] * len(links), ["AI/tool"]))

    def test_a_note_with_such_a_path(self):
        self.assertEqual(self.graph(["ATTACHMENTS/tool"], "AI/tool", "ATTACHMENTS/tool"),
                         (["ATTACHMENTS/tool"], ["ATTACHMENTS/tool"]))


class RelativeLinks(unittest.TestCase):
    """A link with `./` or `../` starts at the folder of its note, as in Obsidian. That counts when two
    notes have the name."""

    def graph(self, notes):
        """{a note: the targets graph.md shows for its links}, and the same for the incoming ones"""
        graph = build({f"{n}.md": text.encode() for n, text in notes.items()})["graph.md"]
        outgoing, incoming = graph.split("## Outgoing\n")[1].split("\n## Incoming\n")
        return ({x.split(" -> ")[0]: x.split(" -> ")[1].split(", ") for x in outgoing.strip().splitlines()},
                {x.split(" <- ")[0]: x.split(" <- ")[1].split(", ") for x in incoming.strip().splitlines()})

    def test_two_notes_with_the_name(self):
        outgoing, incoming = self.graph({
            "AI/New": "x", "DEV/New": "x", "DEV/Sub/New": "x", "AI/Q": "[[../DEV/New]] [[./New]] [[New]]",
            "DEV/Q": "[[./New|it]] [[./Sub/New#h]] [[../AI/New]]", "DEV/Sub/Q": "[[../New]] [[../../AI/New]]",
            "Top": "[[./DEV/New]] [[./Q]]"})
        self.assertEqual(outgoing, {
            "AI/Q": ["DEV/New", "AI/New", "AI/New"], "DEV/Q": ["DEV/New", "DEV/Sub/New", "AI/New"],
            "DEV/Sub/Q": ["DEV/New", "AI/New"], "Top": ["DEV/New", "AI/Q"]})
        self.assertEqual(incoming, {
            "AI/New": ["AI/Q", "DEV/Q", "DEV/Sub/Q"], "DEV/New": ["AI/Q", "DEV/Q", "DEV/Sub/Q", "Top"],
            "DEV/Sub/New": ["DEV/Q"], "AI/Q": ["Top"]})

    def test_a_path_that_no_note_has(self):
        """It is read by its name, like any other path: also one out of `content/`, in other letters,
        or to a retired note."""
        links = ["./New", "../ZED/New", "../dev/New", "../../../x/New", "../_graveyard/New"]
        outgoing, _ = self.graph({"AI/New": "x", "DEV/New": "x", "_graveyard/New": "x",
                                  "ZED/Sub/Q": " ".join(f"[[{x}]]" for x in links)})
        self.assertEqual(outgoing, {"ZED/Sub/Q": ["AI/New"] * 5})

    def test_a_link_to_a_folder(self):
        """A folder is no note, also when a note has its name."""
        links = ["./", "../AI/", "../AI/New/.."]
        outgoing, incoming = self.graph({"AI": "x", "AI/New": "x",
                                         "AI/Q": " ".join(f"[[{x}]]" for x in links)})
        self.assertEqual((outgoing, incoming), ({"AI/Q": links}, {}))


if __name__ == "__main__":
    unittest.main()
