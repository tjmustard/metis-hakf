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
