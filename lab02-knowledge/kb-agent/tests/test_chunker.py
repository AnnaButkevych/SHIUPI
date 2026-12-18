from kb.chunker import chunk_note
from kb.vault import read_vault


def test_split_by_h2_headings(vault):
    note = next(n for n in read_vault(vault) if n.title == "Rebase")
    chunks = chunk_note(note, 900)
    assert [c.section for c in chunks] == ["", "Що робить", "Обмеження"]
    assert chunks[1].ref == "[[Rebase#Що робить]]"
    assert "нову базу" in chunks[1].text


def test_long_section_is_split_without_loss(vault):
    note = next(n for n in read_vault(vault) if n.title == "Merge")
    note.body = "## Довгий\n" + "\n\n".join(f"Абзац номер {i} " + "слово " * 30 for i in range(10))
    chunks = chunk_note(note, 400)
    assert len(chunks) > 3
    assert all(len(c.text) <= 600 for c in chunks)
    assert all(c.section == "Довгий" for c in chunks)
    joined = " ".join(c.text for c in chunks)
    assert all(f"Абзац номер {i} " in joined for i in range(10))
