from __future__ import annotations

from pathlib import Path

from synapse.parsers.base import RawFile
from synapse.parsers.python_parser import PythonParser


def _parse(source: str) -> RawFile:
    return PythonParser().parse(Path("sample.py"), "sample.py", source.encode("utf-8"))


def _nodes(result: RawFile) -> dict[str, object]:
    return {node.local_key: node for node in result.nodes}


def _relations(result: RawFile) -> set[tuple[str, str, str]]:
    return {(rel.from_local_key, rel.relation_type, rel.to_local_key) for rel in result.relations}


def _refs(result: RawFile) -> set[tuple[str, str, str]]:
    return {(ref.from_local_key, ref.ref_kind, ref.target_text) for ref in result.unresolved}


def test_empty_source_still_has_file_node() -> None:
    result = _parse("")
    assert [node.local_key for node in result.nodes] == ["file"]
    assert result.nodes[0].node_type == "file"
    assert result.language == "python"
    assert result.path == "sample.py"
    assert result.relations == []
    assert result.unresolved == []
    assert result.diagnostics == []


def test_top_level_function_node() -> None:
    result = _parse('def greet(name: str) -> str:\n    return f"hi {name}"\n')
    node = _nodes(result)["greet"]
    assert node.node_type == "function"
    assert node.symbol_kind == "function"
    assert node.qualified_name == "greet"
    assert node.title == "greet"
    assert node.start_line == 1
    assert node.end_line == 2
    assert "python" in node.tags
    assert ("file", "CONTAINS", "greet") in _relations(result)


def test_class_with_methods() -> None:
    result = _parse(
        'class BookRecommender:\n    """Rank books."""\n\n'
        "    def recommend(self, history):\n"
        "        return history\n"
    )
    nodes = _nodes(result)
    assert nodes["BookRecommender"].node_type == "class"
    assert nodes["BookRecommender"].docstring == "Rank books."
    assert nodes["BookRecommender"].metadata["bases"] == []
    assert nodes["BookRecommender.recommend"].node_type == "method"
    assert nodes["BookRecommender.recommend"].qualified_name == "BookRecommender.recommend"
    assert ("file", "CONTAINS", "BookRecommender") in _relations(result)
    assert ("BookRecommender", "CONTAINS", "BookRecommender.recommend") in _relations(result)


def test_nested_class_qualified_names() -> None:
    result = _parse("class Outer:\n    class Inner:\n        def run(self):\n            pass\n")
    nodes = _nodes(result)
    assert nodes["Outer.Inner"].node_type == "class"
    assert nodes["Outer.Inner"].qualified_name == "Outer.Inner"
    assert nodes["Outer.Inner.run"].node_type == "method"
    assert ("Outer", "CONTAINS", "Outer.Inner") in _relations(result)
    assert ("Outer.Inner", "CONTAINS", "Outer.Inner.run") in _relations(result)


def test_async_function_is_a_function() -> None:
    result = _parse(
        "async def fetch(url):\n    return await download(url)\n\ndef download(url):\n    return url\n"
    )
    nodes = _nodes(result)
    assert nodes["fetch"].node_type == "function"
    assert ("fetch", "CALLS", "download") in _relations(result)


def test_function_docstring_captured() -> None:
    result = _parse('def build():\n    """Build one recommender."""\n    return 1\n')
    assert _nodes(result)["build"].docstring == "Build one recommender."


def test_call_edge_between_top_level_functions() -> None:
    result = _parse("def helper():\n    return 1\n\ndef main():\n    return helper()\n")
    assert ("main", "CALLS", "helper") in _relations(result)


def test_self_method_call_edge() -> None:
    result = _parse(
        "class Worker:\n"
        "    def run(self):\n"
        "        self.prepare()\n"
        "    def prepare(self):\n"
        "        pass\n"
    )
    assert ("Worker.run", "CALLS", "Worker.prepare") in _relations(result)


def test_builtin_calls_are_not_unresolved_refs() -> None:
    result = _parse("def main():\n    print(len([1, 2]))\n")
    assert _refs(result) == set()


def test_unresolved_call_is_recorded_as_ref() -> None:
    result = _parse("def main():\n    unknown_helper()\n")
    assert ("main", "call", "unknown_helper") in _refs(result)
    assert ("main", "CALLS", "unknown_helper") not in _relations(result)


