---
id: OPR.0.3.0.7
slice: 07-transcript-srt
mission: release-0.3.0
status: active
stage: wip
verified: "2026-11-25 against scaffold (hyper_scope slice create)"
created: "2026-11-25"
intent: "Add an in-house SRT chunker beside the VTT one (per cue, speaker merges, malformed blocks counted not raised) and .srt in the local_fs default include, leaving every existing chunker output unchanged."
depends_on: []
hacf_schema: 1
hacf_type: MiniPRD
hacf_status: executed
node_id: hakf_connectors
parent: null
hacf_touches: [src/hakf/connectors/chunking.py, src/hakf/connectors/config.py, tests/unit/test_srt.py, "tests/fixtures/sources/**", spec/compiled/architecture.yml]
hacf_oracle: [[env, "UV_OFFLINE=1", uv, run, "--frozen", pytest, "-q"], [env, "UV_OFFLINE=1", "UV_PROJECT_ENVIRONMENT=.venv-extras", uv, run, "--frozen", "--extra", slack, "--extra", github, pytest, "-q", "-m", extras], [uv, run, "--frozen", ruff, check, .], [uv, run, "--frozen", ruff, format, "--check", .]]
lore_refs: []
hacf_legacy_source: null
hacf_legacy_order: null
---

# MiniPRD: SRT transcript chunker

## Intent

Add an in-house SRT chunker beside the VTT one, splitting per cue and merging consecutive cues of one
`Name:` speaker as `chunk_vtt` does, skipping and counting malformed blocks, and add `.srt` to the
`local_fs` default include without changing any existing chunker's output.

Context the builder needs:
- **Authority:** mission `SPEC.md` §3 slice 7, US-320; `pysrt` is not adopted.
- **Ledger:** `hakf_connectors` (`src/hakf/connectors/chunking.py`, `src/hakf/connectors/config.py`
  `DEFAULT_INCLUDE`, new `tests/unit/test_srt.py`, `tests/fixtures/sources/**` for one synthetic
  `.srt`).
- **Code facts:** `chunk_vtt` and the suffix dispatch are in `chunking.py:140-147`; `DEFAULT_INCLUDE =
  ["**/*.md", "**/*.txt", "**/*.vtt"]` (`config.py:8`).

## 1. The Confidence Mandate

**Score: 9/10.** A small parser mirroring tested code. Held back: SRT variants in the wild (BOM,
CRLF, comma vs dot milliseconds); the parser accepts all three and the tests cover them.

## Mini-requirements

1. `chunk_srt(source_id, text) -> list[Chunk]`: blocks separated by blank lines (`\n` or `\r\n`, a
   leading BOM stripped); index line, `HH:MM:SS,mmm --> HH:MM:SS,mmm` (comma or dot), text lines.
   `section_path: cue <start>-<end>` in the VTT format `chunk_vtt` uses. Consecutive cues whose text
   starts with the same `Name:` speaker merge as in `chunk_vtt`.
2. Malformed blocks are skipped and counted (a module-level counter returned by a
   `chunk_srt_stats` helper or a return field the builder chooses), never raised.
3. The suffix dispatch gains `srt`; `DEFAULT_INCLUDE` gains `"**/*.srt"`.
4. Tests: a synthetic SRT (CRLF and BOM variants), the speaker merge, a malformed block counted, and a
   pin that the `.md`, `.txt` and `.vtt` fixtures' chunk hashes are unchanged.

## 3. Implementation Plan (Task List)

- [x] Task 1: failing tests (including the hash pin).
- [x] Task 2: `chunk_srt`, dispatch, include. Run the oracle.

## 4. The Negative Space (Constraints)

- **DO NOT** add `pysrt` or any dependency.
- **DO NOT** change `chunk_markdown`, `chunk_text` or `chunk_vtt` output.
- **DO NOT** raise on a malformed block.

## Proof contract

- [ ] SRT files chunk per cue with speaker merges; malformed blocks are counted (tests).
- [ ] Existing chunk hashes are unchanged (test).
- [ ] The oracle exits 0.

## Source material

- `missions/release-0.3.0/SPEC.md` US-320
- `src/hakf/connectors/chunking.py`, `src/hakf/connectors/config.py:8`

## Intent visual

N/A (non-visual slice).

## Status

- compiled

## Dependencies

- None in code; ordered after slice 6 because slices 5 and 6 edit `chunking.py` first. Slice 8 lists
  it as a dependency for the `hakf ingest` default include.
