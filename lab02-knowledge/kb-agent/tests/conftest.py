"""Тестове сховище (fixture) — службові дані для тестів, НЕ база знань лабораторної."""

from pathlib import Path

import uuid

import chromadb
import pytest

from agent.environment import KnowledgeBase
from kb.embedder import HashEmbedder
from kb.store import open_collection

NOTES = {
    "Alpha/Rebase.md": """---
tags: [git, history]
source: https://example.org/rebase
updated: 2026-01-10
---
Вступ до нотатки.

## Що робить
Rebase переносить коміти гілки на нову базу і створює нові коміти.

## Обмеження
Не можна переписувати вже опубліковані коміти. Дивись [[Merge]].
""",
    "Alpha/Merge.md": """---
tags: [git]
source: https://example.org/merge
updated: 2026-01-11
---
## Що робить
Merge поєднує дві гілки через merge-коміт і зберігає історію.

## Коли застосовувати
Для інтеграції довгих гілок. Порівняй з [[Rebase]].
""",
    "Beta/Review.md": """---
tags: [review]
source: https://example.org/review
updated: 2026-01-12
---
## Мета
Рев'ю коду знаходить помилки до злиття і ділиться знаннями в команді.

## Change size
Малі pull request перевіряти легше. Пов'язано з [[Merge]].
""",
}


def write_vault(root: Path, notes: dict[str, str] = NOTES) -> Path:
    for rel, text in notes.items():
        f = root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    return root


@pytest.fixture
def vault(tmp_path) -> Path:
    return write_vault(tmp_path / "vault")


@pytest.fixture
def embedder() -> HashEmbedder:
    return HashEmbedder()


@pytest.fixture
def collection(embedder):
    client = chromadb.EphemeralClient()
    name = f"kb_test_{uuid.uuid4().hex}"
    return open_collection(client, embedder, name=name)


@pytest.fixture
def kb(vault, collection, embedder) -> KnowledgeBase:
    from kb.indexer import index_vault
    index_vault(vault, collection, embedder, 900)
    return KnowledgeBase(vault, collection, embedder)
