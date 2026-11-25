"""Stable chunking (R17): headings and paragraphs for Markdown, cues for VTT, paragraphs for text.

A chunk's hash covers its source id, section path and normalised text, so editing one paragraph
changes exactly one hash.
"""

import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any

from hakf.core.models import SourceEnvelope

_HEADING = re.compile(r"^(#{1,3})[ \t]+(.+?)[ \t#]*$")
_FENCE = re.compile(r"^\s*(```|~~~)")
_CUE_TIMING = re.compile(r"^\s*(\S+)\s+-->\s+(\S+)")
_VOICE = re.compile(r"<v(?:\.[^\s>]*)?\s+([^>]+)>")
_TAG = re.compile(r"</?[^>]+>")


@dataclass(frozen=True)
class Chunk:
    """One stable unit of a source. ``meta`` rides along into the work item, not the hash."""

    source_id: str
    section_path: str
    text: str
    chunk_hash: str
    meta: dict[str, Any] = field(default_factory=dict, compare=False, hash=False)


def normalise(text: str) -> str:
    r"""Strip ``\\r`` and trailing whitespace on every line, and blank lines at either end."""
    lines = [line.rstrip() for line in text.replace("\r", "").split("\n")]
    return "\n".join(lines).strip("\n")


def chunk_hash(source_id: str, section_path: str, text: str) -> str:
    """Return ``sha256(source_id NUL section_path NUL normalised_text)``."""
    material = f"{source_id}\x00{section_path}\x00{normalise(text)}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _make(source_id: str, section_path: str, text: str) -> Chunk | None:
    body = normalise(text)
    if not body.strip():
        return None
    return Chunk(source_id, section_path, body, chunk_hash(source_id, section_path, body))


def _paragraphs(lines: list[str]) -> list[str]:
    paragraphs: list[str] = []
    current: list[str] = []
    for line in lines:
        if line.strip():
            current.append(line)
        elif current:
            paragraphs.append("\n".join(current))
            current = []
    if current:
        paragraphs.append("\n".join(current))
    return paragraphs


def _strip_frontmatter(lines: list[str]) -> list[str]:
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return lines[i + 1 :]
    return lines


def chunk_markdown(source_id: str, text: str) -> list[Chunk]:
    """Split at H1-H3 headings, then blank-line paragraphs; ``section_path`` is "H1 > H2 > H3"."""
    lines = _strip_frontmatter(text.replace("\r", "").split("\n"))
    path: list[str] = []
    block: list[str] = []
    chunks: list[Chunk] = []
    in_fence = False

    def flush() -> None:
        for paragraph in _paragraphs(block):
            chunk = _make(source_id, " > ".join(path), paragraph)
            if chunk:
                chunks.append(chunk)
        block.clear()

    for line in lines:
        if _FENCE.match(line):
            in_fence = not in_fence
        heading = None if in_fence else _HEADING.match(line)
        if heading:
            flush()
            level = len(heading.group(1))
            del path[level - 1 :]
            path.extend([""] * (level - 1 - len(path)))  # a skipped level keeps its slot empty
            path.append(heading.group(2).strip())
        else:
            block.append(line)
    flush()
    return chunks


def chunk_text(source_id: str, text: str) -> list[Chunk]:
    """Split plain text by blank-line paragraph."""
    chunks = (_make(source_id, "", p) for p in _paragraphs(text.replace("\r", "").split("\n")))
    return [c for c in chunks if c]


def chunk_vtt(source_id: str, text: str) -> list[Chunk]:
    """Split VTT per cue, merging consecutive cues of one ``<v Name>`` speaker."""
    cues: list[tuple[str, str, str | None, str]] = []  # start, end, speaker, text
    for block in re.split(r"\n\s*\n", text.replace("\r", "")):
        lines = block.strip("\n").split("\n")
        timing = next((i for i, ln in enumerate(lines) if _CUE_TIMING.match(ln)), None)
        if timing is None:  # WEBVTT header, NOTE, STYLE
            continue
        match = _CUE_TIMING.match(lines[timing])
        assert match is not None
        body = "\n".join(lines[timing + 1 :])
        voice = _VOICE.search(body)
        speaker = voice.group(1).strip() if voice else None
        cues.append((match.group(1), match.group(2), speaker, _TAG.sub("", body).strip()))

    chunks: list[Chunk] = []
    i = 0
    while i < len(cues):
        start, end, speaker, body = cues[i]
        parts = [body]
        while speaker is not None and i + 1 < len(cues) and cues[i + 1][2] == speaker:
            i += 1
            end = cues[i][1]
            parts.append(cues[i][3])
        label = "\n".join(parts)
        chunk = _make(source_id, f"cue {start}-{end}", f"{speaker}: {label}" if speaker else label)
        if chunk:
            chunks.append(chunk)
        i += 1
    return chunks