def test_inherits_edge_to_local_base() -> None:
    result = _parse("class Animal:\n    pass\n\nclass Dog(Animal):\n    pass\n")
    assert ("Dog", "INHERITS", "Animal") in _relations(result)


def test_inherits_edges_to_multiple_bases() -> None:
    result = _parse(
        "class Mixin:\n    pass\n\nclass Base:\n    pass\n\nclass Child(Mixin, Base):\n    pass\n"
    )
    relations = _relations(result)
    assert ("Child", "INHERITS", "Mixin") in relations
    assert ("Child", "INHERITS", "Base") in relations
    assert _nodes(result)["Child"].metadata["bases"] == ["Mixin", "Base"]


def test_inherits_external_base_is_unresolved_ref() -> None:
    result = _parse("class Child(ExternalBase):\n    pass\n")
    assert ("Child", "inherit", "ExternalBase") in _refs(result)
    assert not any(rel.relation_type == "INHERITS" for rel in result.relations)


def test_duplicate_function_definitions_get_numbered_keys() -> None:
    result = _parse(
        "def run():\n    return 1\n\ndef run():\n    return 2\n\ndef run():\n    return 3\n"
    )
    keys = [node.local_key for node in result.nodes]
    assert keys == ["file", "run", "run#2", "run#3"]
    assert _nodes(result)["run"].qualified_name == "run"
    assert _nodes(result)["run#2"].qualified_name == "run"
    relations = _relations(result)
    assert ("file", "CONTAINS", "run") in relations
    assert ("file", "CONTAINS", "run#2") in relations
    assert ("file", "CONTAINS", "run#3") in relations


def test_duplicate_class_definitions_get_numbered_keys() -> None:
    result = _parse("class Widget:\n    pass\n\nclass Widget:\n    pass\n")
    assert [node.local_key for node in result.nodes] == ["file", "Widget", "Widget#2"]


def test_broken_syntax_does_not_crash() -> None:
    result = _parse("def broken(:\n    pass\n")
    assert result.nodes[0].local_key == "file"
    assert isinstance(result.diagnostics, list)


def test_garbage_source_does_not_crash() -> None:
    result = _parse("((((((((((\n")
    assert [node.local_key for node in result.nodes] == ["file"]
    assert result.relations == []
    assert isinstance(result.diagnostics, list)


def test_import_statements_become_unresolved_refs() -> None:
    result = _parse("import os\nfrom pathlib import Path\n\ndef main():\n    os.getcwd()\n")
    refs = _refs(result)
    assert ("file", "import", "os") in refs
    assert ("file", "import", "pathlib") in refs
    # Module attribute calls are kept as heuristic call refs, not CALLS edges.
    assert ("main", "call", "os.getcwd") in refs


def test_decorated_function_is_parsed() -> None:
    result = _parse("@cache\ndef expensive():\n    return 1\n")
    assert _nodes(result)["expensive"].node_type == "function"


def test_function_inside_function_is_nested() -> None:
    result = _parse("def outer():\n    def inner():\n        return 1\n    return inner()\n")
    nodes = _nodes(result)
    assert nodes["outer.inner"].node_type == "function"
    assert nodes["outer.inner"].qualified_name == "outer.inner"
    assert ("outer", "CONTAINS", "outer.inner") in _relations(result)
    # Current parser only resolves top-level names for plain calls, so the
    # call to the nested function is kept as an unresolved ref.
    assert ("outer", "call", "inner") in _refs(result)


def test_line_numbers_cover_class_body() -> None:
    result = _parse("class A:\n    x = 1\n\n    def m(self):\n        pass\n")
    node = _nodes(result)["A"]
    assert (node.start_line, node.end_line) == (1, 5)
    method = _nodes(result)["A.m"]
    assert (method.start_line, method.end_line) == (4, 5)


def test_supports_python_files_and_language() -> None:
    parser = PythonParser()
    assert parser.supports(Path("a.py"), None)
    assert parser.supports(Path("a.py"), "python")
    assert parser.supports(Path("a.txt"), "python")
    assert not parser.supports(Path("a.txt"), None)
    assert not parser.supports(Path("a.md"), "markdown")
