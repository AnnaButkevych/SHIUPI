"""Читання сховища Obsidian: нотатки, властивості (frontmatter), вікі-посилання.

Також містить захист від виходу за межі сховища (resolve_in_vault).
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

import frontmatter

# [[Нотатка]], [[Нотатка#Розділ]], [[Нотатка|псевдонім]], [[Нотатка#Розділ|псевдонім]]
WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:#([^\]|]*))?(?:\|[^\]]*)?\]\]")
SKIP_DIRS = {".obsidian", ".trash", "_templates", ".git"}
INBOX = "Inbox"   # чернетки агента: не індексуються й не перевіряються, доки людина не перенесе їх до папки теми


class VaultPathError(ValueError):
    """Шлях виходить за межі сховища або вказує на недозволений файл."""


@dataclass
class Note:
    path: str                      # відносний шлях із '/', наприклад "Commands/Git rebase.md"
    title: str                     # назва без розширення
    body: str
    tags: list[str] = field(default_factory=list)
    source: str = ""
    updated: str = ""
    links: list[str] = field(default_factory=list)   # цілі вікі-посилань (назви нотаток)


def _as_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [t.strip().lstrip("#") for t in re.split(r"[,\s]+", value) if t.strip()]
    return [str(t).strip().lstrip("#") for t in value]


def parse_note(root: Path, file: Path) -> Note:
    post = frontmatter.load(file)
    rel = file.relative_to(root).as_posix()
    body = post.content
    return Note(
        path=rel,
        title=file.stem,
        body=body,
        tags=_as_list(post.metadata.get("tags")),
        source=str(post.metadata.get("source", "") or ""),
        updated=str(post.metadata.get("updated", "") or ""),
        links=sorted({m.group(1).strip() for m in WIKILINK.finditer(body)}),
    )


def read_vault(root: Path, include_inbox: bool = False) -> list[Note]:
    """Повертає нотатки .md сховища, крім службових каталогів і (за замовчуванням) Inbox/."""
    root = Path(root).resolve()
    notes = []
    for file in sorted(root.rglob("*.md")):
        rel_parts = file.relative_to(root).parts
        if any(p in SKIP_DIRS or p.startswith(".") for p in rel_parts[:-1]):
            continue
        if not include_inbox and rel_parts[0] == INBOX and len(rel_parts) > 1:
            continue
        notes.append(parse_note(root, file))
    return notes


def resolve_in_vault(root: Path, name: str) -> Path:
    """Перетворює назву нотатки або відносний шлях на файл ВСЕРЕДИНІ сховища.

    Приймає "Git rebase", "Commands/Git rebase" і "Commands/Git rebase.md".
    Піднімає VaultPathError для абсолютних шляхів, '..' та посилань назовні.
    """
    root = Path(root).resolve()
    raw = name.strip().replace("\\", "/")
    if not raw or raw.startswith("/") or re.match(r"^[A-Za-z]:", raw) or "\x00" in raw:
        raise VaultPathError(f"path is not allowed: {name!r}")
    if any(part == ".." for part in raw.split("/")):
        raise VaultPathError(f"path escapes the vault: {name!r}")
    if not raw.lower().endswith(".md"):
        raw += ".md"
    candidate = (root / raw).resolve()
    if not candidate.is_relative_to(root):
        raise VaultPathError(f"path escapes the vault: {name!r}")
    if candidate.exists():
        return candidate
    # пошук за назвою без папки
    stem = Path(raw).stem.lower()
    for file in root.rglob("*.md"):
        rel = file.relative_to(root).parts
        if file.stem.lower() == stem and not any(p in SKIP_DIRS or p.startswith(".") for p in rel[:-1]):
            if file.resolve().is_relative_to(root):
                return file.resolve()
    return candidate  # не існує: виклик read_note поверне NOT_FOUND
