# lab04-workbench

ЛР 4 (варіант 15): «Робоче місце DevOps-інженера» — Streamlit-інтерфейс до мультиагентної системи (ЛР 3, `app/`)
і бази знань (ЛР 2, `kb/`). Етап: розгортання; артефакт — `.github/workflows/ci.yml`; додаткова функція — перевірка YAML перед завантаженням.

```
streamlit_app.py     точка входу (справжній режим; без налаштувань показує інструкцію)
tests/demo_app.py    демо-режим: підмінні моделі і тестова база знань (без ключа)
workbench/           service.py (UC1-UC5) journal.py (SQLite) exporter.py ui.py demo.py config.py real.py answerer.py
app/ kb/             пакети з ЛР 3 і ЛР 2 (у графі додано вузол kb_context)
usability/           протокол, форма SUS, sus.py
docs/use-cases.md    таблиця сценаріїв
```

```bash
uv sync
uv run pytest -q                                          # 32 тести без API і з локальним браузерним E2E
PYTHONPATH=. uv run streamlit run tests/demo_app.py       # демонстрація без ключа
cp .env.example .env                                      # шляхи до сховища й індексу з ЛР 2, GEMINI_API_KEY
uv run streamlit run streamlit_app.py                     # справжній режим
```

Браузерний тест (потрібен Chromium): `uv run playwright install chromium && uv run pytest -m e2e -rs`;
