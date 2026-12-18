"""Середовище агента ЛР 2: база знань (Obsidian + Chroma) замість словника фактів."""

import os
from dataclasses import dataclass
from pathlib import Path

from kb.embedder import Embedder, get_embedder
from kb.inbox import write_inbox_note
from kb.search import read_note, search_knowledge
from kb.store import get_client, open_collection

NOT_FOUND = "NOT_FOUND"


@dataclass
class KnowledgeBase:
    """Єдина точка доступу агента до бази знань (її підміняють у тестах)."""

    vault_root: Path
    collection: object
    embedder: Embedder

    def search(self, query: str, tag: str | None = None) -> str:
        return search_knowledge(self.collection, self.embedder, query, tag=tag)

    def read(self, note: str) -> str:
        return read_note(self.vault_root, note)

    def write(self, title: str, content: str) -> str:
        return write_inbox_note(self.vault_root, title, content)


def default_kb() -> KnowledgeBase:
    """Збирає базу знань із змінних оточення (OBSIDIAN_VAULT, CHROMA_PATH / CHROMA_HOST)."""
    vault = Path(os.getenv("OBSIDIAN_VAULT", "../kb-vault"))
    embedder = get_embedder()
    return KnowledgeBase(vault, open_collection(get_client(), embedder), embedder)
