import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gaps  # noqa: E402

SAMPLE = """# Link Graph

## Outgoing
A -> B, C
B -> A

## Incoming
A <- B
B <- A
C <- A
"""


class TestParse(unittest.TestCase):
    def test_degree_and_weak(self):
        res = gaps.analyze(SAMPLE)
        # A: out 2 + in 1 = 3 ; B: out 1 + in 1 = 2 ; C: out 0 + in 1 = 1 (weak)
        self.assertEqual(res["nodes"], 3)
        self.assertIn("C", res["weakly_connected"])
        self.assertNotIn("A", res["weakly_connected"])
        self.assertNotIn("B", res["weakly_connected"])

    def test_empty_graph(self):
        res = gaps.analyze("# Link Graph\n\n## Outgoing\n\n## Incoming\n")
        self.assertEqual(res["nodes"], 0)
        self.assertEqual(res["weakly_connected"], [])


def answer(title, day, gaps=None, supersedes=None):
    field = "" if gaps is None else f"gaps: {gaps}\n"
    if supersedes is not None:
        field += f'supersedes: "{supersedes}"\n'
    return (f'---\ntitle: "{title}"\ndate: {day}\ntype: answer-note\nsummary: "s"\n{field}'
            f"---\n# {title}\nBody.\n")


def research(day, answer_path, origin="agent-research"):
    field = "" if origin is None else f"origin: {origin}\n"
    return (f'---\ntitle: "How long to steep green tea"\ndate: {day}\n{field}'
            f'question: "How long to steep green tea"\nanswer: "{answer_path}"\n'
            f"urls:\n  - https://example.org/tea\n---\n\nWeb research by an agent.\n")


