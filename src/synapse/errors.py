from __future__ import annotations

from typing import Any


class SynapseError(Exception):
    code = "INTERNAL"

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "details": self.details}


class InvalidArgument(SynapseError):
    code = "INVALID_ARGUMENT"


class ProjectNotFound(SynapseError):
    code = "PROJECT_NOT_FOUND"


class NodeNotFound(SynapseError):
    code = "NODE_NOT_FOUND"


class AmbiguousProject(SynapseError):
    code = "AMBIGUOUS_PROJECT"


class IndexUnavailable(SynapseError):
    code = "INDEX_UNAVAILABLE"


class IndexLocked(SynapseError):
    code = "INDEX_LOCKED"


class StorageError(SynapseError):
    code = "STORAGE_ERROR"


class EmbeddingUnavailable(SynapseError):
    code = "EMBEDDING_UNAVAILABLE"