def chunk_source(source_id: str, path: str, text: str) -> list[Chunk]:
    """Chunk ``text`` by the file suffix of ``path``: .md, .vtt, else plain text."""
    suffix = path.lower().rsplit(".", 1)[-1] if "." in path else ""
    if suffix == "md":
        return chunk_markdown(source_id, text)
    if suffix == "vtt":
        return chunk_vtt(source_id, text)
    return chunk_text(source_id, text)


# github:<owner>/<repo>@<sha>, #<n>, #<n>/c<comment id>, #<n>/r<review comment id> (§5.4)
_GITHUB_ID = re.compile(
    r"^github:[^/#@]+/[^/#@]+(?:@(?P<sha>[0-9a-f]{40,64})|#(?P<n>[0-9]+)(?:/(?P<k>[cr])(?P<id>[0-9]+))?)$"
)


def chunk_github(env: SourceEnvelope) -> list[Chunk]:
    """Return the one chunk of a GitHub envelope; ``section_path`` names what it is (R315)."""
    match = _GITHUB_ID.fullmatch(env.source_id)
    if match is None:
        return chunk_source(env.source_id, env.path, env.text)
    if match["sha"]:
        section = f"commit {match['sha'][:12]}"
    elif match["k"] == "c":
        section = f"comment {match['id']}"
    elif match["k"] == "r":
        section = f"review {match['id']}"
    else:
        section = f"issue #{match['n']}"
    chunk = _make(env.source_id, section, env.text)
    return [chunk] if chunk else []


# slack:<team_id>/<channel>/<thread_ts> (§5.4)
_SLACK_ID = re.compile(r"^slack:[^/]+/[^/]+/[0-9.]+$")
#: A Slack ``ts`` is ``<epoch seconds>.<sequence>``; it also becomes a section path.
_SLACK_TS = re.compile(r"^[0-9]{1,12}\.[0-9]{1,9}$")


def chunk_slack(env: SourceEnvelope) -> list[Chunk]:
    """Return one chunk per message of a Slack thread envelope (R315).

    The envelope text is canonical JSON lines, one ``{ts, user, text}`` per message sorted by ts.
    A chunk's text is the message text and its ``section_path`` is ``msg <ts>``. A line that is not
    a JSON object with a valid ``ts`` is skipped, never echoed.
    """
    if _SLACK_ID.fullmatch(env.source_id) is None:
        return chunk_source(env.source_id, env.path, env.text)
    chunks: list[Chunk] = []
    for line in env.text.split("\n"):
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if not isinstance(message, dict):
            continue
        ts, text = message.get("ts"), message.get("text")
        if not isinstance(ts, str) or _SLACK_TS.fullmatch(ts) is None or not isinstance(text, str):
            continue
        chunk = _make(env.source_id, f"msg {ts}", text)
        if chunk:
            chunks.append(chunk)
    return chunks


def chunk_envelope(env: SourceEnvelope) -> list[Chunk]:
    """Chunk an envelope by ``source_type`` first, then by the unchanged path-suffix dispatch.

    ``github`` goes to ``chunk_github`` and ``slack`` to ``chunk_slack``, each only for its own
    source-id prefix, so a ``local_fs`` root that is merely labelled ``github`` or ``slack`` keeps
    its suffix chunking.
    """
    if env.source_type == "github" and env.source_id.startswith("github:"):
        return chunk_github(env)
    if env.source_type == "slack" and env.source_id.startswith("slack:"):
        return chunk_slack(env)
    return chunk_source(env.source_id, env.path, env.text)
