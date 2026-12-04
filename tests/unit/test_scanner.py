"""The secret scanner: per-pattern tests, bounds, clean sources, no literals (OPR.0.3.0.2)."""

import random
import re
import time
from pathlib import Path

import pytest

from hakf.connectors.scanner import PATTERNS, SCANNER_VERSION, Hit, scan

REPO = Path(__file__).resolve().parents[2]
PATTERN_IDS = sorted({pid for pid, _rx in PATTERNS} | {"high_entropy", "oversize"})
FILL = "FAKE" * 16

# One near miss per pattern_id: close to the shape, below a bound or off a delimiter.
NEAR_MISS = {
    "slack_token": "xo" + "xb-short",
    "slack_app_token": "xa" + "pp-1-short",
    "slack_webhook": "https://hooks." + "slack.com/services/T0",
    "github_token": "gh" + "p_" + FILL[:35],
    "github_pat": "github" + "_pat_" + FILL[:21],
    "gitlab_pat": "gl" + "pat-" + FILL[:19],
    "anthropic_key": "sk" + "-ant-" + FILL[:8],
    "sk_key": "sk" + "-" + FILL[:19],
    "stripe_key": "sk" + "_live_" + FILL[:19],
    "hf_token": "hf" + "_" + FILL[:29],
    "aws_access_key": "AK" + "IA" + "A" * 15,
    "google_api_key": "AI" + "za" + FILL[:34],
    "npm_token": "np" + "m_" + FILL[:35],
    "pypi_token": "py" + "pi-AgE" + FILL[:49],
    "private_key": "-----BEGIN " + "PUBLIC KEY-----",
    "pem_body": "\n".join(["A" * 64, "B" * 64]),  # two lines, not three
    "jwt": "ey" + "Jabc.ey" + "Jabc.abc",
    "url_credentials": "https://user" + "@example.com/path",
    "high_entropy": "token=" + "a" * 40,  # long, but no entropy
    "oversize": "a" * (1024 * 1024),  # exactly the limit
}


def ids(text: str) -> set[str]:
    return {h.pattern_id for h in scan(text)}


def test_every_pattern_id_has_a_fixture(fake_tokens):
    assert set(fake_tokens) == set(PATTERN_IDS) == set(NEAR_MISS)
    assert SCANNER_VERSION == 1


@pytest.mark.parametrize("pattern_id", PATTERN_IDS)
def test_positive(fake_tokens, pattern_id):
    assert pattern_id in ids(fake_tokens[pattern_id])


@pytest.mark.parametrize("pattern_id", PATTERN_IDS)
def test_near_miss(pattern_id):
    assert pattern_id not in ids(NEAR_MISS[pattern_id])


@pytest.mark.parametrize("pattern_id", [p for p in PATTERN_IDS if p != "oversize"])
def test_a_token_inside_prose_is_found(fake_tokens, pattern_id):
    sep = "\n" if pattern_id == "pem_body" else " "  # the PEM rule is line-anchored
    text = f"before{sep}{fake_tokens[pattern_id]}{sep}after\n"
    assert pattern_id in ids(text)


def test_hit_is_offsets_only(fake_tokens):
    (hit, *_) = scan("xx " + fake_tokens["github_token"])
    assert (hit.start, hit.end) == (3, 3 + len(fake_tokens["github_token"]))
    assert set(Hit.__dataclass_fields__) == {"pattern_id", "start", "end"}
    assert fake_tokens["github_token"] not in repr(hit)


def test_oversize_is_not_scanned(fake_tokens):
    big = fake_tokens["github_token"] + "a" * (1024 * 1024)
    assert scan(big) == [Hit("oversize", 0, 0)]


def test_hex_entropy_fires_and_english_does_not():
    rnd = random.Random(7)
    assert "high_entropy" in ids("the token = " + rnd.randbytes(20).hex())
    assert "high_entropy" in ids(
        "Bearer " + "".join(rnd.choice("abcdefABCDEF0123456789") for _ in range(48))
    )
    assert not ids("the secret of the project is that every password change needs a review")
    assert not ids("token=" + "ab" * 20)  # a repeating run: entropy 1.0


