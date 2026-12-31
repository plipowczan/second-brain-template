import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lint_scan  # noqa: E402

SCRIPT = Path(__file__).resolve().parent / "lint_scan.py"
OKF_EXPORT = SCRIPT.parents[2] / "brain-export" / "scripts" / "okf_export.py"


class TestSchemaFunctions(unittest.TestCase):
    def test_no_violation_when_complete(self):
        schema = {"knowledge-note": {"required": ["title", "date", "type", "tags", "summary"]}}
        fm = {"title": "X", "date": "2026-01-01", "type": "knowledge-note",
              "tags": '["a"]', "summary": "s"}
        self.assertEqual(lint_scan.schema_violations(fm, "knowledge-note", schema), [])

    def test_reports_missing(self):
        schema = {"tool": {"required": ["title", "summary"]}}
        self.assertEqual(lint_scan.schema_violations({"title": "X"}, "tool", schema), ["summary"])

    def test_unknown_type_no_violation(self):
        self.assertEqual(lint_scan.schema_violations({}, "mystery", {"tool": {"required": ["x"]}}), [])

    def test_load_schema_missing_file(self):
        self.assertEqual(lint_scan.load_schema("definitely-not-here.yml"), {})


class TestScanIntegration(unittest.TestCase):
    def test_scan_flags_schema_violation(self):
        schema = {"knowledge-note": {"required": ["title", "date", "type", "tags", "summary"]}}
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / "content" / "T"
            c.mkdir(parents=True)
            (c / "Bad.md").write_text(
                '---\ntitle: "Bad"\ndate: 2026-01-01\ntype: knowledge-note\n---\n# Bad\n'
                + ("x" * 300), encoding="utf-8")
            res = lint_scan.scan(str(Path(d) / "content"), schema)
            self.assertTrue(any("missing=" in s for s in res["issues"]["schema_violation"]))

    def test_scan_clean_when_complete(self):
        schema = {"knowledge-note": {"required": ["title", "date", "type", "tags", "summary"]}}
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / "content" / "T"
            c.mkdir(parents=True)
            (c / "Good.md").write_text(
                '---\ntitle: "Good"\ndate: 2026-01-01\ntype: knowledge-note\n'
                'tags: ["a"]\nsummary: "s"\n---\n# Good\n' + ("x " * 200), encoding="utf-8")
            res = lint_scan.scan(str(Path(d) / "content"), schema)
            self.assertEqual(res["issues"]["schema_violation"], [])
            self.assertEqual(res["issues"]["bad_type"], [])


class TestUnderscoreFiles(unittest.TestCase):
    def test_scan_skips_underscore_prefixed_files(self):
        with tempfile.TemporaryDirectory() as d:
            content = Path(d) / "content"
            (content / "T").mkdir(parents=True)
            (content / "_privacy.md").write_text("# Privacy rules\n", encoding="utf-8")
            (content / "T" / "_draft.md").write_text("# Draft\n", encoding="utf-8")
            (content / "T" / "Loose.md").write_text("# Loose\n", encoding="utf-8")
            res = lint_scan.scan(str(content))
            self.assertEqual(res["total"], 1)
            self.assertEqual(res["issues"]["missing_frontmatter"],
                             [str(content / "T" / "Loose.md").replace("\\", "/")])


class TestBlockStyleFrontmatter(unittest.TestCase):
    def test_parse_fm_collects_block_list(self):
        fm, _ = lint_scan.parse_fm(
            '---\ntitle: "X"\ntags:\n  - book\n  - learning\ntype: book-note\n---\nbody\n')
        self.assertEqual(fm["tags"], ["book", "learning"])
        self.assertEqual(fm["title"], '"X"')

    def test_scan_does_not_flag_block_style_tags(self):
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / "content" / "T"
            c.mkdir(parents=True)
            (c / "Block.md").write_text(
                '---\ntitle: "Block"\ndate: 2026-01-01\ntype: book-note\n'
                'tags:\n  - book\n  - learning\nsummary: "s"\n---\n# Block\n' + ("x " * 200),
                encoding="utf-8")
            res = lint_scan.scan(str(Path(d) / "content"))
            self.assertEqual(res["issues"]["missing_tags"], [])

    def test_parse_fm_collects_indentless_block_list(self):
        # Valid YAML, and what PyYAML's default dump writes (build_indexes.py reads it).
        fm, _ = lint_scan.parse_fm(
            '---\ntitle: "X"\ntags:\n- book\n- learning\ntype: book-note\n---\nbody\n')
        self.assertEqual(fm["tags"], ["book", "learning"])
        self.assertEqual(fm["type"], "book-note")

    def test_indentless_item_after_a_scalar_value_is_not_joined_to_it(self):
        fm, _ = lint_scan.parse_fm('---\ntitle: "X"\n- stray\ntype: book-note\n---\n')
        self.assertEqual(fm["title"], '"X"')
        self.assertEqual(fm["type"], "book-note")

    def test_blank_and_comment_lines_do_not_end_a_block_list(self):
        fm, _ = lint_scan.parse_fm(
            '---\ntags:\n  - book\n\n  # older tag\n  - learning\ntype: book-note\n---\n')
        self.assertEqual(fm["tags"], ["book", "learning"])
        self.assertEqual(fm["type"], "book-note")
        fm, _ = lint_scan.parse_fm('---\ntags:  # below\n\n- book\n---\n')
        self.assertEqual(fm["tags"], ["book"])

    def test_blank_line_after_a_scalar_still_ends_the_key(self):
        fm, _ = lint_scan.parse_fm('---\ntitle: "X"\n\n  - stray\ntype: book-note\n---\n')
        self.assertEqual(fm["title"], '"X"')
        self.assertEqual(fm["type"], "book-note")

    def test_multiline_flow_list_is_joined(self):
        fm, _ = lint_scan.parse_fm(
            '---\ntags: [\n  book,  # first\n\n  learning\n]\ntype: book-note\n---\n')
        self.assertEqual(fm["tags"], "[ book, learning ]")
        self.assertEqual(fm["type"], "book-note")

    def test_unclosed_bracket_does_not_swallow_later_keys(self):
        fm, _ = lint_scan.parse_fm(
            '---\ntitle: [WIP Note\ndate: 2026-01-01\ntype: book-note\n---\n')
        self.assertEqual(fm["title"], "[WIP Note")
        self.assertEqual(fm["date"], "2026-01-01")
        self.assertEqual(fm["type"], "book-note")

    def test_scan_does_not_flag_indentless_tags(self):
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / "content" / "T"
            c.mkdir(parents=True)
            (c / "Block.md").write_text(
                '---\ntitle: "Block"\ndate: 2026-01-01\ntype: book-note\n'
                'tags:\n- book\n- learning\nsummary: "s"\n---\n# Block\n' + ("x " * 200),
                encoding="utf-8")
            res = lint_scan.scan(str(Path(d) / "content"))
            self.assertEqual(res["issues"]["missing_tags"], [])


def note(fm_lines, body="x " * 150):
    return "---\n" + "\n".join(fm_lines) + "\n---\n# N\n" + body


# Today's date, so the note never turns stale and the no-findings test keeps holding.
VALID_FM = ['title: "N"', f"date: {lint_scan.TODAY.isoformat()}", "type: knowledge-note",
            'tags: ["a"]', 'summary: "s"']


