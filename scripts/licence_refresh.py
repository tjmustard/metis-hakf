"""Propose licence allowlist entries for locked packages that have none.

Network-allowed: run by hand or through the ``live`` test. It prints proposed TOML entries with
``reviewed_by = "proposed"`` and never writes ``licenses/allowlist.toml``. A person (or the build
seat, with evidence) turns each proposal into a reviewed entry.
"""

import json
import re
import sys
import urllib.request
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 floor
    import tomli as tomllib

ROOT = Path(__file__).resolve().parent.parent

# A classifier names one licence only when it appears here. Anything else (``BSD License``,
# ``Other/Proprietary License``, a bare GPL/LGPL, ``Public Domain``) needs the LICENSE file.
CLASSIFIER_SPDX = {
    "License :: OSI Approved :: MIT License": "MIT",
    "License :: OSI Approved :: MIT No Attribution License (MIT-0)": "MIT-0",
    "License :: OSI Approved :: Apache Software License": "Apache-2.0",
    "License :: OSI Approved :: ISC License (ISCL)": "ISC",
    "License :: OSI Approved :: Python Software Foundation License": "PSF-2.0",
    "License :: OSI Approved :: Mozilla Public License 2.0 (MPL 2.0)": "MPL-2.0",
    "License :: OSI Approved :: The Unlicense (Unlicense)": "Unlicense",
    "License :: OSI Approved :: zlib/libpng License": "Zlib",
    "License :: OSI Approved :: Boost Software License 1.0 (BSL-1.0)": "BSL-1.0",
    "License :: CC0 1.0 Universal (CC0 1.0) Public Domain Dedication": "CC0-1.0",
}

# The legacy ``license`` field is free text, so it is trusted only when every operand is a
# licence id this policy knows. ``BSD`` and ``PSF`` are not SPDX ids and fall through to the file.
KNOWN_SPDX = {
    "MIT", "MIT-0", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "ISC", "0BSD", "Zlib",
    "PSF-2.0", "Python-2.0", "CNRI-Python", "BSL-1.0", "CC0-1.0", "Unlicense", "HPND", "MIT-CMU",
    "MPL-2.0",
}  # fmt: skip

_TOKEN = re.compile(r"\s*(\(|\)|[A-Za-z0-9][A-Za-z0-9.+-]*)")
_KEYWORDS = {"AND", "OR", "WITH"}


def normalise(name: str) -> str:
    """Return the PEP 503 normalised project name."""
    return re.sub(r"[-_.]+", "-", name).lower()


def public_version(version: str) -> str:
    """Strip the PEP 440 local segment: ``2.15.0+cpu`` becomes ``2.15.0``."""
    return version.split("+", 1)[0]


def tokenise_spdx(expr: str) -> list[str] | None:
    """Split an SPDX expression into tokens, or return None if it has stray characters."""
    tokens, pos = [], 0
    while pos < len(expr):
        if not expr[pos:].strip():
            break
        match = _TOKEN.match(expr, pos)
        if not match:
            return None
        tokens.append(match.group(1))
        pos = match.end()
    return tokens


def parse_spdx(expr: str):
    """Parse an SPDX licence expression into a nested tuple tree, or None if it is invalid.

    Leaves are licence ids (str). Nodes are ``("AND" | "OR", [children])``. A ``WITH`` exception
    collapses to its base licence. Grammar: ``or := and (OR and)*``, ``and := atom (AND atom)*``,
    ``atom := ID [WITH ID] | "(" or ")"``.
    """
    tokens = tokenise_spdx(expr)
    if not tokens:
        return None
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def is_id(tok):
        return tok is not None and tok not in _KEYWORDS and tok not in "()"

    def parse_or():
        nonlocal pos
        kids = [parse_and()]
        while peek() == "OR":
            pos += 1
            kids.append(parse_and())
        return kids[0] if len(kids) == 1 else ("OR", kids)

    def parse_and():
        nonlocal pos
        kids = [parse_atom()]
        while peek() == "AND":
            pos += 1
            kids.append(parse_atom())
        return kids[0] if len(kids) == 1 else ("AND", kids)

    def parse_atom():
        nonlocal pos
        tok = peek()
        if tok == "(":
            pos += 1
            node = parse_or()
            if peek() != ")":
                raise ValueError("missing )")
            pos += 1
            return node
        if not is_id(tok):
            raise ValueError(f"unexpected {tok!r}")
        pos += 1
        if peek() == "WITH":
            pos += 1
            if not is_id(peek()):
                raise ValueError("WITH needs an exception id")
            pos += 1
        return tok

    try:
        tree = parse_or()
    except ValueError:
        return None
    return tree if pos == len(tokens) else None


