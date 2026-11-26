"""CassetteJudge: mode, key, write refusals, load checks and the manifest (OPR.0.3.2.5).

Every file is written under ``tmp_path``; the allowed record base is patched there. All secrets
are fake and planted here.
"""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from evals import cassette as cs
from hakf.connectors.keyed import key_path
from hakf.core import canon as cg
from hakf.core.models import JudgeError, JudgeVerdict, Node
from hakf.core.templates import TemplateRegistry
from hakf.gates import judge_dspy
from hakf.gates.budget import BudgetMeter, Price, PriceTable
from hakf.gates.judge import Judge, JudgeContext, MockJudge
from tests.unit.test_provenance import SOURCE, node_data

JUDGE_ID, MODEL, PROMPT = "judge:schema", "fake-model", "prompt-1"
FIXTURE_CASSETTES = cs.FIXTURES_BASE / "cassettes"


@pytest.fixture(autouse=True)
def _clean_env(request, monkeypatch, tmp_path):
    """Drop secret-named variables by name (no value is read) and move the record base.

    The committed-cassette test keeps them: on a keyed machine it must check for their values.
    """
    if request.function is not test_committed_cassettes_hold_no_secret_or_host_path:
        for name in list(os.environ):
            if any(part in name.upper() for part in ("KEY", "TOKEN", "SECRET")):
                monkeypatch.delenv(name)
    monkeypatch.delenv("HAKF_LIVE", raising=False)
    monkeypatch.setattr(cs, "CANDIDATES_BASE", tmp_path / "candidate_outputs")


@pytest.fixture
def live(monkeypatch):
    monkeypatch.setenv("HAKF_LIVE", "1")


@pytest.fixture(scope="module")
def ctx():
    canon = TemplateRegistry.load(Path(cg.PACKAGED_CANON))
    return JudgeContext(canon=canon, sources={"src:1": SOURCE})


@pytest.fixture
def root(tmp_path) -> Path:
    path = tmp_path / "instance"
    path.mkdir()
    return path


@pytest.fixture
def cdir(tmp_path) -> Path:
    return tmp_path / "candidate_outputs" / "run" / "cassettes"


def node(**over) -> Node:
    return Node.model_validate(node_data(**over))


def never() -> Judge:
    raise AssertionError("the inner judge factory was called")


def mock() -> Judge:
    return MockJudge(JUDGE_ID, MODEL)


def judge(cdir, root=None, *, mode="replay", inner=never, judge_id=JUDGE_ID, model=MODEL):
    return cs.CassetteJudge(
        judge_id, model, PROMPT, cdir, inner=inner, mode=mode, root=root or cdir
    )


def record(cdir, root, ctx, candidate=None, parent=None):
    """Record one mock verdict; return ``(wrapper, verdict, file path or None)``."""
    wrapper = judge(cdir, root, mode="record", inner=mock)
    candidate = candidate or node()
    verdict = wrapper.evaluate(candidate, parent, ctx)
    cid, _ = wrapper.request(candidate, parent, ctx)
    path = wrapper._path(cid)
    return wrapper, verdict, path if path.exists() else None


def rewrite(path: Path, change) -> None:
    doc = json.loads(path.read_text(encoding="utf-8"))
    change(doc)
    path.write_text(json.dumps(doc), encoding="utf-8")


def assert_invalid(cdir, root, ctx, candidate=None, **kw):
    wrapper = judge(cdir, root, **kw)
    out = wrapper.evaluate(candidate or node(), None, ctx)
    assert isinstance(out, JudgeError) and out.kind == "other"
    assert out.detail.startswith("cassette_miss:")
    assert wrapper.stats["invalid"] == 1 and wrapper.stats["hits"] == 0


# --- protocol and mode (req 1, 2) -----------------------------------------------------------------


def test_it_is_a_judge_with_instance_attributes(cdir):
    wrapper = judge(cdir)
    assert isinstance(wrapper, Judge)
    assert vars(wrapper)["judge_id"] == JUDGE_ID and vars(wrapper)["model"] == MODEL


