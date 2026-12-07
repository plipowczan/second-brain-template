import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lint_scan  # noqa: E402

SCRIPT = Path(__file__).resolve().parent / "lint_scan.py"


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
        # field and the outside_type_folder warning class.
        self.assertEqual(set(res), {"total", "issues", "counts", "warnings", "types"})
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


if __name__ == "__main__":
    unittest.main()
