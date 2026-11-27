"""Shared defaults: model ids and the Stage B triage thresholds."""

from typing import Any

NLI_MODEL = "dleemiller/ModernCE-base-nli"
NLI_MODEL_LARGE = "dleemiller/ModernCE-large-nli"


def _nli_entry() -> dict[str, Any]:
    """One per-model entry: native column order; the live calibration checks it (US-203)."""
    return {
        "temperature": 1.0,
        "label_order": ["contradiction", "entailment", "neutral"],
        "revision": None,
        "calibrated": None,
    }


#: Mirrors ``config/triage.yaml``; a test keeps the two equal.
TRIAGE_DEFAULTS: dict[str, Any] = {
    "retrieval": {"k": 5, "min_retrieval": 0.0},
    "nli": {
        "model": NLI_MODEL,
        "device": "cpu",
        "local_files_only": True,
        "batch_size": 16,
        "max_length": 1024,
        "models": {NLI_MODEL: _nli_entry(), NLI_MODEL_LARGE: _nli_entry()},
        "entail_threshold": 0.6,
        "contra_threshold": 0.5,
        "veto_band_hi": 0.9,
        "veto_threshold": 0.5,
    },
    "numeric_rel_tol": 0.01,
}

#: The only place model ids are written (US-012); everything else reads configuration.
JUDGE_MODEL_SONNET = "claude-sonnet-5-5"
JUDGE_MODEL_OPUS = "claude-opus-5-5"
JUDGE_MODEL_HAIKU = "claude-haiku-5-5"

#: The litellm provider prefix DSPy needs in front of a judge model id.
JUDGE_PROVIDER_PREFIX = "anthropic/"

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