def test_the_default_mode_is_replay_and_a_miss_is_a_judge_error(cdir, root, ctx):
    wrapper = cs.CassetteJudge(JUDGE_ID, MODEL, PROMPT, cdir, inner=never, root=root)
    assert wrapper.mode == "replay"
    out = wrapper.evaluate(node(), None, ctx)
    cid, _ = wrapper.request(node(), None, ctx)
    assert out == JudgeError(
        judge_id=JUDGE_ID, model=MODEL, kind="other", detail=f"cassette_miss:{cid}"
    )
    assert wrapper.stats == {
        "hits": 0,
        "misses": 1,
        "invalid": 0,
        "recorded": 0,
        "refused_secret": 0,
        "refused_host_path": 0,
    }
    assert not cdir.exists()


def test_the_mode_variable_is_read_once(monkeypatch, cdir, root, live):
    monkeypatch.setenv("HAKF_CASSETTE_MODE", "record")
    wrapper = cs.CassetteJudge(JUDGE_ID, MODEL, PROMPT, cdir, root=root)
    monkeypatch.setenv("HAKF_CASSETTE_MODE", "replay")
    assert wrapper.mode == "record"


@pytest.mark.parametrize("bad", ["", "Record", "off"])
def test_an_empty_or_unknown_mode_is_refused(monkeypatch, cdir, bad):
    with pytest.raises(cs.CassetteConfigError):
        judge(cdir, mode=bad)
    monkeypatch.setenv("HAKF_CASSETTE_MODE", bad)
    with pytest.raises(cs.CassetteConfigError):
        cs.CassetteJudge(JUDGE_ID, MODEL, PROMPT, cdir)


def test_record_needs_a_live_run(cdir, root):
    with pytest.raises(cs.CassetteConfigError, match="HAKF_LIVE"):
        judge(cdir, root, mode="record")


def test_record_needs_a_root(cdir, live):
    with pytest.raises(cs.CassetteConfigError, match="root"):
        cs.CassetteJudge(JUDGE_ID, MODEL, PROMPT, cdir, mode="record")


def test_record_writes_only_under_candidate_outputs(monkeypatch, tmp_path, root, live):
    base = tmp_path / "candidate_outputs"
    for target in (tmp_path / "elsewhere", base / ".." / "elsewhere", FIXTURE_CASSETTES):
        with pytest.raises(cs.CassetteConfigError, match="candidate_outputs"):
            judge(target, root, mode="record")
    base.mkdir()
    (tmp_path / "outside").mkdir()
    (base / "link").symlink_to(tmp_path / "outside")
    with pytest.raises(cs.CassetteConfigError):
        judge(base / "link", root, mode="record")
    # fixtures stay refused even if the allowed base were to contain them
    monkeypatch.setattr(cs, "CANDIDATES_BASE", tmp_path)
    monkeypatch.setattr(cs, "FIXTURES_BASE", tmp_path / "fixtures")
    with pytest.raises(cs.CassetteConfigError):
        judge(tmp_path / "fixtures" / "cassettes", root, mode="record")


# --- the key (req 3) ------------------------------------------------------------------------------


class _FakeDspy:
    """Enough of dspy for ``DspyJudge`` to run offline and show what it sends."""

    class Signature:
        @classmethod
        def with_instructions(cls, _text):
            return cls

    def __init__(self) -> None:
        self.sent: list[dict] = []

    def InputField(self, desc=None):  # noqa: N802 - dspy's name
        return desc

    OutputField = InputField

    def Predict(self, _signature):  # noqa: N802
        def predict(**kwargs):
            self.sent.append(kwargs)
            return SimpleNamespace(
                verdict="REJECT",
                canon_compliant=True,
                provenance_grounded=True,
                no_contradiction=True,
                template_complete=True,
                get_lm_usage=lambda: {"m": {"prompt_tokens": 1, "completion_tokens": 1}},
            )

        return predict

    def LM(self, *_a, **_kw):  # noqa: N802
        return object()

    def context(self, **_kw):
        from contextlib import nullcontext

        return nullcontext()


