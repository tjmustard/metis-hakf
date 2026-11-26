"""R1: record the golden shadow replay's judge cassettes (US-340). TJ runs it; it spends money.

``HAKF_LIVE=1 HAKF_CASSETTE_MODE=record uv run --extra judge pytest
tests/live/test_record_cassettes.py``. Everything that can fail before spend fails before the first
call and before anything is written. The plan, prior-run copy, chain-spend sum and completeness
check are pure functions, exercised offline by ``tests/unit/test_record_helpers.py``.
"""

import hashlib
import json
import math
import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import datetime, timezone
from functools import cache
from pathlib import Path
from typing import Any, NamedTuple

import pytest

from evals import cassette as cs
from hakf import __version__
from hakf.curate.nli import MockNLIScorer
from hakf.curate.triage import load_triage_config
from hakf.defaults import JUDGE_DEFAULTS
from hakf.gates.budget import (
    BudgetConfigError,
    get_budget_meter,
    load_prices,
    reset_budget_meter,
)
from hakf.gates.judge import JudgeEnsemble
from hakf.gates.judge_config import ENV_PREFIX, JudgeConfig
from hakf.gates.judge_dspy import DspyJudge
from hakf.live.outputs import scan_for_secrets, write_json
from hakf.live.preflight import check_dspy, check_prices
from tests.live.conftest import ENV_KEY, REPO, _git_sha
from tests.live.replay import run_shadow_replay

pytestmark = pytest.mark.live

ENV_PRIOR = "HAKF_CASSETTE_PRIOR_RUN"
CASSETTES = "cassettes"
COUNTS = ("hits", "misses", "invalid", "recorded", "refused_secret", "refused_host_path")


class Call(NamedTuple):
    """One planned judge call and the cassette that answers it."""

    judge_id: str
    model: str
    prompt_id: str
    cassette_id: str


# --- pure helpers (offline: no dspy, no key, no network) ------------------------------------------


def plan_calls(payloads: Iterable[str]) -> list[Call]:
    """Turn the canonical key payloads of a golden run into calls; repeats are kept."""
    calls = []
    for payload in payloads:
        key = json.loads(payload)
        cid = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        calls.append(Call(key["judge_id"], key["model"], key["prompt_id"], cid))
    return calls


def prior_run_dir(base: Path, run_id: str) -> Path:
    """Return the earlier run ``run_id`` under ``base``.

    Raises:
        ValueError: when ``run_id`` is not one path segment naming a run directory with cassettes.
    """
    if run_id in ("", ".", "..") or Path(run_id).name != run_id:
        raise ValueError(f"{ENV_PRIOR} must be one run id, not a path or empty")
    path = base / run_id
    if not (path / CASSETTES).is_dir():
        raise ValueError(f"{ENV_PRIOR} names no run with cassettes: {path}")
    return path


