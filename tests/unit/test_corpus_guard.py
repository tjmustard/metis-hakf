"""Corpus licence guard (US-305..US-307, R31-15, R31-21).

Scans `git ls-files -co --exclude-standard -- examples evals` for denylisted DOIs, DOIs not in the
corpus allowlist, `terray` content, and for PDFs anywhere in the repo. Hermetic: no network, and it
skips with a stated reason when there is no git checkout. Self-tests build their strings at runtime
from the denylist file, so this module never holds a denylisted id itself.
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 floor
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[2]
SCOPE_DIRS = ("examples", "evals")
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"'<>\])]+")
STATUSES = {"pending-source-check", "verified", "refused", "mismatch", "tj-verified"}
SOURCE_STR_FIELDS = (
    "doi",
    "citation",
    "licence",
    "licence_url",
    "landing_url",
    "final_url",
    "status",
    "matched_licence",
    "title_match",
    "first_author_match",
    "version",
    "checked_at",
    "checked_by",
)
DENY_FIELDS = ("stem", "ids", "reason", "licence", "source")
TERRAY = "ter" + "ray"


def _load(name):
    return tomllib.loads((ROOT / "licenses" / name).read_text(encoding="utf-8"))


DENY = _load("doi_denylist.toml")["deny"]
SOURCES = _load("corpus_sources.toml")["source"]


# --- scanner helpers -------------------------------------------------------------------------


def normalise(raw):
    """Cut at ? or #, decode %2F, strip trailing .,;:, lower-case (mission 5.4)."""
    cut = re.split(r"[?#]", raw, maxsplit=1)[0]
    cut = re.sub(r"%2f", "/", cut, flags=re.IGNORECASE)
    return cut.rstrip(".,;:").lower()


def dois_in(line):
    """Every normalised DOI in one line. %2F is decoded first so an encoded prefix slash matches."""
    decoded = re.sub(r"%2f", "/", line, flags=re.IGNORECASE)
    return [normalise(m) for m in DOI_RE.findall(decoded)]


def denied_hit(line, deny):
    """The denylist entry a line trips (stem prefix of a DOI, or a bare id anywhere), else None."""
    low = line.lower()
    found = dois_in(line)
    for entry in deny:
        if any(d.startswith(entry["stem"].lower()) for d in found):
            return entry
        if any(i.lower() in low for i in entry["ids"]):
            return entry
    return None


class NoGit(Exception):
    """No .git directory or no git binary: the repo-level checks cannot run."""


def _git(root, *args):
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, check=True, text=True
    ).stdout


def require_git(root):
    """The one guard every repo-level check shares: a .git directory and a git binary."""
    if not (Path(root) / ".git").exists():
        raise NoGit("no .git directory")
    if shutil.which("git") is None:
        raise NoGit("no git binary on PATH")


def scope_files(root):
    """Files in scope: `git ls-files -co --exclude-standard -- examples evals`."""
    require_git(root)
    out = _git(root, "ls-files", "-co", "--exclude-standard", "--", *SCOPE_DIRS)
    return [Path(root) / p for p in out.splitlines() if p]


def scope_or_skip(root):
    try:
        return scope_files(root)
    except NoGit as exc:
        pytest.skip(f"corpus guard needs a git checkout: {exc}")


def read_scope(files, root):
    """(relative path, text) per UTF-8 file in scope, and the count of binary files skipped."""
    texts, binary = [], 0
    for path in files:
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            binary += 1
            continue
        texts.append((path.relative_to(root).as_posix(), text))
    return texts, binary


def scan_text(texts, deny, allowed, mismatched):
    """Findings as 'file:line: message' for DOIs, denylisted ids and Terray content."""
    findings = []
    for rel, text in texts:
        for n, line in enumerate(text.splitlines(), 1):
            where = f"{rel}:{n}"
            if TERRAY in line.lower():
                findings.append(f"{where}: Terray content")
            hit = denied_hit(line, deny)
            if hit:
                findings.append(f"{where}: denylisted {hit['stem']} ({hit['licence']})")
                continue
            for doi in dois_in(line):
                if doi not in allowed:
                    findings.append(f"{where}: DOI not in the corpus allowlist: {doi}")
                elif doi in mismatched:
                    findings.append(f"{where}: allowlist entry marked mismatch: {doi}")
    return findings


def pdf_findings(root):
    """Any tracked *.pdf anywhere (git ls-files), or any *.pdf on disk under examples/ or evals/."""
    require_git(root)
    found = [
        f"tracked PDF: {p}"
        for p in _git(root, "ls-files").splitlines()
        if p.lower().endswith(".pdf")
    ]
    for d in SCOPE_DIRS:
        base = Path(root) / d
        if base.is_dir():
            found += [
                f"PDF on disk: {p.relative_to(root).as_posix()}"
                for p in sorted(base.rglob("*"))
                if p.is_file() and p.suffix.lower() == ".pdf"
            ]
    return found


def allowed_set(sources):
    return {normalise(s["doi"]) for s in sources}