@pytest.mark.parametrize("with_parent", [False, True])
def test_the_key_inputs_equal_what_dspy_judge_sends(monkeypatch, ctx, cdir, root, with_parent):
    fake = _FakeDspy()
    monkeypatch.setattr(judge_dspy, "_import_dspy", lambda: fake)
    inner = judge_dspy.DspyJudge(
        JUDGE_ID,
        "ContradictionCritic",
        MODEL,
        prices=PriceTable({MODEL: Price(input=1.0, output=1.0, unverified=False)}),
        meter=BudgetMeter(1.0),
        env={},
    )
    candidate, parent = node(version=2), node() if with_parent else None
    assert isinstance(inner.evaluate(candidate, parent, ctx), JudgeVerdict)
    assert fake.sent == [cs.judge_inputs(candidate, parent, ctx)]
    # no local_fs id: the wrapper's stored inputs are the sent ones, unchanged
    assert judge(cdir, root).request(candidate, parent, ctx)[1] == fake.sent[0]


def test_every_key_field_changes_the_id():
    base = dict(judge_id="j", model="m", prompt_id="p", candidate="c", parent="null", findings="{}")
    ids = {cs.cassette_id(**base)}
    ids |= {cs.cassette_id(**{**base, name: base[name] + "x"}) for name in base}
    assert len(ids) == len(base) + 1


def test_normalise_replaces_only_the_instance_root(tmp_path):
    root = tmp_path / "instance"
    text = f'"local_fs:{root}/sources/a.md" "local_fs:{root}-2/b.md" "local_fs:{root}" {root}/c'
    assert cs.normalise(text, root) == (
        f'"local_fs:<root>/sources/a.md" "local_fs:{root}-2/b.md" "local_fs:<root>" {root}/c'
    )
    assert cs.normalise(text, None) == text


def test_two_roots_give_one_id(tmp_path, ctx, cdir):
    ids = set()
    for name in ("a", "b"):
        root = tmp_path / name
        prov = {**node_data()["provenance"][0], "source_id": f"local_fs:{root}/sources/x.md"}
        wrapper = judge(cdir, root)
        cid, inputs = wrapper.request(node(provenance=[prov]), None, ctx)
        assert "local_fs:<root>/sources/x.md" in inputs["candidate"]
        assert str(root) not in "".join(inputs.values())
        ids.add(cid)
    assert len(ids) == 1


def test_the_prompt_id_is_derived(monkeypatch):
    persona = "SchemaProvenanceAuditor"
    first = cs.dspy_prompt_id(persona)
    assert first == cs.dspy_prompt_id(persona, max_tokens=1024)
    assert first != cs.dspy_prompt_id("ContradictionCritic")
    assert first != cs.dspy_prompt_id(persona, max_tokens=2048)
    with monkeypatch.context() as patch:
        patch.setattr(cs, "JUDGE_PROVIDER_PREFIX", "other/")
        assert cs.dspy_prompt_id(persona) != first
    with monkeypatch.context() as patch:
        patch.setitem(judge_dspy.PERSONA_INSTRUCTIONS, persona, "changed")
        assert cs.dspy_prompt_id(persona) != first
    real = judge_dspy._signature

    def renamed(dspy, who):
        signature = real(dspy, who)
        signature.verdict.desc = "changed"
        return signature

    monkeypatch.setattr(judge_dspy, "_signature", renamed)
    assert cs.dspy_prompt_id(persona) != first


def test_the_module_imports_and_derives_without_dspy():
    code = (
        "import sys; from evals import cassette as c;"
        "c.dspy_prompt_id('ContradictionCritic'); assert 'dspy' not in sys.modules"
    )
    subprocess.run([sys.executable, "-c", code], cwd=cs.REPO, check=True)


def test_judge_slugs_do_not_collide():
    assert cs.judge_slug("judge:a-b").startswith("judge-a-b-")
    assert cs.judge_slug("judge:a-b") != cs.judge_slug("judge:a_b")
    assert cs.judge_slug("judge:a-b").endswith(hashlib.sha256(b"judge:a-b").hexdigest()[:8])


# --- the write path (req 4) -----------------------------------------------------------------------


