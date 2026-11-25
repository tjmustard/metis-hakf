"""Shared defaults: model ids and the Stage B triage thresholds."""

from typing import Any

NLI_MODEL = "dleemiller/ModernCE-base-nli"

#: Mirrors ``config/triage.yaml``; a test keeps the two equal.
TRIAGE_DEFAULTS: dict[str, Any] = {
    "retrieval": {"k": 5, "min_retrieval": 0.0},
    "nli": {
        "temperature": 1.0,
        "entail_threshold": 0.6,
        "contra_threshold": 0.5,
        "veto_band_hi": 0.9,
        "veto_threshold": 0.5,
        # Native column order of the cross-encoder adapter's model.
        "label_order": ["contradiction", "entailment", "neutral"],
    },
    "numeric_rel_tol": 0.01,
}

#: The only place model ids are written (US-012); everything else reads configuration.
JUDGE_MODEL_SONNET = "claude-sonnet-5-5"
JUDGE_MODEL_OPUS = "claude-opus-5-5"
JUDGE_MODEL_HAIKU = "claude-haiku-5-5"

#: Default judge panel: ``(id, persona, model)``. ``judges.yaml`` and env vars override ``model``.
JUDGE_DEFAULTS: list[dict[str, str]] = [
    {
        "id": "judge:schema-auditor",
        "persona": "SchemaProvenanceAuditor",
        "model": JUDGE_MODEL_SONNET,
    },
    {
        "id": "judge:contradiction-critic",
        "persona": "ContradictionCritic",
        "model": JUDGE_MODEL_OPUS,
    },
    {
        "id": "judge:kinetic-reviewer",
        "persona": "KineticCompletenessReviewer",
        "model": JUDGE_MODEL_HAIKU,
    },
]

#: A persona with no ``model`` in ``judges.yaml`` falls back to this one.
PERSONA_DEFAULT_MODEL: dict[str, str] = {d["persona"]: d["model"] for d in JUDGE_DEFAULTS}
