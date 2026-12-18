"""Єдина точка доступу до бази знань (ЛР 2) для сервісного шару."""

import os
import re
from dataclasses import dataclass
from pathlib import Path

from .embedder import Embedder, get_embedder
from .search import NOT_FOUND, read_note, search_knowledge
from .store import get_client, open_collection

REF = re.compile(r'source="(\[\[[^\]]+\]\])"')


@dataclass
class KnowledgeBase:
    vault_root: Path
    collection: object
    embedder: Embedder
    threshold: float | None = None  # None -> KB_MAX_DISTANCE із оточення

    def search(self, query: str, tag: str | None = None) -> str:
        return search_knowledge(
            self.collection, self.embedder, query, tag=tag, threshold=self.threshold
        )

    def read(self, note: str) -> str:
        return read_note(self.vault_root, note)


def refs_in(text: str) -> list[str]:
    """Унікальні посилання [[Нотатка#Розділ]] з результату search_knowledge (зі збереженням порядку)."""
    return list(dict.fromkeys(REF.findall(text)))


def is_not_found(text: str) -> bool:
    return text.startswith(NOT_FOUND)


def open_kb() -> KnowledgeBase:
    """База знань зі змінних оточення OBSIDIAN_VAULT, CHROMA_PATH / CHROMA_HOST."""
    embedder = get_embedder()
    return KnowledgeBase(
        Path(os.environ["OBSIDIAN_VAULT"]),
        open_collection(get_client(), embedder),
        embedder,
    )
