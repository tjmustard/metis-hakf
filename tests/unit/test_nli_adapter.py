"""The cross-encoder adapter: what HAKF passes to sentence-transformers, and what it never reads."""

import sys
import types
from pathlib import Path

import numpy as np
import pytest

from hakf.curate.nli import CrossEncoderNLIScorer
from hakf.curate.triage import TriageConfig
from hakf.errors import MissingExtra

SRC = Path(__file__).resolve().parents[2] / "src"


class StubCrossEncoder:
    """Records its constructor and ``predict`` kwargs; carries a config with a commit hash."""

    instances: list["StubCrossEncoder"] = []

    def __init__(self, model_id, **kwargs):
        self.model_id, self.kwargs, self.predict_kwargs = model_id, kwargs, None
        self.config = types.SimpleNamespace(_commit_hash="abc123")
        StubCrossEncoder.instances.append(self)

    def predict(self, pairs, **kwargs):
        self.predict_kwargs = kwargs
        return np.asarray([[1.0, 2.0, 3.0]] * len(pairs))


@pytest.fixture
def stub(monkeypatch):
    StubCrossEncoder.instances.clear()
    module = types.ModuleType("sentence_transformers")
    module.CrossEncoder = StubCrossEncoder
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    return StubCrossEncoder


def test_the_adapter_passes_all_six_constructor_kwargs(stub):
    cfg = TriageConfig(
        model="org/m", device="cpu", local_files_only=True, max_length=512, revision="deadbeef"
    )
    CrossEncoderNLIScorer(config=cfg)
    (enc,) = stub.instances
    assert enc.model_id == "org/m"
    assert enc.kwargs == {
        "device": "cpu",
        "local_files_only": True,
        "token": False,
        "trust_remote_code": False,
        "revision": "deadbeef",
        "max_length": 512,
    }


def test_config_wins_over_positional_arguments(stub):
    cfg = TriageConfig(
        model="org/from-config", label_order=("neutral", "entailment", "contradiction")
    )
    scorer = CrossEncoderNLIScorer(
        "org/ignored", ["entailment", "neutral", "contradiction"], config=cfg
    )
    assert stub.instances[0].model_id == "org/from-config"
    assert scorer.label_order == ["neutral", "entailment", "contradiction"]


def test_without_a_config_the_defaults_are_offline_and_tokenless(stub):
    CrossEncoderNLIScorer()
    kwargs = stub.instances[0].kwargs
    assert kwargs["token"] is False and kwargs["trust_remote_code"] is False
    assert kwargs["local_files_only"] is True and kwargs["revision"] is None


def test_score_passes_apply_softmax_false_and_batch_size(stub):
    scorer = CrossEncoderNLIScorer(config=TriageConfig(batch_size=7))
    out = scorer.score([("a", "b"), ("c", "d")])
    assert stub.instances[0].predict_kwargs == {"apply_softmax": False, "batch_size": 7}
    assert out.shape == (2, 3)
    # native order (contradiction, entailment, neutral) -> (entailment, neutral, contradiction)
    assert out[0].tolist() == [2.0, 3.0, 1.0]


def test_model_revision_reads_the_commit_hash_from_the_model_config(stub):
    assert CrossEncoderNLIScorer(config=TriageConfig()).model_revision == "abc123"


def test_model_revision_falls_back_to_the_inner_model_then_none(stub):
    scorer = CrossEncoderNLIScorer(config=TriageConfig())
    scorer.model.config = None
    scorer.model.model = types.SimpleNamespace(config=types.SimpleNamespace(_commit_hash="inner"))
    assert scorer.model_revision == "inner"
    scorer.model.model = None
    assert scorer.model_revision is None


def test_missing_extra_is_raised_without_the_package(monkeypatch):
    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    with pytest.raises(MissingExtra) as e:
        CrossEncoderNLIScorer()
    assert e.value.extra == "triage"


FORBIDDEN = (
    "huggingface/token",
    "HF_TOKEN",
    ".cache/huggingface",
    "hf_hub_download",
    "snapshot_download",
    "load_dataset",
)


def test_src_never_reads_a_token_or_downloads():
    hits = [
        f"{p.relative_to(SRC)}: {needle}"
        for p in sorted(SRC.rglob("*.py"))
        for needle in FORBIDDEN
        if needle in p.read_text(encoding="utf-8")
    ]
    assert hits == []
