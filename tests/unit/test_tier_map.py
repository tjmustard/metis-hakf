"""The tier map and the offline timing script (OPR.0.3.1.7, US-320, R31-17).

No test here runs pytest again or asserts a duration.
"""

import ast
import re
import subprocess
import sys
from pathlib import Path

from evals import time_offline

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "evals" / "time_offline.py"
README = REPO / "README.md"
HEADING = "## 🚦 Test tiers"


def _section() -> str:
    text = README.read_text(encoding="utf-8")
    assert HEADING in text, f"README has no {HEADING!r} section"
    return re.split(r"^## ", text.split(HEADING, 1)[1], maxsplit=1, flags=re.M)[0]


def test_time_offline_imports_only_the_standard_library() -> None:
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "no relative imports"
            modules.add((node.module or "").split(".")[0])
    # sys.stdlib_module_names is 3.10+, the project's floor.
    assert modules and modules <= sys.stdlib_module_names, modules - sys.stdlib_module_names


def test_print_paths_runs_isolated() -> None:
    done = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), "--print-paths"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines() == list(time_offline.TIER_A_FAST_PATHS)


def test_every_fast_path_exists() -> None:
    assert time_offline.TIER_A_FAST_PATHS
    for path in time_offline.TIER_A_FAST_PATHS:
        assert (REPO / path).is_file(), path


def test_readme_path_list_equals_the_module_constant() -> None:
    listed = re.findall(r"^- `(tests/[^`]+\.py)`$", _section(), flags=re.M)
    assert listed == list(time_offline.TIER_A_FAST_PATHS)


def test_readme_and_pyproject_name_every_tier() -> None:
    section = _section()
    pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    for text in (section, pyproject):
        for name in ("Tier A", "Tier A-fast", "Tier B", "Tier C"):
            assert name in text
    assert "uv run python -m evals.time_offline" in section
    assert "`extras` belongs to no tier" in section
    assert "extras belongs to no tier" in pyproject


def test_parse_summary_reads_a_canned_closing_line() -> None:
    output = "....s..\n1426 passed, 57 skipped, 2 warnings in 100.12s (0:01:40)\n"
    assert time_offline.parse_summary(output) == {
        "passed": 1426,
        "skipped": 57,
        "warnings": 2,
        "pytest_s": 100.12,
    }


def test_parse_summary_reads_failures_and_a_banner_line() -> None:
    output = "===== 1 failed, 3 passed, 1 xfailed in 5.12s =====\n"
    assert time_offline.parse_summary(output) == {
        "failed": 1,
        "passed": 3,
        "xfailed": 1,
        "pytest_s": 5.12,
    }


def test_parse_summary_without_a_summary_line_is_empty() -> None:
    assert time_offline.parse_summary("ERROR: file or directory not found\n") == {}
