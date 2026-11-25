"""Extract quantities with units and decide whether two sentences numerically diverge (R18)."""

import re
from dataclasses import dataclass

# unit -> (dimension, scale to the dimension's base, offset to the base)
_UNITS: dict[str, tuple[str, float, float]] = {
    "mg": ("mass", 1e-3, 0.0),
    "g": ("mass", 1.0, 0.0),
    "kg": ("mass", 1e3, 0.0),
    "µL": ("volume", 1e-6, 0.0),
    "μL": ("volume", 1e-6, 0.0),
    "uL": ("volume", 1e-6, 0.0),
    "mL": ("volume", 1e-3, 0.0),
    "L": ("volume", 1.0, 0.0),
    "kcal/mol": ("energy", 4.184, 0.0),
    "kJ/mol": ("energy", 1.0, 0.0),
    "eV": ("energy", 96.48533212, 0.0),
    "hartree": ("energy", 2625.4996394799, 0.0),
    "°C": ("temperature", 1.0, 273.15),
    "K": ("temperature", 1.0, 0.0),
    "%": ("percent", 1.0, 0.0),
}
_UNIT_ALT = "|".join(re.escape(u) for u in sorted(_UNITS, key=len, reverse=True))
_QTY_RE = re.compile(
    rf"(?<![\w.])(?P<pre>[v#]?)(?P<num>\d+(?:\.\d+){{0,2}})(?P<ord>st|nd|rd|th)?"
    rf"(?:\s*(?P<unit>{_UNIT_ALT})(?![A-Za-z0-9]))?",
)
_STEP_RE = re.compile(r"(?:step|steps|stage|phase|section|figure|table)\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class Quantity:
    """A number with an optional unit; ``base`` is the value in the dimension's base unit."""

    value: float
    unit: str | None
    dimension: str | None
    base: float | None


def extract_quantities(text: str) -> list[Quantity]:
    """Return the comparable numbers in ``text``.

    Ordinals (``Step 3``, ``#3``, ``3rd``), bare years 1900-2100 and versions
    (``v1.2``, ``1.2.3``) are ignored.
    """
    out: list[Quantity] = []
    for m in _QTY_RE.finditer(text):
        num, unit = m.group("num"), m.group("unit")
        if m.group("pre") or m.group("ord") or num.count(".") > 1:
            continue
        if _STEP_RE.search(text[: m.start()]):
            continue
        if unit is None and re.fullmatch(r"\d{4}", num) and 1900 <= int(num) <= 2100:
            continue
        value = float(num)
        if unit is None:
            out.append(Quantity(value, None, None, None))
            continue
        dim, scale, offset = _UNITS[unit]
        out.append(Quantity(value, unit, dim, value * scale + offset))
    return out


def numeric_divergence(claim: str, reference: str, rel_tol: float = 0.01) -> bool:
    """True when a claim quantity has same-dimension peers in ``reference`` and matches none.

    Two values match when their relative difference, in base units, is at most ``rel_tol``.
    """
    ref = [q for q in extract_quantities(reference) if q.dimension]
    for q in extract_quantities(claim):
        if not q.dimension:
            continue
        peers = [r for r in ref if r.dimension == q.dimension]
        if not peers:
            continue
        assert q.base is not None
        if all(
            abs(q.base - r.base) > rel_tol * max(abs(q.base), abs(r.base))  # type: ignore[operator]
            for r in peers
        ):
            return True
    return False
