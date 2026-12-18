from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from synapse.bootstrap import build_application
from synapse.config import EmbeddingSettings, Settings
from synapse.errors import EmbeddingUnavailable
from synapse.integrations.embeddings import OpenAICompatibleEmbeddingProvider


class FakeEmbeddingProvider:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[list[str]] = []

    def embed(self, texts: list[str]) -> list[list[float]]:
        if self.fail:
            raise EmbeddingUnavailable("embedding backend offline")
        self.calls.append(list(texts))
        vectors: list[list[float]] = []
        for text in texts:
            lowered = text.lower()
            if any(term in lowered for term in ("feline", "cat")):
                vectors.append([1.0, 0.0, 0.0])
            elif any(term in lowered for term in ("budget", "finance", "money")):
                vectors.append([0.0, 1.0, 0.0])
            elif any(term in lowered for term in ("widget", "build")):
                vectors.append([0.0, 0.0, 1.0])
            else:
                vectors.append([0.1, 0.1, 0.1])
        return vectors


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _seed(root: Path) -> None:
    _write(
        root / "cats.py",
        "def feed_cat() -> str:\n"
        "    return 'cat food'\n",
    )
    _write(
        root / "finance.py",
        "def calculate_budget() -> int:\n"
        "    return 100\n",
    )
    _write(
        root / "widgets.py",
        "def build_widget() -> str:\n"
        "    return 'widget'\n",
    )


def _settings(
    tmp_path: Path,
    *,
    enabled: bool = True,
    index_on_ingest: bool = True,
) -> Settings:
    return Settings(
        home=tmp_path / "home",
        embedding={
            "enabled": enabled,
            "base_url": "http://127.0.0.1:9/v1",
            "model": "fake-embedding",
            "batch_size": 2,
            "max_retries": 0,
            "index_on_ingest": index_on_ingest,
        },
    )


def _embedding_count(application: Any) -> int:
    row = application.database.connect().execute(
        "SELECT COUNT(*) AS count FROM node_embeddings"
    ).fetchone()
    return int(row["count"]) if row else 0


def test_incremental_index_builds_and_updates_embeddings(tmp_path: Path) -> None:
    root = tmp_path / "project"
    _seed(root)
    provider = FakeEmbeddingProvider()

    with build_application(
        _settings(tmp_path),
        embedding_provider=provider,
    ) as application:
        project_id = application.project_tools.register(str(root))["id"]
        first = application.project_tools.index(project_id)["stats"]

        assert first["embeddings_upserted"] > 0
        assert first["embeddings_skipped"] == 0
        assert first["embedding_errors"] == []
        total = _embedding_count(application)
        assert total == first["embeddings_upserted"]

        second = application.project_tools.index(project_id)["stats"]
        assert second["embeddings_upserted"] == 0
        assert second["embeddings_skipped"] == total
        assert _embedding_count(application) == total
        assert provider.calls

        semantic = application.search_tools.search(
            "feline",
            project=project_id,
            mode="semantic",
            node_types=["function"],
            limit=5,
        )
        assert semantic["meta"]["degraded"] == []
        assert semantic["results"]
        assert semantic["results"][0]["path"] == "cats.py"
        assert "semantic" in semantic["results"][0]["reasons"]

        hybrid = application.search_tools.search(
            "feline",
            project=project_id,
            mode="hybrid",
            node_types=["function"],
            limit=5,
        )
        assert hybrid["results"]
        assert hybrid["results"][0]["path"] == "cats.py"
        assert "semantic" in hybrid["results"][0]["reasons"]

        _write(
            root / "cats.py",
            "def feed_cat() -> str:\n"
            "    return 'cat food'\n\n"
            "def pet_cat() -> str:\n"
            "    return 'feline purr'\n",
        )
        changed = application.project_tools.index(project_id)["stats"]
        assert changed["embeddings_upserted"] > 0
        assert changed["embeddings_skipped"] > 0
        assert _embedding_count(application) > total

        (root / "cats.py").unlink()
        deleted = application.project_tools.index(project_id)["stats"]
        assert deleted["nodes_removed"] > 0
        orphaned = application.database.connect().execute(
            """
            SELECT COUNT(*) AS count
            FROM node_embeddings e
            LEFT JOIN nodes n ON n.id = e.node_id
            WHERE n.id IS NULL
            """
        ).fetchone()
        assert orphaned is not None
        assert int(orphaned["count"]) == 0


def test_hybrid_and_semantic_degrade_when_provider_fails(tmp_path: Path) -> None:
    root = tmp_path / "project"
    _seed(root)
    provider = FakeEmbeddingProvider(fail=True)

    with build_application(
        _settings(tmp_path),
        embedding_provider=provider,
    ) as application:
        project_id = application.project_tools.register(str(root))["id"]
        stats = application.project_tools.index(project_id)["stats"]
        assert stats["embedding_errors"]
        assert stats["failed"] == 0

        with pytest.raises(EmbeddingUnavailable):
            application.embeddings.index_project(project_id)

        provider.fail = False
        application.embeddings.index_project(project_id)
        provider.fail = True

        hybrid = application.search_tools.search(
            "build_widget",
            project=project_id,
            mode="hybrid",
        )
        assert hybrid["results"]
        assert "semantic_unavailable" in hybrid["meta"]["degraded"]

        semantic = application.search_tools.search(
            "build_widget",
            project=project_id,
            mode="semantic",
        )
        assert semantic["results"]
        assert "semantic_unavailable" in semantic["meta"]["degraded"]