def mismatch_set(sources):
    return {normalise(s["doi"]) for s in sources if s["status"] == "mismatch"}


# --- schema of the two TOML files ----------------------------------------------------------


def test_denylist_schema():
    assert DENY, "denylist must not be empty"
    for entry in DENY:
        assert set(entry) == set(DENY_FIELDS), entry
        assert entry["stem"].startswith("10.") and entry["stem"] == entry["stem"].lower()
        assert isinstance(entry["ids"], list) and entry["ids"]
        assert all(isinstance(i, str) and i for i in entry["ids"])
        for field in ("reason", "licence", "source"):
            assert isinstance(entry[field], str) and entry[field]
        assert "NC-ND" in entry["licence"]


def test_allowlist_schema():
    assert SOURCES, "allowlist must not be empty"
    for s in SOURCES:
        missing = (set(SOURCE_STR_FIELDS) | {"http_status"}) - set(s)
        assert not missing, f"{s.get('doi')}: missing {sorted(missing)}"
        for field in SOURCE_STR_FIELDS:
            assert isinstance(s[field], str), f"{s['doi']}: {field} must be a string"
        assert isinstance(s["http_status"], int) and not isinstance(s["http_status"], bool)
        assert s["status"] in STATUSES, f"{s['doi']}: status {s['status']!r}"
        assert s["doi"] == normalise(s["doi"]) and DOI_RE.fullmatch(s["doi"]), s["doi"]
        assert s["landing_url"] == f"https://doi.org/{s['doi']}"
        assert s["licence"].startswith("CC BY") and "NC" not in s["licence"]
        assert s["licence_url"].startswith("https://creativecommons.org/licenses/by/")


def test_allowlist_dois_unique():
    dois = [normalise(s["doi"]) for s in SOURCES]
    assert len(dois) == len(set(dois))


def test_allowlist_and_denylist_are_disjoint():
    for entry in DENY:
        for s in SOURCES:
            assert not normalise(s["doi"]).startswith(entry["stem"].lower())
            assert not any(i.lower() in s["doi"].lower() for i in entry["ids"])


# --- self-tests on synthetic strings -------------------------------------------------------


def _forms(entry):
    """Each denylisted form the spec names, built at runtime from the denylist entry."""
    stem, bid = entry["stem"], entry["ids"][0]
    return {
        "slash-v1": f"{stem}/v1",
        "slash-v2": f"{stem}/v2",
        "underscore-v2": f"{stem}_v2",
        "dash-v2": f"{stem}-v2",
        "dot-v1": f"{stem}.v1",
        "upper": stem.upper(),
        "upper-v2": f"{stem.upper()}_V2",
        "bare-id": f"see {bid} for details",
        "bare-id-upper": f"see {bid.upper()}",
        "url-query": f"https://doi.org/{stem}?utm_source=x#frag",
        "url-pct": f"https://doi.org/{stem.replace('/', '%2F')}?x=1",
        "url-pct-lower": f"https://doi.org/{stem.replace('/', '%2f')}",
        "trailing-punct": f"({stem}_v1).",
    }


@pytest.mark.parametrize("entry", DENY, ids=[e["ids"][0][:14] for e in DENY])
@pytest.mark.parametrize("form", list(_forms(DENY[0])))
def test_every_denylisted_form_is_caught(entry, form, tmp_path):
    line = _forms(entry)[form]
    assert denied_hit(line, DENY) is entry
    (tmp_path / "examples").mkdir()
    (tmp_path / "examples" / "a.md").write_text(f"x\n{line}\n", encoding="utf-8")
    texts, _ = read_scope([tmp_path / "examples" / "a.md"], tmp_path)
    findings = scan_text(texts, DENY, allowed_set(SOURCES), set())
    assert findings and findings[0].startswith("examples/a.md:2: denylisted"), findings


def test_clean_text_is_not_flagged():
    for line in ("no doi here", "version v2 and v1 and chemrxiv", "10.1234 is not a DOI"):
        assert denied_hit(line, DENY) is None
        assert dois_in(line) == []


def test_normalisation_forms():
    assert normalise("10.1038/ABC-1?x=1#y") == "10.1038/abc-1"
    assert normalise("10.1038%2FABC.") == "10.1038/abc"
    assert normalise("10.1038/abc;,.") == "10.1038/abc"
    assert dois_in("https://doi.org/10.1038%2Fabc%2Fdef?q=1") == ["10.1038/abc/def"]
    assert dois_in("see (10.1038/abc), and [10.1039/xyz].") == ["10.1038/abc", "10.1039/xyz"]


def test_allowlisted_doi_in_url_forms_passes(tmp_path):
    doi = SOURCES[0]["doi"]
    lines = [
        f"https://doi.org/{doi}",
        f"https://doi.org/{doi.upper()}?x=1#y",
        f"{doi.replace('/', '%2F')}.",
        f"({doi}),",
    ]
    texts = [("evals/a.md", "\n".join(lines))]
    assert scan_text(texts, DENY, allowed_set(SOURCES), set()) == []


