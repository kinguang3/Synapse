from __future__ import annotations

import json
import math
import os
import time
import urllib.error
import urllib.request
from typing import Any

from synapse.config import EmbeddingSettings
from synapse.errors import EmbeddingUnavailable


def embedding_endpoint(base_url: str) -> str:
    stripped = base_url.strip().rstrip("/")
    if stripped.endswith("/embeddings"):
        return stripped
    return f"{stripped}/embeddings"


class OpenAICompatibleEmbeddingProvider:
    def __init__(self, settings: EmbeddingSettings) -> None:
        self._settings = settings
        self._endpoint = embedding_endpoint(settings.base_url)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors: list[list[float]] = []
        batch_size = max(1, self._settings.batch_size)
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            vectors.extend(self._request(batch))
        return vectors

    def _request(self, batch: list[str]) -> list[list[float]]:
        last_error = ""
        for attempt in range(self._settings.max_retries + 1):
            try:
                return self._request_once(batch)
            except urllib.error.HTTPError as exc:
                body = _read_error_body(exc)
                if exc.code == 429 or exc.code >= 500:
                    last_error = f"HTTP {exc.code}: {body}"
                    if attempt < self._settings.max_retries:
                        time.sleep(min(0.25 * (2**attempt), 2.0))
                        continue
                raise EmbeddingUnavailable(
                    f"Embedding 请求失败: HTTP {exc.code}",
                    details={"status": exc.code, "endpoint": self._endpoint},
                ) from exc
            except (urllib.error.URLError, TimeoutError) as exc:
                last_error = str(exc)
                if attempt < self._settings.max_retries:
                    time.sleep(min(0.25 * (2**attempt), 2.0))
                    continue
        raise EmbeddingUnavailable(
            f"Embedding 服务不可达: {last_error}",
            details={"endpoint": self._endpoint},
        )

    def _request_once(self, batch: list[str]) -> list[list[float]]:
        payload: dict[str, Any] = {
            "model": self._settings.model,
            "input": batch,
        }
        if self._settings.dimensions is not None:
            payload["dimensions"] = self._settings.dimensions
        headers = {"Content-Type": "application/json"}
        api_key = os.environ.get(self._settings.api_key_env, "").strip()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        request = urllib.request.Request(
            self._endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(
            request,
            timeout=self._settings.timeout_seconds,
        ) as response:
            raw = response.read().decode("utf-8")
        try:
            body = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise EmbeddingUnavailable(
                "Embedding 响应不是合法 JSON",
                details={"endpoint": self._endpoint},
            ) from exc
        if not isinstance(body, dict):
            raise EmbeddingUnavailable(
                "Embedding 响应格式无效",
                details={"endpoint": self._endpoint},
            )
        data = body.get("data")
        if not isinstance(data, list) or len(data) != len(batch):
            raise EmbeddingUnavailable(
                "Embedding 响应数量不匹配",
                details={
                    "endpoint": self._endpoint,
                    "expected": len(batch),
                    "received": len(data) if isinstance(data, list) else None,
                },
            )
        vectors: dict[int, list[float]] = {}
        for position, item in enumerate(data):
            if not isinstance(item, dict):
                raise EmbeddingUnavailable(
                    "Embedding 响应项格式无效",
                    details={"endpoint": self._endpoint},
                )
            index = item.get("index", position)
            if (
                not isinstance(index, int)
                or isinstance(index, bool)
                or index < 0
                or index >= len(batch)
                or index in vectors
            ):
                raise EmbeddingUnavailable(
                    "Embedding 响应索引无效",
                    details={"endpoint": self._endpoint, "index": index},
                )
            embedding = item.get("embedding")
            if not isinstance(embedding, list) or not embedding:
                raise EmbeddingUnavailable(
                    "Embedding 响应缺少向量",
                    details={"endpoint": self._endpoint, "index": index},
                )
            vector: list[float] = []
            for value in embedding:
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise EmbeddingUnavailable(
                        "Embedding 向量包含非数值",
                        details={"endpoint": self._endpoint, "index": index},
                    )
                number = float(value)
                if not math.isfinite(number):
                    raise EmbeddingUnavailable(
                        "Embedding 向量包含非有限值",
                        details={"endpoint": self._endpoint, "index": index},
                    )
                vector.append(number)
            vectors[index] = vector
        if len(vectors) != len(batch):
            raise EmbeddingUnavailable(
                "Embedding 响应不完整",
                details={"endpoint": self._endpoint},
            )
        return [vectors[index] for index in range(len(batch))]


def _read_error_body(exc: urllib.error.HTTPError) -> str:
    try:
        return exc.read().decode("utf-8", errors="replace")[:500]
    except OSError:
        return ""