def test_record_then_replay_returns_the_recorded_verdict(ctx, cdir, root, live):
    wrapper, verdict, path = record(cdir, root, ctx)
    assert isinstance(verdict, JudgeVerdict) and wrapper.stats["recorded"] == 1
    assert wrapper.stats["misses"] == 0
    assert path.parent == cdir / cs.judge_slug(JUDGE_ID)
    assert [p.name for p in path.parent.iterdir()] == [path.name]  # no temp file left
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert set(doc) == {
        "cassette_schema",
        "cassette_id",
        "judge_id",
        "model",
        "prompt_id",
        "inputs",
        "outcome",
        "recorded_at",
        "hakf_version",
        "dspy_version",
    }
    assert doc["cassette_id"] == path.stem
    replay = judge(cdir, root)  # the inner factory raises if called
    assert replay.evaluate(node(), None, ctx) == verdict
    assert replay.stats["hits"] == 1 and replay.stats["misses"] == 0
    again = judge(cdir, root, mode="record")
    assert again.evaluate(node(), None, ctx) == verdict and again.stats["hits"] == 1


def test_a_judge_error_is_returned_and_not_written(ctx, cdir, root, live):
    error = JudgeError(judge_id=JUDGE_ID, model=MODEL, kind="timeout", detail="slow")

    def failing():
        return MockJudge(JUDGE_ID, MODEL, {"node:chem:reactor@v1": error})

    wrapper = judge(cdir, root, mode="record", inner=failing)
    assert wrapper.evaluate(node(), None, ctx) == error
    assert wrapper.stats["recorded"] == 0 and wrapper.stats["misses"] == 1
    assert not cdir.exists()


def test_an_inner_judge_of_another_model_is_refused(ctx, cdir, root, live):
    wrapper = judge(cdir, root, mode="record", inner=lambda: MockJudge(JUDGE_ID, "other"))
    with pytest.raises(cs.CassetteConfigError):
        wrapper.evaluate(node(), None, ctx)
    assert not cdir.exists()


def refused(ctx, cdir, root, planted: str):
    wrapper, verdict, path = record(cdir, root, ctx, node(title=f"Reactor {planted}"))
    assert isinstance(verdict, JudgeVerdict)  # the verdict is still returned
    assert path is None and not cdir.exists() and wrapper.stats["recorded"] == 0
    assert all(planted not in json.dumps(r) for r in wrapper.refusals)
    return wrapper


@pytest.mark.parametrize(
    "planted",
    [
        "/home/somebody/notes.md",
        "/Users/somebody/notes.md",
        "x/pytest-of-somebody/y",
        "{root}/sources/a.md",
        "{repo}/README.md",
        "{home}",
    ],
)
def test_a_host_path_is_refused(ctx, cdir, root, live, planted):
    planted = planted.format(root=root, repo=cs.REPO, home=Path.home())
    wrapper = refused(ctx, cdir, root, planted)
    assert wrapper.stats["refused_host_path"] == 1 and wrapper.stats["refused_secret"] == 0
    assert [set(r) for r in wrapper.refusals] == [{"cassette_id", "reason"}]
    assert wrapper.refusals[0]["reason"] == "host_path"


def test_a_planted_key_pattern_is_refused(ctx, cdir, root, live, fake_tokens):
    wrapper = refused(ctx, cdir, root, fake_tokens["anthropic_key"])
    assert wrapper.stats["refused_secret"] == 1
    assert {r["pattern_id"] for r in wrapper.refusals} >= {"anthropic_key"}
    assert all(set(r) == {"cassette_id", "pattern_id"} for r in wrapper.refusals)


def test_an_env_secret_value_is_refused(monkeypatch, ctx, cdir, root, live):
    planted = "planted-fake-value-0001"
    monkeypatch.setenv("FAKE_API_TOKEN", planted)
    wrapper = refused(ctx, cdir, root, planted)
    assert [r["pattern_id"] for r in wrapper.refusals] == ["env_secret"]


@pytest.mark.parametrize("form", ["raw", "hex"])
def test_the_instance_hmac_key_value_is_refused(ctx, cdir, root, live, form):
    key = b"fake-instance-hmac-material-0001"  # 32 bytes, planted
    key_path(root).parent.mkdir(parents=True)
    key_path(root).write_bytes(key)
    wrapper = refused(ctx, cdir, root, key.decode() if form == "raw" else key.hex())
    assert "env_secret" in {r["pattern_id"] for r in wrapper.refusals}


