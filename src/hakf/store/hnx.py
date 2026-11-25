"""Optional HyperNetX adapter, installed with ``pip install 'hakf[hnx]'``.

Licence notice: HyperNetX pulls in ``igraph``, which is GPL-licensed. HAKF itself never imports
this module, and the extra is opt-in, so the core stays MIT with no GPL dependency. If you install
the extra you accept those terms for your environment.
"""

from typing import Any

from hakf.errors import MissingExtra


def to_hypernetx(obj: dict[str, Any]) -> Any:
    """Convert a compiled hypergraph into ``hypernetx.Hypergraph({edge_id: [endpoint refs]})``.

    Raises:
        MissingExtra: when ``hypernetx`` is not installed.
    """
    try:
        import hypernetx
    except ImportError as exc:
        raise MissingExtra("hnx") from exc
    data = {
        e["id"]: [ep.get("node_ref") or ep["node_id"] for ep in e["endpoints"]]
        for e in obj["edges"]
    }
    return hypernetx.Hypergraph(data)
