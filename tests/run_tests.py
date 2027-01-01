#!/usr/bin/env python3
"""Integration self-tests for the KB template skills. Builds a throwaway temp vault
and exercises build_indexes, lint_scan, lint_links, gaps, refactor and the OKF export end
to end, then adopts and upgrades a synthetic old base with brain-upgrade, and runs the curate and
brain-upgrade unit suites.
Run from anywhere:  python tests/run_tests.py   (exit 0 = all pass)."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / ".claude" / "skills"
BUILD = SKILLS / "brain-reindex" / "scripts" / "build_indexes.py"
LINT_SCAN = SKILLS / "brain-lint" / "scripts" / "lint_scan.py"
LINT_LINKS = SKILLS / "brain-lint" / "scripts" / "lint_links.py"
REFACTOR = SKILLS / "brain-refactor" / "scripts" / "refactor.py"
GAPS = SKILLS / "brain-gaps" / "scripts" / "gaps.py"
OKF_EXPORT = SKILLS / "brain-export" / "scripts" / "okf_export.py"
CURATE_SCRIPTS = SKILLS / "brain-curate" / "scripts"
UPGRADE_SCRIPTS = SKILLS / "brain-upgrade" / "scripts"
UPGRADE = UPGRADE_SCRIPTS / "upgrade.py"
DEV = ROOT / "dev"

PAD = " padding" * 30
NOTE_A = ('---\ntitle: "Alpha"\ndate: 2026-01-01\ntags: ["x"]\ntype: knowledge-note\n'
          'summary: "Alpha note."\n---\n# Alpha\nLinks to [[Beta]] and a code span '
          '`[[NotARealLink]]`.\n' + PAD)
NOTE_B = ('---\ntitle: "Beta"\ndate: 2026-01-01\ntags: ["x"]\ntype: knowledge-note\n'
          'summary: "Beta note."\n---\n# Beta\nLinks back to [[Alpha]].\n' + PAD)
# A declaration of its own: schema.yml belongs to the base, so a test never reads it.
SCHEMA = ("format: 2\ntypes:\n  knowledge-note:\n"
          "    required: [title, date, type, tags, summary]\n    folders: [KNOWLEDGE/INFO]\n")


TEMP_PREFIX = "kb-upgrade-"  # brain-upgrade's temporary folders (sources.private_dir)


def isolate_temp():
    """Point the temp directory of this run, and of every process it starts, at one
    TemporaryDirectory, before anything starts: brain-upgrade's folders land there, and a
    test that leaves one behind is seen, not mixed up with other sessions' folders in the
    shared temp directory. `tempfile` caches its directory, so tempfile.tempdir is set as
    well as TMP, TEMP and TMPDIR; KB_TEST_TEMP tells the brain-upgrade fixtures to use it."""
    tmp = tempfile.TemporaryDirectory(prefix="kb-tests-")
    for var in ("TMP", "TEMP", "TMPDIR", "KB_TEST_TEMP"):
        os.environ[var] = tmp.name
    tempfile.tempdir = tmp.name
    return tmp


def leftover_temp_folders(tmp):
    return sorted(p.name for p in Path(tmp.name).glob(TEMP_PREFIX + "*") if p.is_dir())


def release_temp(tmp):
    try:
        tmp.cleanup()
    except OSError as e:  # a file still held open (Windows); the run's result stands
        print(f"note: could not remove {tmp.name}: {e}")


failures = []


def check(name, cond, detail=""):
    print(("PASS" if cond else "FAIL"), "-", name, ("" if cond else f":: {detail}"))
    if not cond:
        failures.append(name)


def run(script, args=None, cwd=None):
    return subprocess.run([sys.executable, str(script)] + (args or []),
                          cwd=cwd, capture_output=True, text=True)


def okf_export_case():
    """`/b:export --okf` from the command line: the preview writes nothing, the export gives
    the same numbers, and a reader that knows only [text](path) finds the notes."""
    with tempfile.TemporaryDirectory() as d:
        base = Path(d) / "base"
        c = base / "content"
        (c / "KNOWLEDGE").mkdir(parents=True)
        (c / "_raw" / "processed").mkdir(parents=True)
        (c / "_raw" / "processed" / "a.md").write_text("raw\n", encoding="utf-8")
        (c / "KNOWLEDGE" / "Alpha.md").write_text(
            NOTE_A.replace("type:", "source: _raw/processed/a.md\ntype:"), encoding="utf-8")
        (c / "Beta.md").write_text(NOTE_B + "\n[[Held]] [[Nowhere]]\n", encoding="utf-8")
        (c / "Held.md").write_text(NOTE_B.replace("type:", "draft: true\ntype:"), encoding="utf-8")
        before = {p: p.read_bytes() for p in base.rglob("*") if p.is_file()}
        out = Path(d) / "copy"

        r = run(OKF_EXPORT, ["--preview", "--out", str(out)], cwd=base)
        check("okf preview runs", r.returncode == 0, r.stdout + r.stderr)
        check("okf preview writes nothing", [p.name for p in Path(d).iterdir()] == ["base"])
        planned = json.loads(r.stdout or "{}")
        r = run(OKF_EXPORT, ["--out", str(out)], cwd=base)
        check("okf export runs", r.returncode == 0, r.stdout + r.stderr)
        done = json.loads(r.stdout or "{}")
        check("okf export gives the numbers of the preview",
              {**planned, "mode": "export"} == done and planned != {}, (planned, done))
        check("okf report", done.get("readable_links") == {"before": 0, "after": 2}
              and done["notes"]["left_out"] == {"marked draft": 1}
              and (done["links"]["not_in_copy"], done["links"]["no_such_note"]) == (1, 1), done)
        files = {p.relative_to(out).as_posix(): p for p in out.rglob("*") if p.is_file()}
        check("okf copy holds the notes and an index per folder", sorted(files) == [
            "Beta.md", "KNOWLEDGE/Alpha.md", "KNOWLEDGE/index.md", "index.md"], sorted(files))
        dead = [(rel, t) for rel, p in files.items()
                for t in re.findall(r"\]\(([^)\s]+)\)", p.read_text(encoding="utf-8"))
                if not (p.parent / t).is_file()]
        check("okf links lead to files of the copy", files and not dead, dead)
        check("okf export leaves the base alone",
              before == {p: p.read_bytes() for p in base.rglob("*") if p.is_file()})
        r = run(OKF_EXPORT, ["--public"], cwd=base)
        check("okf export refuses --public", r.returncode == 1 and "privacy" in r.stderr, r.stderr)
        check("okf export left no temporary folder",
              sorted(p.name for p in Path(d).iterdir()) == ["base", "copy"])


def adoption_case():
    """brain-upgrade end to end: a synthetic pre-0.1.0 base (old skill paths, no
    CHANGELOG.md) is adopted to the older release 0.1.0 and then upgraded to 0.2.0, with
    the template's git clone as the source (no network)."""
    sys.path.insert(0, str(UPGRADE_SCRIPTS))
    import fixtures as fx
    import kbtemplate as kt

    with tempfile.TemporaryDirectory() as d:
        repo, base = Path(d) / "template", Path(d) / "kb"
        shas = fx.build_history(repo)
        tree = {p: v for p, v in fx.enc(fx.P0).items() if not p.endswith(".template.md")}
        tree[".claude/hooks/hook.py"] = fx.P2[".claude/hooks/hook.py"].encode()  # re-pulled
        tree["AGENTS.md"] = b"# Test KB\n\nOwner: Owner\n"
        tree[kt.ONBOARD_VALUES] = json.dumps(fx.VALUES).encode()
        fx.write_tree(base, tree)
        fx.git_init(base)
        fx.git(base, "add", "-A")
        fx.git(base, "commit", "-q", "-m", "my base")
        seeded = {p: kt.file_hash(base / p) for p in ("README.md", "content/REFERENCE/Example.md")}
        decisions = Path(d) / "decisions.json"
        decisions.write_text("{}", encoding="utf-8")

        def cycle(name, *extra):
            plan = str(Path(d) / f"{name}.json")
            # A local clone cannot prove where it comes from: the owner's consent.
            consent = ["--allow-repository", fx.REPO]
            steps = [["plan", "--instance", str(base), "--source", str(repo), "--out", plan,
                      *consent, *extra],
                     ["apply", "--plan", plan, "--decisions", str(decisions)],
                     ["commit", "--plan", plan]]
            for args in steps:
                r = run(UPGRADE, args)
                check(f"brain-upgrade {name}: {args[0]}", r.returncode == 0, r.stdout + r.stderr)
            return json.loads(Path(plan).read_text(encoding="utf-8"))

        adopt = cycle("adopt", "--adopt")
        check("adoption picks release 0.1.0", adopt["to_version"] == "0.1.0", adopt["to_version"])
        stamp = json.loads(fx.git(base, "show", f"HEAD:{kt.STAMP}"))
        check("adoption stamp names 0.1.0 and its commit",
              (stamp["version"], stamp["commit"]) == ("0.1.0", shas["P1"]), stamp["version"])
        check("re-pulled newer file not rewound",
              (base / ".claude/hooks/hook.py").read_text(encoding="utf-8") == "hook v2\n")
        check("pristine old file moved to 0.1.0",
              (base / ".claude/skills/ingest/SKILL.md").read_text(encoding="utf-8") == "ingest v1\n")

        upgrade = cycle("upgrade")
        log = fx.git(base, "log", "--format=%s").splitlines()
        check("two commits: adoption, then upgrade",
              log[:3] == [f"chore(template): upgrade to {fx.REPO} 0.2.0",
                          f"chore(template): adopt {fx.REPO} 0.1.0", "my base"], log[:3])
        stamp = json.loads((base / kt.STAMP).read_text(encoding="utf-8"))
        check("upgrade stamp names 0.2.0", stamp["version"] == "0.2.0", stamp["version"])
        check("pre-rename skill deleted in the upgrade",
              any(a["path"] == ".claude/skills/ingest/SKILL.md" and a["kind"] == "delete"
                  for a in upgrade["actions"]) and not (base / ".claude/skills/ingest").exists())
        check("content/ and README.md untouched",
              all(kt.file_hash(base / p) == h for p, h in seeded.items()))
        check("nothing left uncommitted", fx.git(base, "status", "--porcelain") == "")


