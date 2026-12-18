# kb-agent

Агент із базою знань: сховище Obsidian (`../kb-vault`) → фрагменти за заголовками → ембединги Gemini → колекція Chroma →
дії `search_knowledge` / `read_note` / `write_note` / `finish` у власному циклі агента з ЛР 1.

```
kb/        vault.py chunker.py embedder.py store.py indexer.py search.py vaultcheck.py
agent/     environment.py (KnowledgeBase) validator.py loop.py reasoning.py state.py
eval/      retrieval.py run_eval.py citations.py retrieval_set.json experiment_queries.json
scripts/   check_vault.py index_vault.py chunk_stats.py
tests/     43 тести без API (HashEmbedder, тестове сховище)
```

## Запуск

```bash
cp .env.example .env                      # вставте GEMINI_API_KEY
uv sync && uv run pytest -q               # без API
uv run python scripts/check_vault.py ../kb-vault        # 
uv run python scripts/chunk_stats.py ../kb-vault 600 900 1200   # обґрунтування chunk_chars
uv run python scripts/index_vault.py      # інкрементна індексація (4 запуски — див. звіт)
uv run chroma browse kb_notes --path chroma_data   # перегляд колекції
uv run python -m eval.run_eval            # hit@4, MRR, калібрування KB_MAX_DISTANCE
uv run python main.py "Trunk-based development чи GitFlow для команди з щотижневими релізами?"
uv run python main.py "..." --mode rag    # наївний RAG;  --mode oneshot — без бази знань
uv run python -m eval.citations traces/trace_*.json --vault ../kb-vault
uv run python run_experiment.py --repeats 1
PYTHONPATH=. uv run python demo_offline.py    # демонстрація без ключа (тестове сховище)
```

## write_note (просунутий крок 17)

Модель лише **пропонує** нотатку (`title`, `content`). Записує програма, і тільки після підтвердження людини в терміналі
(`agent/confirm.py`: запит `[y/N]`; без інтерактивного терміналу — відмова). Аргументу `confirmed` у дії немає: валідатор
відхиляє його як зайвий, тож модель не може «підтвердити» сама. Нотатка потрапляє лише в `Inbox/` (назва проходить
`slugify`, файл створюється режимом `x` і ніколи не перезаписується). Папка `Inbox/` **не індексується і не входить до
перевірки сховища**, доки людина не перенесе нотатку до папки теми: так неперевірений текст агента не потрапляє у пошук.
