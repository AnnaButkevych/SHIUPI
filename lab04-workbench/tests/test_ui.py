"""Сценарії інтерфейсу через streamlit.testing.AppTest (демо-режим, без API)."""

import pytest
from streamlit.testing.v1 import AppTest

APP = "demo_app.py"


@pytest.fixture
def at() -> AppTest:
    return AppTest.from_file(APP, default_timeout=60).run()


def team_run(at: AppTest, text="Python-проєкт: pytest на push, кеш pip") -> AppTest:
    at.text_area(key="request").set_value(text)
    next(b for b in at.button if b.label == "Запустити команду").click()
    return at.run()


def test_three_tabs_and_demo_banner(at):
    assert not at.exception
    assert [t.label for t in at.tabs] == [
        "База знань",
        "Команда агентів",
        "Історія і метрики",
    ]
    assert any("ДЕМОНСТРАЦІЙНИЙ РЕЖИМ" in w.value for w in at.warning)


def test_chat_answers_with_sources(at):
    at.chat_input[0].set_value("Як закріпити версії дій у workflow?").run()
    assert not at.exception
    roles = [m.name for m in at.chat_message]
    assert roles == ["user", "assistant"]
    captions = " ".join(c.value for c in at.caption)
    assert "Джерела:" in captions and "obsidian://open" in captions


def test_chat_declines_unknown_topic(at):
    at.chat_input[0].set_value("Який рецепт борщу?").run()
    assistant = next(m for m in at.chat_message if m.name == "assistant")
    assert "немає інформації" in assistant.markdown[0].value
    assert not any("Джерела:" in c.value for c in at.caption)


def test_team_run_shows_result_and_valid_yaml_check(at):
    team_run(at)
    assert not at.exception
    assert any(m.label == "Статус" and m.value == "approved" for m in at.metric)
    assert any("Перевірка YAML: структура коректна" in s.value for s in at.success)
    assert at.session_state["runs_used"] == 1


def test_editing_yaml_into_invalid_blocks_download(at):
    team_run(at)
    at.text_area(key="yaml_edit").set_value(
        "name: x\njobs:\n  a:\n    runs-on: x\n    steps:\n      - uses: actions/checkout@main\n"
    ).run()
    assert any("Перевірка YAML не пройдена" in e.value for e in at.error)
    assert any("Завантаження недоступне" in i.value for i in at.info)


def test_save_without_confirmation_is_refused_then_allowed(at):
    team_run(at)
    svc = at.session_state["svc"]
    inbox = svc.kb.vault_root / "Inbox"
    next(b for b in at.button if b.label == "Зберегти в Inbox").click()
    at.run()
    assert any("Потрібне підтвердження" in w.value for w in at.warning)
    assert not list(inbox.glob("*.md"))
    at.checkbox(
        key="confirm_save"
    ).check().run()  # прапорець є, імені рецензента ще немає
    next(b for b in at.button if b.label == "Зберегти в Inbox").click()
    at.run()
    assert any("ім'я рецензента" in w.value for w in at.warning)
    assert not list(inbox.glob("*.md"))
    at.text_input(key="reviewer").set_value("Олена К.").run()
    next(b for b in at.button if b.label == "Зберегти в Inbox").click()
    at.run()
    assert any("Збережено: Inbox/" in s.value for s in at.success)
    assert len(list(inbox.glob("*.md"))) == 1


def test_session_run_limit(at):
    for _ in range(3):
        team_run(at)
    assert at.session_state["runs_used"] == 3
    team_run(at)
    assert at.session_state["runs_used"] == 3
    assert any("Ліміт запусків" in w.value for w in at.warning)


def test_rating_is_written_to_journal(at):
    team_run(at)
    next(b for b in at.button if b.label == "👍 Так").click()
    at.run()
    assert at.session_state["svc"].history()[0]["rating"] == 1


def test_real_app_without_config_shows_instructions(monkeypatch, tmp_path):
    for k in ("GEMINI_API_KEY", "OBSIDIAN_VAULT", "CHROMA_PATH", "CHROMA_HOST"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda: False)
    monkeypatch.chdir(tmp_path)  # немає .env у поточній теці
    import pathlib

    app = AppTest.from_file(
        str(pathlib.Path(__file__).resolve().parent.parent / "streamlit_app.py"),
        default_timeout=30,
    ).run()
    assert not app.exception
    assert any(
        "не налаштовано" in e.value and "GEMINI_API_KEY" in e.value for e in app.error
    )
    assert any("tests/demo_app.py" in i.value for i in app.info)


def test_chat_marks_invented_citation(at):
    from tests.test_service import InventedCitationAnswerer

    at.session_state["svc"].answerer = InventedCitationAnswerer()
    at.chat_input[0].set_value("Як закріпити версії дій у workflow?").run()
    assert any("Непідтверджені цитати" in w.value for w in at.warning)