class TestSourceValues(unittest.TestCase):
    def values(self, text):
        fm, _ = lint_scan.parse_fm(text)
        return lint_scan.source_values(fm)

    def test_scalar(self):
        self.assertEqual(self.values('---\nsource: "_raw/inbox/a.md"\n---\n'),
                         ["_raw/inbox/a.md"])

    def test_block_list(self):
        self.assertEqual(
            self.values('---\nsources:\n  - "_raw/processed/a.md"\n  - https://x.io/p\n---\n'),
            ["_raw/processed/a.md", "https://x.io/p"])

    def test_indentless_block_list(self):
        self.assertEqual(
            self.values('---\nsources:\n- "_raw/processed/a.md"\n- https://x.io/p\n---\n'),
            ["_raw/processed/a.md", "https://x.io/p"])
        self.assertEqual(
            self.values('---\nsources:  # list\n- _raw/a.md  # first\n- _raw/b.md\n---\n'),
            ["_raw/a.md", "_raw/b.md"])

    def test_multiline_flow_list(self):
        self.assertEqual(
            self.values('---\nsources: [  # two\n  "_raw/processed/a.md",\n\n'
                        '  # the post\n  https://x.io/p#frag,\n]\ntype: tool\n---\n'),
            ["_raw/processed/a.md", "https://x.io/p#frag"])
        self.assertEqual(
            self.values("---\nsources: [\n  'Call, [draft]',\n  _raw/a.md]\n---\n"),
            ["Call, [draft]", "_raw/a.md"])

    def test_block_list_with_blank_and_comment_lines(self):
        self.assertEqual(
            self.values('---\nsources:\n  - _raw/a.md\n\n  # later\n  - "_raw/b.md"\n---\n'),
            ["_raw/a.md", "_raw/b.md"])

    def test_flow_list_with_comma_inside_quotes(self):
        self.assertEqual(
            self.values("---\nsources: [\"_raw/processed/a.md\", 'Call, with vendor']\n---\n"),
            ["_raw/processed/a.md", "Call, with vendor"])

    def test_both_fields(self):
        self.assertEqual(
            self.values("---\nsource: _raw/a.md\nsources: [_raw/b.md]\n---\n"),
            ["_raw/a.md", "_raw/b.md"])

    def test_trailing_comments_are_removed(self):
        # The AGENTS.template.md frontmatter example writes a commented flow list.
        self.assertEqual(
            self.values('---\nsources: ["_raw/processed/a.md"]  # or source: "<one>"\n---\n'),
            ["_raw/processed/a.md"])
        self.assertEqual(self.values('---\nsource: "_raw/inbox/a.md" # moved\n---\n'),
                         ["_raw/inbox/a.md"])
        self.assertEqual(self.values("---\nsource: _raw/inbox/a.md # moved\n---\n"),
                         ["_raw/inbox/a.md"])
        self.assertEqual(
            self.values('---\nsources:  # list\n  - "_raw/a.md"  # first\n  - _raw/b.md\n---\n'),
            ["_raw/a.md", "_raw/b.md"])
        self.assertEqual(self.values("---\nsource: # none yet\n---\n"), [])

    def test_hash_that_is_not_a_comment_is_kept(self):
        self.assertEqual(
            self.values("---\nsources: [\"_raw/a #1.md\", https://x.io/p#frag, 'Q&A #2']\n---\n"),
            ["_raw/a #1.md", "https://x.io/p#frag", "Q&A #2"])

    def test_apostrophe_inside_plain_scalar(self):
        self.assertEqual(
            self.values("---\nsources: [Bob's call, _raw/a.md]  # two\n---\n"),
            ["Bob's call", "_raw/a.md"])
        self.assertEqual(self.values("---\nsource: 'Bob''s call'\n---\n"), ["Bob's call"])


class TestMissingSourceFile(unittest.TestCase):
    def scan(self, fm_extra, processed=(), existing=()):
        with tempfile.TemporaryDirectory() as d:
            content = Path(d) / "content"
            (content / "T").mkdir(parents=True)
            (content / "_raw" / "processed").mkdir(parents=True)
            (content / "_raw" / "inbox").mkdir(parents=True)
            for name in processed:
                (content / "_raw" / "processed" / name).write_text("src", encoding="utf-8")
            for rel in existing:
                (content / rel).write_text("src", encoding="utf-8")
            (content / "T" / "N.md").write_text(note(VALID_FM + fm_extra), encoding="utf-8")
            return lint_scan.scan(str(content))

    def test_one_archived_copy_gives_fix(self):
        res = self.scan(['source: "_raw/inbox/talk.md"'], processed=["2026-07-02_talk.md"])
        self.assertEqual(len(res["issues"]["missing_source_file"]), 1)
        self.assertIn("source=_raw/inbox/talk.md, fix=_raw/processed/2026-07-02_talk.md",
                      res["issues"]["missing_source_file"][0])

    def test_two_archived_copies_give_candidates_only(self):
        res = self.scan(['source: "_raw/inbox/talk.md"'],
                        processed=["2026-07-02_talk.md", "2026-08-10_talk.md"])
        [finding] = res["issues"]["missing_source_file"]
        self.assertIn("candidates=_raw/processed/2026-07-02_talk.md|"
                      "_raw/processed/2026-08-10_talk.md", finding)
        self.assertNotIn("fix=", finding)

    def test_collision_suffixed_archive_is_a_candidate(self):
        # Ingest archives a second talk.md of the same day as 2026-10-20_talk-2.md.
        res = self.scan(['source: "_raw/inbox/talk.md"'],
                        processed=["2026-10-20_talk.md", "2026-10-20_talk-2.md",
                                   "2026-10-20_talk-final.md", "2026-10-20_talk-2.txt"])
        [finding] = res["issues"]["missing_source_file"]
        self.assertIn("candidates=_raw/processed/2026-10-20_talk-2.md|"
                      "_raw/processed/2026-10-20_talk.md", finding)
        self.assertNotIn("fix=", finding)
        self.assertNotIn("talk-final", finding)
        self.assertNotIn("talk-2.txt", finding)

    def test_no_copy_plain_finding(self):
        res = self.scan(['source: "_raw/inbox/talk.md"'], processed=["2026-07-02_other.md"])
        [finding] = res["issues"]["missing_source_file"]
        self.assertTrue(finding.endswith("(source=_raw/inbox/talk.md)"))

    def test_existing_path_no_finding(self):
        res = self.scan(['source: "_raw/processed/2026-07-02_talk.md"'],
                        processed=["2026-07-02_talk.md"])
        self.assertEqual(res["issues"]["missing_source_file"], [])

    def test_content_prefix_resolved_and_kept_in_fix(self):
        res = self.scan(['sources: ["content/_raw/inbox/talk.md"]'],
                        processed=["2026-07-02_talk.md"])
        [finding] = res["issues"]["missing_source_file"]
        self.assertIn("fix=content/_raw/processed/2026-07-02_talk.md", finding)
        res = self.scan(['source: "content/_raw/processed/2026-07-02_talk.md"'],
                        processed=["2026-07-02_talk.md"])
        self.assertEqual(res["issues"]["missing_source_file"], [])

    def test_missing_youtube_archive_plain_finding(self):
        res = self.scan(['source: "_raw/processed/2026-05-22_yt-abc_talk.md"'])
        [finding] = res["issues"]["missing_source_file"]
        self.assertTrue(finding.endswith("(source=_raw/processed/2026-05-22_yt-abc_talk.md)"))

    def test_urls_wikilinks_and_text_are_skipped(self):
        res = self.scan(['sources:', '  - "https://example.com/post"', '  - "[[Other Note]]"',
                         '  - "Call with the vendor"'])
        self.assertEqual(res["issues"]["missing_source_file"], [])

    def test_commented_source_fields_are_checked(self):
        res = self.scan(['sources: ["_raw/processed/missing.md"]  # source archive',
                         'source: "_raw/inbox/talk.md" # moved'],
                        processed=["2026-07-02_talk.md"])
        details = [f.split(" (", 1)[1] for f in res["issues"]["missing_source_file"]]
        self.assertEqual(sorted(details), [
            "source=_raw/inbox/talk.md, fix=_raw/processed/2026-07-02_talk.md)",
            "source=_raw/processed/missing.md)"])

    def test_indentless_source_list_is_checked(self):
        res = self.scan(['sources:', '- _raw/processed/missing.md', '- "_raw/inbox/talk.md"'],
                        processed=["2026-07-02_talk.md"])
        details = [f.split(" (", 1)[1] for f in res["issues"]["missing_source_file"]]
        self.assertEqual(sorted(details), [
            "source=_raw/inbox/talk.md, fix=_raw/processed/2026-07-02_talk.md)",
            "source=_raw/processed/missing.md)"])

    def test_multiline_and_interrupted_source_lists_are_checked(self):
        res = self.scan(['sources: [', '  "_raw/processed/missing.md",', '  "_raw/inbox/talk.md"',
                         ']', 'source:', '  - _raw/processed/ok.md', '', '  # second',
                         '  - _raw/processed/gone.md'],
                        processed=["2026-07-02_talk.md", "ok.md"])
        details = [f.split(" (", 1)[1] for f in res["issues"]["missing_source_file"]]
        self.assertEqual(sorted(details), [
            "source=_raw/inbox/talk.md, fix=_raw/processed/2026-07-02_talk.md)",
            "source=_raw/processed/gone.md)",
            "source=_raw/processed/missing.md)"])

    def test_one_finding_per_missing_path(self):
        res = self.scan(['sources: ["_raw/inbox/a.md", "_raw/inbox/b.md", "_raw/inbox/ok.md"]'],
                        existing=["_raw/inbox/ok.md"])
        self.assertEqual(len(res["issues"]["missing_source_file"]), 2)


