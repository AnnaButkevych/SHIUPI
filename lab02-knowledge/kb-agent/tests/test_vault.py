import pytest

from kb.vault import VaultPathError, read_vault, resolve_in_vault


def test_reads_properties_and_wikilinks(vault):
    notes = {n.title: n for n in read_vault(vault)}
    rebase = notes["Rebase"]
    assert rebase.tags == ["git", "history"]
    assert rebase.source == "https://example.org/rebase"
    assert rebase.updated == "2026-01-10"
    assert rebase.links == ["Merge"]
    assert rebase.path == "Alpha/Rebase.md"


def test_skips_service_dirs(vault):
    (vault / ".obsidian").mkdir()
    (vault / ".obsidian" / "x.md").write_text("service", encoding="utf-8")
    assert len(read_vault(vault)) == 3


@pytest.mark.parametrize("bad", ["../secret", "/etc/passwd", "Alpha/../../x", "C:/Windows/win.ini", "a\\..\\..\\b"])
def test_path_outside_vault_is_rejected(vault, bad):
    with pytest.raises(VaultPathError):
        resolve_in_vault(vault, bad)


def test_symlink_escape_is_rejected(vault, tmp_path):
    outside = tmp_path / "outside.md"
    outside.write_text("secret", encoding="utf-8")
    (vault / "link.md").symlink_to(outside)
    with pytest.raises(VaultPathError):
        resolve_in_vault(vault, "link")


def test_resolve_by_title_and_path(vault):
    assert resolve_in_vault(vault, "Rebase").name == "Rebase.md"
    assert resolve_in_vault(vault, "Alpha/Merge.md").name == "Merge.md"
