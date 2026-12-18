"""Безпечний запис нотаток агента: лише в Inbox/, без перезапису, з обмеженнями на розмір."""

import re
import time
from pathlib import Path

MAX_TITLE = 80
MAX_CONTENT = 8000


class InboxError(ValueError):
    """Нотатку не можна записати (порожня назва/текст, завеликий розмір, сховища немає)."""


def slugify(title: str) -> str:
    slug = re.sub(r"[^\w\-]+", "-", title.strip().lower(), flags=re.UNICODE).strip("-_")
    return slug[:60] or "note"


def write_inbox_note(vault_root: Path, title: str, content: str) -> str:
    """Створює Inbox/<slug>.md і повертає відносний шлях.

    Назва проходить slugify, тому '../../x' не виходить за Inbox/; файл відкривається режимом 'x'
    (ніколи не перезаписує: при збігу імені додається суфікс -2, -3, ...).
    """
    title, content = title.strip(), content.strip()
    if not title or len(title) > MAX_TITLE:
        raise InboxError(f"title must be 1..{MAX_TITLE} characters")
    if not content or len(content) > MAX_CONTENT:
        raise InboxError(f"content must be 1..{MAX_CONTENT} characters")
    root = Path(vault_root).resolve()
    if not root.is_dir():
        raise InboxError("vault directory does not exist")
    inbox = root / "Inbox"
    inbox.mkdir(exist_ok=True)
    text = (f"---\ntags: [agent-created]\nsource: agent proposal, approved by a human\n"
            f"updated: {time.strftime('%Y-%m-%d')}\n---\n# {title}\n\n{content}\n")
    slug, n = slugify(title), 1
    while True:
        path = inbox / (f"{slug}.md" if n == 1 else f"{slug}-{n}.md")
        try:
            with path.open("x", encoding="utf-8") as f:
                f.write(text)
            break
        except FileExistsError:
            n += 1
    assert path.resolve().is_relative_to(inbox.resolve())
    return path.relative_to(root).as_posix()