def test_an_unreadable_hmac_key_refuses_the_write(ctx, cdir, root, live):
    key_path(root).parent.mkdir(parents=True)
    key_path(root).write_bytes(b"short")
    wrapper, _, path = record(cdir, root, ctx)
    assert path is None
    assert [r["pattern_id"] for r in wrapper.refusals] == ["hmac_key_unreadable"]


def test_the_staging_dir_is_private_outside_the_repo_and_removed(
    monkeypatch, ctx, cdir, root, live
):
    seen = []
    real = cs.find_secrets

    def spy(text, directory, **kw):
        seen.append((Path(directory), os.stat(directory).st_mode & 0o777))
        return real(text, directory, **kw)

    monkeypatch.setattr(cs, "find_secrets", spy)
    record(cdir, root, ctx)
    ((staging, mode),) = seen
    assert mode == 0o700 and not cs.inside_repo(staging, cs.REPO) and not staging.exists()


# --- the load path (req 5) ------------------------------------------------------------------------


@pytest.fixture
def recorded(ctx, cdir, root, live):
    """One recorded cassette; returns its path."""
    return record(cdir, root, ctx)[2]


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d.update(cassette_schema=2),
        lambda d: d.update(cassette_schema=True),
        lambda d: d.update(cassette_id="0" * 64),
        lambda d: d.update(prompt_id="other"),
        lambda d: d["inputs"].update(candidate="{}"),
        lambda d: d["inputs"].pop("parent"),
        lambda d: d["outcome"].update(verdict="MAYBE"),
        lambda d: d["outcome"].update(judge_id="judge:other"),
        lambda d: d["outcome"].update(model="other"),
        lambda d: d.pop("outcome"),
    ],
)
def test_a_tampered_document_is_invalid(ctx, cdir, root, recorded, change):
    rewrite(recorded, change)
    assert_invalid(cdir, root, ctx)


@pytest.mark.parametrize("content", [b"", b"not json", b"[]", b"\xff"])
def test_an_unreadable_document_is_invalid(ctx, cdir, root, recorded, content):
    recorded.write_bytes(content)
    assert_invalid(cdir, root, ctx)


def test_a_renamed_file_is_invalid(ctx, cdir, root, recorded):
    other = node(version=2)
    cid, _ = judge(cdir, root).request(other, None, ctx)
    recorded.rename(recorded.with_name(f"{cid}.json"))
    assert_invalid(cdir, root, ctx, other)
    old = judge(cdir, root)
    assert isinstance(old.evaluate(node(), None, ctx), JudgeError) and old.stats["misses"] == 1


def test_record_mode_replaces_an_invalid_file(ctx, cdir, root, recorded):
    rewrite(recorded, lambda d: d.update(cassette_schema=2))
    wrapper = judge(cdir, root, mode="record", inner=mock)
    assert isinstance(wrapper.evaluate(node(), None, ctx), JudgeVerdict)
    assert wrapper.stats["invalid"] == 1 and wrapper.stats["recorded"] == 1
    assert judge(cdir, root).evaluate(node(), None, ctx).verdict


# --- the manifest (req 5, 6) ----------------------------------------------------------------------


@pytest.fixture
def run_json(tmp_path):
    run = tmp_path / "candidate_outputs" / cs.VERSION_DIR / "run-1"
    run.mkdir(parents=True)
    (run / "run.json").write_text(json.dumps({"git_sha": "abc123"}), encoding="utf-8")


@pytest.fixture
def manifested(monkeypatch, cdir, recorded, run_json):
    """A recorded cassette promoted with the CLI (the golden digest is stubbed here)."""
    monkeypatch.setattr(cs, "golden_inputs_digest", lambda: "digest")
    assert cs.main(["manifest", str(cdir), "--run-id", "run-1"]) == 0
    return recorded


