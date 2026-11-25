"""The README's source-authority list must match the Canon's precedence, in order (OPR.0.2.0.11)."""

import re
from pathlib import Path

import yaml

from hakf.core.canon import authority

REPO = Path(__file__).resolve().parents[2]
CONSTITUTION = REPO / "src" / "hakf" / "_data" / "canon" / "constitution.yaml"
README = REPO / "README.md"
HEADING = "## 🏛️ Source authority"


def _section() -> str:
    text = README.read_text(encoding="utf-8")
    assert HEADING in text, f"README has no {HEADING!r} section"
    body = text.split(HEADING, 1)[1]
    return re.split(r"^## ", body, maxsplit=1, flags=re.M)[0]


def _readme_list() -> list[tuple[str, int]]:
    return [
        (m.group(1), int(m.group(2)))
        for m in re.finditer(r"^\d+\. `([a-z_]+)` \((\d+)\)", _section(), flags=re.M)
    ]


def test_readme_authority_list_matches_the_canon_in_order() -> None:
    canon = yaml.safe_load(CONSTITUTION.read_text(encoding="utf-8"))["source_authority_precedence"]
    assert _readme_list() == list(canon.items())


def test_readme_authority_values_match_core_authority() -> None:
    for source_type, value in _readme_list():
        assert authority(source_type) == value


def test_readme_names_the_canon_file_as_the_source_of_truth() -> None:
    assert "source_authority_precedence" in _section()
    assert "constitution.yaml" in _section()


# -- v0.3.0 docs (OPR.0.3.0.12): scanner-clean placeholders and a runbook that names its files --

CHANGELOG = REPO / "CHANGELOG.md"
LIVE_FILES = ("test_slack_live.py", "test_github_live.py")


def _section_after(path: Path, heading: str) -> str:
    text = path.read_text(encoding="utf-8")
    assert heading in text, f"{path.name} has no {heading!r} section"
    body = text.split(heading, 1)[1]
    return re.split(r"^## ", body, maxsplit=1, flags=re.M)[0]


def test_docs_are_scanner_clean() -> None:
    """The secret scanner finds nothing in the README or the CHANGELOG (R324, US-330)."""
    from hakf.connectors.scanner import scan

    for path in (README, CHANGELOG):
        hits = scan(path.read_text(encoding="utf-8"))
        assert not hits, f"{path.name}: the scanner matched {[h.pattern_id for h in hits]}"


def test_the_scanner_would_see_a_real_shaped_placeholder() -> None:
    """The docs test is not vacuous: a token-shaped string built here does trip the scanner."""
    from hakf.connectors.scanner import scan

    fake = "xox" + "b-" + "0" * 12 + "-" + "a" * 12  # built, never a literal token
    assert [h.pattern_id for h in scan(fake)] == ["slack_token"]


def test_runbook_names_each_live_file_and_never_the_whole_directory() -> None:
    text = README.read_text(encoding="utf-8")
    for name in LIVE_FILES:
        assert f"tests/live/{name}" in text, f"the runbook never names {name}"
    for line in text.splitlines():
        if "pytest" in line and "tests/live" in line:
            assert not re.search(r"tests/live/?(\s|$|`)", line), f"whole-directory run: {line!r}"


def test_runbook_shows_env_var_names_not_values() -> None:
    section = _section_after(README, "## 🔬 Live run: v0.3.0 (TJ only)")
    for name in ("SLACK_BOT_TOKEN", "SLACK_APP_TOKEN", "GITHUB_TOKEN", "HAKF_ROOT"):
        assert name in section
    assigned = r"(SLACK_BOT_TOKEN|SLACK_APP_TOKEN|GITHUB_TOKEN)=\S*[A-Za-z0-9]{8}"
    assert not re.search(assigned, section)


def test_changelog_has_an_unreleased_0_3_0_block_with_the_out_note_and_no_bump() -> None:
    text = CHANGELOG.read_text(encoding="utf-8")
    unreleased = text.split("## [Unreleased]", 1)[1].split("\n## [0.", 1)[0]
    assert "### v0.3.0 (unreleased)" in unreleased
    block = unreleased.split("### v0.3.0 (unreleased)", 1)[1].split("\n### v0.2.0", 1)[0]
    assert "--out" in block and "working directory" in block
    assert "## [0.3.0]" not in text  # R311: the lead's release step renames it


