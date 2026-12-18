"""Перевірка вимог до сховища (ЛР 2, крок 3): кількість, властивості, розділи, посилання."""

import re
from pathlib import Path

from .chunker import H2
from .vault import read_vault

TODO_MARK = re.compile(r"\bTODO\b")


def check_vault(
    root: Path, min_notes: int = 15, min_folders: int = 3, max_folders: int = 5
) -> list[str]:
    """Повертає список порушень (порожній — сховище відповідає вимогам)."""
    notes = read_vault(root)
    problems: list[str] = []
    if len(notes) < min_notes:
        problems.append(f"notes: {len(notes)} < {min_notes}")
    folders = {n.path.split("/")[0] for n in notes if "/" in n.path}
    if not (min_folders <= len(folders) <= max_folders):
        problems.append(
            f"folders: {len(folders)} not in [{min_folders}, {max_folders}]"
        )
    titles = {n.title for n in notes}
    incoming: dict[str, int] = {t: 0 for t in titles}
    for n in notes:
        if not n.tags:
            problems.append(f"{n.path}: no tags")
        if not n.source:
            problems.append(f"{n.path}: no source")
        if not n.updated:
            problems.append(f"{n.path}: no updated")
        if len(H2.findall(n.body)) < 2:
            problems.append(f"{n.path}: fewer than two '##' sections")
        if not n.links:
            problems.append(f"{n.path}: no wikilinks")
        if TODO_MARK.search(n.body):
            problems.append(f"{n.path}: contains unfinished TODO")
        for target in n.links:
            if target in incoming and target != n.title:
                incoming[target] += 1
            elif target not in titles:
                problems.append(f"{n.path}: link to missing note [[{target}]]")
    for n in notes:
        if incoming[n.title] == 0 and not n.links:
            problems.append(f"{n.path}: isolated note (no incoming or outgoing links)")
    return problems
