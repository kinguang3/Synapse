from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from synapse.domain.models import KnowledgeNode
from synapse.domain.scoring import normalize_scores, recency_score, relevance


@dataclass(slots=True)
class Candidate:
    node: KnowledgeNode
    lexical: float = 0.0
    graph: float = 0.0
    semantic: float = 0.0
    exact: bool = False
    snippet: str = ""
    reasons: list[str] = field(default_factory=list)
    score: float = 0.0


class HybridRanker:
    def __init__(
        self,
        *,
        weight_lexical: float,
        weight_graph: float,
        weight_recency: float,
        weight_importance: float,
        weight_confidence: float,
        weight_semantic: float = 0.0,
    ) -> None:
        self._weight_lexical = weight_lexical
        self._weight_graph = weight_graph
        self._weight_recency = weight_recency
        self._weight_importance = weight_importance
        self._weight_confidence = weight_confidence
        self._weight_semantic = weight_semantic

    def rank(
        self,
        candidates: dict[str, Candidate],
        *,
        now: datetime | None = None,
    ) -> list[Candidate]:
        raw_lexical = {
            node_id: candidate.lexical
            for node_id, candidate in candidates.items()
            if candidate.lexical > 0
        }
        normalized = normalize_scores(raw_lexical)
        semantic_active = (
            self._weight_semantic > 0
            and any(candidate.semantic > 0 for candidate in candidates.values())
        )
        total_weight = (
            self._weight_lexical
            + self._weight_graph
            + self._weight_recency
            + self._weight_importance
            + self._weight_confidence
            + (self._weight_semantic if semantic_active else 0.0)
        )
        factor = 1.0 / total_weight if semantic_active and total_weight > 0 else 1.0
        ranked: list[Candidate] = []
        for node_id, candidate in candidates.items():
            lexical = 1.0 if candidate.exact else normalized.get(node_id, 0.0)
            if candidate.exact and "exact_symbol" not in candidate.reasons:
                candidate.reasons.append("exact_symbol")
            elif candidate.lexical > 0 and "fts" not in candidate.reasons:
                candidate.reasons.append("fts")
            if candidate.semantic > 0 and "semantic" not in candidate.reasons:
                candidate.reasons.append("semantic")
            candidate.score = relevance(
                lexical=lexical,
                graph=candidate.graph,
                recency=recency_score(candidate.node.updated_at, now),
                salience=candidate.node.salience,
                confidence=candidate.node.confidence,
                weight_lexical=self._weight_lexical * factor,
                weight_graph=self._weight_graph * factor,
                weight_recency=self._weight_recency * factor,
                weight_importance=self._weight_importance * factor,
                weight_confidence=self._weight_confidence * factor,
                semantic=candidate.semantic,
                weight_semantic=self._weight_semantic * factor,
            )
            ranked.append(candidate)
        ranked.sort(key=lambda item: item.score, reverse=True)
        return ranked
