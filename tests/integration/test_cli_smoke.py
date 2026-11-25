"""The CLI smoke: init, validate and status on a tmp root, and a TTY-less approve."""

import pytest
from typer.testing import CliRunner

import hakf.cli as cli
from hakf.instance import init_instance
from hakf.store.git_markdown import GitMarkdownStore
from tests.integration.conftest import confirm_yes

runner = CliRunner()


def hakf(*args):
    return runner.invoke(cli.app, [str(a) for a in args])


@pytest.fixture
def person(monkeypatch):
    """Stand in for a person at a terminal: the confirmer is injected, never bypassed."""
    monkeypatch.setattr(cli, "TTYConfirmer", lambda detail="": confirm_yes)


def test_init_validate_and_status_exit_zero(tmp_path, person):
    root = tmp_path / "inst"
    init = hakf("init", root)
    assert init.exit_code == 0, init.output
    validate = hakf("validate", "--root", root)
    assert validate.exit_code == 0, validate.output
    assert validate.output.rstrip().endswith("valid")
    status = hakf("status", "--root", root)
    assert status.exit_code == 0, status.output
    assert "revision: 0" in status.output


def test_approve_without_a_terminal_exits_non_zero(tmp_path):
    root = tmp_path / "inst"
    init_instance(root, "human:test-steward", confirm_yes)
    GitMarkdownStore.init(root)
    result = hakf("approve", "bundle:none", "--root", root)  # the real TTYConfirmer: no terminal
    assert result.exit_code != 0
    assert "interactive terminal" in result.output
