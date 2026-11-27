"""The shadow golden replay (R205): the §5.9 step tests run with mocks driving state.

The step functions of ``tests/integration/test_golden_slice.py`` are called as they are, in
order, outside pytest's collection. Nothing is copied from them and no assertion changes. Two
hooks add the shadow: the ``World`` carries a shadow-wrapped judge panel (steps 1-10), and its
``curate`` method first diffs Stage B routes between the mock and the live scorer.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from hakf.curate.nli import NLIScorer
from hakf.curate.triage import TriageConfig
from hakf.gates.judge import JudgeEnsemble
from hakf.gates.judge_config import build_ensemble, load_config
from hakf.live.route_diff import diff_routes
from hakf.live.shadow import ShadowSink, shadow_ensemble
from hakf.queue.flags import reset_rate_limiter
from tests.integration import test_golden_slice as golden_steps
from tests.integration.conftest import World, make_world


@dataclass
class ReplayResult:
    """What one replay recorded."""

    steps: list[str] = field(default_factory=list)
    route_rows: list[dict[str, Any]] = field(default_factory=list)
    shadow_records: list[dict[str, Any]] = field(default_factory=list)
    stage_b_steps: list[str] = field(default_factory=list)  # one entry per ``curate`` call


def _current_nodes(world: World) -> list:
    """The curator's index input: the latest version of each node that is still valid."""
    latest: dict[str, Any] = {}
    for node in sorted(world.nodes(), key=lambda n: n.version):
        latest[node.id] = node
    return [n for n in latest.values() if n.valid_to is None]


def run_shadow_replay(
    workdir: Path,
    *,
    live_scorer: NLIScorer,
    mock_cfg: TriageConfig,
    live_cfg: TriageConfig,
    live_panel: Callable[[Path], JudgeEnsemble],
) -> ReplayResult:
    """Run all 12 golden steps with mocks driving state and the live side recorded.

    Args:
        workdir: A scratch directory the replay owns (instances are created under it).
        live_scorer: The scorer shadowed at each Stage B point (the mock-vs-live diff).
        mock_cfg: Stage B thresholds for the mock side.
        live_cfg: Stage B thresholds for the live side.
        live_panel: Builds the live judge panel for an instance root (steps 1-10 only; step 11
            and 12 shadow the scorer only, D-206).

    Returns:
        The route-diff rows, the shadow judge records and the steps that ran.
    """
    result = ReplayResult()
    sink = ShadowSink()
    current = {"step": "step_00"}

    def instrument(world: World, with_judges: bool) -> World:
        if with_judges:
            mock_panel = build_ensemble(load_config(world.root))
            world.ensemble = shadow_ensemble(
                mock_panel, live_panel(world.root), sink, lambda: current["step"]
            )
        original = world.curate

        def curate(items, resolves=(), **kw):
            step = current["step"]
            texts = [(i.payload if hasattr(i, "payload") else dict(i))["text"] for i in items]
            result.route_rows += diff_routes(
                _current_nodes(world), texts, world.scorer, live_scorer, mock_cfg, live_cfg, step
            )
            result.stage_b_steps.append(step)
            return original(items, resolves, **kw)

        world.curate = curate  # type: ignore[method-assign]
        return world

    g = golden_steps
    real_make_world, real_bootstrap = g.make_world, g.bootstrap
    reset_rate_limiter()
    g.STATE.clear()
    golden = instrument(make_world(workdir / "golden" / "reaction-screening"), with_judges=True)

    def bootstrap(root, **kw):
        return real_bootstrap(root, ensemble=golden.ensemble, **kw)

    def make_shadowed_world(*a, **kw):  # steps 11-12: scorer shadowed, plain mock judges (D-206)
        return instrument(real_make_world(*a, **kw), with_judges=False)

    g.bootstrap, g.make_world = bootstrap, make_shadowed_world
    try:
        singles = sorted(
            n for n in vars(g) if n.startswith("test_step_") and not n.startswith("test_step_11")
        )
        for name in singles:
            current["step"] = name.removeprefix("test_")
            getattr(g, name)(golden)
            result.steps.append(current["step"])
        for i, template_id in enumerate(g.TEMPLATES):
            current["step"] = f"step_11_12:{template_id}"
            g.test_step_11_12_promotion_at_the_templates_own_threshold_then_demotion(
                template_id, workdir / f"promo-{i}"
            )
            result.steps.append(current["step"])
    finally:
        g.bootstrap, g.make_world = real_bootstrap, real_make_world
        g.STATE.clear()
    result.shadow_records = list(sink.records)
    return result
