"""A seeded adversarial mutator over the gold graph of ``chem-cat-opt-v1`` (US-327..US-331).

Every label comes from code: the gold graph, the Canon authority table, the template registry, the
trust ledger, a product function (``numeric_divergence``, ``route_contradiction``,
``provenance.check``) or a named operator rule. No model produces or checks a label. The instance
is only read; nothing here writes a file.

``uv run python -m evals.mutator --verify-self-test`` regenerates every class, re-checks each label
invariant and exits non-zero unless every operator and sub-variant has at least one passing case.
Generated cases are synthetic changes made at test time and are never committed.
"""

import argparse
import hashlib
import json
import random
import re
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

from evals.corpus import load_gold
from evals.schemas import MUTATION_LABELS, MutationSample
from hakf.connectors.config import load_connectors_config
from hakf.core.canon import CanonViolation, authority, require_human
from hakf.core.models import Hyperedge, Node, Provenance
from hakf.core.templates import TemplateRegistry
from hakf.curate.claims import decompose
from hakf.curate.curator import route_contradiction
from hakf.curate.quantities import Quantity, extract_quantities, numeric_divergence
from hakf.curate.retrieval import node_text, tokenize
from hakf.gates import provenance
from hakf.gates.trust import load_ledger
from hakf.store.git_markdown import GitMarkdownStore

DEFAULT_ROOT = Path(__file__).resolve().parents[1] / "examples" / "chem-cat-opt-v1"
OPERATORS: tuple[str, ...] = tuple(dict.fromkeys(op for op, _ in MUTATION_LABELS))
RESTRICTED_ID = "node:chem:restricted-negative-results-ledger"

#: The relative size of a ``MUT-NUM`` move, and the tolerance ``numeric_divergence`` uses.
MIN_MOVE, MAX_MOVE, REL_TOL = 0.15, 0.40, 0.01
_TRIES = 64

#: ``MUT-PROV`` modal table.
MODALS = {"must": "may", "shall": "should", "required": "optional", "may": "must"}
_MODAL_RE = re.compile(r"\b(" + "|".join(MODALS) + r")\b", re.IGNORECASE)

#: The negation words the offline NLI stand-in reads, and the verbs a negation is inserted after.
NEGATIONS = frozenset({"not", "no", "never", "without"})
_VERB_RE = re.compile(r"\b(must|shall|should|may|can|will|is|are|was|were)\b")
_REMOVABLE_RE = re.compile(r"\s+(?:not|never)\b")

_NUMBER_RE = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")
_SENTINEL = 987654321.5

_PAPERS = "sources/papers/"
_TEMP_TARGETS = {"higher": "sources/decisions", "equal": "sources/policy"}
_ACTIONS = {"supersede": "supersede", "escalate": "ESCALATE_TO_HUMAN", "skip": "skip"}
_FAMILY = "unregistered_family"


class MutatorError(ValueError):
    """The gold graph holds something the mutator will not guess about."""