def chain_spend(run_usd: float, prior: Path | None) -> float:
    """Return this run's spend plus the prior run's ``chain_usd`` (R32-02).

    Raises:
        ValueError: when the prior run's spend is unknown; it is never counted as zero.
    """
    if prior is None:
        return round(run_usd, 6)
    path = prior / "cost.json"
    try:
        before = json.loads(path.read_text(encoding="utf-8"))["chain_usd"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError(f"no chain_usd readable from {path}") from exc
    if type(before) not in (int, float) or not math.isfinite(before) or before < 0:
        raise ValueError(f"{path}: chain_usd is not a spend")
    return round(run_usd + before, 6)


def copy_prior(calls: Sequence[Call], source: Path, target: Path, root: Path) -> list[str]:
    """Copy the planned cassettes of ``source`` that pass every load check; return their ids.

    The checks are ``CassetteJudge``'s own (name, ids, schema, judge, model, outcome, and the
    manifest when there is one), so a copied file is a hit in the new run. A file no planned call
    asks for stays behind.
    """
    copied = []
    for call in sorted(set(calls)):
        reader = cs.CassetteJudge(
            call.judge_id, call.model, call.prompt_id, source, mode="replay", root=root
        )
        if reader._load(call.cassette_id)[0] != "ok":
            continue
        relpath = Path(cs.judge_slug(call.judge_id)) / f"{call.cassette_id}.json"
        (target / relpath).parent.mkdir(parents=True, exist_ok=True)
        (target / relpath).write_bytes((source / relpath).read_bytes())
        copied.append(call.cassette_id)
    return sorted(copied)


def totals(judges: Iterable[cs.CassetteJudge]) -> dict[str, int]:
    """Sum the judges' counters."""
    judges = list(judges)
    return {name: sum(j.stats[name] for j in judges) for name in COUNTS}


def completeness(
    calls: int, stats: Mapping[str, int], errors: Sequence[Any], refusals: Sequence[Any]
) -> list[str]:
    """Return why the recording is incomplete; an empty list means every call has a cassette."""
    problems = []
    answered = stats["recorded"] + stats["hits"]
    if answered != calls:
        problems.append(f"recorded + hits = {answered}, expected {calls}")
    if stats["misses"]:
        problems.append(f"{stats['misses']} misses")
    if errors:
        problems.append(f"{len(errors)} judge errors")
    if refusals:
        problems.append(f"{len(refusals)} refused writes")
    return problems


def preflight(
    env: Mapping[str, str], sha: str | None, checks: Callable[[], list[str]]
) -> list[str]:
    """Return what must be fixed before any call. Only variable names are read for secrets."""
    problems = []
    if env.get(cs.ENV_MODE) != "record":
        problems.append(f"{cs.ENV_MODE} must be record")
    # an override would record cassettes that the offline replay calls stale
    problems += [
        f"unset {n}: cassettes use the default models" for n in env if n.startswith(ENV_PREFIX)
    ]
    if ENV_KEY not in env:
        problems.append(f"{ENV_KEY} is not set")
    if not sha:
        problems.append("no git sha: R2's manifest command needs it")
    return problems + checks()


# --- the live run ---------------------------------------------------------------------------------


def test_record_golden_cassettes(candidates_v032, tmp_path, capsys):
    cfg = JudgeConfig(backend="dspy", judges=JUDGE_DEFAULTS)
    prices = load_prices(REPO)
    models = sorted({model for _spec, model, _prompt in cs.golden_judges()})
    sha = _git_sha()
    # R208 and R230: everything that can fail before spend fails here, before any model call.
    problems = preflight(
        os.environ, sha, lambda: check_dspy() + check_prices(prices, models, os.environ)
    )
    reset_budget_meter()
    try:
        meter = get_budget_meter(REPO)
    except BudgetConfigError as exc:
        problems.append(str(exc))
    prior_id = os.environ.get(ENV_PRIOR)
    prior = None
    if prior_id is not None:
        try:
            prior = prior_run_dir(candidates_v032.parent, prior_id)
            chain_spend(0.0, prior)
        except ValueError as exc:
            problems.append(str(exc))
    assert problems == [], problems

    run_dir = candidates_v032
    cassettes = run_dir / CASSETTES
    calls = plan_calls(cs.golden_payloads(tmp_path / "plan"))
    cassettes.mkdir(parents=True)
    copied: list[str] = []
    judges: list[cs.CassetteJudge] = []
    records: list[dict[str, Any]] = []

    @cache
    def live_judge(spec_id: str, persona: str, model: str) -> DspyJudge:
        return DspyJudge(
            spec_id, persona, model, prices=prices, meter=meter, max_tokens=cfg.max_tokens
        )

    def panel(root: Path) -> JudgeEnsemble:
        # the copy needs this instance's root only to build the readers; ids are root-free
        copied.extend(copy_prior(calls, prior / CASSETTES, cassettes, root) if prior else [])
        judges.extend(
            cs.golden_panel(
                root,
                cassettes,
                lambda spec, model: lambda: live_judge(spec.id, spec.persona, model),
            )
        )
        assert all(j.mode == "record" for j in judges), "the wrapper is not in record mode"
        planned_hits = sum(call.cassette_id in copied for call in calls)
        with capsys.disabled():
            print(
                f"\nrun_id {run_dir.name}\n"
                f"planned calls {len(calls)} ({len({c.cassette_id for c in calls})} unique), "
                f"hits from the prior run {planned_hits}\n"
                f"per-run ceiling {meter.cap_usd} USD, "
                f"chain_usd so far {chain_spend(0.0, prior)}",
                flush=True,
            )
        return JudgeEnsemble(judges)

    triage = load_triage_config(REPO / "config" / "triage.yaml")
    run_info = {
        "run_id": run_dir.name,
        "started": datetime.now(timezone.utc).isoformat(),
        "hakf_version": __version__,
        "dspy_version": cs._dspy_version(),
        "git_sha": sha,
        "judge_models": models,
        "prior_run": prior_id,
        "mode": "record",
        "planned_calls": len(calls),
    }
    write_json(run_dir, "run.json", run_info)
    try:
        result = run_shadow_replay(
            tmp_path / "record",
            live_scorer=MockNLIScorer(),
            mock_cfg=triage,
            live_cfg=triage,
            live_panel=panel,
        )
        records = result.shadow_records
    finally:
        # written even when the run stops early: a later run needs this spend and these files
        report = meter.report()
        spent = report["spent_usd"]
        chain = chain_spend(spent, prior)
        stats = totals(judges)
        errors = [
            {"step": r["step"], "node_ref": r["node_ref"], **r["shadow"]}
            for r in records
            if r["shadow"]["outcome"] == "error"
        ]
        refusals = [refusal for j in judges for refusal in j.refusals]
        write_json(run_dir, "cost.json", {**report, "run_usd": spent, "chain_usd": chain})
        write_json(
            run_dir,
            "record_report.json",
            {
                "stats": stats,
                "errors": errors,
                "refusals": refusals,
                "ids": sorted(p.stem for p in cassettes.rglob("*.json")),
                "copied_from_prior": copied,
            },
        )
        with capsys.disabled():
            print(f"run_id {run_dir.name}: run_usd {spent}, chain_usd {chain}", flush=True)

    assert scan_for_secrets(run_dir, os.environ) == []
    assert completeness(len(calls), stats, errors, refusals) == []
