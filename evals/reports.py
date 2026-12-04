"""Write an eval report to ``tests/candidate_outputs/<version>/<run_id>/<name>.json`` (US-303).

Candidate outputs wait for a person; nothing here may land in ``tests/fixtures/`` or anywhere else.
"""

from pathlib import Path

from evals.schemas import JudgeEvalReport, NLIEvalReport, UXEvalReport
from hakf.live.outputs import scan_for_secrets, write_json

REPO = Path(__file__).resolve().parents[1]
CANDIDATES = Path("tests") / "candidate_outputs"
FIXTURES = Path("tests") / "fixtures"

Report = NLIEvalReport | JudgeEvalReport | UXEvalReport


class ReportTargetError(ValueError):
    """The resolved report path is not under ``tests/candidate_outputs/``."""


def _under(path: Path, parent: Path) -> bool:
    return path == parent or parent in path.parents


def write_report(
    report: Report, version: str, run_id: str, *, base: Path | str | None = None
) -> Path:
    """Write ``report`` as sorted JSON and return its path.

    ``base`` is the directory that holds ``tests/`` (the repository root by default). Raises
    ``ReportTargetError`` when the resolved target is under ``tests/fixtures/`` or is not under
    ``tests/candidate_outputs/``, and ``ValueError`` when the written file holds an env secret.
    """
    root = Path(base).resolve() if base is not None else REPO
    candidates = (root / CANDIDATES).resolve()
    run_dir = (candidates / version / run_id).resolve()
    if _under(run_dir, (root / FIXTURES).resolve()) or not _under(run_dir, candidates):
        raise ReportTargetError(f"refusing to write outside {CANDIDATES}: {run_dir}")
    if run_dir.parent.parent != candidates:
        raise ReportTargetError("version and run_id must each be one path segment")
    path = write_json(run_dir, f"{report.report_name}.json", report.model_dump(mode="json"))
    hits = scan_for_secrets(run_dir)
    if hits:
        path.unlink()
        raise ValueError(f"report held a secret value and was removed: {hits}")
    return path
