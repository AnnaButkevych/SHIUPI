"""Підтвердження людини в терміналі для дій, що змінюють базу знань (просунутий крок 17)."""

import sys


def terminal_confirm(title: str, content: str) -> bool:
    """Показує нотатку й питає y/N. Без інтерактивного терміналу — відмова (безпечне значення)."""
    if not sys.stdin or not sys.stdin.isatty():
        return False
    preview = content if len(content) <= 600 else content[:600] + " […]"
    print(f"\n=== Агент пропонує зберегти нотатку в Inbox/ ===\nНазва: {title}\n{preview}\n")
    try:
        return input("Зберегти? [y/N]: ").strip().lower() in {"y", "yes", "т", "так"}
    except EOFError:
        return False