@pytest.mark.parametrize(
    "prefix",
    ["access_token_secret=", "api_key_id=", "secret_hex=", "token=", "password: ", "Bearer "],
)
def test_hex_run_anywhere_in_the_window_fires(prefix):
    rnd = random.Random(11)
    run = rnd.randbytes(20).hex()
    assert "high_entropy" in ids(prefix + run)
    assert "high_entropy" in ids(prefix + run + "-x")
    assert "high_entropy" in ids(prefix + run.upper())


@pytest.mark.parametrize(
    "prefix",
    ["token=", "api_key=", "secret=", "token:", "token: ", 'token="', "token='", "Bearer "],
)
def test_base64_run_after_a_separator_fires(prefix):
    rnd = random.Random(23)
    run = "".join(
        rnd.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/")
        for _ in range(48)
    )
    assert "high_entropy" in ids(prefix + run)
    assert "high_entropy" in ids(prefix + run + "==")


def test_pem_body_with_crlf_lines(fake_tokens):
    assert "pem_body" in ids(fake_tokens["pem_body"].replace("\n", "\r\n") + "\r\n")


ADVERSARIAL = {
    "scheme_runs": "a://" * 10_000,
    "userinfo_colons": "x://" + "a:" * 20_000,
    "long_userinfo": "ab://" + "a" * 40_000,
    "dashes": "sk-" + "a-" * 20_000,
    "base64_lines": ("A" * 61 + "\n") * 600,
    "keywords": "token" * 8_000,
    "keyword_then_run": "key " + "A" * 40_000,
    "xox_runs": "xoxb-" * 8_000,
    "eyJ_runs": "eyJ" + "a" * 40_000,
    "spaces": " " * 40_000,
}


@pytest.mark.parametrize("name", sorted(ADVERSARIAL))
def test_adversarial_40kb_scans_under_half_a_second(name):
    text = ADVERSARIAL[name][:40_000]
    # CPU time: backtracking burns CPU, while wall time also counts waiting for one on a busy host.
    start = time.process_time()
    scan(text)
    assert time.process_time() - start < 0.5


def test_every_quantifier_is_bounded_at_512():
    for pid, rx in PATTERNS:
        bare = re.sub(r"\\.|\[[^\]]*\]", "", rx.pattern)  # drop escapes and character classes
        assert not re.search(r"[*+]|\{\d+,\}", bare), pid
        assert all(int(n) <= 512 for n in re.findall(r"\{\d+,(\d+)\}", rx.pattern)), pid


CLEAN_GLOBS = ("README.md", "CHANGELOG.md", "examples/**/*", "tests/fixtures/sources/**/*")


def test_documentation_examples_and_fixtures_scan_clean():
    found = []
    for pattern in CLEAN_GLOBS:
        for path in sorted(REPO.glob(pattern)):
            if path.is_file():
                found += [
                    f"{path.relative_to(REPO)}:{h.pattern_id}"
                    for h in scan(path.read_text(encoding="utf-8", errors="replace"))
                ]
    assert not found, f"scanner hits in clean sources (report, do not weaken a pattern): {found}"


FORBIDDEN = tuple(
    "".join(p) for p in (("xo", "xb-"), ("xa", "pp-"), ("gh", "p_"), ("github", "_pat_"))
)


def test_no_token_prefix_literal_in_src():
    offenders = [
        f"{path.relative_to(REPO)} has {lit!r}"
        for path in sorted((REPO / "src").rglob("*"))
        if path.is_file()
        and path.suffix in {".py", ".yaml", ".yml", ".md", ".json", ".toml", ".txt"}
        for lit in FORBIDDEN
        if lit in path.read_text(encoding="utf-8", errors="replace")
    ]
    assert not offenders, offenders


def test_the_no_leak_harness_catches_a_leak(tmp_path, fake_tokens, caplog, capsys, assert_no_leak):
    from _pytest.outcomes import Failed

    token = fake_tokens["github_token"]
    (tmp_path / "queue").mkdir()
    (tmp_path / "queue" / "x.txt").write_text("padding " + token)
    with pytest.raises(Failed) as err:
        assert_no_leak(tmp_path, token, caplog, capsys)
    assert token not in str(err.value) and "x.txt" in str(err.value)
    (tmp_path / "queue" / "x.txt").unlink()
    assert_no_leak(tmp_path, token, caplog, capsys)
    print(token)
    with pytest.raises(Failed):
        assert_no_leak(tmp_path, token, caplog, capsys)
    with pytest.raises(Failed):
        assert_no_leak(tmp_path, token, caplog, capsys, exceptions=[ValueError(token)])
