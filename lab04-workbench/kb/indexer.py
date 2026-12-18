"""Інкрементна індексація: перераховуються ембединги лише змінених нотаток."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

from .chunker import DEFAULT_CHUNK_CHARS, chunk_note
from .vault import read_vault


@dataclass
class IndexReport:
    added: int = 0
    updated: int = 0
    deleted: int = 0
    unchanged: int = 0
    chunks_total: int = 0
    embedded_chunks: int = 0  # скільки фрагментів реально відправлено на ембединг

    def __str__(self) -> str:
        return (
            f"added={self.added} updated={self.updated} deleted={self.deleted} "
            f"unchanged={self.unchanged} | chunks_total={self.chunks_total} "
            f"embedded_chunks={self.embedded_chunks}"
        )


def _note_hash(note, chunk_chars: int) -> str:
    # хеш включає параметри, що впливають на фрагменти: інакше зміна chunk_chars не помічається
    payload = f"{chunk_chars}|{note.title}|{note.tags}|{note.source}|{note.body}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _existing(collection) -> dict[str, dict]:
    """note_path -> {"hash": ..., "ids": [...]}"""
    res = collection.get(include=["metadatas"])
    out: dict[str, dict] = {}
    for cid, meta in zip(res["ids"], res["metadatas"]):
        entry = out.setdefault(
            meta["note_path"], {"hash": meta["note_hash"], "ids": []}
        )
        entry["ids"].append(cid)
    return out


def index_vault(
    vault_root: Path, collection, embedder, chunk_chars: int = DEFAULT_CHUNK_CHARS
) -> IndexReport:
    report = IndexReport()
    notes = read_vault(vault_root)
    existing = _existing(collection)
    seen = set()

    for note in notes:
        seen.add(note.path)
        h = _note_hash(note, chunk_chars)
        old = existing.get(note.path)
        if old and old["hash"] == h:
            report.unchanged += 1
            continue
        if old:
            collection.delete(ids=old["ids"])
            report.updated += 1
        else:
            report.added += 1
        chunks = chunk_note(note, chunk_chars)
        if not chunks:
            continue
        vectors = embedder.embed_documents([c.embed_text() for c in chunks])
        metadatas = []
        for c in chunks:
            meta = {
                "note_path": c.note_path,
                "note_hash": h,
                "title": c.title,
                "section": c.section,
                "source": note.source,
                "updated": note.updated,
            }
            meta.update({f"tag:{t}": True for t in c.tags})
            metadatas.append(meta)
        collection.add(
            ids=[c.id for c in chunks],
            embeddings=vectors,
            documents=[c.text for c in chunks],
            metadatas=metadatas,
        )
        report.embedded_chunks += len(chunks)

    for path, old in existing.items():
        if path not in seen:  # нотатку видалено зі сховища
            collection.delete(ids=old["ids"])
            report.deleted += 1

    report.chunks_total = collection.count()
    return report
