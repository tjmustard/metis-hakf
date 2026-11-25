"""Node file round-trip and deterministic dump."""

from pathlib import Path

import pytest

from hakf.core.ids import node_file_name
from hakf.core.nodefile import dump_node, load_node, parse_node

FIXTURES = sorted((Path(__file__).resolve().parents[1] / "fixtures" / "nodes").glob("*.md"))


def test_fixture_exists_and_is_named_by_the_grammar():
    assert FIXTURES
    for p in FIXTURES:
        assert p.name == node_file_name(load_node(p).id, load_node(p).version)


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name)
def test_round_trip_and_deterministic_dump(path):
    node = load_node(path)
    text = dump_node(node)
    assert load_node_text(text) == node
    assert dump_node(node) == text
    assert dump_node(load_node_text(text)) == text
    assert text.endswith("\n") and not text.endswith("\n\n") and "\r" not in text
    assert path.read_text(encoding="utf-8") == text  # the fixture is canonical


def load_node_text(text: str):
    return parse_node(text)


def test_fixture_has_both_projections_and_public_scope():
    node = load_node(FIXTURES[0])
    assert node.id.split(":")[1] == "chem"
    assert node.acl_scopes == ["public"]
    assert node.context_projection and node.kinetic_projection
    assert list(node.sections) == ["Context Projection", "Kinetic Projection"]


def test_section_order_template_first_then_alphabetical():
    node = load_node(FIXTURES[0])
    node = node.model_copy(
        update={
            "sections": {
                "Zeta": "z",
                "Alpha": "a",
                "Kinetic Projection": "k",
                "Context Projection": "c",
            }
        }
    )
    text = dump_node(node)
    order = [line for line in text.splitlines() if line.startswith("## ")]
    assert order == [
        "## Context Projection {#context-projection}",
        "## Kinetic Projection {#kinetic-projection}",
        "## Alpha {#alpha}",
        "## Zeta {#zeta}",
    ]
    assert dump_node(node, section_order=["Zeta"]).index("## Zeta") < dump_node(
        node, section_order=["Zeta"]
    ).index("## Alpha")


def test_crlf_input_is_normalized():
    text = FIXTURES[0].read_text(encoding="utf-8").replace("\n", "\r\n")
    assert parse_node(text) == load_node(FIXTURES[0])


def test_h2_inside_code_fence_is_body_text():
    node = load_node(FIXTURES[0])
    body = "```\n## not a heading\n```"
    node = node.model_copy(update={"sections": {"Context Projection": body}})
    assert parse_node(dump_node(node)).sections["Context Projection"] == body


@pytest.mark.parametrize(
    "mutate",
    [
        lambda t: t.removeprefix("---\n"),
        lambda t: t.replace("\n---\n", "\n", 1),
        lambda t: t.replace(
            "\n## Context Projection", "\nstray text\n\n## Context Projection", 1
        ).replace("---\n\nstray", "---\nstray"),
        lambda t: t + "\n## Context Projection {#again}\n\nx\n",
        lambda t: "---\n- a list\n---\n",
    ],
)
def test_malformed_files_raise_value_error(mutate):
    with pytest.raises(ValueError):
        parse_node(mutate(FIXTURES[0].read_text(encoding="utf-8")))


def test_python_object_tags_are_refused():
    text = (
        FIXTURES[0]
        .read_text(encoding="utf-8")
        .replace(
            "title: Automated Reaction Screening Protocol",
            "title: !!python/object/apply:os.getcwd []",
        )
    )
    with pytest.raises(Exception) as e:
        parse_node(text)
    assert "python/object" in str(e.value) or "could not determine" in str(e.value)