def one_cycle_case():
    """brain-upgrade end to end, the route of a base without .kb-onboard.json whose
    instruction files the stamp records with no output hash: the values come from a file
    outside the base (plan --values), the owner takes the AGENTS.md proposal ("take"), and
    one apply and one commit do it all."""
    sys.path.insert(0, str(UPGRADE_SCRIPTS))
    import fixtures as fx
    import kbtemplate as kt

    with tempfile.TemporaryDirectory() as d:
        base = Path(d) / "kb"
        fx.write_tree(base, fx.template("0.2.0"))
        fx.git_init(base)
        fx.git(base, "add", "-A")
        fx.git(base, "commit", "-q", "-m", "clone")
        fx.onboard(base)
        stamp = json.loads((base / kt.STAMP).read_text(encoding="utf-8"))
        for entry in stamp["rendered"].values():
            entry["output_hash"] = None  # as an adoption without render inputs records
        (base / kt.STAMP).write_text(json.dumps(stamp), encoding="utf-8")
        (base / "AGENTS.md").write_text("# Test KB\n", encoding="utf-8")  # an older rendering
        fx.git(base, "rm", "-q", "--cached", "--ignore-unmatch", kt.ONBOARD_VALUES)
        (base / kt.ONBOARD_VALUES).unlink()
        fx.git(base, "add", "-A")
        fx.git(base, "commit", "-q", "-m", "an older base")
        values = Path(d) / "values.json"
        values.write_text(json.dumps(fx.VALUES), encoding="utf-8")
        agents = "# {{KB_NAME}}\n\nOwner: {{KB_OWNER}}\n\nNew section.\n"

        def cycle(name, version, template, decisions, *extra):
            src = fx.write_tree(Path(d) / f"src-{name}",
                                fx.template(version, {"AGENTS.template.md": template}))
            plan, dec = str(Path(d) / f"{name}.json"), Path(d) / f"{name}-decisions.json"
            dec.write_text(json.dumps(decisions), encoding="utf-8")
            steps = [["plan", "--instance", str(base), "--source", str(src), "--out", plan,
                      *fx.CONSENT, *extra],
                     ["apply", "--plan", plan, "--decisions", str(dec)],
                     ["commit", "--plan", plan]]
            for args in steps:
                r = run(UPGRADE, args)
                check(f"brain-upgrade {name}: {args[0]}", r.returncode == 0, r.stdout + r.stderr)
            return r

        start = len(fx.git(base, "log", "--format=%H").splitlines())
        cycle("one-cycle", "0.3.0", agents, {"take": ["AGENTS.md"]}, "--values", str(values))
        head = set(fx.git(base, "show", "--name-only", "--format=", "HEAD").splitlines())
        check("one cycle: one commit with the values, the taken file and the stamp",
              len(fx.git(base, "log", "--format=%H").splitlines()) == start + 1
              and {kt.ONBOARD_VALUES, "AGENTS.md", kt.STAMP} <= head, sorted(head))
        check("one cycle: the taken file is the proposal",
              "New section." in (base / "AGENTS.md").read_text(encoding="utf-8"))
        check("one cycle: nothing left uncommitted", fx.git(base, "status", "--porcelain") == "")
        src = fx.write_tree(Path(d) / "src-again", fx.template("0.3.0", {"AGENTS.template.md": agents}))
        r = run(UPGRADE, ["plan", "--instance", str(base), "--source", str(src),
                          "--out", str(Path(d) / "again.json"), *fx.CONSENT])
        check("one cycle: the next dry run is up to date", "Up to date" in r.stdout, r.stdout + r.stderr)
        cycle("later", "0.4.0", agents + "\nNewer section.\n", {})
        check("one cycle: a later template change re-renders the taken file by default",
              "Newer section." in (base / "AGENTS.md").read_text(encoding="utf-8"))


