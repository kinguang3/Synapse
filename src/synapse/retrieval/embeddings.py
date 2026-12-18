from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any

from synapse.config import Settings
from synapse.core.hashing import sha256_text
from synapse.domain.models import KnowledgeNode
from synapse.errors import EmbeddingUnavailable
from synapse.ports.embeddings import EmbeddingPort
from synapse.storage.sqlite.repositories import EmbeddingRepository, NodeRepository


@dataclass(slots=True)
class EmbeddingStats:
    model: str = ""
    embedded: int = 0
    skipped: int = 0
    batches: int = 0
    duration_ms: int = 0
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "embedded": self.embedded,
            "skipped": self.skipped,
            "batches": self.batches,
            "duration_ms": self.duration_ms,
            "errors": self.errors,
        }


def embedding_text(node: KnowledgeNode, *, max_chars: int = 4000) -> str:
    parts = [
        node.title,
        node.qualified_name or "",
        node.path or "",
        node.summary or "",
        node.tags.strip(),
        (node.content or "").strip(),
    ]
    text = "\n".join(part for part in parts if part)
    return text[:max_chars].strip()


class EmbeddingService:
    def __init__(
        self,
        *,
        settings: Settings,
        nodes: NodeRepository,
        repository: EmbeddingRepository,
        provider: EmbeddingPort | None = None,
    ) -> None:
        self._settings = settings
        self._nodes = nodes
        self._repository = repository
        self._provider = provider

    @property
    def enabled(self) -> bool:
        return self._settings.embedding.enabled and self._provider is not None

    @property
    def model(self) -> str:
        return self._settings.embedding.model

    @property
    def index_on_ingest(self) -> bool:
        return self._settings.embedding.index_on_ingest

    def status(self, project_id: str) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "model": self.model,
            "embedded": self._repository.count(project_id, self.model),
            "min_similarity": self._settings.retrieval.semantic_min_similarity,
        }

    def embed_query(self, text: str) -> list[float]:
        if not self.enabled:
            raise EmbeddingUnavailable(
                "向量检索未启用",
                details={"hint": "设置 [embedding] enabled=true 并提供 base_url 与 model"},
            )
        vectors = self._embed_texts([text])
        if not vectors:
            raise EmbeddingUnavailable("Embedding 服务返回空结果")
        return vectors[0]

    def search(
        self,
        query: str,
        *,
        project_id: str | None,
        limit: int,
        node_types: list[str] | None = None,
        path_prefix: str | None = None,
    ) -> list[tuple[KnowledgeNode, float]]:
        if (
            project_id is not None
            and self._repository.count(project_id, self.model) == 0
        ):
            raise EmbeddingUnavailable(
                "项目尚未构建向量索引",
                details={"hint": "运行 synapse embeddings build"},
            )
        query_vector = self.embed_query(query)
        return self._repository.search_similar(
            project_id=project_id,
            query_vector=query_vector,
            model=self.model,
            limit=limit,
            node_types=node_types,
            path_prefix=path_prefix,
            min_similarity=self._settings.retrieval.semantic_min_similarity,
        )

    def index_project(
        self,
        project_id: str,
        *,
        force: bool = False,
    ) -> EmbeddingStats:
        if not self.enabled:
            return EmbeddingStats(model=self.model)
        started = time.monotonic()
        existing = (
            {}
            if force
            else self._repository.hashes_for_project(project_id, self.model)
        )
        pending: list[tuple[str, str, str]] = []
        skipped = 0
        for node in self._nodes.all_for_project(project_id):
            text = embedding_text(
                node,
                max_chars=self._settings.embedding.max_chars,
            )
            if not text:
                skipped += 1
                continue
            digest = sha256_text(text)
            if not force and existing.get(node.id) == digest:
                skipped += 1
                continue
            pending.append((node.id, text, digest))
        stats = self._store_pending(project_id, pending, started)
        stats.skipped = skipped
        return stats

    def index_nodes(
        self,
        project_id: str,
        nodes: list[KnowledgeNode],
        *,
        force: bool = False,
    ) -> EmbeddingStats:
        if not self.enabled:
            return EmbeddingStats(model=self.model)
        started = time.monotonic()
        existing = (
            {}
            if force
            else self._repository.hashes_for_project(project_id, self.model)
        )
        pending: list[tuple[str, str, str]] = []
        skipped = 0
        for node in nodes:
            if node.project_id != project_id:
                continue
            text = embedding_text(
                node,
                max_chars=self._settings.embedding.max_chars,
            )
            if not text:
                skipped += 1
                continue
            digest = sha256_text(text)
            if not force and existing.get(node.id) == digest:
                skipped += 1
                continue
            pending.append((node.id, text, digest))
        stats = self._store_pending(project_id, pending, started)
        stats.skipped = skipped
        return stats

    def _store_pending(
        self,
        project_id: str,
        pending: list[tuple[str, str, str]],
        started: float,
    ) -> EmbeddingStats:
        stats = EmbeddingStats(model=self.model)
        if not pending:
            stats.duration_ms = int((time.monotonic() - started) * 1000)
            return stats
        texts_by_hash: dict[str, str] = {}
        node_ids_by_hash: dict[str, list[str]] = {}
        for node_id, text, digest in pending:
            texts_by_hash.setdefault(digest, text)
            node_ids_by_hash.setdefault(digest, []).append(node_id)
        hashes = list(texts_by_hash)
        batch_size = max(1, self._settings.embedding.batch_size)
        dimensions: int | None = None
        for start in range(0, len(hashes), batch_size):
            chunk = hashes[start : start + batch_size]
            vectors = self._embed_texts([texts_by_hash[digest] for digest in chunk])
            if len(vectors) != len(chunk):
                raise EmbeddingUnavailable(
                    "Embedding 返回数量与输入不一致",
                    details={"expected": len(chunk), "received": len(vectors)},
                )
            items: list[tuple[str, str, list[float]]] = []
            for digest, vector in zip(chunk, vectors, strict=True):
                if not vector:
                    raise EmbeddingUnavailable("Embedding 返回空向量")
                if dimensions is None:
                    dimensions = len(vector)
                elif len(vector) != dimensions:
                    raise EmbeddingUnavailable(
                        "Embedding 向量维度不一致",
                        details={
                            "expected": dimensions,
                            "received": len(vector),
                        },
                    )
                for node_id in node_ids_by_hash[digest]:
                    items.append((node_id, digest, vector))
            stats.embedded += self._repository.upsert_many(
                project_id=project_id,
                model=self.model,
                items=items,
            )
            stats.batches += 1
        stats.duration_ms = int((time.monotonic() - started) * 1000)
        return stats

    def _embed_texts(self, texts: list[str]) -> list[list[float]]:
        if self._provider is None:
            raise EmbeddingUnavailable(
                "向量检索未启用",
                details={"hint": "设置 [embedding] enabled=true 并提供 base_url 与 model"},
            )
        try:
            vectors = self._provider.embed(texts)
        except EmbeddingUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001
            raise EmbeddingUnavailable(f"Embedding 调用失败: {exc}") from exc
        validated: list[list[float]] = []
        for vector in vectors:
            result: list[float] = []
            for value in vector:
                number = float(value)
                if not math.isfinite(number):
                    raise EmbeddingUnavailable("Embedding 向量包含非有限值")
                result.append(number)
            validated.append(result)
        return validated
