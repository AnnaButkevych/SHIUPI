# lab03-mas

ЛР 3 (варіант 15): мультиагентна система «Workflow GitHub Actions» на Google ADK 2.x —
`pipeline_writer`, `security_reviewer`, `cost_reviewer` → `devops_lead`.

```
ci-team/
  app/schemas.py    контракти Pydantic          app/nodes.py     детерміновані вузли + analyze_workflow()
  app/agents.py     build_agents(model)         app/workflow.py  build_workflow(model): граф
  app/baseline.py   один агент (базова лінія)   app/runner.py    запуск і трасування
  run_cli.py        запуск з термінала          experiment.py    експеримент і сліпа оцінка
  tests/unit/       30 тестів без API (підмінна модель RoleModel)
  app/coordinator.py  координатор з експертами (sub_agents, mode=single_turn): просунутий крок 12
  demo_offline.py   демонстрація на підмінній моделі (scripted)
MAS-CARD.md         паспорт системи
```

```bash
cd ci-team
cp .env.example .env                       # вставте GEMINI_API_KEY
agents-cli install
uv run pytest tests/unit -q                # без API
uv run python run_cli.py "Python-проєкт: pytest на push, кеш pip"        # справжній запуск + runs/*.json
uv run python run_cli.py "..." --system single                            # базова лінія
agents-cli playground                      # Playground на localhost:8080
agents-cli lint
uv run python experiment.py run && uv run python experiment.py blind     # експеримент, сліпий аркуш
PYTHONPATH=. uv run python demo_offline.py # демонстрація без ключа
```

Модель береться зі змінної `GEMINI_MODEL` у `.env` (типово `gemini-3.5-flash-lite`).
Порівняння графа з координатором (3 запити × 3 повтори): `uv run python experiment.py coordinator --repeats 3`, потім `coord-summary`.