class TestContradiction(unittest.TestCase):
    def scan(self, body):
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / "content" / "T"
            c.mkdir(parents=True)
            (c / "N.md").write_text(note(VALID_FM, body + "x " * 150), encoding="utf-8")
            return lint_scan.scan(str(Path(d) / "content"))

    def test_two_markers(self):
        res = self.scan("> [!contradiction] Price\n> Earlier: 10\n> New: 20\n\n"
                        "> [!contradiction]\n> Earlier: a\n> New: b\n")
        [finding] = res["issues"]["contradiction"]
        self.assertTrue(finding.endswith("(2 markers)"))

    def test_case_insensitive(self):
        res = self.scan("> [!CONTRADICTION] Date\n> Earlier: 2025\n> New: 2026\n")
        [finding] = res["issues"]["contradiction"]
        self.assertTrue(finding.endswith("(1 marker)"))

    def test_marker_in_code_block_ignored(self):
        res = self.scan("Format:\n\n```markdown\n> [!contradiction] Title\n> Earlier: a\n```\n")
        self.assertEqual(res["issues"]["contradiction"], [])

    def test_note_without_marker(self):
        res = self.scan("> [!note] Just a note\n")
        self.assertEqual(res["issues"]["contradiction"], [])

    def test_longer_fence_holds_shorter_fence_examples(self):
        # A ```` block showing ``` Markdown: the inner ``` lines do not close it, and a
        # real marker after the block is still counted.
        res = self.scan("````markdown\n```\n> [!contradiction] Example\n> Earlier: a\n```\n"
                        "> [!contradiction] Another example\n````\n\n"
                        "> [!contradiction] Real\n> Earlier: a\n> New: b\n")
        [finding] = res["issues"]["contradiction"]
        self.assertTrue(finding.endswith("(1 marker)"))

    def test_fence_closes_only_on_same_char_without_info(self):
        res = self.scan("```markdown\n~~~\n```python\n> [!contradiction] Example\n```\n")
        self.assertEqual(res["issues"]["contradiction"], [])


class TestWarningsAndCompatibility(unittest.TestCase):
    def test_output_keys_and_warnings(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "content").mkdir()
            res = lint_scan.scan(str(Path(d) / "content"))
        # Every key and class of 0.2.1 is still there; add-type-homes added the `types`
        # field and the outside_type_folder warning class, add-okf-lint-checks the
        # `not_checked` field.
        self.assertEqual(set(res), {"total", "issues", "counts", "warnings", "types",
                                    "not_checked"})
        self.assertEqual(res["warnings"],
                         ["missing_source_file", "contradiction", "outside_type_folder"])
        for key in ("missing_frontmatter", "missing_title", "missing_date", "missing_tags",
                    "missing_type", "missing_summary", "bad_type", "stub", "todo", "stale",
                    "title_filename_mismatch", "schema_violation"):
            self.assertIn(key, res["issues"])
            self.assertIn(key, res["counts"])

    def test_note_valid_under_0_2_1_has_no_findings(self):
        schema = {"knowledge-note": {"required": ["title", "date", "type", "tags", "summary"]}}
        with tempfile.TemporaryDirectory() as d:
            content = Path(d) / "content"
            (content / "T").mkdir(parents=True)
            (content / "_raw" / "processed").mkdir(parents=True)
            (content / "_raw" / "processed" / "2026-01-01_src.md").write_text(
                "src", encoding="utf-8")
            (content / "T" / "N.md").write_text(
                note(VALID_FM + ['source: "_raw/processed/2026-01-01_src.md"']),
                encoding="utf-8")
            res = lint_scan.scan(str(content), schema)
        self.assertEqual({k: v for k, v in res["counts"].items() if v}, {})


