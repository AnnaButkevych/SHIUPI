"""Офлайн-демонстрація (без API і ключа): ТЕСТОВЕ сховище, HashEmbedder, агент зі сценарієм.

УВАГА: це НЕ запуск справжньої моделі й НЕ база знань лабораторної. Скрипт показує:
чотири запуски інкрементної індексації, пошук із порогом, трасування і eval.citations.

    PYTHONPATH=. uv run python demo_offline.py
"""

import json
import tempfile
from pathlib import Path

import chromadb

from agent.environment import KnowledgeBase
from agent.loop import run_agent
from eval.citations import check_trace, vault_index
from kb.embedder import HashEmbedder
from kb.indexer import index_vault
from kb.search import search_knowledge
from kb.store import open_collection
from tests.conftest import write_vault


def main() -> None:
    tmp = Path(tempfile.mkdtemp())
    vault = write_vault(tmp / "vault")
    emb = HashEmbedder()
    col = open_collection(chromadb.EphemeralClient(), emb, name="kb_demo_run")
    print("== 1. первинний запуск:", index_vault(vault, col, emb))
    print("== 2. повторний без змін:", index_vault(vault, col, emb))
    note = vault / "Alpha" / "Merge.md"
    note.write_text(note.read_text(encoding="utf-8") + "\nДодано рядок.\n", encoding="utf-8")
    print("== 3. після редагування нотатки:", index_vault(vault, col, emb))
    (vault / "Beta" / "Review.md").unlink()
    print("== 4. після видалення нотатки:", index_vault(vault, col, emb))

    print("\n== пошук з порогом")
    print(search_knowledge(col, emb, "Rebase переносить коміти на нову базу", threshold=0.9))
    print(search_knowledge(col, emb, "квантова хромодинаміка", threshold=0.3))

    kb = KnowledgeBase(vault, col, emb)
    script = iter([
        {"action": "search_knowledge", "arguments": {"query": "Rebase переносить коміти на нову базу"}},
        {"action": "read_note", "arguments": {"note": "../../etc/passwd"}},
        {"action": "finish", "arguments": {"answer": "Rebase переносить коміти на нову базу [[Rebase#Що робить]]."}},
    ])
    state = run_agent("Що робить rebase?", decide=lambda g, o, s, m: next(script), kb=kb)
    trace = {"source": "scripted", "goal": state.goal, "final_answer": state.final_answer, "trace": state.trace}
    print("\n== eval.citations:", json.dumps(check_trace(trace, vault_index(vault)), ensure_ascii=False))


if __name__ == "__main__":
    main()