def test_documented_cli_verbs_exist() -> None:
    """Every `hakf` verb the new README sections name is a real command (read from the CLI)."""
    from typer.testing import CliRunner

    from hakf.cli import app

    runner = CliRunner()
    for argv in (
        ["ingest", "--help"],
        ["watch", "slack", "--help"],
        ["quarantine", "list", "--help"],
        ["scan-secrets", "--help"],
        ["purge", "node", "--help"],
        ["purge", "source", "--help"],
        ["bench", "packet", "--help"],
    ):
        result = runner.invoke(app, argv)
        assert result.exit_code == 0, argv
    packet = runner.invoke(app, ["bench", "packet", "--help"]).output
    for flag in ("--under-ingest", "--baseline-for", "--load", "--out"):
        assert flag in packet


# -- round 2 (OPR.0.3.0.12): claims pinned to the code they describe --

PURGE = REPO / "src" / "hakf" / "store" / "purge.py"


def _text() -> str:
    return README.read_text(encoding="utf-8")


def test_slack_is_skipped_only_on_the_bot_token_and_the_docs_say_so() -> None:
    text = _text()
    assert "Slack polling is skipped only when the bot `token_env` variable is unset" in text
    assert "needs no extra" in text
    assert "A connector whose extra or token" not in text
    assert "A connector whose extra or token" not in CHANGELOG.read_text(encoding="utf-8")


def test_purge_plan_claim_matches_the_key_creation_wording() -> None:
    text = _text()
    assert "writes nothing, except creating the instance key if it is absent" in text
    assert "created on the first keyed use" in text
    assert "created on first hit" not in text
    assert "writes nothing\n" not in text.split("## 🧹 Purge", 1)[1].split("```", 2)[1]


def test_only_apply_is_documented_as_refused_in_an_agent_harness() -> None:
    text = _text()
    assert "`--apply` is refused in an agent harness" in text
    assert "**Refused in an agent harness.**" not in text


def test_every_printed_limit_is_in_the_readme_and_the_full_text_is_not_called_printed() -> None:
    text = _text()
    assert "a short form of these four; in full" in text
    assert "(printed after every apply)" not in text
    assert "tests/candidate_outputs/" in text.split("**Stated limits**", 1)[1]
    assert "LIMITS = (" in PURGE.read_text(encoding="utf-8")


def test_queue_state_gitignore_claim_is_scoped_to_this_repo() -> None:
    text = _text()
    assert "git-ignored only under this repository's `.gitignore`" in text
    assert "`hakf init` writes no" in text
    changelog = CHANGELOG.read_text(encoding="utf-8")
    assert "git-ignored only under this repository's `.gitignore`" in changelog
    assert "queue/state/" in (REPO / ".gitignore").read_text(encoding="utf-8")


def test_the_token_is_not_claimed_to_be_read_once() -> None:
    assert "reads the value once" not in _text()


def test_l1_description_matches_the_assertions_of_the_live_test() -> None:
    text = _text()
    live = (REPO / "tests" / "live" / "test_slack_live.py").read_text(encoding="utf-8")
    for needle in ('inbox_total"] > 0', "work_items", "source_tombstoned"):
        assert needle in live
    assert "drains them" not in text
    assert "`source_tombstoned` flag exist" in text


def test_pat_permissions_are_marked_unverified() -> None:
    text = _text()
    assert "not verified in GitHub's UI" in text
    assert "Contents if you also clone" not in text


def test_l3_command_uses_shell_variables_and_baseline_for_and_names_the_scan_gap() -> None:
    section = _section_after(README, "### L3: ingest-load benchmark").split("### L4", 1)[0]
    assert "RUN_ID=..." in section and '"tests/candidate_outputs/v0.3.0/$RUN_ID/' in section
    assert "--baseline-for v0.3.0" in section
    assert "Not covered by the automatic scan" in section
    assert "bench_packet_ingest.json" in section


def test_no_runbook_command_uses_an_angle_bracket_placeholder() -> None:
    """A pasted `<x>` is a shell redirection; code blocks use variables instead."""
    for block in re.findall(r"```bash\n(.*?)```", _text().split("## 🧹 Purge", 1)[1], flags=re.S):
        for line in block.splitlines():
            code = line.split("#", 1)[0]
            assert not re.search(r"<[A-Za-z][^>\n]*>", code), line
