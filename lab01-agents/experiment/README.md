# Експеримент ЛР 1

Запити лежать у `queries.json` (типи A–E за МВ + запит F для другої дії).

```bash
cd manual-agent && uv run python run_experiment.py --repeats 1   # one-shot + власний агент -> experiment/results_manual.csv
cd ../adk-agent && uv run python run_experiment.py --repeats 1   # ADK-агент              -> experiment/results_adk.csv
```

`--repeats 3` — просунуте завдання 19 (відтворюваність). `--pause` — пауза між запитами (ліміти безкоштовного рівня).

Автоматично заповнюються: `llm_calls`, `actions`, `tokens` (лише власний агент), `seconds`, `trajectory`, `answer`.