def lint_warnings_case():
    """A note citing an inbox file that ingest has since archived is a warning with a
    ready fix, never one of the classes the pre-commit hook blocks on."""
    with tempfile.TemporaryDirectory() as d:
        content = Path(d) / "content"
        (content / "REFERENCE").mkdir(parents=True)
        (content / "_raw" / "processed").mkdir(parents=True)
        (content / "_raw" / "processed" / "2026-07-02_talk.md").write_text("src\n", encoding="utf-8")
        (content / "REFERENCE" / "Alpha.md").write_text(
            NOTE_A.replace('summary: "Alpha note."',
                           'summary: "Alpha note."\nsource: "_raw/inbox/talk.md"'),
            encoding="utf-8")
        (Path(d) / "schema.yml").write_text(SCHEMA, encoding="utf-8")
        r = run(LINT_SCAN, cwd=d)
        scan = json.loads(r.stdout)
        found = scan["issues"]["missing_source_file"]
        check("lint_scan warns on an archived inbox source, with the fix",
              len(found) == 1 and "fix=_raw/processed/2026-07-02_talk.md" in found[0], found)
        check("lint_scan names its warning classes",
              scan.get("warnings") == ["missing_source_file", "contradiction", "outside_type_folder"],
              scan.get("warnings"))
        check("missing source stays out of the pre-commit classes",
              scan["counts"]["missing_frontmatter"] == 0 and scan["counts"]["schema_violation"] == 0,
              scan["counts"])


