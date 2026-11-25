"""The optional HyperNetX adapter."""

import pytest

from hakf.errors import MissingExtra
from hakf.store.hnx import to_hypernetx

OBJ = {
    "edges": [
        {
            "id": "edge:e1",
            "endpoints": [{"node_id": "node:a:b"}, {"node_ref": "node:a:c@v1"}],
        }
    ]
}


def test_missing_extra_names_hnx(monkeypatch):
    import builtins

    real = builtins.__import__

    def fake(name, *a, **k):
        if name == "hypernetx":
            raise ImportError(name)
        return real(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake)
    with pytest.raises(MissingExtra) as ei:
        to_hypernetx(OBJ)
    assert ei.value.extra == "hnx"


def test_builds_a_hypergraph():
    hnx = pytest.importorskip("hypernetx")
    h = to_hypernetx(OBJ)
    assert isinstance(h, hnx.Hypergraph)
    assert set(h.edges) == {"edge:e1"}