def test_the_manifest_command_writes_the_r32_01_shape(ctx, cdir, root, manifested):
    doc = json.loads((cdir / "MANIFEST.json").read_text(encoding="utf-8"))
    relpath = manifested.relative_to(cdir).as_posix()
    assert doc == {
        "manifest_schema": 1,
        "promoting_run_id": "run-1",
        "record_git_sha": "abc123",
        "golden_inputs_digest": "digest",
        "files": {relpath: hashlib.sha256(manifested.read_bytes()).hexdigest()},
    }
    assert cs.manifest_problems(cdir) == []
    wrapper = judge(cdir, root)
    assert isinstance(wrapper.evaluate(node(), None, ctx), JudgeVerdict)


def test_an_edited_outcome_is_caught_by_the_manifest(ctx, cdir, root, manifested):
    assert json.loads(manifested.read_text())["outcome"]["verdict"] == "CONFIDENT_ACCEPT"
    text = manifested.read_text(encoding="utf-8")
    manifested.write_text(text.replace("CONFIDENT_ACCEPT", "REJECT"), encoding="utf-8")
    assert cs.manifest_problems(cdir) == [f"mismatch: {manifested.relative_to(cdir).as_posix()}"]
    assert_invalid(cdir, root, ctx)
    # and the other direction, with no manifest, is a well-formed document that would replay
    (cdir / "MANIFEST.json").unlink()
    assert judge(cdir, root).evaluate(node(), None, ctx).verdict == "REJECT"


def test_a_missing_file_is_invalid(ctx, cdir, root, manifested):
    manifested.unlink()
    assert_invalid(cdir, root, ctx)


def test_an_extra_file_makes_the_directory_invalid(ctx, cdir, root, manifested):
    manifested.with_name("extra.json").write_text("{}", encoding="utf-8")
    assert_invalid(cdir, root, ctx)


def test_a_renamed_file_under_a_manifest_is_invalid(ctx, cdir, root, manifested):
    manifested.rename(manifested.with_name("renamed.json"))
    assert_invalid(cdir, root, ctx)


def test_a_judge_id_mismatch_is_invalid(ctx, cdir, root, recorded):
    other = judge(cdir, root, judge_id="judge:other")
    cid, _ = other.request(node(), None, ctx)
    other._path(cid).parent.mkdir(parents=True)
    recorded.rename(other._path(cid))
    assert_invalid(cdir, root, ctx, judge_id="judge:other")


@pytest.mark.parametrize("content", ["no", "[]", '{"manifest_schema": 2, "files": {}}'])
def test_an_unreadable_manifest_is_invalid(ctx, cdir, root, manifested, content):
    (cdir / "MANIFEST.json").write_text(content, encoding="utf-8")
    assert_invalid(cdir, root, ctx)


@pytest.mark.parametrize("run_id", ["missing", "..", "a/b", ""])
def test_the_manifest_command_refuses_a_bad_run(cdir, recorded, run_json, run_id, capsys):
    assert cs.main(["manifest", str(cdir), "--run-id", run_id]) == 1
    assert "cassette:" in capsys.readouterr().err
    assert not (cdir / "MANIFEST.json").exists()


def test_the_manifest_command_refuses_an_empty_or_absent_dir(tmp_path, run_json):
    empty = tmp_path / "empty"
    assert cs.main(["manifest", str(empty), "--run-id", "run-1"]) == 1
    empty.mkdir()
    assert cs.main(["manifest", str(empty), "--run-id", "run-1"]) == 1


# --- committed cassettes (req 9) ------------------------------------------------------------------


def test_committed_cassettes_hold_no_secret_or_host_path(tmp_path, capsys):
    files = sorted(FIXTURE_CASSETTES.rglob("*.json"))
    for i, path in enumerate(files):
        text = path.read_text(encoding="utf-8")
        staged = tmp_path / str(i)
        staged.mkdir()
        (staged / path.name).write_text(text, encoding="utf-8")
        name = path.relative_to(cs.REPO).as_posix()
        # results go to locals first: a failing assert must not print the file's text
        host, found = cs.find_host_path(text), cs.find_secrets(text, staged)
        assert not host, f"host path in {name}"
        assert not found, f"secret in {name}: {found}"
    with capsys.disabled():
        print(f"\ncommitted cassette files checked: {len(files)}")