class TestOnboardingTypes(unittest.TestCase):
    """Bug 11: the note types chosen at onboarding (`NOTE_TYPES` of .kb-onboard.json)
    are valid without being written into schema.yml."""

    SCHEMA = {"knowledge-note": {"required": ["title", "date", "type", "tags", "summary"]}}

    def onboard(self, d, data):
        path = Path(d) / ".kb-onboard.json"
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return str(path)

    def scan_types(self, types, schema=None, extra=None):
        with tempfile.TemporaryDirectory() as d:
            content = Path(d) / "content"
            (content / "T").mkdir(parents=True)
            for i, t in enumerate(types):
                # Only title and type: a type with required fields would be violated.
                (content / "T" / f"N{i}.md").write_text(
                    note(['title: "N%d"' % i, f"type: {t}"]), encoding="utf-8")
            return lint_scan.scan(str(content), schema, extra)

    def test_load_reads_the_pipe_separated_list(self):
        with tempfile.TemporaryDirectory() as d:
            path = self.onboard(d, {"KB_NAME": "x",
                                    "NOTE_TYPES": "basic-note | knowledge-note |recipe-note"})
            self.assertEqual(lint_scan.load_onboard_types(path),
                             {"basic-note", "knowledge-note", "recipe-note"})

    def test_load_reads_a_list_and_a_bom(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / ".kb-onboard.json"
            path.write_bytes(b"\xef\xbb\xbf" + json.dumps(
                {"NOTE_TYPES": ["recipe-note", " ", 3]}).encode("utf-8"))
            self.assertEqual(lint_scan.load_onboard_types(str(path)), {"recipe-note"})

    def test_load_missing_or_broken_file_gives_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(lint_scan.load_onboard_types(str(Path(d) / "absent.json")), set())
            for data in ('{"NOTE_TYPES": "recipe-note"', '["recipe-note"]', '"recipe-note"',
                         {"NOTE_TYPES": 3}, {"NOTE_TYPES": None}, {"KB_NAME": "x"},
                         {"NOTE_TYPES": {"recipe-note": 1}}):
                self.assertEqual(lint_scan.load_onboard_types(self.onboard(d, data)), set(),
                                 data)
            path = Path(d) / ".kb-onboard.json"
            path.write_bytes(b'{"NOTE_TYPES": "caf\xe9"}')   # not UTF-8
            self.assertEqual(lint_scan.load_onboard_types(str(path)), set())
            self.assertEqual(lint_scan.load_onboard_types(d), set())   # a folder

    def test_own_type_accepted_without_required_fields(self):
        res = self.scan_types(["recipe-note"], self.SCHEMA, {"recipe-note"})
        self.assertEqual(res["issues"]["bad_type"], [])
        self.assertEqual(res["issues"]["schema_violation"], [])

    def test_type_in_neither_file_is_bad_type(self):
        res = self.scan_types(["mystery-note"], self.SCHEMA, {"recipe-note"})
        self.assertEqual(len(res["issues"]["bad_type"]), 1)
        self.assertIn("type=mystery-note", res["issues"]["bad_type"][0])

    def test_schema_still_enforces_a_type_in_both(self):
        res = self.scan_types(["knowledge-note"], self.SCHEMA, {"knowledge-note"})
        self.assertEqual(res["issues"]["bad_type"], [])
        self.assertEqual(len(res["issues"]["schema_violation"]), 1)

    def test_without_schema_the_default_types_and_onboarding_types(self):
        res = self.scan_types(["recipe-note", "book-note", "mystery-note"], None,
                              {"recipe-note"})
        self.assertEqual(len(res["issues"]["bad_type"]), 1)
        self.assertIn("type=mystery-note", res["issues"]["bad_type"][0])

    def test_without_onboarding_types_nothing_changes(self):
        res = self.scan_types(["recipe-note"], self.SCHEMA)
        self.assertEqual(len(res["issues"]["bad_type"]), 1)

    def run_script(self, onboard):
        with tempfile.TemporaryDirectory() as d:
            content = Path(d) / "content" / "T"
            content.mkdir(parents=True)
            (content / "N.md").write_text(note(['title: "N"', "type: recipe-note"]),
                                          encoding="utf-8")
            if onboard is not None:
                self.onboard(d, onboard)
            r = subprocess.run([sys.executable, str(SCRIPT)], cwd=d, capture_output=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(r.stdout.decode("utf-8"))

    def test_script_reads_the_values_file(self):
        self.assertEqual(self.run_script({"NOTE_TYPES": "basic-note | recipe-note"})
                         ["counts"]["bad_type"], 0)
        self.assertEqual(self.run_script(None)["counts"]["bad_type"], 1)
        self.assertEqual(self.run_script("{not json")["counts"]["bad_type"], 1)


class TestTypeHomes(unittest.TestCase):
    """add-type-homes: with a declaration (schema.yml, format 2) a note outside its
    type's folders is a warning, and an unknown type names the closest declared one."""

    DECL = """format: 2
types:
  tool:
    required: [title]
    templates:
      tool.md: TOOLS
  knowledge-note:
    required: [title]
    folders: [KNOWLEDGE]
  recipe-note:
    required: [title]
    folders: [RECIPES]
  compiled-note:
    required: [title]
"""

    def run_lint(self, notes, schema=DECL):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "content" / "templates").mkdir(parents=True)
            (Path(d) / "content" / "templates" / "tool.md").write_text(
                "---\ntype: tool\n---\n", encoding="utf-8")
            if schema is not None:
                (Path(d) / "schema.yml").write_text(schema, encoding="utf-8")
            for path, ntype in notes.items():
                target = Path(d) / "content" / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(note([f'title: "{target.stem}"', f"type: {ntype}"]),
                                  encoding="utf-8")
            r = subprocess.run([sys.executable, str(SCRIPT)], cwd=d, capture_output=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(r.stdout.decode("utf-8"))

    def test_note_in_another_folder(self):
        res = self.run_lint({"AI/BOOKS/Some Tool.md": "tool", "AI/TOOLS/cli/Ok.md": "tool"})
        self.assertEqual(res["issues"]["outside_type_folder"],
                         ["content/AI/BOOKS/Some Tool.md (type=tool, folder=BOOKS, accepted=TOOLS)"])
        self.assertIn("outside_type_folder", res["warnings"])
        self.assertEqual(res["types"], {"source": "declaration", "problems": []})

    def test_note_in_the_topic_folder_when_it_is_not_accepted(self):
        res = self.run_lint({"AI/Root Tool.md": "tool"})
        self.assertEqual(len(res["issues"]["outside_type_folder"]), 1)
        self.assertIn("folder=.,", res["issues"]["outside_type_folder"][0])

    def test_never_checked(self):
        res = self.run_lint({"AI/X/C.md": "compiled-note",     # a type without folders
                             "AI/X/U.md": "zzz",               # an unknown type
                             "Loose.md": "tool"})              # directly under content/
        self.assertEqual(res["issues"]["outside_type_folder"], [])

    def test_fallback_checks_no_place_and_names_no_closest(self):
        res = self.run_lint({"AI/BOOKS/T.md": "tool", "AI/R.md": "recipe-notes"},
                            schema="types:\n  tool:\n    required: [title]\n")
        self.assertEqual(res["issues"]["outside_type_folder"], [])
        self.assertEqual(res["issues"]["bad_type"], [
            res["issues"]["bad_type"][0].split(" (")[0] + " (type=recipe-notes)"])
        self.assertEqual(res["types"]["source"], "schema-format-1")

    def test_closest_type(self):
        res = self.run_lint({"AI/R.md": "recipe-notes", "AI/RECIPES/Z.md": "zzz",
                             "AI/Q.md": "zzz"})
        found = sorted(res["issues"]["bad_type"])
        self.assertEqual(found, [
            "content/AI/Q.md (type=zzz)",
            "content/AI/R.md (type=recipe-notes, closest=recipe-note)",
            "content/AI/RECIPES/Z.md (type=zzz, closest=recipe-note)"])

    def test_problems_are_reported(self):
        res = self.run_lint({}, schema=self.DECL.replace("tool.md", "missing.md"))
        self.assertTrue(any("missing.md" in p for p in res["types"]["problems"]))

    def test_hook_classes_unchanged_by_placement(self):
        res = self.run_lint({"AI/BOOKS/T.md": "tool"})
        self.assertEqual(res["counts"]["missing_frontmatter"] + res["counts"]["schema_violation"], 0)


class TestOkfDefects(unittest.TestCase):
    """add-okf-lint-checks: frontmatter YAML cannot read, a key written twice, and a note
    under a name OKF reserves (index.md, log.md)."""

    BODY = "\n# N\n" + "x " * 200 + "\n"
    LOG = ("# Directory update log\n\n## 2026-05-22\n* **Update**: added [A](a.md).\n\n"
           "## 2026-05-15\n* **Creation**: the folder.\n")
    INDEX = "# Notes\n\nWhat is here.\n\n* [A](a.md) - the first note\n- [B](sub/b.md)\n"

    def scan(self, files):
        with tempfile.TemporaryDirectory() as d:
            for path, text in files.items():
                target = Path(d) / "content" / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
            return lint_scan.scan(str(Path(d) / "content"))

    def header(self, *lines):
        """The issues of a note whose frontmatter is these lines (the first is line 2)."""
        res = self.scan({"T/N.md": "---\n" + "\n".join(lines) + "\n---\n" + self.BODY})
        return {k: [f.split("content/", 1)[1] for f in v] for k, v in res["issues"].items()}

    def reserved(self, path, text):
        return self.scan({path: text})["issues"]["reserved_name"]

    # --- frontmatter that YAML cannot read

    def test_unquoted_colon_is_named_with_its_line(self):
        found = self.header('title: "N"', "summary: Talk: part two", "type: tool")
        self.assertEqual(found["invalid_yaml"], [
            "T/N.md (line=3, problem=mapping values are not allowed here)"])
        self.assertEqual(found["missing_type"], [])      # the other checks still run

    def test_other_headers_yaml_cannot_read(self):
        for line in ('title: "N', "related: [[A]], [[B]]", "date: {{date: YYYY-MM-DD}}",
                     "date: 2026-02-30", "title: a\x07b"):
            with self.subTest(line):
                [finding] = self.header("type: tool", line)["invalid_yaml"]
                self.assertIn("problem=", finding)
                self.assertNotIn("\n", finding)

    def test_value_that_does_not_fit_its_tag(self):
        # PyYAML raises KeyError, AttributeError, IndexError or ValueError for these
        for line in ("enabled: !!bool maybe", "date: !!timestamp soon", "n: !!int ''", "n: !!int x",
                     "!!seq foo: bar", "!!map foo: bar", "a: " + "[" * 2000 + "]" * 2000):
            with self.subTest(line):
                [finding] = self.header("type: tool", line)["invalid_yaml"]
                self.assertIn("problem=", finding)

    def test_quoted_key_is_the_key(self):
        for line in ('"type": tool', "'type': tool"):
            with self.subTest(line):
                found = self.header('"tags": [', "  a]", line)
                self.assertEqual((found["missing_type"], found["invalid_yaml"]), ([], []))

    def test_a_list_where_a_single_value_belongs_does_not_end_the_scan(self):
        for key in ("type", '"type"', "title", "date", "agent-reviewed"):
            with self.subTest(key):
                found = self.header("tags: [a]", f"{key}:", "  - tool")
                self.assertEqual(found["invalid_yaml"], [])
                self.assertEqual(bool(found["bad_type"]), "type" in key)

    def test_header_written_as_one_flow_mapping_has_its_keys(self):
        found = self.header('{type: tool, title: N, date: 2026-01-02, tags: [a], summary: "s"}')
        for key in ("missing_type", "missing_title", "missing_date", "missing_tags",
                    "missing_summary", "bad_type", "schema_violation"):
            self.assertEqual(found[key], [], key)

    def test_impossible_review_date_does_not_end_the_scan(self):
        for key in ("agent-reviewed", '"agent-reviewed"'):
            with self.subTest(key):
                found = self.header("type: tool", "date: 2020-01-01", f"{key}: 2026-02-30")
                self.assertEqual(len(found["invalid_yaml"]), 1)
                self.assertEqual(len(found["stale"]), 1)

    def test_type_is_what_a_loaded_header_holds(self):
        for line in ("type: # TODO", 'type: ""', "type: ~"):
            with self.subTest(line):
                found = self.header(line)
                self.assertEqual((len(found["missing_type"]), found["bad_type"]), (1, []))
        found = self.header('type: "tool"  # a tool')
        self.assertEqual((found["missing_type"], found["bad_type"]), ([], []))

    def test_value_on_the_next_line_is_the_value(self):
        self.assertEqual(self.header("type:", "  tool")["missing_type"], [])

    def test_values_too_big_to_write_out_are_not_written_out(self):
        # Keys parse_fm does not read (a space in the name), so the loaded value is used.
        fm = {}
        lint_scan.complete_fm(fm, "---\na 0: &a0 [x]\n" + "".join(
            f"a {n}: &a{n} [*a{n - 1}, *a{n - 1}]\n" for n in range(1, 11))
            + "big: 0x" + "f" * 9000 + "\nlist: [0x" + "f" * 9000 + ", 2]\n---\n")
        self.assertEqual(fm["a 0"], ["x"])
        self.assertEqual(fm["a 10"], ["[...]", "[...]"])
        self.assertEqual((fm["big"], fm["list"]), ("[...]", ["[...]", "2"]))

    def test_header_that_is_not_a_mapping(self):
        for line in ("- title", "just text"):
            with self.subTest(line):
                [finding] = self.header(line)["invalid_yaml"]
                self.assertIn("not a list of `key: value` lines", finding)

    def test_headers_yaml_can_read(self):
        for line in ('title: "Talk: part two"', "url: https://x.io/a#b", "related: [[A]]",
                     "title: Bob's call", 'date: "2026-02-28"', "tags:\n- a\n- b", ""):
            with self.subTest(line):
                found = self.header("type: tool", line)
                self.assertEqual((found["invalid_yaml"], found["duplicate_key"]), ([], []))

    def test_empty_header_is_left_to_the_missing_classes(self):
        res = self.scan({"T/N.md": "---\n---\n" + self.BODY})
        self.assertEqual(res["counts"]["invalid_yaml"], 0)
        self.assertEqual(res["counts"]["missing_type"], 1)

    # --- a key written twice

    def test_repeated_key_is_named_with_its_lines(self):
        found = self.header('title: "N"', "type: tool", "tags: [a]", "type: basic-note")
        self.assertEqual(found["duplicate_key"], ["T/N.md (key=type, lines=3|5)"])
        self.assertEqual(found["invalid_yaml"], [])

    def test_repeated_key_below_the_top_level(self):
        found = self.header("type: tool", "sources:", "  - title: a", "    title: b")
        self.assertEqual(found["duplicate_key"], ["T/N.md (key=title, lines=4|5)"])

    def test_repeated_key_in_two_spellings(self):
        found = self.header("type: tool", "sources:", "  yes: a", "  true: b")
        self.assertEqual(found["duplicate_key"], ["T/N.md (key=yes|true, lines=4|5)"])

    def test_repeated_key_next_to_a_value_yaml_cannot_load(self):
        found = self.header("type: tool", "on: !!bool maybe", "type: basic-note")
        self.assertEqual(found["duplicate_key"], ["T/N.md (key=type, lines=2|4)"])
        self.assertEqual(len(found["invalid_yaml"]), 1)

    def test_repeated_key_written_as_an_alias(self):
        found = self.header("&k type: tool", "title: a", "*k : basic-note")
        self.assertEqual(found["duplicate_key"], ["T/N.md (key=type, lines=2|4)"])

    def test_keys_that_only_look_alike_are_fine(self):
        found = self.header("type: tool", "sources:", '  "1": a', "  1: b", "  True story: c")
        self.assertEqual(found["duplicate_key"], [])

    def test_merge_and_value_keys_do_not_stop_the_scan(self):
        found = self.header("type: tool", "a: &x {k: 1}", "b:", "  <<: *x", "  =: 2")
        self.assertEqual((found["invalid_yaml"], found["duplicate_key"]), ([], []))

    def test_same_key_in_two_mappings_is_fine(self):
        found = self.header("type: tool", "title: c", "sources:", "  - title: a", "  - title: b")
        self.assertEqual(found["duplicate_key"], [])

    def test_header_that_refers_to_itself_does_not_hang(self):
        found = self.header("type: tool", "a: &x [*x]")
        self.assertEqual(found["duplicate_key"], [])

    # --- reserved names

    def test_note_under_a_reserved_name(self):
        for name in ("index.md", "log.md"):
            with self.subTest(name):
                res = self.scan({f"T/{name}": note(VALID_FM)})
                [finding] = res["issues"]["reserved_name"]
                self.assertTrue(finding.endswith(f"T/{name} (layout=has frontmatter)"), finding)
                self.assertEqual(res["counts"]["title_filename_mismatch"], 1)  # still a note

    def test_reserved_files_with_the_layout_are_not_notes(self):
        res = self.scan({"T/log.md": self.LOG, "log.md": self.LOG, "T/index.md": self.INDEX,
                         "index.md": '---\nokf_version: "0.3"\n---\n' + self.INDEX})
        self.assertEqual({k: v for k, v in res["counts"].items() if v}, {})

    def test_root_index_frontmatter_is_still_read(self):
        res = self.scan({"index.md": "---\ntitle: a: b\n---\n" + self.INDEX})
        self.assertEqual({k: v for k, v in res["counts"].items() if v}, {"invalid_yaml": 1})

    def test_breaches_of_the_index_layout(self):
        for text in ("# Notes\n\nOnly prose.\n", "* [A](a.md)\n", "# Notes\n\n* [[A]]\n",
                     "# Notes\n\n```\n* [A](a.md)\n```\n"):
            with self.subTest(text):
                [finding] = self.reserved("T/index.md", text)
                self.assertIn("no list of [title](path) links under a heading", finding)

    def test_breaches_of_the_log_layout(self):
        cases = {"# Log\n\nProse.\n": "no `## YYYY-MM-DD` heading",
                 "# 2026-05-22\n* a\n": "no `## YYYY-MM-DD` heading",
                 "## 2026-05-22\n\nProse.\n": "no list entry under a date",
                 "## 2026-05-22\n\n# Shopping\n- Milk\n": "no list entry under a date",
                 "## 22 May 2026\n* a\n": "heading is not a YYYY-MM-DD date",
                 "## 2026-02-30\n* a\n": "heading is not a YYYY-MM-DD date",
                 "## 2026-05-15\n* a\n\n## 2026-05-22\n* b\n": "newest date is not first"}
        for text, reason in cases.items():
            with self.subTest(text):
                [finding] = self.reserved("T/log.md", text)
                self.assertIn(f"layout={reason}", finding)

    def test_other_names_are_not_reserved(self):
        res = self.scan({"T/Blog.md": note(VALID_FM), "T/_index.md": "x", "T/log/A.md": "x"})
        self.assertEqual(res["counts"]["reserved_name"], 0)

    def test_operation_log_of_the_template_gives_no_finding(self):
        oplog = SCRIPT.parents[2] / "brain-reindex" / "scripts" / "oplog.py"
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "content").mkdir()
            r = subprocess.run([sys.executable, str(oplog), "append", "--op", "ingest",
                                "--count", "created=1"], cwd=d, capture_output=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue((Path(d) / "content" / "_outputs" / "log.md").is_file())
            res = lint_scan.scan(str(Path(d) / "content"))
        self.assertEqual({k: v for k, v in res["counts"].items() if v}, {})

    # --- a check that did not run

    def test_not_checked_names_the_yaml_classes_without_pyyaml(self):
        text = "---\ntype: tool\ntype: tool\nsummary: a: b\n---\n" + self.BODY
        self.assertEqual(self.scan({"T/N.md": text})["not_checked"], [])
        with mock.patch.dict(sys.modules, {"yaml": None}):   # import yaml fails
            res = self.scan({"T/N.md": text, "T/log.md": note(VALID_FM)})
        self.assertEqual(res["not_checked"],
                         ["invalid_yaml", "duplicate_key", "frontmatter_end", "alias_loop"])
        self.assertEqual((res["counts"]["invalid_yaml"], res["counts"]["duplicate_key"]), (0, 0))
        self.assertEqual(res["counts"]["reserved_name"], 1)

    def test_new_classes_are_issues(self):
        res = self.scan({})
        for key in ("invalid_yaml", "duplicate_key", "reserved_name"):
            self.assertIn(key, res["issues"])
            self.assertNotIn(key, res["warnings"])


def load_okf_export():
    """brain-export's okf_export, loaded by file location, or None without PyYAML or the
    file: it exits at import when PyYAML is missing."""
    try:
        import yaml  # noqa: F401
    except ImportError:
        return None
    if not OKF_EXPORT.is_file():
        return None
    spec = importlib.util.spec_from_file_location("_okf_export_for_lint_tests", OKF_EXPORT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestNotUtf8(unittest.TestCase):
    """A note that is not UTF-8 is a finding of its own, and the other notes are checked."""

    TEXT = note(VALID_FM) + "Zażółć\n"

    def scan(self, files):
        with tempfile.TemporaryDirectory() as d:
            content = Path(d) / "content"
            for rel, data in files.items():
                (content / rel).parent.mkdir(parents=True, exist_ok=True)
                (content / rel).write_bytes(data)
            res = lint_scan.scan(str(content))
            prefix = str(content).replace("\\", "/") + "/"
            res["issues"] = {k: [x.replace(prefix, "") for x in v]
                             for k, v in res["issues"].items() if v}
            return res

    def test_each_is_named_once_with_the_line(self):
        last = self.TEXT.count("\n")
        res = self.scan({"T/N.md": self.TEXT.encode("utf-8"),
                         "T/Old.md": self.TEXT.encode("cp1250"),
                         "T/Wide.md": self.TEXT.encode("utf-16"),
                         "T/Stray.md": self.TEXT.encode("utf-8") + b"one bad byte: \xff\n"})
        self.assertEqual({k: sorted(v) for k, v in res["issues"].items()}, {"unreadable": [
            f"T/Old.md (line={last}, problem=not UTF-8)",
            f"T/Stray.md (line={last + 1}, problem=not UTF-8)",
            "T/Wide.md (line=1, problem=not UTF-8)"]})
        self.assertEqual(res["counts"]["unreadable"], 3)
        self.assertEqual(res["total"], 4)
        self.assertNotIn("unreadable", res["warnings"])

    def test_the_line_with_every_kind_of_line_break(self):
        for end in ("\n", "\r\n", "\r"):
            res = self.scan({"T/N.md": f"a{end}b{end}".encode("ascii") + b"\xff"})
            self.assertEqual(res["issues"], {"unreadable": ["T/N.md (line=3, problem=not UTF-8)"]})

    def test_findings_of_the_other_notes_stay(self):
        bad = {"T/Bare.md": b"# Bare\n"}
        alone = self.scan(bad)["issues"]
        with_it = self.scan({**bad, "T/Old.md": self.TEXT.encode("cp1250")})["issues"]
        del with_it["unreadable"]
        self.assertEqual(with_it, alone)

    def test_a_reserved_name(self):
        """Its layout cannot be checked, so it is not under reserved_name."""
        res = self.scan({"T/log.md": "# Dziennik\nZażółć\n".encode("cp1250")})
        self.assertEqual(res["issues"], {"unreadable": ["T/log.md (line=2, problem=not UTF-8)"]})

    def test_script_prints_the_report(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "content" / "T").mkdir(parents=True)
            (Path(d) / "content" / "T" / "Żółw.md").write_bytes(self.TEXT.encode("cp1250"))
            r = subprocess.run([sys.executable, str(SCRIPT)], cwd=d, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        self.assertEqual(json.loads(r.stdout.decode("utf-8"))["counts"]["unreadable"], 1)


class TestFrontmatterEnd(unittest.TestCase):
    """add-frontmatter-end-check: an indented `---` outside a written value, and a closing
    line with something after its `---`; add-frontmatter-start-and-alias-check: a first line
    with white space after its `---`. /b:export --okf keeps such a note at home."""

    BODY = TestOkfDefects.BODY
    INDENTED = "an indented --- outside a | or > or quoted value"
    CLOSING = "the closing line is not exactly ---"
    OPENING = "the first line of the file is not exactly ---"
    ALIAS = "a value that holds itself through an alias"

    def scan(self, text):
        """The issues of the note content/T/N.md that holds text. It is written as bytes, so
        that its line breaks stay as they are on every system."""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "content" / "T" / "N.md"
            path.parent.mkdir(parents=True)
            path.write_bytes(text.encode("utf-8"))
            res = lint_scan.scan(str(Path(d) / "content"))
        return {k: [f.split("content/", 1)[1] for f in v] for k, v in res["issues"].items()}

    def ends(self, text):
        return self.scan(text).get("frontmatter_end", [])

    def finding(self, line, problem):
        return f"T/N.md (line={line}, problem={problem})"

    # --- an indented ---

    def test_end_typed_with_a_space_in_front(self):
        found = self.scan("---\ntype: tool\npublish: false\n ---\ntitle: N\n---\n" + self.BODY)
        self.assertEqual(found.get("frontmatter_end"), [self.finding(4, self.INDENTED)])
        self.assertEqual(found["invalid_yaml"], [])
        self.assertEqual(found["missing_title"], [])     # lint reads the keys below it, as before

    def test_other_indented_ends(self):
        # the frontmatter lines from line 3 on, and the line of the file the finding names
        cases = {("publish: false", "    --- "): 4,
                 ("sep:", "  ---"): 4,
                 ("summary: |", "  a", "x: y", " ---"): 6,
                 ("tags:", "- a", " ---"): 5}
        for lines, at in cases.items():
            with self.subTest(lines):
                text = "---\ntype: tool\n" + "\n".join(lines) + "\n---\n" + self.BODY
                self.assertEqual(self.ends(text), [self.finding(at, self.INDENTED)])

    def test_dashes_in_a_written_value(self):
        for lines in (("summary: |", "  a", "  ---", "  b"), ("summary: >", "  a", "  ---"),
                      ("summary: |-", "  ---"), ('summary: "a', "  ---", '  b"'),
                      ("summary: 'a", "  ---", "  b'"), ("tags: [a,", "  ---]"),
                      ("items:", "  - |", "    ---")):
            with self.subTest(lines):
                found = self.scan("---\ntype: tool\n" + "\n".join(lines) + "\n---\n" + self.BODY)
                self.assertEqual((found.get("frontmatter_end"), found["invalid_yaml"]), ([], []))

    def test_indented_end_is_not_checked_when_the_yaml_does_not_compose(self):
        found = self.scan("---\ntitle: a: b\n ---\n---\n" + self.BODY)
        self.assertEqual(len(found["invalid_yaml"]), 1)
        self.assertEqual(found.get("frontmatter_end"), [])

    # --- the closing line

    def test_closing_line_with_something_after_its_dashes(self):
        clean = self.scan("---\ntype: tool\ntitle: N\n---\n" + self.BODY)
        for closing in ("--- ", "---  ", "---\t", "----", "--- x", "---x", "--- \r"):
            with self.subTest(closing):
                found = self.scan("---\ntype: tool\ntitle: N\n" + closing + "\n" + self.BODY)
                self.assertEqual(found.get("frontmatter_end"), [self.finding(4, self.CLOSING)])
                found.pop("frontmatter_end")
                self.assertEqual(found, {k: v for k, v in clean.items() if k != "frontmatter_end"})

    def test_line_breaks_of_windows(self):
        text = "---\r\ntype: tool\r\nsummary: |\r\n  ---\r\n---\r\n" + self.BODY.replace("\n", "\r\n")
        self.assertEqual(self.ends(text), [])
        self.assertEqual(self.ends(text.replace("\n---\r\n", "\n--- \r\n", 1)),
                         [self.finding(5, self.CLOSING)])

    def test_closing_line_is_named_when_the_yaml_does_not_load(self):
        found = self.scan("---\ntitle: a: b\n ---\n--- \n" + self.BODY)
        self.assertEqual(len(found["invalid_yaml"]), 1)
        self.assertEqual(found.get("frontmatter_end"), [self.finding(4, self.CLOSING)])

    def test_both_mistakes_in_one_note(self):
        self.assertEqual(self.ends("---\ntype: tool\npublish: false\n ---\n--- \n" + self.BODY),
                         [self.finding(4, self.INDENTED), self.finding(5, self.CLOSING)])

    def test_notes_without_frontmatter_give_nothing(self):
        for text in ("# N\n" + self.BODY, "---\ntype: tool\n" + self.BODY, "---\n---\n" + self.BODY,
                     "--- \ntype: tool\n" + self.BODY):
            with self.subTest(text[:12]):
                self.assertEqual(self.ends(text), [])

    # --- the first line

    def test_first_line_with_white_space_after_its_dashes(self):
        clean = self.scan("---\ntype: tool\ntitle: N\n---\n" + self.BODY)
        for opening in ("--- ", "---  ", "--- \r", "---\ufeff"):
            with self.subTest(opening):
                found = self.scan(opening + "\ntype: tool\ntitle: N\n---\n" + self.BODY)
                self.assertEqual(found.get("frontmatter_end"), [self.finding(1, self.OPENING)])
                found.pop("frontmatter_end")
                self.assertEqual(found, {k: v for k, v in clean.items() if k != "frontmatter_end"})

    def test_first_line_with_a_character_yaml_refuses_after_its_dashes(self):
        for opening in ("---\t", "---\u00a0", "---\x0c"):
            with self.subTest(repr(opening)):
                found = self.scan(opening + "\ntype: tool\ntitle: N\n---\n" + self.BODY)
                self.assertEqual(found.get("frontmatter_end"), [self.finding(1, self.OPENING)])
                self.assertEqual(len(found["invalid_yaml"]), 1)     # as before

    def test_first_line_of_windows(self):
        text = "---\r\ntype: tool\r\n---\r\n" + self.BODY.replace("\n", "\r\n")
        self.assertEqual(self.ends(text), [])
        self.assertEqual(self.ends(text.replace("---\r\n", "--- \r\n", 1)),
                         [self.finding(1, self.OPENING)])

    def test_first_line_is_named_when_the_yaml_does_not_load(self):
        found = self.scan("--- \ntitle: a: b\n---\n" + self.BODY)
        self.assertEqual(len(found["invalid_yaml"]), 1)
        self.assertEqual(found.get("frontmatter_end"), [self.finding(1, self.OPENING)])

    def test_first_and_closing_line_in_one_note(self):
        self.assertEqual(self.ends("--- \ntype: tool\n--- \n" + self.BODY),
                         [self.finding(1, self.OPENING), self.finding(3, self.CLOSING)])

    def test_more_after_the_opening_dashes(self):
        # Lint reads the frontmatter below such a line; the export keeps the note at home.
        for opening in ("----", "---x", "--- # c", "--- &x"):
            for eol in ("\n", "\r\n"):
                with self.subTest(opening, eol=eol):
                    text = f"{opening}\ntype: tool\n---\n{self.BODY}".replace("\n", eol)
                    self.assertEqual(self.ends(text), [self.finding(1, self.OPENING)])

    # --- the class

    def test_not_checked_without_pyyaml(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "content" / "T" / "N.md"
            path.parent.mkdir(parents=True)
            path.write_text("---\ntype: tool\npublish: false\n ---\n--- \n" + self.BODY,
                            encoding="utf-8")
            with mock.patch.dict(sys.modules, {"yaml": None}):   # import yaml fails
                res = lint_scan.scan(str(Path(d) / "content"))
        self.assertIn("frontmatter_end", res["not_checked"])
        self.assertEqual(res["counts"].get("frontmatter_end"), 0)

    def test_the_class_is_an_issue(self):
        with tempfile.TemporaryDirectory() as d:
            res = lint_scan.scan(d)
        self.assertIn("frontmatter_end", res["issues"])
        self.assertNotIn("frontmatter_end", res["warnings"])

    # --- the same verdict as /b:export --okf

    AGREE = {
        # refused by the export
        "indented, after a mark": "---\ntype: tool\npublish: false\n ---\ntitle: N\n---\n",
        "indented, right before the end": "---\ntype: tool\npublish: false\n ---\n---\n",
        "indented, spaces after": "---\ntype: tool\n  --- \n---\n",
        "indented, as a value": "---\ntype: tool\nsep:\n  ---\n---\n",
        "indented, after a block": "---\ntype: tool\nsummary: |\n  a\nx: y\n ---\n---\n",
        "closing with a space": "---\ntype: tool\n--- \n",
        "closing with a tab": "---\ntype: tool\n---\t\n",
        "closing with a space, CRLF": "---\r\ntype: tool\r\n--- \r\n",
        "closing ----": "---\ntype: tool\n----\n",
        "closing --- x": "---\ntype: tool\n--- x\n",
        "closing ---x": "---\ntype: tool\n---x\n",
        "closing ----, a rule further down": "---\ntype: tool\n----\nText.\n\n---\n",
        "opening with a space": "--- \ntype: tool\n---\n",
        "opening with two spaces": "---  \ntype: tool\n---\n",
        "opening with a space, CRLF": "--- \r\ntype: tool\r\n---\r\n",
        "opening with a tab": "---\t\ntype: tool\n---\n",
        "opening with a no-break space": "---\u00a0\ntype: tool\n---\n",
        "opening with a byte-order mark after it": "---\ufeff\ntype: tool\n---\n",
        "opening and closing with a space": "--- \ntype: tool\n--- \n",
        "opening ----": "----\ntype: tool\n---\n",
        "opening ---x": "---x\ntype: tool\n---\n",
        "opening with a comment": "--- # c\ntype: tool\n---\n",
        "opening with an anchor": "--- &x\ntype: tool\n---\n",
        "opening with a comment, CRLF": "--- # c\r\ntype: tool\r\n---\r\n",
        "a list that holds itself": "---\ntype: tool\nrel: &x [*x]\n---\n",
        "a mapping that holds itself": "---\ntype: tool\nrel: &x {a: *x}\n---\n",
        "a loop further down": "---\ntype: tool\nitems:\n  - a\n  - &y\n    b: [c, *y]\n---\n",
        "a loop through another value": "---\ntype: tool\nrel: &x [&y [*x, *y]]\n---\n",
        "two loops": "---\ntype: tool\na: &x [*x]\nb: &y {c: *y}\n---\n",
        "a merge of itself": "---\ntype: tool\nrel: &x {<<: *x}\n---\n",
        # read by the export
        "plain": "---\ntype: tool\n---\n",
        "CRLF": "---\r\ntype: tool\r\n---\r\n",
        "in a | block": "---\ntype: tool\nsummary: |\n  a\n  ---\n  b\n---\n",
        "at the end of a > block": "---\ntype: tool\nsummary: >\n  a\n  ---\n---\n",
        "in a double-quoted value": '---\ntype: tool\nsummary: "a\n  ---\n  b"\n---\n',
        "in a single-quoted value": "---\ntype: tool\nsummary: 'a\n  ---\n  b'\n---\n",
        "in a flow list": "---\ntype: tool\ntags: [a,\n  ---]\n---\n",
        "in a block of a list": "---\ntype: tool\nitems:\n  - |\n    ---\n---\n",
        "a document end": "---\ntype: tool\n...\n---\n",
        "a value used twice": "---\ntype: tool\na: &x [1]\nb: *x\n---\n",
        "a value twice in one list": "---\ntype: tool\na: &x {k: v}\nb: [*x, *x]\n---\n",
        "a scalar used twice": "---\ntype: tool\na: &x 1\nb: *x\n---\n",
    }

    @unittest.skipIf(load_okf_export() is None, "needs PyYAML and brain-export's okf_export.py")
    def test_lint_lists_what_the_export_refuses_for_its_end(self):
        """Both ends of the frontmatter (frontmatter_end) and a value that holds itself
        (alias_loop): the export refuses exactly the headers lint lists, at the same line."""
        okf = load_okf_export()
        verdicts = set()
        for name, header in self.AGREE.items():
            with self.subTest(name):
                text = header + self.BODY
                try:
                    okf.read_header(text)
                    refused = None
                except okf.HeaderError as e:
                    refused = str(e)
                found = self.scan(text)
                ends, loops = found.get("frontmatter_end", []), found.get("alias_loop", [])
                self.assertEqual(bool(ends + loops), refused is not None, (ends, loops, refused))
                m = re.fullmatch(r"line (\d+): (.*)", refused or "")
                if m and m.group(2) in (self.INDENTED, self.CLOSING):
                    verdicts.add(m.group(2))
                    self.assertIn(self.finding(m.group(1), m.group(2)), ends)
                if m and m.group(2) == self.ALIAS:
                    verdicts.add(self.ALIAS)
                    self.assertEqual(loops, [f"T/N.md (line={m.group(1)})"])
                if refused in (self.OPENING, "line 1: the opening line is not exactly ---"):
                    verdicts.add(self.OPENING)
                    self.assertIn(self.finding(1, self.OPENING), ends)
                verdicts.add("read" if refused is None else "refused")
        self.assertEqual(verdicts, {self.INDENTED, self.CLOSING, self.OPENING, self.ALIAS,
                                    "read", "refused"})


class TestAliasLoop(unittest.TestCase):
    """add-frontmatter-start-and-alias-check: a list or mapping that holds itself through an
    alias. PyYAML loads it; /b:export --okf keeps the note at home."""

    BODY = TestOkfDefects.BODY

    def scan(self, *lines):
        """The issues of content/T/N.md, whose frontmatter is `type: tool` and lines."""
        return TestFrontmatterEnd.scan(self, "---\ntype: tool\n" + "\n".join(lines)
                                       + "\n---\n" + self.BODY)

    def loops(self, *lines):
        return self.scan(*lines).get("alias_loop", [])

    def test_list_that_holds_itself(self):
        found = self.scan("rel: &x [*x]")
        self.assertEqual(found.get("alias_loop"), ["T/N.md (line=3)"])
        self.assertEqual((found["invalid_yaml"], found["duplicate_key"]), ([], []))

    def test_other_loops(self):
        cases = {("rel: &x {a: *x}",): 3,
                 ("rel: &x", "  a:", "    - *x"): 3,
                 ("items:", "  - a", "  - &y", "    b: [c, *y]"): 5,
                 ("rel: &x [&y [*x, *y]]",): 3,
                 ("rel: &x {<<: *x}",): 3,
                 ("title: N", "a:", "  b: &x", "    c: *x"): 5}
        for lines, at in cases.items():
            with self.subTest(lines):
                self.assertEqual(self.loops(*lines), [f"T/N.md (line={at})"])

    def test_one_finding_per_note(self):
        self.assertEqual(self.loops("a: &x [*x]", "b: &y {c: *y}"), ["T/N.md (line=3)"])

    def test_values_an_alias_repeats(self):
        for lines in (("a: &x [1]", "b: *x"), ("a: &x {k: v}", "b: [*x, *x]"),
                      ("a: &x 1", "b: *x", "c: [*x]"), ("a: &x [1]", "b: &y [*x, *x]", "c: [*y, *x]")):
            with self.subTest(lines):
                found = self.scan(*lines)
                self.assertEqual((found.get("alias_loop"), found["invalid_yaml"]), ([], []))

    def test_not_checked_when_the_yaml_does_not_compose(self):
        found = self.scan("title: a: b", "rel: &x [*x]")
        self.assertEqual(len(found["invalid_yaml"]), 1)
        self.assertEqual(found.get("alias_loop"), [])

    def test_a_deep_header_does_not_end_the_walk(self):
        import yaml
        mark = yaml.Mark("", 0, 0, 0, None, None)
        top = node = yaml.SequenceNode("tag:yaml.org,2002:seq", [], mark, mark)
        for _ in range(sys.getrecursionlimit() * 3):
            child = yaml.SequenceNode("tag:yaml.org,2002:seq", [], mark, mark)
            node.value.append(child)
            node = child
        self.assertIsNone(lint_scan.alias_loop(top))
        node.value.append(top)
        self.assertIs(lint_scan.alias_loop(top), top)

    def test_a_deep_header_with_a_loop(self):
        depth = 100
        found = self.scan("rel: &x " + "[" * depth + "*x" + "]" * depth)
        self.assertEqual(found.get("alias_loop"), ["T/N.md (line=3)"])

    def test_not_checked_without_pyyaml(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "content" / "T" / "N.md"
            path.parent.mkdir(parents=True)
            path.write_text("---\ntype: tool\nrel: &x [*x]\n---\n" + self.BODY, encoding="utf-8")
            with mock.patch.dict(sys.modules, {"yaml": None}):   # import yaml fails
                res = lint_scan.scan(str(Path(d) / "content"))
        self.assertIn("alias_loop", res["not_checked"])
        self.assertEqual(res["counts"].get("alias_loop"), 0)

    def test_the_class_is_an_issue(self):
        with tempfile.TemporaryDirectory() as d:
            res = lint_scan.scan(d)
        self.assertIn("alias_loop", res["issues"])
        self.assertNotIn("alias_loop", res["warnings"])


if __name__ == "__main__":
    unittest.main()