def vault_map_hook_case():
    """The session hook prints the map in UTF-8, whatever the console uses: Claude Code reads
    it as UTF-8, and a Windows console has a code page of its own."""
    with tempfile.TemporaryDirectory() as tmp:
        indexes = Path(tmp) / "content" / "_indexes"
        indexes.mkdir(parents=True)
        text = "# Vault Map\nZażółć → 知識\n"
        (indexes / "vault-map.md").write_text(text, encoding="utf-8")
        env = {**os.environ, "CLAUDE_PROJECT_DIR": tmp, "PYTHONIOENCODING": "cp1250",
               "PYTHONUTF8": "0"}
        r = subprocess.run([sys.executable, str(ROOT / ".claude" / "hooks" / "load_vault_map.py")],
                           env=env, capture_output=True)
        check("the session hook prints the vault map in UTF-8",
              r.returncode == 0 and r.stdout.decode("utf-8", "replace").splitlines()
              == text.splitlines(), r.stdout + r.stderr[-300:])


def hook_placement_case():
    """With the pre-commit hook on, a note outside its type's folders is a warning and the
    commit goes through, and so does one with a key written twice, with a closing or a first
    line `--- `, or with a value that holds itself through an alias, issues that do not block.
    A note without a type, one that is not UTF-8 and one without frontmatter in the same base
    are blocked, which shows the hook ran."""
    sys.path.insert(0, str(UPGRADE_SCRIPTS))
    import fixtures as fx

    lint_dir = Path(".claude") / "skills" / "brain-lint" / "scripts"
    with tempfile.TemporaryDirectory() as d:
        base = Path(d) / "kb"
        fx.git_init(base)
        (base / ".githooks").mkdir()
        shutil.copy(ROOT / ".githooks" / "pre-commit", base / ".githooks" / "pre-commit")
        (base / lint_dir).mkdir(parents=True)
        for name in ("lint_scan.py", "note_types.py"):
            shutil.copy(ROOT / lint_dir / name, base / lint_dir / name)
        (base / "schema.yml").write_text(SCHEMA, encoding="utf-8")
        fx.git(base, "config", "core.hooksPath", ".githooks")
        # knowledge-note lives in KNOWLEDGE/INFO; this one is in BOOKS.
        note = base / "content" / "AI" / "BOOKS" / "Alpha.md"
        note.parent.mkdir(parents=True)
        note.write_text(NOTE_A, encoding="utf-8")

        scan = json.loads(run(base / lint_dir / "lint_scan.py", cwd=str(base)).stdout)
        check("lint_scan warns on a note outside its type's folders",
              scan["counts"]["outside_type_folder"] == 1, scan["issues"]["outside_type_folder"])

        def commit(message):
            fx.git(base, "add", "-A")
            return subprocess.run(["git", "-C", str(base), "commit", "-q", "-m", message],
                                  capture_output=True, text=True)

        r = commit("misplaced note")
        check("pre-commit hook lets a misplaced note through", r.returncode == 0,
              r.stdout + r.stderr)
        note.write_text(NOTE_A.replace('tags: ["x"]', 'tags: ["x"]\ntags: ["y"]'),
                        encoding="utf-8")
        r = commit("key written twice")
        check("pre-commit hook lets a repeated key through", r.returncode == 0,
              r.stdout + r.stderr)
        note.write_text(NOTE_A.replace("\n---\n# Alpha", "\n--- \n# Alpha"), encoding="utf-8")
        scan = json.loads(run(base / lint_dir / "lint_scan.py", cwd=str(base)).stdout)
        check("lint_scan names a closing line with a space after its ---",
              scan["counts"]["frontmatter_end"] == 1, scan["issues"]["frontmatter_end"])
        r = commit("closing line with a space")
        check("pre-commit hook lets a closing line with a space through", r.returncode == 0,
              r.stdout + r.stderr)
        note.write_text(NOTE_A.replace("---\n", "--- \n", 1), encoding="utf-8")
        scan = json.loads(run(base / lint_dir / "lint_scan.py", cwd=str(base)).stdout)
        check("lint_scan names a first line with a space after its ---",
              scan["issues"]["frontmatter_end"] == [
                  "content/AI/BOOKS/Alpha.md (line=1, problem=the first line of the file is not exactly ---)"],
              scan["issues"]["frontmatter_end"])
        r = commit("first line with a space")
        check("pre-commit hook lets a first line with a space through", r.returncode == 0,
              r.stdout + r.stderr)
        note.write_text(NOTE_A.replace('tags: ["x"]', 'tags: ["x"]\nrel: &x [*x]'), encoding="utf-8")
        scan = json.loads(run(base / lint_dir / "lint_scan.py", cwd=str(base)).stdout)
        check("lint_scan names a value that holds itself through an alias",
              scan["issues"]["alias_loop"] == ["content/AI/BOOKS/Alpha.md (line=5)"]
              and scan["counts"]["frontmatter_end"] == 0, scan["issues"]["alias_loop"])
        r = commit("value that holds itself")
        check("pre-commit hook lets a value that holds itself through", r.returncode == 0,
              r.stdout + r.stderr)
        untyped = base / "content" / "AI" / "Untyped.md"
        untyped.write_text(NOTE_B.replace("type: knowledge-note\n", ""), encoding="utf-8")
        r = commit("note without a type")
        check("pre-commit hook blocks a note without a type and names it",
              r.returncode != 0 and "Untyped.md" in r.stderr and "no type" in r.stderr,
              r.stdout + r.stderr)
        untyped.unlink()
        old = base / "content" / "AI" / "Old.md"
        old.write_bytes(NOTE_B.encode("utf-8") + "Zażółć\n".encode("cp1250"))
        r = commit("note that is not UTF-8")
        check("pre-commit hook blocks a note that is not UTF-8 and names it",
              r.returncode != 0 and "content/AI/Old.md (line=" in r.stderr
              and "Traceback" not in r.stderr, r.stdout + r.stderr)
        old.unlink()
        (base / "content" / "AI" / "Bare.md").write_text("# Bare\n" + PAD, encoding="utf-8")
        r = commit("note without frontmatter")
        check("pre-commit hook still blocks a note without frontmatter",
              r.returncode != 0 and "KB lint" in r.stderr, r.stdout + r.stderr)