def test_non_allowlisted_doi_fails_with_file_and_line(tmp_path):
    texts = [("evals/a.md", "ok\nsee 10.9999/not-in-the-list.\n")]
    findings = scan_text(texts, DENY, allowed_set(SOURCES), set())
    assert findings == ["evals/a.md:2: DOI not in the corpus allowlist: 10.9999/not-in-the-list"]


def test_mismatch_entry_fails_while_its_doi_is_in_scope():
    sources = [dict(s) for s in SOURCES]
    sources[0]["status"] = "mismatch"
    doi = sources[0]["doi"]
    texts = [("examples/a.md", f"cites {doi}\n")]
    findings = scan_text(texts, DENY, allowed_set(sources), mismatch_set(sources))
    assert findings == [f"examples/a.md:1: allowlist entry marked mismatch: {doi}"]
    assert (
        scan_text(
            [("examples/a.md", "no doi\n")], DENY, allowed_set(sources), mismatch_set(sources)
        )
        == []
    )


def test_terray_content_fails_case_insensitively():
    for text in (f"a {TERRAY} b", f"a {TERRAY.upper()} b", f"{TERRAY.title()}"):
        findings = scan_text([("evals/n.md", text)], DENY, allowed_set(SOURCES), set())
        assert findings == ["evals/n.md:1: Terray content"], findings


def _git_repo(path):
    subprocess.run(["git", "init", "-q", str(path)], check=True, capture_output=True)
    return path


needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="no git binary")


@needs_git
def test_tracked_pdf_anywhere_fails(tmp_path):
    repo = _git_repo(tmp_path)
    (repo / "docs").mkdir()
    (repo / "docs" / "Paper.PDF").write_bytes(b"%PDF-1.4\n")
    subprocess.run(["git", "-C", str(repo), "add", "docs/Paper.PDF"], check=True)
    assert pdf_findings(repo) == ["tracked PDF: docs/Paper.PDF"]


@needs_git
def test_untracked_pdf_on_disk_under_scope_fails(tmp_path):
    repo = _git_repo(tmp_path)
    (repo / "evals" / "deep").mkdir(parents=True)
    (repo / "evals" / "deep" / "p.pdf").write_bytes(b"%PDF-1.4\n")
    (repo / "elsewhere").mkdir()
    (repo / "elsewhere" / "ok.pdf").write_bytes(b"%PDF-1.4\n")  # untracked, outside scope: not ours
    assert pdf_findings(repo) == ["PDF on disk: evals/deep/p.pdf"]


@needs_git
def test_no_pdf_passes(tmp_path):
    assert pdf_findings(_git_repo(tmp_path)) == []


@needs_git
def test_scope_lists_tracked_and_untracked_but_not_ignored(tmp_path):
    repo = _git_repo(tmp_path)
    (repo / "examples").mkdir()
    (repo / ".gitignore").write_text("examples/local.md\n", encoding="utf-8")
    for name in ("tracked.md", "untracked.md", "local.md"):
        (repo / "examples" / name).write_text("x\n", encoding="utf-8")
    (repo / "outside.md").write_text("x\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "examples/tracked.md"], check=True)
    names = sorted(p.name for p in scope_files(repo))
    assert names == ["tracked.md", "untracked.md"]


@needs_git
def test_binary_files_are_skipped_and_counted(tmp_path):
    repo = _git_repo(tmp_path)
    (repo / "evals").mkdir()
    (repo / "evals" / "b.bin").write_bytes(b"\xff\xfe\x00\x80")
    (repo / "evals" / "t.md").write_text("plain\n", encoding="utf-8")
    texts, binary = read_scope(scope_files(repo), repo)
    assert [t[0] for t in texts] == ["evals/t.md"] and binary == 1


def test_no_git_directory_skips_with_a_reason(tmp_path):
    with pytest.raises(pytest.skip.Exception) as info:
        scope_or_skip(tmp_path)
    assert "no .git directory" in str(info.value)


def test_no_git_binary_skips_with_a_reason(tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(pytest.skip.Exception) as info:
        scope_or_skip(tmp_path)
    assert "no git binary" in str(info.value)


def test_pdf_findings_without_a_git_binary_raises_nogit(tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    with pytest.raises(NoGit) as info:
        pdf_findings(tmp_path)
    assert "no git binary" in str(info.value)


# --- the real repo -------------------------------------------------------------------------


def test_repo_corpus_has_no_denied_unlisted_or_terray_content():
    texts, binary = read_scope(scope_or_skip(ROOT), ROOT)
    findings = scan_text(texts, DENY, allowed_set(SOURCES), mismatch_set(SOURCES))
    assert not findings, f"{len(findings)} finding(s) ({binary} binary skipped):\n" + "\n".join(
        findings
    )


def test_repo_has_no_pdf():
    try:
        findings = pdf_findings(ROOT)
    except NoGit as exc:
        pytest.skip(f"corpus guard needs a git checkout: {exc}")
    assert not findings, "\n".join(findings)
