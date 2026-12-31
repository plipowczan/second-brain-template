#!/usr/bin/env python3
"""Structural gap signals from the vault link graph. Parses
content/_indexes/graph.md to compute per-note link degree and surface
weakly-connected notes (total degree <= 1). Also lists saved Q&A answers
(content/_outputs/answers/) whose `gaps:` count is above zero: questions the vault
could not fully answer. An answer that a newer answer names in `supersedes:` is left
out: the newer one carries the gaps still open. A saved answer that is not UTF-8 cannot be
read: `unreadable`, there only when there is one, names it. And it lists the research sources
waiting in content/_raw/inbox/ (frontmatter `origin: agent-research`), each with the
answer it was researched for. The `brain-gaps` skill layers semantic analysis (missing
topics, stale clusters) on top of these signals.

Usage:
  python gaps.py                 # reads content/_indexes/graph.md
  python gaps.py --graph PATH --answers DIR --inbox DIR
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

ANSWER_FIELD = re.compile(r'^(title|date|gaps|supersedes):\s*(.*)$', re.M)
RESEARCH_FIELD = re.compile(r'^(origin|date|answer|question):\s*(.*)$', re.M)
RESEARCH_ORIGIN = "agent-research"
HEAD_CHARS = 16384  # enough for any frontmatter worth reading


def frontmatter(text):
    """The frontmatter block of text, without its fences, or None."""
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    return None if end == -1 else text[3:end]


def fields_of(block, pattern):
    return {k: v.strip().strip("\"'") for k, v in pattern.findall(block)}


def answer_key(value):
    """The file name a `supersedes:` value points to. Answers live in one folder, so
    `_outputs/answers/x.md`, `content/_outputs/answers/x.md` and `x.md` are the same."""
    name = value.replace("\\", "/").strip().rsplit("/", 1)[-1]
    return name if name.endswith(".md") else name + ".md"


def parse_graph(text):
    out_deg, in_deg = {}, {}
    section = None
    for line in text.splitlines():
        s = line.strip()
        low = s.lower()
        if low.startswith("## outgoing"):
            section = "out"; continue
        if low.startswith("## incoming"):
            section = "in"; continue
        if not s or s.startswith("#"):
            continue
        if section == "out" and "->" in s:
            left, right = s.split("->", 1)
            node = left.strip()
            tgts = [t for t in (x.strip() for x in right.split(",")) if t]
            out_deg[node] = out_deg.get(node, 0) + len(tgts)
            in_deg.setdefault(node, in_deg.get(node, 0))
        elif section == "in" and "<-" in s:
            left, right = s.split("<-", 1)
            node = left.strip()
            srcs = [t for t in (x.strip() for x in right.split(",")) if t]
            in_deg[node] = in_deg.get(node, 0) + len(srcs)
            out_deg.setdefault(node, out_deg.get(node, 0))
    return out_deg, in_deg


def analyze(text):
    out_deg, in_deg = parse_graph(text)
    nodes = set(out_deg) | set(in_deg)
    degree = {n: out_deg.get(n, 0) + in_deg.get(n, 0) for n in nodes}
    weak = sorted(n for n in nodes if degree[n] <= 1)
    return {"nodes": len(nodes), "weak_count": len(weak), "weakly_connected": weak}


def not_utf8_line(path):
    """The line of the first byte of the file that is not UTF-8."""
    with open(path, "rb") as f:
        data = f.read()
    try:
        data.decode("utf-8")
    except UnicodeDecodeError as e:
        data = data[:e.start]
    return len((data + b"x").splitlines())


def answer_gaps(folder, unreadable=None):
    """Saved answers whose `gaps:` is above zero, newest first. Answers without the
    field predate it and are skipped; so is an answer another answer names in
    `supersedes:`, whatever the newer answer's own gaps. A missing folder gives []. An
    answer that is not UTF-8 is skipped, supersedes nothing, and goes to the list
    `unreadable`, as /b:lint shows such a note."""
    found, superseded = [], set()
    if not os.path.isdir(folder):
        return found
    for fn in sorted(os.listdir(folder)):
        if not fn.endswith(".md"):
            continue
        path = os.path.join(folder, fn)
        shown = path.replace("\\", "/")
        try:
            with open(path, encoding="utf-8") as f:
                block = frontmatter(f.read())
        except UnicodeDecodeError:
            if unreadable is not None:
                unreadable.append(f"{shown} (line={not_utf8_line(path)}, problem=not UTF-8)")
            continue
        if block is None:
            continue
        fields = fields_of(block, ANSWER_FIELD)
        if fields.get("supersedes") and answer_key(fields["supersedes"]) != fn:
            superseded.add(answer_key(fields["supersedes"]))
        try:
            gaps = int(fields.get("gaps", ""))
        except ValueError:
            continue
        if gaps > 0:
            found.append({"path": shown, "title": fields.get("title") or fn[:-3],
                          "date": fields.get("date", ""), "gaps": gaps, "file": fn})
    found = [a for a in found if a.pop("file") not in superseded]
    found.sort(key=lambda a: (a["date"], a["path"]), reverse=True)
    return found


def research_pending(folder):
    """Research sources waiting in the inbox (frontmatter `origin: agent-research`),
    newest first, each with the answer it was researched for. A missing folder gives []."""
    found = []
    if not os.path.isdir(folder):
        return found
    for root, dirs, files in os.walk(folder):
        dirs.sort()
        for fn in sorted(files):
            if not fn.endswith(".md"):
                continue
            path = os.path.join(root, fn)
            try:
                with open(path, encoding="utf-8", errors="replace") as f:
                    block = frontmatter(f.read(HEAD_CHARS))
            except OSError:
                continue
            if block is None:
                continue
            fields = fields_of(block, RESEARCH_FIELD)
            if fields.get("origin") != RESEARCH_ORIGIN:
                continue
            found.append({"path": path.replace("\\", "/"), "date": fields.get("date", ""),
                          "answer": fields.get("answer", ""),
                          "question": fields.get("question", "")})
    found.sort(key=lambda r: (r["date"], r["path"]), reverse=True)
    return found


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        # A code page may lack a letter, and UTF-8 half a character in a file name.
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    ap = argparse.ArgumentParser(description="Structural gap signals from the link graph.")
    ap.add_argument("--graph", default=os.path.join("content", "_indexes", "graph.md"))
    ap.add_argument("--answers", default=os.path.join("content", "_outputs", "answers"))
    ap.add_argument("--inbox", default=os.path.join("content", "_raw", "inbox"))
    args = ap.parse_args(argv)
    try:
        text = open(args.graph, encoding="utf-8").read()
    except FileNotFoundError:
        print(f"gaps: no graph index at {args.graph}; run /b:reindex first", file=sys.stderr)
        return 2
    result = analyze(text)
    unreadable = []
    result["answer_gaps"] = answer_gaps(args.answers, unreadable)
    result["research_pending"] = research_pending(args.inbox)
    if unreadable:
        result["unreadable"] = unreadable
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