class TestAnswerGaps(unittest.TestCase):
    def test_lists_only_answers_with_open_gaps(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.md").write_text(answer("Pricing", "2026-10-01", 2), encoding="utf-8")
            (Path(d) / "b.md").write_text(answer("Setup", "2026-10-02", 0), encoding="utf-8")
            (Path(d) / "c.md").write_text(answer("Old", "2026-01-01"), encoding="utf-8")
            res = gaps.answer_gaps(d)
        self.assertEqual([(a["title"], a["date"], a["gaps"]) for a in res],
                         [("Pricing", "2026-10-01", 2)])
        self.assertTrue(res[0]["path"].endswith("/a.md"))

    def test_newest_first(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "x.md").write_text(answer("Older", "2026-09-01", 1), encoding="utf-8")
            (Path(d) / "y.md").write_text(answer("Newer", "2026-10-05", 3), encoding="utf-8")
            res = gaps.answer_gaps(d)
        self.assertEqual([a["title"] for a in res], ["Newer", "Older"])

    def test_missing_folder(self):
        self.assertEqual(gaps.answer_gaps("definitely-not-a-folder"), [])

    def test_main_keeps_existing_keys(self):
        with tempfile.TemporaryDirectory() as d:
            graph = Path(d) / "graph.md"
            graph.write_text(SAMPLE, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = gaps.main(["--graph", str(graph), "--answers", str(Path(d) / "none"),
                                  "--inbox", str(Path(d) / "none")])
        res = json.loads(out.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(set(res), {"nodes", "weak_count", "weakly_connected", "answer_gaps",
                                    "research_pending"})
        self.assertEqual(res["answer_gaps"], [])
        self.assertEqual(res["research_pending"], [])


class TestSupersedes(unittest.TestCase):
    def write(self, d, name, text):
        (Path(d) / name).write_text(text, encoding="utf-8")

    def titles(self, d):
        return [(a["title"], a["gaps"]) for a in gaps.answer_gaps(d)]

    def test_superseded_answer_is_left_out(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "2026-10-01_tea.md", answer("Tea", "2026-10-01", 2))
            self.write(d, "2026-12-07_tea.md",
                       answer("Tea again", "2026-12-07", 1, "_outputs/answers/2026-10-01_tea.md"))
            self.assertEqual(self.titles(d), [("Tea again", 1)])

    def test_every_gap_closed_lists_neither(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "2026-10-01_tea.md", answer("Tea", "2026-10-01", 2))
            self.write(d, "2026-12-07_tea.md",
                       answer("Tea again", "2026-12-07", 0, "_outputs/answers/2026-10-01_tea.md"))
            self.assertEqual(self.titles(d), [])

    def test_chain_lists_only_the_newest(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "v1.md", answer("V1", "2026-10-01", 3))
            self.write(d, "v2.md", answer("V2", "2026-11-01", 2, "_outputs/answers/v1.md"))
            self.write(d, "v3.md", answer("V3", "2026-12-01", 1, "_outputs/answers/v2.md"))
            self.assertEqual(self.titles(d), [("V3", 1)])

    def test_deleting_the_superseding_answer_lists_the_old_one_again(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "old.md", answer("Old", "2026-10-01", 2))
            self.write(d, "new.md", answer("New", "2026-12-07", 1, "_outputs/answers/old.md"))
            (Path(d) / "new.md").unlink()
            self.assertEqual(self.titles(d), [("Old", 2)])

    def test_leading_content_resolves_the_same(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "old.md", answer("Old", "2026-10-01", 2))
            self.write(d, "new.md",
                       answer("New", "2026-12-07", 1, "content/_outputs/answers/old.md"))
            self.assertEqual(self.titles(d), [("New", 1)])

    def test_answer_without_gaps_field_still_supersedes(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "old.md", answer("Old", "2026-10-01", 2))
            self.write(d, "new.md", answer("New", "2026-12-07", None, "_outputs/answers/old.md"))
            self.assertEqual(self.titles(d), [])

    def test_an_answer_never_hides_itself(self):
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "self.md", answer("Self", "2026-12-07", 1, "_outputs/answers/self.md"))
            self.assertEqual(self.titles(d), [("Self", 1)])


class TestAnswersThatAreNotUtf8(unittest.TestCase):
    """Such an answer cannot be read. It is left out and named; the others are listed."""

    def listing(self, answers):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / "answers"
            folder.mkdir()
            for name, data in answers.items():
                (folder / name).write_bytes(data)
            (Path(d) / "graph.md").write_text(SAMPLE, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = gaps.main(["--graph", str(Path(d) / "graph.md"), "--answers", str(folder),
                                  "--inbox", str(Path(d) / "none")])
            self.assertEqual(code, 0)
            return json.loads(out.getvalue()), folder.as_posix()

    def test_left_out_and_named_with_the_line(self):
        text = answer("Herbata", "2026-10-01", 2) + "Za\u017c\u00f3\u0142\u0107\n"
        line = text.count("\n")
        res, folder = self.listing({
            "a.md": text.encode("cp1250"), "b.md": text.encode("utf-16"),
            "c.md": answer("Pricing", "2026-10-02", 1).encode("utf-8")})
        self.assertEqual([a["title"] for a in res["answer_gaps"]], ["Pricing"])
        self.assertEqual(res["unreadable"], [f"{folder}/a.md (line={line}, problem=not UTF-8)",
                                             f"{folder}/b.md (line=1, problem=not UTF-8)"])

    def test_it_supersedes_nothing(self):
        res, _ = self.listing({
            "old.md": answer("Old", "2026-10-01", 2).encode("utf-8"),
            "new.md": answer("New", "2026-12-07", 0, "_outputs/answers/old.md").encode("utf-16")})
        self.assertEqual([a["title"] for a in res["answer_gaps"]], ["Old"])

    def test_a_file_name_that_is_no_valid_text(self):
        """Linux gives a name in an old code page as half a character, which UTF-8 cannot hold."""
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "graph.md").write_text(SAMPLE, encoding="utf-8")
            try:
                (Path(d) / "Bad\udce9.md").write_bytes("x".encode("utf-16"))
            except OSError as error:
                self.skipTest(f"this system refuses the name: {error}")
            run = subprocess.run([sys.executable, gaps.__file__, "--graph", "graph.md",
                                  "--answers", ".", "--inbox", "none"], cwd=d, capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)["unreadable"],
                         ["./Bad\udce9.md (line=1, problem=not UTF-8)"])

    def test_no_key_when_every_answer_is_utf8(self):
        res, _ = self.listing({"c.md": answer("Pricing", "2026-10-02", 1).encode("utf-8")})
        self.assertNotIn("unreadable", res)


class TestResearchPending(unittest.TestCase):
    def test_lists_research_sources_with_their_answer(self):
        with tempfile.TemporaryDirectory() as d:
            inbox = Path(d)
            (inbox / "research-tea.md").write_text(
                research("2026-12-07", "_outputs/answers/2026-12-07_tea.md"), encoding="utf-8")
            (inbox / "talk.md").write_text("# A talk\nNo frontmatter.\n", encoding="utf-8")
            (inbox / "other.md").write_text(
                research("2026-12-06", "_outputs/answers/x.md", origin=None), encoding="utf-8")
            res = gaps.research_pending(d)
        self.assertEqual(len(res), 1)
        self.assertTrue(res[0]["path"].endswith("/research-tea.md"))
        self.assertEqual(res[0]["date"], "2026-12-07")
        self.assertEqual(res[0]["answer"], "_outputs/answers/2026-12-07_tea.md")
        self.assertEqual(res[0]["question"], "How long to steep green tea")

    def test_subfolders_and_newest_first(self):
        with tempfile.TemporaryDirectory() as d:
            sub = Path(d) / "batch"
            sub.mkdir()
            (Path(d) / "research-a.md").write_text(
                research("2026-12-01", "_outputs/answers/a.md"), encoding="utf-8")
            (sub / "research-b.md").write_text(
                research("2026-12-07", "_outputs/answers/b.md"), encoding="utf-8")
            res = gaps.research_pending(d)
        self.assertEqual([r["answer"] for r in res],
                         ["_outputs/answers/b.md", "_outputs/answers/a.md"])

    def test_missing_inbox(self):
        self.assertEqual(gaps.research_pending("definitely-not-a-folder"), [])


if __name__ == "__main__":
    unittest.main()
