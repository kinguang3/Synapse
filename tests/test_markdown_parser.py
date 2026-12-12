from __future__ import annotations

from pathlib import Path

from synapse.parsers.base import RawFile
from synapse.parsers.markdown_parser import MarkdownParser


def _parse(source: str) -> RawFile:
    return MarkdownParser().parse(Path("doc.md"), "doc.md", source.encode("utf-8"))


def _nodes(result: RawFile) -> dict[str, object]:
    return {node.local_key: node for node in result.nodes}


def _relations(result: RawFile) -> set[tuple[str, str, str]]:
    return {(rel.from_local_key, rel.relation_type, rel.to_local_key) for rel in result.relations}


def _refs(result: RawFile) -> set[tuple[str, str, str]]:
    return {(ref.from_local_key, ref.ref_kind, ref.target_text) for ref in result.unresolved}


def test_empty_document_still_has_doc_node() -> None:
    result = _parse("")
    assert [node.local_key for node in result.nodes] == ["doc"]
    assert result.nodes[0].node_type == "document"
    assert result.language == "markdown"
    assert result.relations == []
    assert result.unresolved == []
    assert result.diagnostics == []


def test_headings_become_sections() -> None:
    result = _parse("# Overview\n\nSome text.\n\n## Details\n\nMore text.\n")
    nodes = _nodes(result)
    assert nodes["Overview"].node_type == "doc_section"
    assert nodes["Overview"].title == "Overview"
    assert nodes["Overview"].metadata["level"] == 1
    assert nodes["Overview/Details"].node_type == "doc_section"
    assert nodes["Overview/Details"].metadata["level"] == 2
    relations = _relations(result)
    assert ("doc", "CONTAINS", "Overview") in relations
    assert ("Overview", "CONTAINS", "Overview/Details") in relations


def test_deeper_heading_nesting_uses_nearest_parent() -> None:
    result = _parse("# A\n\n## B\n\n### C\n\n## D\n")
    nodes = _nodes(result)
    assert set(nodes) == {"doc", "A", "A/B", "A/B/C", "A/D"}
    relations = _relations(result)
    assert ("A/B", "CONTAINS", "A/B/C") in relations
    assert ("A", "CONTAINS", "A/D") in relations
    assert ("A/B", "CONTAINS", "A/D") not in relations


def test_duplicate_headings_get_numbered_keys() -> None:
    result = _parse("# Same\n\n# Same\n\n# Same\n")
    assert [node.local_key for node in result.nodes] == ["doc", "Same", "Same#2", "Same#3"]


def test_front_matter_title_and_tags() -> None:
    result = _parse("---\ntitle: My Doc\ntags: [guide, setup]\n---\n\n# Head\n")
    doc = _nodes(result)["doc"]
    assert doc.title == "My Doc"
    assert doc.metadata["front_matter"]["title"] == "My Doc"
    assert "guide" in doc.tags
    assert "setup" in doc.tags


def test_relative_link_is_unresolved_ref() -> None:
    result = _parse("# Guide\n\nSee [other page](other.md) for details.\n")
    assert ("Guide", "link", "other.md") in _refs(result)


def test_external_and_anchor_links_are_skipped() -> None:
    result = _parse(
        "# Guide\n\n[web](https://example.com) [anchor](#section) [mail](mailto:a@b.c)\n"
    )
    assert _refs(result) == set()


def test_same_link_twice_in_one_section_is_deduped() -> None:
    result = _parse("# Guide\n\n[one](other.md) and [two](other.md)\n")
    assert _refs(result) == {("Guide", "link", "other.md")}


def test_no_headings_text_becomes_root_section() -> None:
    result = _parse("Just some text, no headings.\n")
    nodes = _nodes(result)
    assert nodes["root"].node_type == "doc_section"
    assert ("doc", "CONTAINS", "root") in _relations(result)


def test_text_before_first_heading_becomes_root_section() -> None:
    result = _parse("Intro paragraph.\n\n# First\n\nBody.\n")
    nodes = _nodes(result)
    assert "root" in nodes
    assert nodes["root"].content.strip() == "Intro paragraph."
    assert ("doc", "CONTAINS", "root") in _relations(result)
    assert ("doc", "CONTAINS", "First") in _relations(result)


def test_section_line_numbers() -> None:
    result = _parse("# One\n\ntext\n\n# Two\n\ntext\n")
    one = _nodes(result)["One"]
    two = _nodes(result)["Two"]
    assert (one.start_line, one.end_line) == (1, 4)
    assert (two.start_line, two.end_line) == (5, 7)


def test_supports_markdown_files_and_language() -> None:
    parser = MarkdownParser()
    assert parser.supports(Path("a.md"), None)
    assert parser.supports(Path("a.markdown"), None)
    assert parser.supports(Path("a.txt"), "markdown")
    assert not parser.supports(Path("a.txt"), None)
    assert not parser.supports(Path("a.py"), "python")
