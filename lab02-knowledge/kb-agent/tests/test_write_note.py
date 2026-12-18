"""Просунутий крок 17: дія write_note — лише Inbox/, лише після підтвердження людини."""

import pytest

from agent.confirm import terminal_confirm
from agent.errors import DecisionError
from agent.loop import run_agent
from agent.validator import validate_decision
from kb.indexer import index_vault
from kb.inbox import InboxError, write_inbox_note
from kb.vault import read_vault
from kb.vaultcheck import check_vault

PROPOSE = {"action": "write_note", "arguments": {"title": "Висновок про rebase", "content": "Rebase не для опублікованих комітів."}}
FINISH = {"action": "finish", "arguments": {"answer": "готово"}}


def scripted(*decisions):
    q = iter(decisions)
    return lambda goal, obs, step, max_steps: next(q)


def test_model_cannot_pass_confirmed_itself():
    with pytest.raises(DecisionError, match="unexpected arguments"):
        validate_decision({"action": "write_note", "arguments": {"title": "t", "content": "c", "confirmed": True}})
    validate_decision(PROPOSE)


def test_note_is_written_only_after_human_confirms(kb):
    asked = []
    state = run_agent("збережи", decide=scripted(PROPOSE, FINISH), kb=kb,
                      confirm=lambda t, c: asked.append((t, c)) or True)
    assert asked == [("Висновок про rebase", "Rebase не для опублікованих комітів.")]
    assert state.saved_notes == ["Inbox/висновок-про-rebase.md"]
    assert state.observations[0] == "SAVED: Inbox/висновок-про-rebase.md"
    text = (kb.vault_root / state.saved_notes[0]).read_text(encoding="utf-8")
    assert "tags: [agent-created]" in text and "Rebase не для опублікованих комітів." in text


def test_declined_note_is_not_written(kb):
    state = run_agent("збережи", decide=scripted(PROPOSE, FINISH), kb=kb, confirm=lambda t, c: False)
    assert state.observations[0].startswith("DECLINED_BY_HUMAN")
    assert state.saved_notes == [] and not (kb.vault_root / "Inbox").exists()


def test_without_interactive_terminal_the_default_is_refusal(monkeypatch):
    import io
    monkeypatch.setattr("sys.stdin", io.StringIO("y\n"))       # не tty: навіть «y» у потоці не вважається підтвердженням
    assert terminal_confirm("t", "c") is False


def test_title_cannot_escape_inbox_and_files_are_not_overwritten(vault):
    first = write_inbox_note(vault, "../../etc/passwd", "один")
    second = write_inbox_note(vault, "../../etc/passwd", "два")
    assert first == "Inbox/etc-passwd.md" and second == "Inbox/etc-passwd-2.md"
    assert (vault / first).read_text(encoding="utf-8").count("один") == 1
    for rel in (first, second):
        assert (vault / rel).resolve().is_relative_to((vault / "Inbox").resolve())


@pytest.mark.parametrize("title, content", [("", "x"), ("t", ""), ("x" * 81, "c"), ("t", "c" * 8001)])
def test_inbox_limits(vault, title, content):
    with pytest.raises(InboxError):
        write_inbox_note(vault, title, content)


def test_inbox_is_excluded_from_index_and_vault_check(vault, collection, embedder):
    write_inbox_note(vault, "Чернетка", "незавершений текст без розділів")
    assert all(not n.path.startswith("Inbox/") for n in read_vault(vault))
    assert any(n.path.startswith("Inbox/") for n in read_vault(vault, include_inbox=True))
    report = index_vault(vault, collection, embedder, 900)
    assert report.added == 3                                   # лише початкові нотатки
    assert not any("Inbox" in p for p in check_vault(vault, min_notes=1))
