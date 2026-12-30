"""YouTube source fetcher for /ingest skill.

Fetches metadata + transcript for a YouTube URL and writes a synthesized
source markdown file under content/_raw/processed/ for downstream ingest.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse, parse_qs


class YTUrlError(ValueError):
    """Raised when input does not look like a recognized YouTube URL."""


_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}
_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def normalize_url(url: str) -> str:
    """Return canonical 11-char video_id for a YouTube URL.

    Raises YTUrlError on anything that doesn't parse to a valid YT video id.
    """
    parsed = urlparse(url)

    if parsed.scheme not in {"http", "https"} or parsed.netloc not in _HOSTS:
        raise YTUrlError(f"Not a YouTube URL: {url!r}")

    if parsed.netloc == "youtu.be":
        candidate = parsed.path.strip("/")
    else:
        candidate = parse_qs(parsed.query).get("v", [""])[0]

    if not _VIDEO_ID_RE.match(candidate):
        raise YTUrlError(f"Could not extract video_id from {url!r}")
    return candidate


import html
from dataclasses import dataclass


@dataclass(frozen=True)
class VttCue:
    start: float  # seconds
    text: str


_VTT_TIME_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2})\.(\d{3})\s*-->")
_VTT_TAG_RE = re.compile(r"<[^>]+>")
# A timestamp inside a cue's text, before a word: YouTube's auto-captions carry them.
_VTT_INLINE_TIME_RE = re.compile(r"<(?:\d+:)?\d{2}:\d{2}\.\d{3}>")


def _vtt_time_to_seconds(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def _vtt_line(raw: str) -> str:
    """One cue line as plain text: tags stripped, entities decoded, whitespace collapsed."""
    return " ".join(html.unescape(_VTT_TAG_RE.sub("", raw)).split())


def _repeated_lines(prev: list[str], cur: list[str]) -> int:
    """How many leading lines of `cur` repeat the trailing lines of `prev`."""
    for n in range(min(len(prev), len(cur)), 0, -1):
        if prev[-n:] == cur[:n]:
            return n
    return 0


def parse_vtt(vtt_text: str) -> list[VttCue]:
    """Parse WebVTT into a list of cues. Strips styling tags and timing tags.

    YouTube auto-captions roll: each cue repeats the previous cue's last line above the
    new one, with a 10 ms cue between them that holds only the finished line. In a file
    that rolls, recognised by the inline word timestamps only auto-captions carry, lines a
    cue repeats from the cue before it are dropped, so each line appears once, at the cue
    that introduced it. Any other track keeps every line: a cue that opens with the
    previous cue's last line says it again. In both, consecutive identical cues coalesce.
    """
    rolling = _VTT_INLINE_TIME_RE.search(vtt_text) is not None
    cues: list[VttCue] = []
    prev: list[str] = []
    lines = vtt_text.splitlines()
    i = 0
    while i < len(lines):
        m = _VTT_TIME_RE.match(lines[i])
        if not m:
            i += 1
            continue
        start = _vtt_time_to_seconds(*m.groups())
        i += 1
        text_parts: list[str] = []
        # A cue ends at an empty line. Rolling cues pad their empty slot with a lone space,
        # so a whitespace-only line is part of the cue, not its end.
        while i < len(lines) and lines[i] and not _VTT_TIME_RE.match(lines[i]):
            part = _vtt_line(lines[i])
            if part:
                text_parts.append(part)
            i += 1
        if not text_parts:
            continue
        if rolling:
            new = text_parts[_repeated_lines(prev, text_parts):]
        else:
            new = [] if " ".join(text_parts) == " ".join(prev) else text_parts
        prev = text_parts
        if new:
            cues.append(VttCue(start=start, text=" ".join(new)))
    return cues


def format_timestamp(seconds: float) -> str:
    """Format seconds as M:SS or H:MM:SS."""
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


import unicodedata


_TRANSLITERATE = str.maketrans(
    "ÀÁÂÃÄÅàáâãäåÆæÇçÈÉÊËèéêëÌÍÎÏìíîïÐðÑñÒÓÔÕÖØòóôõöøÙÚÛÜùúûüÝýÿŁłŃńŚśŹźŻż",
    "AAAAAAaaaaaaAaCcEEEEeeeeIIIIiiiiDdNnOOOOOOooooooUUUUuuuuYyyLlNnSsZzZz",
)


def slugify(text: str, max_len: int = 60) -> str:
    """ASCII slug: lowercase, hyphenated, max_len chars."""
    text = text.translate(_TRANSLITERATE)
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_text).strip("-").lower()
    if len(slug) > max_len:
        slug = slug[:max_len].rstrip("-")
    return slug


def archive_filename(date_str: str, video_id: str, title: str) -> str:
    """Return the canonical archive filename for a YT source."""
    return f"{date_str}_yt-{video_id}_{slugify(title)}.md"


import functools
import importlib.util
import json
import shlex
import shutil
import subprocess
import sys
import tempfile
import os
from pathlib import Path
from typing import Callable, Mapping


class YTFetchError(RuntimeError):
    """Raised when yt-dlp or whisper fails in a way we should report."""


_YT_DLP_MISSING = "yt-dlp not found: run `pip install yt-dlp`, or set YT_DLP_CMD"


def find_program(name):
    """The full path of a program in an absolute folder of PATH, or None. On Windows a program
    started by its bare name, and shutil.which, look in the current folder first, and that is
    a base here: a file in it must not run as `git`. Copied into each script that starts a
    program, because a skill works without the others; brain-upgrade's test_find_program.py
    compares the copies."""
    folders = [f.strip('"') for f in os.environ.get("PATH", "").split(os.pathsep)]
    endings = [""]
    if os.name == "nt":     # by ending, so that an .exe anywhere beats a .bat
        endings = (os.environ.get("PATHEXT") or ".COM;.EXE;.BAT;.CMD").split(os.pathsep)
    for ending in endings:
        for folder in folders:
            path = os.path.join(folder, name + ending)
            if os.path.isabs(folder) and os.path.isfile(path) and os.access(path, os.X_OK):
                return path
    return None


def _split_cmd(raw: str) -> list[str]:
    """Split a YT_DLP_CMD value into argv. Double-quote paths that contain spaces."""
    return [t[1:-1] if len(t) >= 2 and t[0] == t[-1] == '"' else t
            for t in shlex.split(raw, posix=False)]


def _starts(cmd: list[str]) -> bool:
    """True if `cmd --version` runs and exits 0 (an OS policy may block the binary)."""
    try:
        proc = subprocess.run([*cmd, "--version"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return proc.returncode == 0


def _has_yt_dlp_module() -> bool:
    return importlib.util.find_spec("yt_dlp") is not None


# Runs the yt_dlp module with the current directory out of the search path. The ingest runs
# inside the owner's base, where `python -m yt_dlp` would prefer a yt_dlp.py lying around in
# that folder over the installed package. Python's own -P does this too, but only from 3.11.
_RUN_MODULE = ("import runpy, sys; sys.path[:] = filter(None, sys.path); "
               "runpy.run_module('yt_dlp', run_name='__main__', alter_sys=True)")


def resolve_yt_dlp_cmd(
    env: Mapping[str, str],
    *,
    which: Callable[[str], str | None] = find_program,
    starts: Callable[[list[str]], bool] = _starts,
    has_module: Callable[[], bool] = _has_yt_dlp_module,
) -> tuple[str, ...] | None:
    """Return the argv prefix that runs yt-dlp here, or None.

    Order: $YT_DLP_CMD (used as given, not probed); a `yt-dlp` on PATH that actually
    starts; the yt_dlp module under this interpreter. The middle check matters on
    Windows, where Smart App Control blocks pip's unsigned yt-dlp.exe while the
    signed python.exe runs the module fine.
    """
    raw = env.get("YT_DLP_CMD", "").strip()
    if raw:
        return tuple(_split_cmd(raw))
    exe = which("yt-dlp")
    if exe and starts([exe]):
        return (exe,)
    if has_module():
        return (sys.executable, "-c", _RUN_MODULE)
    return None


@functools.lru_cache(maxsize=None)
def yt_dlp_cmd() -> tuple[str, ...] | None:
    """resolve_yt_dlp_cmd for this process, probed once."""
    return resolve_yt_dlp_cmd(os.environ)


def yt_dlp_available() -> bool:
    return yt_dlp_cmd() is not None


def _yt_dlp() -> list[str]:
    """argv prefix for yt-dlp; raises YTFetchError with an install hint if there is none."""
    cmd = yt_dlp_cmd()
    if cmd is None:
        raise YTFetchError(_YT_DLP_MISSING)
    return list(cmd)


def _cannot_start(cmd: list[str], err: OSError) -> str:
    """Message for a yt-dlp command that does not start (a bad YT_DLP_CMD is not probed)."""
    return (f"yt-dlp not found: {cmd[0]} cannot start ({err}); "
            "fix YT_DLP_CMD, or run `pip install yt-dlp`")


def _run_yt_dlp(cmd: list[str], args: list[str], timeout: int) -> subprocess.CompletedProcess:
    """Run yt-dlp in an empty temporary folder, so that no path in `args` may be relative. It
    starts ffmpeg and other helpers by name, and Windows looks for these in the current
    folder first, which is the owner's base. A $YT_DLP_CMD runs where it always did: it may
    be a relative path."""
    own = os.environ.get("YT_DLP_CMD", "").strip()
    folder = None if own else tempfile.mkdtemp(prefix="yt-dlp-")
    try:
        return subprocess.run([*cmd, *args], capture_output=True, text=True, timeout=timeout,
                              check=True, cwd=folder)
    finally:
        if folder:
            shutil.rmtree(folder, ignore_errors=True)


def _client_args(player_client: str | None) -> list[str]:
    """Return yt-dlp extractor-args for an alternate player client, or []."""
    if not player_client:
        return []
    return ["--extractor-args", f"youtube:player_client={player_client}"]


def fetch_metadata(url: str, timeout: int = 60, player_client: str | None = None) -> dict:
    """Run yt-dlp to get full video metadata as a dict."""
    yt_dlp = _yt_dlp()
    try:
        proc = _run_yt_dlp(yt_dlp, ["--dump-single-json", "--skip-download", "--no-warnings",
                                    *_client_args(player_client), url], timeout)
    except subprocess.CalledProcessError as e:
        raise YTFetchError(f"yt-dlp metadata failed: {e.stderr.strip()[:500]}") from e
    except subprocess.TimeoutExpired as e:
        raise YTFetchError(f"yt-dlp metadata timed out after {timeout}s") from e
    except OSError as e:
        raise YTFetchError(_cannot_start(yt_dlp, e)) from e
    data = json.loads(proc.stdout)
    # Normalize: ensure `video_id` key exists
    data["video_id"] = data.get("id", "")
    return data


import time


_DEFAULT_LANGS = ("en", "en-US", "en-GB", "pl")


def caption_langs(meta: Mapping, preferred: tuple[str, ...] = _DEFAULT_LANGS) -> list[str]:
    """Return the --sub-langs to try for this video, best first, from its metadata.

    Per preferred language: its manual subtitles, else its original-language auto-captions
    (`<lang>-orig`), else plain `<lang>`. A video with dubbed audio has an ASR track per
    dub, and yt-dlp files all of them, translated, under plain `<lang>` and downloads the
    last one: a machine translation (`tlang`) of another dub, which YouTube refuses with
    HTTP 429. The video's own `<language>-orig` track comes last when no preferred
    language matched it. Metadata without caption lists keeps `preferred` as is.
    """
    if "subtitles" not in meta and "automatic_captions" not in meta:
        return list(preferred)
    manual = meta.get("subtitles") or {}
    auto = meta.get("automatic_captions") or {}
    langs: list[str] = []
    for lang in preferred:
        if lang in manual:
            langs.append(lang)
        elif f"{lang}-orig" in auto:
            langs.append(f"{lang}-orig")
        elif lang in auto:
            langs.append(lang)
    language = meta.get("language")
    if language:  # "en-US" -> "en-US-orig", then "en-orig"
        orig = next((o for o in (f"{language}-orig", f"{language.split('-')[0]}-orig")
                     if o in auto), None)
        if orig and orig not in langs:
            langs.append(orig)
    return langs


def _try_one_lang(url: str, lang: str, out_template: str, timeout: int, retries: int = 2,
                  player_client: str | None = None) -> bool:
    """Try to fetch subs for a single language. Returns True on success, False on hard failure.

    Retries on HTTP 429 with short backoff; treats "no subs for this lang" as a soft miss (False).
    A yt-dlp command that cannot start raises YTFetchError: no other language would fare better.
    """
    yt_dlp = _yt_dlp()
    for attempt in range(retries + 1):
        try:
            _run_yt_dlp(yt_dlp, [
                "--write-subs", "--write-auto-subs",
                "--sub-langs", lang, "--sub-format", "vtt",
                "--skip-download", "--no-warnings",
                *_client_args(player_client),
                "-o", out_template, url,
            ], timeout)
            return True
        except subprocess.CalledProcessError as e:
            err = (e.stderr or "").strip()
            if "429" in err and attempt < retries:
                time.sleep(15 * (attempt + 1))
                continue
            # 429 exhausted, or any other yt-dlp error for this language: treat as miss.
            return False
        except subprocess.TimeoutExpired:
            return False
        except OSError as e:
            raise YTFetchError(_cannot_start(yt_dlp, e)) from e
    return False


def fetch_captions_vtt(url: str, langs: str | tuple[str, ...] = _DEFAULT_LANGS, timeout: int = 120,
                       player_client: str | None = None) -> str | None:
    """Download caption VTT for the URL. Returns VTT text or None if no captions available.

    Iterates per-language so a 429 / missing-subs on one language does not abort the rest.
    Accepts either a comma-separated string (legacy) or a sequence of language codes.
    """
    _yt_dlp()  # fail fast with the install hint
    if isinstance(langs, str):
        lang_list = [x.strip() for x in langs.split(",") if x.strip()]
    else:
        lang_list = list(langs)

    with tempfile.TemporaryDirectory() as tmp:
        out_template = os.path.join(tmp, "sub")
        for lang in lang_list:
            if _try_one_lang(url, lang, out_template, timeout, player_client=player_client):
                break  # stop at the first language that yields anything

        vtt_files = sorted(Path(tmp).glob("*.vtt"))
        if not vtt_files:
            return None
        # Prefer non-auto captions if both exist (no "auto" tag in filename).
        manual = [p for p in vtt_files if ".auto." not in p.name]
        chosen = manual[0] if manual else vtt_files[0]
        return chosen.read_text(encoding="utf-8")


def _yaml_str(s: str) -> str:
    """Quote string for safe YAML inclusion."""
    return json.dumps(s, ensure_ascii=False)


def _yaml_list(items: list) -> str:
    return "[" + ", ".join(_yaml_str(str(x)) for x in items) + "]"


def assemble_source_markdown(
    *,
    meta: dict,
    cues: list[VttCue],
    transcription: str,
    fetched_iso: str,
) -> str:
    """Build the full archived-source markdown (frontmatter + body)."""
    upload = meta["upload_date"]  # YYYYMMDD
    published = f"{upload[0:4]}-{upload[4:6]}-{upload[6:8]}"
    duration = int(meta["duration"])
    duration_human = format_timestamp(duration)

    chapter_lines = []
    for ch in meta.get("chapters") or []:
        title = ch.get("title", "")
        start = int(ch.get("start_time", 0))
        chapter_lines.append(f'  - {{ start: {start}, title: {_yaml_str(title)} }}')
    chapters_block = "chapters:\n" + ("\n".join(chapter_lines) if chapter_lines else "  []")

    fm = [
        "---",
        f"video_id: {meta['video_id']}",
        f"source_url: {meta['webpage_url']}",
        f"title: {_yaml_str(meta['title'])}",
        f"channel: {_yaml_str(meta['channel'])}",
        f"uploader_id: {_yaml_str(meta.get('uploader_id', ''))}",
        f"duration: {duration}",
        f"duration_human: {_yaml_str(duration_human)}",
        f"published: {published}",
        f"language: {meta.get('language') or 'unknown'}",
        f"transcription: {transcription}",
        chapters_block,
        f"tags: {_yaml_list(meta.get('tags') or [])}",
        f"categories: {_yaml_list(meta.get('categories') or [])}",
        f"fetched: {fetched_iso}",
        "---",
        "",
        f"# {meta['title']}",
        "",
    ]
    body_lines = [f"[{format_timestamp(c.start)}] {c.text}" for c in cues]
    return "\n".join(fm + body_lines) + ("\n" if body_lines else "")


_WHISPER_LINE_RE = re.compile(
    r"^\[(\d{2}):(\d{2}):(\d{2})\.(\d{3})\s*-->\s*\d{2}:\d{2}:\d{2}\.\d{3}\]\s*(.*)$"
)


def whisper_available() -> bool:
    bin_path = os.environ.get("WHISPER_CPP_BIN")
    model_path = os.environ.get("WHISPER_MODEL")
    return bool(bin_path and model_path and Path(bin_path).exists() and Path(model_path).exists())


def parse_whisper_output(text: str) -> list[VttCue]:
    """Parse whisper.cpp default stdout format into cues."""
    cues: list[VttCue] = []
    for line in text.splitlines():
        m = _WHISPER_LINE_RE.match(line)
        if not m:
            continue
        h, mm, s, ms, body = m.groups()
        start = _vtt_time_to_seconds(h, mm, s, ms)
        body = body.strip()
        if body:
            cues.append(VttCue(start=start, text=body))
    return cues


def transcribe_with_whisper(url: str, timeout: int = 1800) -> list[VttCue]:
    """Download audio with yt-dlp and transcribe with whisper.cpp. Returns cues.

    Requires WHISPER_CPP_BIN and WHISPER_MODEL env vars and ffmpeg on PATH.
    """
    yt_dlp = _yt_dlp()
    if not find_program("ffmpeg"):
        raise YTFetchError("ffmpeg not on PATH (required for audio extraction)")
    bin_path = os.environ.get("WHISPER_CPP_BIN")
    model_path = os.environ.get("WHISPER_MODEL")
    if not (bin_path and model_path):
        raise YTFetchError("WHISPER_CPP_BIN and WHISPER_MODEL env vars not set")
    if not Path(bin_path).exists():
        raise YTFetchError(f"WHISPER_CPP_BIN not found: {bin_path}")
    if not Path(model_path).exists():
        raise YTFetchError(f"WHISPER_MODEL not found: {model_path}")

    with tempfile.TemporaryDirectory() as tmp:
        audio = os.path.join(tmp, "audio.wav")
        try:
            _run_yt_dlp(yt_dlp, [
                "-x", "--audio-format", "wav",
                "--no-warnings",
                "-o", os.path.join(tmp, "audio.%(ext)s"),
                url,
            ], timeout)
        except subprocess.CalledProcessError as e:
            raise YTFetchError(f"yt-dlp audio failed: {e.stderr.strip()[:500]}") from e
        except OSError as e:
            raise YTFetchError(_cannot_start(yt_dlp, e)) from e

        if not Path(audio).exists():
            raise YTFetchError("yt-dlp produced no audio.wav")

        try:
            proc = subprocess.run(
                [bin_path, "-m", model_path, "-f", audio, "-otxt", "-of", os.path.join(tmp, "out")],
                capture_output=True, text=True, timeout=timeout, check=True,
            )
        except subprocess.CalledProcessError as e:
            raise YTFetchError(f"whisper.cpp failed: {e.stderr.strip()[:500]}") from e

        # whisper.cpp -otxt writes <of>.txt with [HH:MM:SS.mmm --> HH:MM:SS.mmm]  text
        txt = Path(os.path.join(tmp, "out.txt"))
        if not txt.exists():
            # some whisper.cpp versions print to stdout
            return parse_whisper_output(proc.stdout)
        return parse_whisper_output(txt.read_text(encoding="utf-8"))


import datetime
import argparse


@dataclass(frozen=True)
class FetchResult:
    video_id: str
    title: str
    archive_path: Path
    transcription: str  # "captions" | "whisper-large-v3"
    duration: int


def fetch_to_archive(
    *,
    meta: dict,
    cues: list[VttCue],
    transcription: str,
    out_dir: Path,
    today: datetime.date,
    fetched_iso: str,
) -> FetchResult:
    """Write the archived source file. Pure I/O — no network."""
    out_dir.mkdir(parents=True, exist_ok=True)
    fname = archive_filename(today.isoformat(), meta["video_id"], meta["title"])
    target = out_dir / fname
    content = assemble_source_markdown(
        meta=meta, cues=cues, transcription=transcription, fetched_iso=fetched_iso,
    )
    target.write_text(content, encoding="utf-8")
    return FetchResult(
        video_id=meta["video_id"],
        title=meta["title"],
        archive_path=target,
        transcription=transcription,
        duration=int(meta["duration"]),
    )


def process_url(url: str, out_dir: Path, player_client: str | None = None) -> FetchResult:
    """End-to-end: URL → archived source file. Raises YTFetchError on failure."""
    video_id = normalize_url(url)
    # The checked id is all that reaches yt-dlp: on the pasted URL it would pick its own
    # video from `?v=A&v=B` or `/redirect?q=...&v=...`, and walk a whole `&list=`.
    url = f"https://www.youtube.com/watch?v={video_id}"
    meta = fetch_metadata(url, player_client=player_client)
    meta["video_id"] = video_id

    vtt = fetch_captions_vtt(url, langs=caption_langs(meta), player_client=player_client)
    if vtt:
        cues = parse_vtt(vtt)
        transcription = "captions"
    else:
        if not whisper_available():
            raise YTFetchError(
                "No captions and whisper.cpp not configured "
                "(set WHISPER_CPP_BIN and WHISPER_MODEL, install ffmpeg)"
            )
        cues = transcribe_with_whisper(url)
        transcription = "whisper-large-v3"

    if not cues:
        raise YTFetchError("Transcript fetch returned no content")

    return fetch_to_archive(
        meta=meta, cues=cues, transcription=transcription,
        out_dir=out_dir,
        today=datetime.date.today(),
        fetched_iso=datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch a YouTube video as a wiki source.")
    parser.add_argument("url", help="YouTube URL")
    parser.add_argument(
        "--out-dir", required=True, type=Path,
        help="Directory to write the archived source (e.g. content/_raw/processed/)",
    )
    parser.add_argument(
        "--player-client", default=None,
        help="yt-dlp youtube player_client (e.g. android) to bypass bot-check/DRM",
    )
    args = parser.parse_args(argv)

    try:
        result = process_url(args.url, args.out_dir, player_client=args.player_client)
    except YTUrlError as e:
        print(f"ERROR url: {e}", file=sys.stderr)
        return 2
    except YTFetchError as e:
        print(f"ERROR fetch: {e}", file=sys.stderr)
        return 3

    print(json.dumps({
        "video_id": result.video_id,
        "title": result.title,
        "archive_path": str(result.archive_path),
        "transcription": result.transcription,
        "duration": result.duration,
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
