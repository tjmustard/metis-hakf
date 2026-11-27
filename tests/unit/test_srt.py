"""SRT chunking (OPR.0.3.0.7): per cue, speaker merges, malformed counted."""

import re
import time
from pathlib import Path

import pytest

from hakf.connectors.chunking import chunk_source, chunk_srt, chunk_srt_stats
from hakf.connectors.config import DEFAULT_INCLUDE

SOURCES = Path(__file__).resolve().parents[1] / "fixtures" / "sources"

#: Chunk hashes of the pre-existing fixtures under source id "s"; a drift here is a regression.
PINNED = {
    "release.md": [
        "7cb2f81617d4e757ef033e8aeae0f73ff2c2bedbb7debe4645f6dcc82c2f21fe",
        "83143d09db2cd1224207bbbeac03a4e4a95d9812ca635f1c814b50720ff10bc0",
        "d170d67c3f6044d8a1273cad35513a39b79bc61d06d1144a17fc36150cdf204f",
        "cbac1f907099f14e6162bd11fd8e581ea66114260f79f305ac44e5d4ff2884a8",
    ],
    "notes.txt": [
        "fcabda0197b00a54fd83bd2a0d6c49193cd65ec7f5f804d77786b536605c5a3a",
        "eb7c68825f28abbf3f6cefa1a35997f5e93852caaae43bd5cd510eaeac6d15b1",
    ],
    "meeting.vtt": [
        "6b3a02aea98ddd82acc9fb19d82d23ff1136ff90a146581ec663fcbffecfa618",
        "8280138137fa342768d00cc494f2e03caf07a5e7354c63b3ee842e02f703d9bb",
    ],
}


def _fixture(name: str) -> str:
    return (SOURCES / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", sorted(PINNED))
def test_existing_chunk_hashes_unchanged(name):
    chunks = chunk_source("s", name, _fixture(name))
    assert [c.chunk_hash for c in chunks] == PINNED[name]


def test_srt_per_cue_with_speaker_merge():
    chunks = chunk_srt("s", _fixture("meeting.srt"))
    assert [c.section_path for c in chunks] == [
        "cue 00:00:01,000-00:00:05,000",
        "cue 00:00:05,000-00:00:08,500",
        "cue 00:00:09,000-00:00:10,000",
    ]
    assert chunks[0].text == "Alice: We should ship on Friday.\nAfter the audit passes."
    assert chunks[1].text == "Bob: Agreed, the audit comes first.\nIt is a synthetic sample."
    assert chunks[2].text == "No speaker on this cue."


def test_dispatch_by_suffix_and_default_include():
    text = _fixture("meeting.srt")
    assert chunk_source("s", "a/Meeting.SRT", text) == chunk_srt("s", text)
    assert "**/*.srt" in DEFAULT_INCLUDE


def test_crlf_bom_and_dot_milliseconds_chunk_the_same():
    base = _fixture("meeting.srt")
    expected = [(c.section_path, c.text) for c in chunk_srt("s", base)]
    crlf = "﻿" + base.replace("\n", "\r\n")
    assert [(c.section_path, c.text) for c in chunk_srt("s", crlf)] == expected
    dotted = re.sub(r"(\d),(\d{3})", r"\1.\2", base)
    got = chunk_srt("s", dotted)
    assert [c.text for c in got] == [t for _, t in expected]
    assert got[0].section_path == "cue 00:00:01.000-00:00:05.000"


def test_malformed_blocks_are_counted_not_raised():
    text = (
        "1\n00:00:01,000 --> 00:00:02,000\nGood cue.\n\n"
        "2\nnot a timing line\nSECRET-LOOKING TEXT\n\n"
        "3\n00:00:03,000 --> 00:00:04\nbad end stamp\n\n"
        "4\n00:00:05,000 --> 00:00:06,000\n\n"
        "just stray text\n\n"
        "5\n00:00:07,000 --> 00:00:08,000\nAnother good cue.\n"
    )
    chunks, malformed = chunk_srt_stats("s", text)
    assert [c.text for c in chunks] == ["Good cue.", "Another good cue."]
    assert malformed == 4
    assert chunk_srt("s", text) == chunks


def test_empty_and_whitespace_inputs():
    assert chunk_srt_stats("s", "") == ([], 0)
    assert chunk_srt_stats("s", "﻿\n\n  \n") == ([], 0)


def test_indexless_block_is_accepted():
    chunks = chunk_srt("s", "00:00:01,000 --> 00:00:02,000\nNo index line.\n")
    assert [c.text for c in chunks] == ["No index line."]


def test_chunk_hash_is_stable_and_text_sensitive():
    a = chunk_srt("s", _fixture("meeting.srt"))
    b = chunk_srt("s", _fixture("meeting.srt"))
    assert [c.chunk_hash for c in a] == [c.chunk_hash for c in b]
    edited = chunk_srt("s", _fixture("meeting.srt").replace("Friday", "Monday"))
    assert [c.chunk_hash for c in edited][1:] == [c.chunk_hash for c in a][1:]
    assert edited[0].chunk_hash != a[0].chunk_hash


ADVERSARIAL = {
    "huge_cue": "1\n00:00:01,000 --> 00:00:02,000\n" + "word " * 8_000,
    "huge_speaker": "1\n00:00:01,000 --> 00:00:02,000\n" + "A" * 40_000 + ": x\n",
    "colon_runs": "1\n00:00:01,000 --> 00:00:02,000\n" + ": " * 20_000,
    "malformed_timestamps": ("1\n00:00:0" + "1" * 40_000 + " --> 00:00:02,000\nx\n"),
    "no_blank_lines": "1\n00:00:01,000 --> 00:00:02,000\nx\n" * 2_000,
    "many_blank_lines": "\n" * 40_000,
    "whitespace_blank_lines": ("1\n00:00:01,000 --> 00:00:02,000\nx\n" + " \n" * 20_000),
    "arrows": "-->" * 13_000,
    "many_tiny_blocks": "a\n\n" * 13_000,
}


@pytest.mark.parametrize("name", sorted(ADVERSARIAL))
def test_adversarial_input_parses_under_half_a_second(name):
    text = ADVERSARIAL[name][:40_000]
    start = time.perf_counter()
    chunk_srt_stats("s", text)
    assert time.perf_counter() - start < 0.5


def test_errors_and_stats_never_echo_text():
    chunks, malformed = chunk_srt_stats("s", "1\nHUSH-HUSH-CANARY\nmore\n")
    assert chunks == [] and malformed == 1
    assert "CANARY" not in repr(malformed)