def test_memory_remember_is_embedded_for_semantic_recall(tmp_path: Path) -> None:
    root = tmp_path / "project"
    _seed(root)
    provider = FakeEmbeddingProvider()

    with build_application(
        _settings(tmp_path),
        embedding_provider=provider,
    ) as application:
        project_id = application.project_tools.register(str(root))["id"]
        application.project_tools.index(project_id)
        memory = application.memory_tools.remember(
            project_id,
            "A feline mascot improves morale.",
            title="Team mascot",
            memory_type="decision",
        )
        node_id = memory["node"]["node_id"]
        row = application.database.connect().execute(
            "SELECT node_id FROM node_embeddings WHERE node_id = ?",
            (node_id,),
        ).fetchone()
        assert row is not None

        recalled = application.memory_tools.recall(
            "cat",
            project=project_id,
            mode="semantic",
        )
        assert recalled["meta"]["degraded"] == []
        assert recalled["results"]
        assert recalled["results"][0]["node_id"] == node_id


def test_semantic_unavailable_without_enabled_embeddings(tmp_path: Path) -> None:
    root = tmp_path / "project"
    _seed(root)
    with build_application(_settings(tmp_path, enabled=False)) as application:
        project_id = application.project_tools.register(str(root))["id"]
        application.project_tools.index(project_id)
        result = application.search_tools.search(
            "build_widget",
            project=project_id,
            mode="semantic",
        )
        assert result["results"]
        assert "semantic_unavailable" in result["meta"]["degraded"]
        assert application.embeddings.status(project_id)["enabled"] is False


def test_semantic_unavailable_when_index_has_no_vectors(tmp_path: Path) -> None:
    root = tmp_path / "project"
    _seed(root)
    provider = FakeEmbeddingProvider()

    with build_application(
        _settings(tmp_path, index_on_ingest=False),
        embedding_provider=provider,
    ) as application:
        project_id = application.project_tools.register(str(root))["id"]
        application.project_tools.index(project_id)
        result = application.search_tools.search(
            "build_widget",
            project=project_id,
            mode="semantic",
        )
        assert result["results"]
        assert "semantic_unavailable" in result["meta"]["degraded"]
        assert provider.calls == []


def test_cli_embeddings_commands_with_fake_provider(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from typer.testing import CliRunner

    import synapse.integrations.cli.main as cli

    root = tmp_path / "project"
    _seed(root)
    provider = FakeEmbeddingProvider()
    settings = _settings(tmp_path)
    monkeypatch.setattr(
        cli,
        "build_application",
        lambda: build_application(settings, embedding_provider=provider),
    )
    runner = CliRunner()
    registered = runner.invoke(
        cli.app,
        ["projects", "register", str(root), "--index", "--json"],
    )
    assert registered.exit_code == 0, registered.output
    project_id = json.loads(registered.output)["id"]

    built = runner.invoke(
        cli.app,
        ["embeddings", "build", project_id, "--json"],
    )
    assert built.exit_code == 0, built.output
    built_payload = json.loads(built.output)
    assert built_payload["embedded"] == 0
    assert built_payload["skipped"] > 0

    status = runner.invoke(
        cli.app,
        ["embeddings", "status", project_id, "--json"],
    )
    assert status.exit_code == 0, status.output
    status_payload = json.loads(status.output)
    assert status_payload["enabled"] is True
    assert status_payload["embedded"] > 0

    searched = runner.invoke(
        cli.app,
        ["search", "feline", "--project", project_id, "--mode", "semantic", "--json"],
    )
    assert searched.exit_code == 0, searched.output
    assert json.loads(searched.output)["results"][0]["path"] == "cats.py"


def test_openai_compatible_provider_request_and_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[dict[str, Any]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            captured.append(
                {
                    "path": self.path,
                    "authorization": self.headers.get("Authorization"),
                    "payload": payload,
                }
            )
            body = json.dumps(
                {
                    "data": [
                        {"index": 1, "embedding": [0.0, 1.0]},
                        {"index": 0, "embedding": [1.0, 0.0]},
                    ]
                }
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        monkeypatch.setenv("TEST_EMBED_KEY", "secret")
        provider = OpenAICompatibleEmbeddingProvider(
            EmbeddingSettings(
                enabled=True,
                base_url=f"http://127.0.0.1:{server.server_port}/v1",
                model="test-model",
                api_key_env="TEST_EMBED_KEY",
                dimensions=2,
                max_retries=0,
            )
        )
        vectors = provider.embed(["first", "second"])
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    assert vectors == [[1.0, 0.0], [0.0, 1.0]]
    assert captured[0]["path"] == "/v1/embeddings"
    assert captured[0]["authorization"] == "Bearer secret"
    assert captured[0]["payload"] == {
        "model": "test-model",
        "input": ["first", "second"],
        "dimensions": 2,
    }
