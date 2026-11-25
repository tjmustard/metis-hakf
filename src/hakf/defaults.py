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
