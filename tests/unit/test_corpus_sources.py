"""Corpus paper sources, ATTRIBUTION and NOTICE (US-308, US-309, US-314; R31-04, R31-21, R31-24).

Offline: reads the allowlist, the paper-source files and the attribution files under
`examples/chem-cat-opt-v1/`. It makes no request and holds no paper text.
"""

import re
from pathlib import Path

import pytest
import yaml

from hakf.curate.quantities import extract_quantities

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 floor
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[2]
INSTANCE = ROOT / "examples" / "chem-cat-opt-v1"
PAPERS = INSTANCE / "sources" / "papers"
SOURCES = tomllib.loads((ROOT / "licenses" / "corpus_sources.toml").read_text(encoding="utf-8"))[
    "source"
]

FRONT_FIELDS = ("doi", "citation", "licence", "version", "changes")
CHANGES = "facts restated by the HAKF authors; quotes verbatim"
STATUSES = {"verified", "refused", "mismatch", "tj-verified"}
CHECKED_BY = {"agent:build-execute (pending TJ review)", "tj-reviewed", "tj-verified"}
ATTRIBUTION_FIELDS = (
    "authors",
    "title",
    "venue",
    "doi",
    "uri",
    "version used",
    "copyright_notice",
    "licence",
    "licence_url",
    "warranty",
    "adaptation",
    "landing-page check",
)
LANDING_PARTS = ("final URL", "HTTP status", "matched licence", "checked at", "checked_by")
MAX_QUOTE_WORDS = 40
MAX_QUOTES_PER_DOI = 5
MOL_MINUS = re.compile(r"mol(?:−|-)1")


def _split(path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), f"{path.name}: no frontmatter"
    head, body = text[4:].split("\n---\n", 1)
    return yaml.safe_load(head), body


def _papers():
    return sorted(PAPERS.glob("*.md"))


def _quotes(body):
    """Return each blockquote (consecutive `> ` lines) as one string."""
    quotes, current = [], []
    for line in body.splitlines():
        if line.startswith(">"):
            current.append(line.lstrip("> ").strip())
        elif current:
            quotes.append(" ".join(current))
            current = []
    if current:
        quotes.append(" ".join(current))
    return quotes


def _without_quotes(body):
    return "\n".join(line for line in body.splitlines() if not line.startswith(">"))


def _attribution_sections():
    text = (INSTANCE / "ATTRIBUTION.md").read_text(encoding="utf-8")
    sections = {}
    for chunk in re.split(r"^## ", text, flags=re.MULTILINE)[1:]:
        doi, _, rest = chunk.partition("\n")
        fields = {}
        for line in rest.splitlines():
            m = re.match(r"- ([^:]+): (.*)$", line)
            if m:
                fields[m.group(1)] = m.group(2)
        sections[doi.strip().lower()] = fields
    return sections


# --- (a) the three DOI sets agree -----------------------------------------------------------


def test_doi_sets_agree():
    allow = {s["doi"].lower() for s in SOURCES}
    attribution = set(_attribution_sections())
    sources = {_split(p)[0]["doi"].lower() for p in _papers()}
    assert len(allow) == 10
    assert allow == attribution == sources


def test_every_doi_has_a_source_file():
    per_doi = {}
    for p in _papers():
        per_doi.setdefault(_split(p)[0]["doi"].lower(), []).append(p.name)
    assert all(len(v) >= 1 for v in per_doi.values())
    # the held-back gap-closing source (R31-16): a second file of one allowlisted DOI
    assert any(len(v) >= 2 for v in per_doi.values())


# --- (b) allowlist state --------------------------------------------------------------------


def test_no_pending_entries_and_allowed_values():
    for s in SOURCES:
        assert s["status"] != "pending-source-check", s["doi"]
        assert s["status"] in STATUSES, s["doi"]
        assert s["checked_by"] in CHECKED_BY, s["doi"]
        for field in (
            "final_url",
            "matched_licence",
            "title_match",
            "first_author_match",
            "version",
        ):
            assert s[field], f"{s['doi']}: {field} empty"
        assert s["checked_at"].endswith("Z")
        assert s["http_status"] > 0


def test_no_mismatch_doi_in_corpus():
    mismatched = {s["doi"].lower() for s in SOURCES if s["status"] == "mismatch"}
    in_corpus = set(_attribution_sections()) | {_split(p)[0]["doi"].lower() for p in _papers()}
    assert not (mismatched & in_corpus)


