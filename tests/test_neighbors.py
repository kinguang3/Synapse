from __future__ import annotations

from pathlib import Path

from synapse.bootstrap import build_application
from synapse.config import Settings
from synapse.domain.enums import NodeType, Provenance, RelationType
from synapse.domain.models import NodeDraft, Project, RelationDraft


def test_neighbors_keep_each_node_when_one_hub_is_dense(tmp_path: Path) -> None:
    application = build_application(Settings(home=tmp_path / "home"))
    project = application.projects.create(
        Project(id="proj", slug="proj", name="Proj", root_path=str(tmp_path / "repo"))
    )
    hub = _node(project.id, "hub")
    quiet = _node(project.id, "quiet")
    leaves = [_node(project.id, f"leaf-{index}") for index in range(6)]
    application.nodes.upsert_many([hub, quiet, *leaves])
    relations = [
        RelationDraft(
            id=f"hub-{index}",
            project_id=project.id,
            from_node_id=hub.id,
            to_node_id=leaf.id,
            relation_type=RelationType.CALLS,
            confidence=0.99,
            weight=1.0,
            provenance=Provenance.AST,
        )
        for index, leaf in enumerate(leaves)
    ]
    relations.append(
        RelationDraft(
            id="quiet-edge",
            project_id=project.id,
            from_node_id=quiet.id,
            to_node_id=leaves[0].id,
            relation_type=RelationType.CALLS,
            confidence=0.2,
            weight=1.0,
            provenance=Provenance.AST,
        )
    )
    application.relations.upsert_many(relations)

    found = application.relations.get_neighbors(
        [hub.id, quiet.id],
        direction="outgoing",
        limit_per_node=2,
        total_limit=8,
    )
    sources = {edge.from_node_id for edge in found}
    assert hub.id in sources
    assert quiet.id in sources
    assert sum(edge.from_node_id == hub.id for edge in found) == 2
    application.close()


def _node(project_id: str, key: str) -> NodeDraft:
    return NodeDraft(
        id=key,
        project_id=project_id,
        source_id=None,
        node_type=NodeType.FUNCTION,
        node_key=key,
        title=key,
        content="",
        search_text=key,
        tags="",
        content_hash=key,
        path=f"{key}.py",
        start_line=1,
        end_line=1,
    )
