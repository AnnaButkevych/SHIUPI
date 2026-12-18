"""Розбиття нотатки на фрагменти за заголовками другого рівня (##).

Межі фрагмента збігаються з логічними розділами нотатки: так посилання
[[Нотатка#Розділ]] вказує точно на місце, звідки взято текст. Розділ, довший за
chunk_chars, ділиться за абзацами без розривання абзаців.
"""

import re
from dataclasses import dataclass, field

from .vault import Note

DEFAULT_CHUNK_CHARS = 900
H2 = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)


@dataclass
class Chunk:
    id: str
    note_path: str
    title: str
    section: str
    text: str
    tags: list[str] = field(default_factory=list)

    @property
    def ref(self) -> str:
        return (
            f"[[{self.title}#{self.section}]]" if self.section else f"[[{self.title}]]"
        )

    def embed_text(self) -> str:
        """Текст для ембедингу: з назвою нотатки й розділу для контексту."""
        head = f"{self.title} — {self.section}" if self.section else self.title
        return f"{head}\n{self.text}"


def _split_long(text: str, limit: int) -> list[str]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    parts, cur = [], ""
    for p in paragraphs:
        if cur and len(cur) + len(p) + 2 > limit:
            parts.append(cur)
            cur = p
        else:
            cur = f"{cur}\n\n{p}" if cur else p
    if cur:
        parts.append(cur)
    # абзац, що сам перевищує ліміт, ріжемо за реченнями/символами
    out = []
    for part in parts:
        while len(part) > limit * 1.5:
            cut = part.rfind(". ", 0, limit)
            cut = cut + 1 if cut > 0 else limit
            out.append(part[:cut].strip())
            part = part[cut:].strip()
        out.append(part)
    return out


def chunk_note(note: Note, chunk_chars: int = DEFAULT_CHUNK_CHARS) -> list[Chunk]:
    body = note.body.strip()
    matches = list(H2.finditer(body))
    sections: list[tuple[str, str]] = []
    if not matches:
        sections.append(("", body))
    else:
        preface = body[: matches[0].start()].strip()
        if preface:
            sections.append(("", preface))
        for i, m in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
            sections.append((m.group(1).strip(), body[m.end() : end].strip()))
    chunks: list[Chunk] = []
    for section, text in sections:
        if not text:
            continue
        pieces = [text] if len(text) <= chunk_chars else _split_long(text, chunk_chars)
        for piece in pieces:
            chunks.append(
                Chunk(
                    id=f"{note.path}::{len(chunks)}",
                    note_path=note.path,
                    title=note.title,
                    section=section,
                    text=piece,
                    tags=note.tags,
                )
            )
    return chunks
