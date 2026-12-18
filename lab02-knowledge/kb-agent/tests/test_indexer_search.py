import chromadb
import pytest

from agent.environment import KnowledgeBase
from kb.embedder import HashEmbedder
from kb.indexer import index_vault
from kb.search import NOT_FOUND, read_note, search_knowledge
from kb.store import EmbedderMismatch, open_collection


def test_incremental_indexing_four_runs(vault, collection, embedder):
    first = index_vault(vault, collection, embedder, 900)
    assert first.added == 3 and first.embedded_chunks == first.chunks_total > 0

    second = index_vault(vault, collection, embedder, 900)            # без змін
    assert (second.added, second.updated, second.deleted, second.unchanged) == (0, 0, 0, 3)
    assert second.embedded_chunks == 0                                # жодного виклику ембедингу

    (vault / "Alpha" / "Merge.md").write_text(
        (vault / "Alpha" / "Merge.md").read_text(encoding="utf-8") + "\nДодано новий рядок.\n", encoding="utf-8")
    third = index_vault(vault, collection, embedder, 900)             # редагування
    assert (third.added, third.updated, third.deleted, third.unchanged) == (0, 1, 0, 2)

    (vault / "Beta" / "Review.md").unlink()
    fourth = index_vault(vault, collection, embedder, 900)            # видалення
    assert (fourth.added, fourth.updated, fourth.deleted, fourth.unchanged) == (0, 0, 1, 2)
    titles = {m["title"] for m in collection.get()["metadatas"]}
    assert "Review" not in titles


def test_updated_metadata_is_refreshed_in_collection(vault, collection, embedder):
    index_vault(vault, collection, embedder, 900)
    note = vault / "Alpha" / "Rebase.md"
    text = note.read_text(encoding="utf-8").replace(
        "updated: 2026-01-10", "updated: 2026-02-01"
    )
    note.write_text(text, encoding="utf-8")

    report = index_vault(vault, collection, embedder, 900)

    assert report.updated == 1
    metadata = next(
        meta for meta in collection.get()["metadatas"] if meta["title"] == "Rebase"
    )
    assert metadata["updated"] == "2026-02-01"


def test_search_returns_tagged_fragments_with_reference(kb):
    out = search_knowledge(kb.collection, kb.embedder, "Rebase переносить коміти на нову базу", threshold=0.9)
    assert out.startswith("<fragment source=\"[[Rebase#Що робить]]\"")
    assert "distance=" in out


def test_tag_filter(kb):
    out = search_knowledge(kb.collection, kb.embedder, "коміти гілки злиття", tag="review", threshold=1.0)
    refs = [line for line in out.splitlines() if line.startswith("<fragment")]
    assert refs and all("[[Review#" in r for r in refs)


def test_threshold_and_not_found(kb):
    assert search_knowledge(kb.collection, kb.embedder, "квантова хромодинаміка кварки", threshold=0.3).startswith(NOT_FOUND)
    assert not search_knowledge(kb.collection, kb.embedder, "Rebase переносить коміти", threshold=0.9).startswith(NOT_FOUND)


def test_read_note_inside_and_outside_vault(vault):
    assert read_note(vault, "Merge").startswith('<note source="[[Merge]]"')
    assert read_note(vault, "../etc/passwd").startswith("ERROR")
    assert read_note(vault, "Немає такої").startswith(NOT_FOUND)


def test_embedder_mismatch_on_dimension_change(tmp_path):
    client = chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    open_collection(client, HashEmbedder(dim=64))
    with pytest.raises(EmbedderMismatch):
        open_collection(client, HashEmbedder(dim=128))
