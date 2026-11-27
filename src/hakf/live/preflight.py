"""Pre-spend checks (R208, R230): every function returns its mismatches and raises nothing."""

import inspect
from typing import Any

from hakf.gates.budget import ENV_ACCEPT_UNVERIFIED, PriceTable

CROSS_ENCODER_KWARGS = (
    "token",
    "local_files_only",
    "revision",
    "trust_remote_code",
    "device",
    "max_length",
)


def _signature_missing(callable_: Any, wanted: tuple[str, ...]) -> list[str]:
    """Return the names in ``wanted`` that ``callable_``'s signature does not name.

    A ``**kwargs`` catch-all does not count: it may swallow a name instead of forwarding it.
    """
    try:
        params = inspect.signature(callable_).parameters
    except (TypeError, ValueError) as exc:
        return [f"signature unreadable: {type(exc).__name__}"]
    return [name for name in wanted if name not in params]


def check_cross_encoder(cross_encoder: Any = None) -> list[str]:
    """Return the missing ``CrossEncoder.__init__`` kwargs, or a note when it cannot be imported."""
    try:
        if cross_encoder is None:
            from sentence_transformers import CrossEncoder as cross_encoder
        init = cross_encoder.__init__
    except Exception as exc:  # noqa: BLE001 - preflight reports, never raises
        return [f"CrossEncoder unavailable: {type(exc).__name__}"]
    return [
        f"CrossEncoder.__init__ lacks {n}" for n in _signature_missing(init, CROSS_ENCODER_KWARGS)
    ]


def check_dspy(dspy: Any = None) -> list[str]:
    """Return what this ``dspy`` lacks: ``LM(cache=, max_tokens=)`` and a usage path."""
    try:
        if dspy is None:
            import dspy
        lm = dspy.LM
    except Exception as exc:  # noqa: BLE001 - preflight reports, never raises
        return [f"dspy unavailable: {type(exc).__name__}"]
    out = [f"dspy.LM lacks {n}" for n in _signature_missing(lm.__init__, ("cache", "max_tokens"))]
    prediction = getattr(dspy, "Prediction", None)
    has_usage = hasattr(prediction, "get_lm_usage") or "track_usage" in _context_names(dspy)
    if not has_usage:
        out.append("dspy has no usage path (Prediction.get_lm_usage or track_usage)")
    if not out:  # probing a signature already known to be wrong would only add noise
        out.extend(_check_native_route(dspy))
    return out


def _check_native_route(dspy: Any) -> list[str]:
    """Prove the judge's ``anthropic/`` route is native: no litellm, no anthropic SDK (R232).

    Builds the LM only, so there is no request. dspy 3.5.0 does not read a key at construction,
    so any exception here is a real mismatch; it is reported by type name only, since the text
    of an exception could carry a credential.
    """
    import sys

    from hakf.defaults import JUDGE_PROVIDER_PREFIX

    before = set(sys.modules)
    try:
        dspy.LM(JUDGE_PROVIDER_PREFIX + "preflight-probe", cache=False, max_tokens=1)
    except Exception as exc:  # noqa: BLE001 - preflight reports, never raises
        return [f"{JUDGE_PROVIDER_PREFIX} route probe failed: {type(exc).__name__}"]
    new = set(sys.modules) - before
    out = []
    if "litellm" in new:
        out.append(f"{JUDGE_PROVIDER_PREFIX} route needs litellm")
    if "anthropic" in new:
        out.append(f"{JUDGE_PROVIDER_PREFIX} route needs the anthropic SDK")
    return out


def _context_names(dspy: Any) -> set[str]:
    """Return the settings names ``dspy.context`` is documented to take, when readable."""
    try:
        names = set(inspect.signature(dspy.context).parameters)
        names |= set(getattr(getattr(dspy, "settings", None), "__dict__", {}))
    except Exception:  # noqa: BLE001 - unreadable means "no evidence"
        return set()
    return names


def check_prices(
    prices: PriceTable, models: list[str], env: dict[str, str] | None = None
) -> list[str]:
    """Name every judge model that is missing, non-positive, or unverified without the override.

    ``HAKF_ACCEPT_UNVERIFIED_PRICES`` waives only ``unverified``; it never admits a price
    that is not positive (R230).
    """
    import os

    env = os.environ if env is None else env
    problems: list[str] = []
    for model in sorted(set(models)):
        price = prices.price(model)
        if price is None:
            problems.append(f"{model}: no price")
        elif price.input <= 0 or price.output <= 0:
            problems.append(f"{model}: non-positive price")
        elif price.unverified and env.get(ENV_ACCEPT_UNVERIFIED) != "1":
            problems.append(f"{model}: unverified price")
    return problems