def main():
    tmp = isolate_temp()
    try:
        return run_all(tmp)
    finally:
        release_temp(tmp)


def run_all(tmp):
    with tempfile.TemporaryDirectory() as d:
        c = Path(d) / "content" / "REFERENCE"
        c.mkdir(parents=True)
        (Path(d) / "content" / "_indexes").mkdir()
        (c / "Alpha.md").write_text(NOTE_A, encoding="utf-8")
        (c / "Beta.md").write_text(NOTE_B, encoding="utf-8")
        # A retired note in _graveyard/ must be excluded from indexing (curate skill).
        grave = Path(d) / "content" / "_graveyard"
        grave.mkdir()
        (grave / "Retired.md").write_text(NOTE_A.replace("Alpha", "Retired"), encoding="utf-8")

        r = run(BUILD, cwd=d)
        check("build_indexes runs", r.returncode == 0, r.stderr)
        check("build_indexes notes=2 (_graveyard excluded)", "notes=2" in r.stdout, r.stdout)

        r = run(LINT_SCAN, cwd=d)
        scan = json.loads(r.stdout)
        check("lint_scan no missing_frontmatter", scan["counts"]["missing_frontmatter"] == 0)
        check("lint_scan no bad_type", scan["counts"]["bad_type"] == 0)

        r = run(LINT_LINKS, cwd=d)
        links = json.loads(r.stdout)
        check("lint_links skips code span (no broken)", links["broken"] == {}, links["broken"])

        r = run(GAPS, cwd=d)
        check("gaps runs", r.returncode == 0, r.stderr)

        wide = c / "Wide.md"
        wide.write_bytes(NOTE_B.encode("utf-16"))
        before = {p: p.read_bytes() for p in c.rglob("*.md")}
        r = run(REFACTOR, ["rename", "--old", "Beta", "--new", "Gamma"], cwd=d)
        check("refactor refuses, and names the note, when one is not UTF-8",
              r.returncode == 2 and "/Wide.md: not UTF-8 (line 1)" in r.stderr
              and "Traceback" not in r.stderr, r.stdout + r.stderr)
        check("refactor that refuses changes no file",
              {p: p.read_bytes() for p in c.rglob("*.md")} == before)
        wide.unlink()

        before = {p: p.read_bytes() for p in Path(d).rglob("*.md")}
        r = run(REFACTOR, ["rename", "--old", "Beta", "--new", "C: Gamma"], cwd=d)
        check("refactor refuses a new name that Windows reads as a drive",
              r.returncode == 2 and '"C: Gamma" holds :' in r.stderr, r.stdout + r.stderr)
        check("refactor that refuses a name changes no file",
              {p: p.read_bytes() for p in Path(d).rglob("*.md")} == before)

        r = run(REFACTOR, ["rename", "--old", "Beta", "--new", "Gamma"], cwd=d)
        check("refactor rename ok", r.returncode == 0, r.stderr)
        alpha = (c / "Alpha.md").read_text(encoding="utf-8")
        check("refactor rewrote link", "[[Gamma]]" in alpha and "[[Beta]]" not in alpha)
        check("refactor renamed file", (c / "Gamma.md").exists())

        # A merge into one of two notes of the same name. Lint takes a link to either.
        twin = Path(d) / "content" / "Twin"
        twin.mkdir()
        (twin / "Gamma.md").write_text(NOTE_B, encoding="utf-8")
        (twin / "Old.md").write_text(NOTE_B, encoding="utf-8")
        (twin / "Ref.md").write_text("[[Old]] [[Twin/Old]]\n", encoding="utf-8")
        r = run(REFACTOR, ["relink", "--old", "Old", "--new", "Gamma"], cwd=d)
        check("refactor relink refuses a name that two notes have, and names both",
              r.returncode == 2 and "REFERENCE/Gamma or Twin/Gamma" in r.stderr,
              r.stdout + r.stderr)
        r = run(REFACTOR, ["relink", "--old", "Old", "--new", "Twin/Gamma"], cwd=d)
        check("refactor relink takes the folder of one of them", r.returncode == 0, r.stderr)
        r = run(BUILD, cwd=d)
        graph = (Path(d) / "content" / "_indexes" / "graph.md").read_text(encoding="utf-8")
        check("the graph then leads to that note",
              "\nTwin/Ref -> Twin/Gamma\n" in graph, r.stdout + r.stderr + graph)

        # One of two notes of the same name is renamed, and one merged. Every other link, one in
        # a table too, still leads to its note, and lint finds nothing.
        def leads():
            run(BUILD, cwd=d)
            text = (Path(d) / "content" / "_indexes" / "graph.md").read_text(encoding="utf-8")
            return next(x for x in text.splitlines() if x.startswith("Twin/Ref -> "))[12:]
        for name in ("Zeta", "Eta"):
            (twin / f"{name}.md").write_text(NOTE_B, encoding="utf-8")
        ref = twin / "Ref.md"
        ref.write_text("[[Gamma]]\n\n| [[Zeta\\|z]] |\n|---|\n", encoding="utf-8")
        check("a link without a folder leads to the first of two notes",
              leads() == "REFERENCE/Gamma, Twin/Zeta")
        r = run(REFACTOR, ["rename", "--old", "Zeta", "--new", "Gamma#2"], cwd=d)
        check("refactor refuses a new name that a link cannot hold",
              r.returncode == 2 and '"Gamma#2" holds #' in r.stderr, r.stdout + r.stderr)
        (twin / "Gamma.md").unlink()
        r = run(REFACTOR, ["rename", "--old", "Zeta", "--new", "Gamma"], cwd=d)
        check("refactor rename to the name of another note keeps the links apart",
              r.returncode == 0 and leads() == "REFERENCE/Gamma, Twin/Gamma"
              and "| [[Twin/Gamma\\|z]] |" in ref.read_text(encoding="utf-8"),
              r.stdout + r.stderr + leads())
        r = run(REFACTOR, ["relink", "--old", "Gamma", "--new", "Eta"], cwd=d)
        check("refactor relink refuses an old name that two notes have, and names both",
              r.returncode == 2 and "REFERENCE/Gamma or Twin/Gamma" in r.stderr,
              r.stdout + r.stderr)
        head = twin / "Head.md"
        head.write_text('---\nrelated: "[[Twin/Gamma]]"\n---\n[[Gamma]]\n', encoding="utf-8")
        r = run(REFACTOR, ["links", "--old", "Twin/Gamma"], cwd=d)
        check("refactor links lists a link in a frontmatter, and none to the other note",
              r.returncode == 0 and json.loads(r.stdout) == {"links": {
                  "content/Twin/Head.md": ["[[Twin/Gamma]]"],
                  "content/Twin/Ref.md": ["[[Twin/Gamma\\|z]]"]}}, r.stdout + r.stderr)
        head.unlink()
        r = run(REFACTOR, ["relink", "--old", "Twin/Gamma", "--new", "Eta"], cwd=d)
        check("refactor relink changes only the links to the note that is merged",
              r.returncode == 0 and leads() == "REFERENCE/Gamma, Twin/Eta",
              r.stdout + r.stderr + leads())
        # Without its folder the link would lead to Twin/Gamma once the other one is in Zed/.
        ref.write_text("[[Gamma]] [[Twin/Gamma]]\n", encoding="utf-8")
        r = run(REFACTOR, ["move", "--old", "REFERENCE/Gamma", "--to", "Zed"], cwd=d)
        check("refactor move refuses a folder that does not exist",
              r.returncode == 2 and 'no folder for notes has the path "Zed"' in r.stderr,
              r.stdout + r.stderr)
        (Path(d) / "content" / "Zed").mkdir()
        r = run(REFACTOR, ["move", "--old", "REFERENCE/Gamma", "--to", "Zed"], cwd=d)
        check("refactor move keeps the links to two notes with one name apart",
              r.returncode == 0 and leads() == "Zed/Gamma, Twin/Gamma"
              and not (c / "Gamma.md").exists(), r.stdout + r.stderr + leads())
        r = run(LINT_LINKS, cwd=d)
        check("no broken link afterwards", json.loads(r.stdout)["broken"] == {}, r.stdout)

        # A template with the name of a note, and a note that was retired before its links were
        # changed: a link to the first stays, and one that may mean the second is not passed over.
        ref.write_text("Template: [[templates/Eta]] [[Eta]]\n", encoding="utf-8")
        r = run(REFACTOR, ["rename", "--old", "Eta", "--new", "Theta"], cwd=d)
        check("refactor leaves a link to a template with the name of the note",
              r.returncode == 0
              and ref.read_text(encoding="utf-8") == "Template: [[templates/Eta]] [[Theta]]\n",
              r.stdout + r.stderr)
        retired = Path(d) / "content" / "_graveyard" / "Solo"
        retired.mkdir(parents=True)
        for folder in (retired, twin):
            (folder / "Iota.md").write_text(NOTE_B, encoding="utf-8")
        ref.write_text("[[Solo/Iota]] [[Iota]]\n", encoding="utf-8")
        r = run(REFACTOR, ["relink", "--old", "_graveyard/Solo/Iota", "--new", "Theta"], cwd=d)
        check("refactor relink refuses when a link may mean a retired note or another one",
              r.returncode == 2 and 'mean "_graveyard/Solo/Iota" or Twin/Iota: [[Iota]]. ' in r.stderr
              and ref.read_text(encoding="utf-8") == "[[Solo/Iota]] [[Iota]]\n",
              r.stdout + r.stderr)

        # A source with the name of a note: the link to it is none to the note, and not broken. A
        # link in other letters goes with the note, and so does one that starts at its folder.
        source = Path(d) / "content" / "_raw" / "Theta.md"
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text("A source.\n", encoding="utf-8")
        ref.write_text("[[../_raw/Theta]] [[theta]]\n", encoding="utf-8")
        check("the graph shows a link to a source as it is written",
              leads() == "../_raw/Theta, theta", leads())
        r = run(REFACTOR, ["rename", "--old", "Theta", "--new", "Kappa"], cwd=d)
        check("refactor changes a link in other letters, and not the one to the source",
              r.returncode == 0
              and ref.read_text(encoding="utf-8") == "[[../_raw/Theta]] [[Kappa]]\n",
              r.stdout + r.stderr)
        r = run(LINT_LINKS, cwd=d)
        check("lint does not list the link to the source", json.loads(r.stdout)["broken"] == {}, r.stdout)
        r = run(REFACTOR, ["move", "--old", "Ref", "--to", "."], cwd=d)
        moved = Path(d) / "content" / "Ref.md"
        check("refactor move gives a link that starts at the folder the full path",
              r.returncode == 0
              and moved.read_text(encoding="utf-8") == "[[_raw/Theta]] [[Kappa]]\n",
              r.stdout + r.stderr)

        # Twin/Gamma comes first for the name alone, and a path from the folder of the note says
        # which of the two is meant.
        ref.write_text("[[../Zed/Gamma]] [[./Gamma]]\n", encoding="utf-8")
        check("the graph reads a path from the folder of the note",
              leads() == "Zed/Gamma, Twin/Gamma", leads())
        r = run(REFACTOR, ["rename", "--old", "Twin/Gamma", "--new", "Nu"], cwd=d)
        check("refactor rename leaves such a link to the other note",
              r.returncode == 0
              and ref.read_text(encoding="utf-8") == "[[../Zed/Gamma]] [[Twin/Nu]]\n",
              r.stdout + r.stderr)

    okf_export_case()
    lint_warnings_case()
    vault_map_hook_case()
    hook_placement_case()
    adoption_case()
    one_cycle_case()

    # curate skill: run its pure-function unit suites (scoring + link classification).
    r = subprocess.run([sys.executable, "-m", "unittest", "-v"],
                       cwd=str(CURATE_SCRIPTS), capture_output=True, text=True)
    check("curate unit tests pass", r.returncode == 0, r.stderr)

    # brain-upgrade: sources, planner, apply/commit, adoption (no network needed).
    r = subprocess.run([sys.executable, "-m", "unittest"],
                       cwd=str(UPGRADE_SCRIPTS), capture_output=True, text=True)
    check("brain-upgrade unit tests pass", r.returncode == 0, r.stderr[-3000:])

    # Template source only: dev/ (author class) never reaches an instance, and its
    # checks of every tracked file and of the Codex files would fail there.
    if DEV.is_dir():
        # A note template is frontmatter too: YAML reads it before its {{variables}} are
        # filled in. A base's own templates are its owner's business.
        sys.path.insert(0, str(LINT_SCAN.parent))
        import lint_scan
        bad = {p.name: d for p in sorted((ROOT / "content" / "templates").glob("*.md"))
               for d in [lint_scan.yaml_defects(p.read_text(encoding="utf-8"))]
               if d is None or any(d.values())}
        check("note templates read as YAML", bad == {}, bad)
        r = run(DEV / "check_manifest.py", cwd=str(ROOT))
        check("dev/check_manifest.py passes", r.returncode == 0, r.stdout + r.stderr)
        r = run(DEV / "build_codex_files.py", ["--check"], cwd=str(ROOT))
        check("dev/build_codex_files.py --check passes", r.returncode == 0, r.stdout + r.stderr)
        r = subprocess.run([sys.executable, "-m", "unittest", "-v"],
                           cwd=str(DEV), capture_output=True, text=True)
        check("dev unit tests pass", r.returncode == 0, r.stderr)
    else:
        print("SKIP - dev/check_manifest.py and dev/build_codex_files.py --check "
              "(no dev/: not the template source)")

    left = leftover_temp_folders(tmp)
    check("no kb-upgrade-* folder left in the temp directory", not left, left)

    print("---")
    if failures:
        print("FAILURES:", failures)
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