def spdx_operands(tree) -> set[str]:
    """Return every licence id that appears in a parsed SPDX tree."""
    if isinstance(tree, str):
        return {tree}
    return set().union(*(spdx_operands(kid) for kid in tree[1]))


def locked_packages(lock: Path) -> list[tuple[str, str]]:
    """Return ``(name, version)`` for every locked package except hakf itself."""
    data = tomllib.loads(lock.read_text(encoding="utf-8"))
    return [
        (p["name"], p["version"])
        for p in data.get("package", [])
        if p["name"] != "hakf" and "version" in p
    ]


def allowlisted(path: Path) -> set[tuple[str, str]]:
    """Return the normalised ``(name, version)`` pairs already present in the allowlist."""
    if not path.exists():
        return set()
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return {(normalise(p["name"]), p["version"]) for p in data.get("package", [])}


def fetch_info(name: str, version: str) -> dict:
    """Fetch the PyPI JSON ``info`` block for one release (the public version)."""
    url = f"https://pypi.org/pypi/{name}/{public_version(version)}/json"
    with urllib.request.urlopen(url, timeout=30) as resp:  # noqa: S310 - fixed https host
        return json.load(resp)["info"]


def choose_spdx(info: dict) -> tuple[str, str]:
    """Pick ``(spdx, evidence)`` from PyPI metadata in the fixed order, else UNKNOWN/needs-file."""
    expr = (info.get("license_expression") or "").strip()
    if expr and parse_spdx(expr) is not None:
        return expr, "pypi:license_expression"
    legacy = (info.get("license") or "").strip()
    tree = parse_spdx(legacy) if legacy and "\n" not in legacy else None
    if tree is not None and spdx_operands(tree) <= KNOWN_SPDX:
        return legacy, "pypi:license"
    classifiers = [c for c in info.get("classifiers", []) if c.startswith("License ::")]
    if len(classifiers) == 1 and classifiers[0] in CLASSIFIER_SPDX:
        return CLASSIFIER_SPDX[classifiers[0]], "pypi:classifier"
    return "UNKNOWN", "needs-file"


def propose(name: str, version: str, info: dict) -> str:
    """Render one proposed TOML entry; a local-segment version always needs the wheel's file."""
    spdx, evidence = choose_spdx(info)
    note = ""
    if "+" in version:
        # The PyPI page describes the public build, not this one.
        spdx, evidence = "UNKNOWN", "needs-file"
        note = f"  # local build: read the wheel's METADATA, not PyPI {public_version(version)}"
    return (
        "[[package]]\n"
        f'name = "{name}"\n'
        f'version = "{version}"\n'
        f'spdx = "{spdx}"{note}\n'
        f'evidence = "{evidence}"\n'
        'reviewed_by = "proposed"\n'
        'date = "proposed"\n'
    )


def main() -> int:
    """Print proposals for every locked ``(name, version)`` with no allowlist entry."""
    have = allowlisted(ROOT / "licenses" / "allowlist.toml")
    for name, version in locked_packages(ROOT / "uv.lock"):
        if (normalise(name), version) in have:
            continue
        try:
            print(propose(name, version, fetch_info(name, version)))
        except OSError as exc:
            print(f"# {name} {version}: fetch failed: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
