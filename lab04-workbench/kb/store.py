"""Колекція Chroma: косинусна метрика і перевірка моделі ембедингів у метаданих."""

import os
from pathlib import Path

import chromadb

COLLECTION = "kb_notes"


class EmbedderMismatch(RuntimeError):
    """Колекцію побудовано іншою моделлю ембедингів або іншою розмірністю."""


def get_client(path: str | Path | None = None):
    """CHROMA_HOST задано -> HttpClient (клієнт-сервер), інакше PersistentClient."""
    host = os.getenv("CHROMA_HOST")
    if host:
        h, _, port = host.partition(":")
        return chromadb.HttpClient(host=h, port=int(port or 8000))
    return chromadb.PersistentClient(
        path=str(path or os.getenv("CHROMA_PATH", "chroma_data"))
    )


def open_collection(client, embedder, name: str = COLLECTION):
    """Відкриває або створює колекцію; кидає EmbedderMismatch за розбіжності моделі.

    get_or_create_collection залишає СТАРІ метадані, тому перевірку робимо самі.
    """
    col = client.get_or_create_collection(
        name,
        metadata={
            "hnsw:space": "cosine",
            "embedder": embedder.name,
            "embed_dim": embedder.dim,
        },
    )
    meta = col.metadata or {}
    if (
        meta.get("embedder") != embedder.name
        or int(meta.get("embed_dim", -1)) != embedder.dim
    ):
        raise EmbedderMismatch(
            f"collection '{name}' was built with {meta.get('embedder')}/{meta.get('embed_dim')}, "
            f"but the current embedder is {embedder.name}/{embedder.dim}; "
            "delete the collection (or chroma_data/) and re-index"
        )
    return col