def test_verified_entries_matched_by_title_and_author():
    for s in SOURCES:
        if s["status"] in ("verified", "tj-verified"):
            assert s["title_match"] == "match" and s["first_author_match"] == "match", s["doi"]
            assert "creativecommons.org/licenses/by/" in s["matched_licence"], s["doi"]


# --- (c) ATTRIBUTION sections ---------------------------------------------------------------


def test_attribution_sections_have_every_field():
    by_doi = {s["doi"].lower(): s for s in SOURCES}
    for doi, fields in _attribution_sections().items():
        missing = [f for f in ATTRIBUTION_FIELDS if not fields.get(f)]
        assert not missing, f"{doi}: {missing}"
        assert fields["doi"].lower() == doi
        assert fields["uri"] == f"https://doi.org/{fields['doi']}"
        assert fields["warranty"] == "No warranties are given; see the licence."
        assert fields["adaptation"] == "Adapted: facts restated, quotes verbatim."
        assert fields["licence"] == by_doi[doi]["licence"]
        assert fields["licence_url"] == by_doi[doi]["licence_url"]
        for part in LANDING_PARTS:
            assert part in fields["landing-page check"], f"{doi}: {part}"
        assert by_doi[doi]["final_url"] in fields["landing-page check"]


def test_gee_is_cc_by_3_unported():
    fields = _attribution_sections()["10.1039/d5dd00220f"]
    assert fields["licence"] == "CC BY 3.0 Unported"
    assert fields["licence_url"] == "https://creativecommons.org/licenses/by/3.0/"


# --- (d), (e), (f) paper sources ------------------------------------------------------------


def test_frontmatter_fields_present():
    for p in _papers():
        front, body = _split(p)
        for field in FRONT_FIELDS:
            assert front.get(field), f"{p.name}: {field}"
        assert front["changes"] == CHANGES, p.name
        assert body.strip(), p.name


def test_quote_budget():
    per_doi = {}
    for p in _papers():
        front, body = _split(p)
        for q in _quotes(body):
            assert len(q.split()) <= MAX_QUOTE_WORDS, f"{p.name}: quote of {len(q.split())} words"
            per_doi[front["doi"].lower()] = per_doi.get(front["doi"].lower(), 0) + 1
    assert per_doi, "no quotes at all"
    assert all(n <= MAX_QUOTES_PER_DOI for n in per_doi.values()), per_doi


def test_no_mol_minus_one_outside_quotes():
    for p in _papers():
        front, body = _split(p)
        assert not MOL_MINUS.search(_without_quotes(body)), p.name
        assert not MOL_MINUS.search(str(front)), p.name


def test_required_reference_values_present():
    """The two values slice 06's G3b(a) needs parse with a dimension (R31-03, R31-04a)."""
    kalita = " ".join(_without_quotes(_split(PAPERS / "kalita-aimnet2-nse.md")[1]).split())
    assert "ωB97M-D3(BJ) single-point" in kalita and "intrinsic-reaction-coordinate" in kalita
    mad = [q for q in extract_quantities(kalita) if q.value == 1.17]
    assert [(q.unit, q.dimension) for q in mad] == [("kcal/mol", "energy")]
    pennel = " ".join(_without_quotes(_split(PAPERS / "pennel-bax.md")[1]).split())
    assert "soluble yield of only 20 %" in pennel
    pct = [q for q in extract_quantities(pennel) if q.value == 20.0]
    assert [(q.unit, q.dimension) for q in pct] == [("%", "percent")]


def test_no_governance_text_in_paper_sources():
    forbidden = ("owner_role", "decision_authority", "escalate", "sign-off", "approval gate")
    for p in _papers():
        body = _without_quotes(_split(p)[1]).lower()
        for word in forbidden:
            assert word not in body, f"{p.name}: {word}"


# --- (g) NOTICE -----------------------------------------------------------------------------


def test_notice_statements():
    text = " ".join((INSTANCE / "NOTICE").read_text(encoding="utf-8").split())
    assert "ATTRIBUTION.md" in text
    assert "under their own Creative Commons Attribution (CC BY) licences" in text
    assert "not under the MIT licence of this repository" in text
    assert "No endorsement by the authors or publishers of those papers is implied." in text


@pytest.mark.parametrize("name", ["ATTRIBUTION.md", "NOTICE"])
def test_attribution_files_are_not_empty(name):
    assert (INSTANCE / name).read_text(encoding="utf-8").strip()