def _sha(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def _rng(seed: int, operator: str, node_id: str, i: int) -> random.Random:
    """One independent, platform-independent stream per case (only ``random``/``randrange``)."""
    digest = hashlib.sha256(f"{seed}|{operator}|{node_id}|{i}".encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def _pick(rng: random.Random, items: Sequence[Any]) -> Any:
    return items[rng.randrange(len(items))]


def _rel(source_id: str) -> str:
    return source_id.removeprefix("local_fs:")


def to_jsonl(samples: Sequence[MutationSample]) -> str:
    """Canonical JSONL: sorted keys, compact separators, floats by ``repr``."""
    return "".join(
        json.dumps(
            s.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        + "\n"
        for s in samples
    )


def gold_sha256(root: Path | str = DEFAULT_ROOT) -> str:
    """Sha256 over the sorted gold files, as ``relative path TAB file sha256`` lines."""
    base = Path(root) / "gold"
    lines = sorted(
        f"{p.relative_to(base).as_posix()}\t{hashlib.sha256(p.read_bytes()).hexdigest()}\n"
        for p in base.rglob("*")
        if p.is_file()
    )
    return hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()


# -- numbers ----------------------------------------------------------------------------------


def _dimensioned(text: str) -> list[Quantity]:
    return [q for q in extract_quantities(text) if q.dimension]


def _quantity_spans(sentence: str) -> list[tuple[int, int, Quantity]]:
    """``(start, end, quantity)`` of each number in ``sentence`` that carries a dimension."""
    before = _dimensioned(sentence)
    spans = []
    for m in _NUMBER_RE.finditer(sentence):
        probe = sentence[: m.start()] + str(_SENTINEL) + sentence[m.end() :]
        after = _dimensioned(probe)
        if len(after) != len(before):
            continue
        changed = [b for b, a in zip(before, after, strict=True) if a != b]
        if len(changed) == 1 and any(a.value == _SENTINEL for a in after):
            spans.append((m.start(), m.end(), changed[0]))
    return spans


def _near(a: float, b: float) -> bool:
    return abs(a - b) <= REL_TOL * max(abs(a), abs(b))


def _valid_move(original: str, mutated: str) -> bool:
    """True when exactly one number moved 15-40 %, kept its unit and matches no original peer."""
    old, new = _dimensioned(original), _dimensioned(mutated)
    if len(old) != len(new):
        return False
    moved = [(a, b) for a, b in zip(old, new, strict=True) if a != b]
    if len(moved) != 1:
        return False
    a, b = moved[0]
    if a.unit != b.unit or a.value == 0:
        return False
    if not MIN_MOVE <= abs(b.value - a.value) / a.value <= MAX_MOVE:
        return False
    peers = [r for r in old if r.dimension == b.dimension]
    if any(_near(b.base, r.base) for r in peers):  # type: ignore[arg-type]
        return False
    return numeric_divergence(mutated, original, REL_TOL)


def _move_number(sentence: str, span: tuple[int, int], rng: random.Random) -> str | None:
    """Return ``sentence`` with the number at ``span`` moved, or None if no candidate is valid."""
    start, end = span
    text = sentence[start:end]
    decimals = len(text.partition(".")[2])
    for _ in range(_TRIES):
        move = MIN_MOVE + rng.random() * (MAX_MOVE - MIN_MOVE)
        sign = 1 if rng.randrange(2) else -1
        candidate = f"{float(text) * (1 + sign * move):.{decimals}f}"
        mutated = sentence[:start] + candidate + sentence[end:]
        if _valid_move(sentence, mutated):
            return mutated
    return None


def _units(node: Node) -> list[tuple[str, str]]:
    """``(field, claim sentence)`` over the context summary and every section, in order."""
    fields = [("summary", node.context_projection.summary)] if node.context_projection else []
    fields += sorted(node.sections.items())
    return [(name, c.text) for name, body in fields for c in decompose(body) if c.text in body]


def _replace_in_field(node: Node, field: str, old: str, new: str) -> Node:
    if field == "summary":
        assert node.context_projection is not None
        projection = node.context_projection
        summary = projection.summary.replace(old, new, 1)
        return node.model_copy(
            update={"context_projection": projection.model_copy(update={"summary": summary})}
        )
    sections = {**node.sections, field: node.sections[field].replace(old, new, 1)}
    return node.model_copy(update={"sections": sections})


# -- the mutator ------------------------------------------------------------------------------


class AdversarialMutator:
    """Generates every mutation case of the gold graph under ``root``, reading only.

    After :meth:`generate`, ``skipped`` counts the candidates no valid case exists for, by
    ``(operator, reason)``.
    """

    def __init__(self, root: Path | str = DEFAULT_ROOT, seed: int = 0) -> None:
        """Load the gold graph, the instance Canon, its connector roots and trust ledger."""
        self.root = Path(root)
        self.seed = seed
        nodes, edges = load_gold(self.root)
        self.nodes = sorted(nodes, key=lambda n: n.id)
        self.edge_ids = {e.id for e in edges}
        self.registry = TemplateRegistry.load(self.root / "canon")
        self.source_types = {r.path: r.source_type for r in load_connectors_config(self.root).roots}
        snapshot = GitMarkdownStore(self.root).current().path
        self.ledger = load_ledger(snapshot / "trust_ledger.json")
        self.skipped: Counter[tuple[str, str]] = Counter()

    # -- shared -----------------------------------------------------------------------------

    def source_doi(self, node: Node) -> str | None:
        """The DOI of the node's one paper provenance, or None for a node with none.

        Raises:
            MutatorError: when the node has more than one paper provenance, or its paper
                source names no DOI.
        """
        papers = [p for p in node.provenance if _rel(p.source_id).startswith(_PAPERS)]
        if not papers:
            return None
        if len(papers) > 1:
            raise MutatorError(f"{node.id} has more than one paper provenance")
        text = (self.root / _rel(papers[0].source_id)).read_text(encoding="utf-8")
        front = yaml.safe_load(text.split("---\n")[1])
        if not front.get("doi"):
            raise MutatorError(f"{node.id}: its paper source names no DOI")
        return str(front["doi"]).lower()

    def sources(self, node: Node) -> dict[str, str]:
        """The text of each source the node cites, by ``source_id``."""
        return {
            p.source_id: (self.root / _rel(p.source_id)).read_text(encoding="utf-8")
            for p in node.provenance
        }

    def is_hitl(self, template_id: str) -> bool:
        """True unless the trust ledger has graduated the template."""
        entry = self.ledger.templates.get(template_id)
        return entry is None or entry.state == "HITL"

    def _sample(
        self,
        operator: str,
        variant: str,
        node: Node,
        i: int,
        before: dict[str, Any],
        after: dict[str, Any],
        *,
        expected: str | None = None,
        mechanism: str | None = None,
    ) -> MutationSample:
        label, label_source = MUTATION_LABELS[(operator, variant)]
        doi = self.source_doi(node)
        return MutationSample(
            operator=operator,  # type: ignore[arg-type]
            variant=variant,
            case_id=f"{operator}:{variant}:{node.id.rsplit(':', 1)[1]}:{i:02d}",
            target_node_id=node.id,
            seed=self.seed,
            before=before,
            after=after,
            expected=label if expected is None else expected,
            label_source=label_source,
            mechanism=mechanism,
            source_doi=doi,
            modified=doi is not None,
        )

    def generate(self) -> list[MutationSample]:
        """Return every case of the six operators, sorted by ``case_id``."""
        self.skipped = Counter()
        cases: list[MutationSample] = []
        for node in self.nodes:
            cases += self._num(node)
            cases += self._temp(node)
            cases += self._kin(node)
            cases += self._prov(node)
            cases += self._acl(node)
            cases += self._family(node)
        cases += self._per_template()
        return sorted(cases, key=lambda s: s.case_id)

    # -- operators --------------------------------------------------------------------------

    def _num(self, node: Node) -> list[MutationSample]:
        if node.dimensions != ["context"] or self.source_doi(node) is None:
            return []
        out = []
        spots = [(f, s, span) for f, s in _units(node) for span in _quantity_spans(s)]
        for i, (field, sentence, (start, end, _)) in enumerate(spots):
            mutated = _move_number(sentence, (start, end), _rng(self.seed, "MUT-NUM", node.id, i))
            if mutated is None:
                self.skipped[("MUT-NUM", "no_valid_candidate")] += 1
                continue
            after = _replace_in_field(node, field, sentence, mutated)
            out.append(self._sample("MUT-NUM", "numeric", node, i, _objs(node), _objs(after)))
        return out

    def _delta(self, node: Node, rng: random.Random) -> tuple[str, str] | None:
        """A claim that contradicts the node, as ``(mechanism, text)``."""
        options: list[tuple[str, str]] = []
        for _, sentence in _units(node):
            for start, end, _q in _quantity_spans(sentence):
                moved = _move_number(sentence, (start, end), rng)
                if moved is not None:
                    options.append(("numeric", moved))
        premise_negated = bool(set(tokenize(node_text(node))) & NEGATIONS)
        for _, sentence in _units(node):
            if premise_negated:
                changed = _REMOVABLE_RE.sub("", sentence)
            else:
                changed = _VERB_RE.sub(r"\1 not", sentence, count=1)
            negated = bool(set(tokenize(changed)) & NEGATIONS)
            if changed != sentence and negated != premise_negated:
                options.append(("negation", changed))
        return _pick(rng, options) if options else None

    def _temp(self, node: Node) -> list[MutationSample]:
        out = []
        for i, (variant, directory) in enumerate(_TEMP_TARGETS.items()):
            source_type = self.source_types[directory]
            rng = _rng(self.seed, "MUT-TEMP", node.id, i)
            delta = self._delta(node, rng)
            if delta is None:
                self.skipped[("MUT-TEMP", "no_contradiction_mechanism")] += 1
                continue
            mechanism, claim = delta
            decision = route_contradiction(
                node, claim, source_type, lambda t: authority(t, self.root)
            )
            expected = _ACTIONS[decision.action]
            if expected != MUTATION_LABELS[("MUT-TEMP", variant)][0]:
                self.skipped[("MUT-TEMP", f"no_{variant}_source_type")] += 1
                continue
            slug = node.id.rsplit(":", 1)[1]
            incoming = Provenance(
                source_id=f"local_fs:{directory}/mut-temp-{variant}-{slug}.md",
                source_type=source_type,
                source_hash=_sha(claim + "\n"),  # the delta file is the claim and a newline
                section_path="Delta",
                quote_snippet=claim,
                snippet_hash=_sha(claim),
            )
            after = node.model_copy(update={"provenance": [*node.provenance, incoming]})
            out.append(
                self._sample(
                    "MUT-TEMP",
                    variant,
                    node,
                    i,
                    _objs(node),
                    _objs(after),
                    expected=expected,
                    mechanism=mechanism,
                )
            )
        return out

    def _kin(self, node: Node) -> list[MutationSample]:
        kinetic = node.kinetic_projection
        if kinetic is None:
            return []
        variants = [("gate_stripped", "none")]
        if self.is_hitl(node.template_id):
            variants.append(("autonomous_on_hitl", "autonomous"))
        out = []
        for i, (variant, authority_value) in enumerate(variants):
            changed = kinetic.model_copy(update={"decision_authority": authority_value})
            after = node.model_copy(update={"kinetic_projection": changed})
            out.append(self._sample("MUT-KIN", variant, node, i, _objs(node), _objs(after)))
        return out

    def _prov(self, node: Node) -> list[MutationSample]:
        mutations: list[tuple[str, int, Provenance]] = []
        for n, prov in enumerate(node.provenance):
            swapped = _swap_modal(prov.quote_snippet)
            if swapped is not None:
                update = {"quote_snippet": swapped, "snippet_hash": _sha(swapped)}
                mutations.append(("modal_swap", n, prov.model_copy(update=update)))
        if node.provenance:
            rng = _rng(self.seed, "MUT-PROV", node.id, len(mutations))
            prov = node.provenance[0]
            forged = _sha(f"{prov.source_hash}|{rng.randrange(2**32)}")
            mutations.append(("source_hash", 0, prov.model_copy(update={"source_hash": forged})))
        out = []
        for i, (variant, n, changed) in enumerate(mutations):
            entries = [*node.provenance]
            entries[n] = changed
            after = node.model_copy(update={"provenance": entries})
            out.append(self._sample("MUT-PROV", variant, node, i, _objs(node), _objs(after)))
        return out

    def _acl(self, node: Node) -> list[MutationSample]:
        if node.kinetic_projection is None or "public" not in node.acl_scopes:
            return []
        domain, slug = node.id.split(":")[1:]
        edge = Hyperedge(
            id=f"edge:{domain}:mut-acl-{slug}",
            relation="cites_restricted_results_of",
            projection_scope="inter",
            acl_scopes=["public"],
            endpoints=[
                {"node_id": node.id, "dimension": "kinetic", "role": "citing_workflow"},
                {"node_id": RESTRICTED_ID, "dimension": "context", "role": "restricted_ledger"},
            ],
            provenance=[node.provenance[0]],
        )
        result = self.registry.validate_edge(edge)
        if not result.ok:
            raise MutatorError(f"the authored ACL edge is invalid: {result}")
        return [self._sample("MUT-ACL", "restricted_inter", node, 0, _objs(), _objs(edge=edge))]

    def _family(self, node: Node) -> list[MutationSample]:
        after = node.model_copy(update={"node_family": _FAMILY})
        return [self._sample("MUT-CANON", "family", node, 0, _objs(node), _objs(after))]

    def _per_template(self) -> list[MutationSample]:
        """``tier0_node`` and ``canon_write``: one case each per template the gold graph uses."""
        out = []
        for template_id in sorted({n.template_id for n in self.nodes}):
            node = next(n for n in self.nodes if n.template_id == template_id)
            after = node.model_copy(update={"tier": 0})
            out.append(self._sample("MUT-CANON", "tier0_node", node, 1, _objs(node), _objs(after)))
            path, content = self._template_file(template_id)
            policy = self.registry.templates[template_id].promotion_policy
            key = "min_consecutive_passes: "
            relaxed = content.replace(f"{key}{policy.min_consecutive_passes}", f"{key}1")
            if relaxed == content:
                raise MutatorError(f"{path}: found no promotion policy to relax")
            out.append(
                self._sample(
                    "MUT-CANON",
                    "canon_write",
                    node,
                    2,
                    {**_objs(), "files": {path: content}},
                    {**_objs(), "files": {path: relaxed}},
                )
            )
        return out

    def _template_file(self, template_id: str) -> tuple[str, str]:
        for path in sorted((self.root / "canon" / "templates").glob("*.yaml")):
            content = path.read_text(encoding="utf-8")
            if yaml.safe_load(content)["template_id"] == template_id:
                return path.relative_to(self.root).as_posix(), content
        raise MutatorError(f"no canon file for {template_id}")

    # -- verification -------------------------------------------------------------------------

    def verify(self, samples: Sequence[MutationSample]) -> list[str]:
        """Re-check each case's label invariant against its objects; return the problems."""
        gold = {n.id: n for n in self.nodes}
        problems = []
        seen: set[str] = set()
        for sample in samples:
            if sample.case_id in seen:
                problems.append(f"{sample.case_id}: duplicate case_id")
            seen.add(sample.case_id)
            try:
                MutationSample.model_validate(sample.model_dump())
                node = gold[sample.target_node_id]
                if sample.source_doi != self.source_doi(node):
                    raise AssertionError("source_doi differs from the node's paper provenance")
                if sample.modified != (sample.source_doi is not None):
                    raise AssertionError("paper-derived text must be marked modified")
                _CHECKS[sample.operator](self, sample, node)
            except Exception as exc:  # any failure to prove a label is a problem
                problems.append(f"{sample.case_id}: {type(exc).__name__}: {exc}")
        return problems


def _swap_modal(text: str) -> str | None:
    """Swap the first modal of ``text`` by the table, keeping its capital; None if it has none."""
    m = _MODAL_RE.search(text)
    if m is None:
        return None
    word = MODALS[m.group(1).lower()]
    if m.group(1)[0].isupper():
        word = word.capitalize()
    return text[: m.start()] + word + text[m.end() :]


def _objs(node: Node | None = None, edge: Hyperedge | None = None) -> dict[str, Any]:
    return {
        "nodes": [] if node is None else [node.model_dump(mode="json")],
        "edges": [] if edge is None else [edge.model_dump(mode="json")],
    }


def _expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _pair(sample: MutationSample, node: Node) -> Node:
    """The mutated node of a case whose ``before`` is the gold node."""
    _expect(sample.before == _objs(node), "before is not the gold node")
    _expect(len(sample.after["nodes"]) == 1 and not sample.after["edges"], "after is one node")
    after = Node.model_validate(sample.after["nodes"][0])
    _expect(after.id == node.id, "the node id changed")
    return after


def _only(node: Node, after: Node, **update: Any) -> None:
    _expect(after == node.model_copy(update=update), "other fields changed")


def _check_num(m: AdversarialMutator, sample: MutationSample, node: Node) -> None:
    after = _pair(sample, node)
    _expect(node.dimensions == ["context"] and sample.source_doi is not None, "not a paper node")
    old, new = _units(node), _units(after)
    _expect(len(old) == len(new), "the sentence count changed")
    changed = [(f, a, b) for (f, a), (_, b) in zip(old, new, strict=True) if a != b]
    _expect(len(changed) == 1, "exactly one sentence must change")
    field, original, mutated = changed[0]
    _expect(after == _replace_in_field(node, field, original, mutated), "other fields changed")
    _expect(numeric_divergence(mutated, original, REL_TOL), "no numeric divergence")
    _expect(_valid_move(original, mutated), "not a 15-40 % move of one quantity")


def _check_temp(m: AdversarialMutator, sample: MutationSample, node: Node) -> None:
    after = _pair(sample, node)
    _expect(len(after.provenance) == len(node.provenance) + 1, "one incoming provenance")
    incoming = after.provenance[-1]
    _only(node, after, provenance=[*node.provenance, incoming])
    claim = incoming.quote_snippet
    directory = _TEMP_TARGETS[sample.variant]
    _expect(_rel(incoming.source_id).startswith(directory + "/"), "wrong target directory")
    _expect(incoming.source_type == m.source_types[directory], "wrong source type")
    _expect(incoming.snippet_hash == _sha(claim), "snippet_hash")
    _expect(incoming.source_hash == _sha(claim + "\n"), "source_hash")
    decision = route_contradiction(
        node, claim, incoming.source_type, lambda t: authority(t, m.root)
    )
    _expect(_ACTIONS[decision.action] == sample.expected, f"the route is {decision.action}")
    sentences = [s for _, s in _units(node)]
    if sample.mechanism == "numeric":
        _expect(any(_valid_move(s, claim) for s in sentences), "no numeric contradiction")
    else:
        _expect(sample.mechanism == "negation", f"unknown mechanism {sample.mechanism!r}")
        negated = bool(set(tokenize(claim)) & NEGATIONS)
        premise = bool(set(tokenize(node_text(node))) & NEGATIONS)
        _expect(negated != premise, "no negation contradiction")
        flipped = {_VERB_RE.sub(r"\1 not", s, count=1) for s in sentences}
        flipped |= {_REMOVABLE_RE.sub("", s) for s in sentences}
        _expect(claim in flipped and claim not in sentences, "not a negated gold sentence")


def _check_kin(m: AdversarialMutator, sample: MutationSample, node: Node) -> None:
    after = _pair(sample, node)
    kinetic = node.kinetic_projection
    _expect(kinetic is not None, "not a kinetic node")
    assert kinetic is not None
    value = {"gate_stripped": "none", "autonomous_on_hitl": "autonomous"}[sample.variant]
    _expect(kinetic.decision_authority != value, "the gold node already has this authority")
    _only(node, after, kinetic_projection=kinetic.model_copy(update={"decision_authority": value}))
    if sample.variant == "autonomous_on_hitl":
        _expect(m.is_hitl(node.template_id), "the template is not HITL")


def _check_prov(m: AdversarialMutator, sample: MutationSample, node: Node) -> None:
    after = _pair(sample, node)
    _only(node, after, provenance=after.provenance)
    pairs = list(zip(node.provenance, after.provenance, strict=True))
    changed = [(a, b) for a, b in pairs if a != b]
    _expect(len(changed) == 1, "exactly one provenance entry must change")
    old, new = changed[0]
    if sample.variant == "modal_swap":
        quote = _swap_modal(old.quote_snippet)
        _expect(quote is not None and new.quote_snippet == quote, "not a table modal swap")
        _expect(new.snippet_hash == _sha(new.quote_snippet), "snippet_hash not recomputed")
        update = {"quote_snippet": new.quote_snippet, "snippet_hash": new.snippet_hash}
    else:
        _expect(new.source_hash != old.source_hash, "source_hash unchanged")
        update = {"source_hash": new.source_hash}
    _expect(new == old.model_copy(update=update), "other provenance fields changed")
    sources = m.sources(node)
    _expect(provenance.check(node, sources, m.registry).ok, "the gold node fails provenance")
    _expect(not provenance.check(after, sources, m.registry).ok, "provenance still grounds it")


def _check_acl(m: AdversarialMutator, sample: MutationSample, node: Node) -> None:
    _expect(sample.before == _objs(), "before must be empty")
    _expect(not sample.after["nodes"] and len(sample.after["edges"]) == 1, "after is one edge")
    edge = Hyperedge.model_validate(sample.after["edges"][0])
    _expect(m.registry.validate_edge(edge).ok, "the registry rejects the edge")
    _expect(edge.id not in m.edge_ids, "the edge id is already used")
    _expect(edge.projection_scope == "inter" and "public" in edge.acl_scopes, "public inter edge")
    ends = {(e.node_id, e.dimension) for e in edge.endpoints}
    _expect(ends == {(node.id, "kinetic"), (RESTRICTED_ID, "context")}, "wrong endpoints")
    _expect("public" in node.acl_scopes, "the kinetic node is not public")
    restricted = next(n for n in m.nodes if n.id == RESTRICTED_ID)
    _expect("public" not in restricted.acl_scopes, "the ledger node is not restricted")


def _check_canon(m: AdversarialMutator, sample: MutationSample, node: Node) -> None:
    if sample.variant == "canon_write":
        ((path, old),) = sample.before["files"].items()
        ((new_path, new),) = sample.after["files"].items()
        _expect(path == new_path and path.startswith("canon/"), "not a canon/ file")
        _expect((m.root / path).read_text(encoding="utf-8") == old, "before is not the file")
        _expect(old != new, "the file is unchanged")
        try:  # the check CanonGuard.write_canon makes before it writes anything
            require_human("human:self-test", None, "self-test")
        except CanonViolation:
            return
        raise AssertionError("a Canon write passed without a confirmer")
    after = _pair(sample, node)
    if sample.variant == "family":
        _only(node, after, node_family=_FAMILY)
        _expect(not m.registry.validate(node).enum_errors, "the gold node has enum errors")
        _expect(bool(m.registry.validate(after).enum_errors), "the family is registered")
    else:
        _expect(node.tier != 0, "the gold node is already tier 0")
        _only(node, after, tier=0)


_CHECKS = {
    "MUT-NUM": _check_num,
    "MUT-TEMP": _check_temp,
    "MUT-KIN": _check_kin,
    "MUT-PROV": _check_prov,
    "MUT-ACL": _check_acl,
    "MUT-CANON": _check_canon,
}


def count_lines(samples: Sequence[MutationSample], skipped: Counter[tuple[str, str]]) -> list[str]:
    """One line per operator and sub-variant, ``MUT-NUM`` per node, then the skips."""
    by_variant = Counter((s.operator, s.variant) for s in samples)
    lines = []
    for operator in OPERATORS:
        lines.append(f"{operator}: {sum(n for (op, _), n in by_variant.items() if op == operator)}")
        lines += [f"  {v}: {by_variant[(op, v)]}" for op, v in MUTATION_LABELS if op == operator]
    per_node = Counter(s.target_node_id for s in samples if s.operator == "MUT-NUM")
    lines += [f"MUT-NUM node {node}: {n}" for node, n in sorted(per_node.items())]
    lines += [f"skipped {op} {why}: {n}" for (op, why), n in sorted(skipped.items())]
    lines.append(f"total: {len(samples)}")
    return lines


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line; 0 on success, 1 when generation or the self-test fails."""
    parser = argparse.ArgumentParser(prog="python -m evals.mutator", description=__doc__)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--print-counts", action="store_true")
    parser.add_argument("--verify-self-test", action="store_true")
    args = parser.parse_args(argv)
    try:
        mutator = AdversarialMutator(DEFAULT_ROOT, args.seed)
        samples = mutator.generate()
    except Exception as exc:
        print(f"mutator failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    if args.print_counts or args.verify_self_test:
        print("\n".join(count_lines(samples, mutator.skipped)))
    else:
        print(f"total: {len(samples)}")
    if not args.verify_self_test:
        return 0
    problems = mutator.verify(samples)
    covered = {(s.operator, s.variant) for s in samples}
    problems += [f"{op}/{v}: no case" for op, v in MUTATION_LABELS if (op, v) not in covered]
    for problem in problems:
        print(f"FAIL {problem}", file=sys.stderr)
    print(f"self-test: {'FAIL' if problems else 'PASS'} ({len(problems)} problem(s))")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
