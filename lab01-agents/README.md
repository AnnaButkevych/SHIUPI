# lab01-agents

Лабораторна робота № 1: AI-агент про **команди Git** (варіант 6) — власний цикл
Observe → Reason → Act → Evaluate (`manual-agent`) і той самий агент на Google ADK (`adk-agent`).

```
lab01-agents/
├── manual-agent/   # агент без фреймворку: state, validator, dispatcher, loop, trace, tests
├── adk-agent/      # той самий агент на Google ADK (agents-cli)
├── experiment/     # запити A–F і README; CSV з'являться після запуску експерименту
├── AGENT-CARD.md   # паспорт агента 1.0.0
└── README.md
```

## Швидкий старт

Потрібні: Git, [uv](https://docs.astral.sh/uv/), Python 3.12, `uv tool install google-agents-cli`.

```bash
# 1. власний агент
cd manual-agent
cp .env.example .env          # вставте GEMINI_API_KEY у .env (файл ігнорується Git)
uv sync
uv run pytest -q              # 27 офлайн-тестів, API не потрібен
uv run python main.py "Чим відрізняються merge, rebase і cherry-pick?"
uv run python main.py "Опиши команду git stash" --mode oneshot
uv run python main.py "..." --max-steps 2          # демонстрація зупинки за MAX_STEPS
uv run python demo_offline.py                      # офлайн-сценарії валідатора і лімітів (без LLM)

# 2. ADK-агент
cd ../adk-agent
cp .env.example .env          # вставте GEMINI_API_KEY
agents-cli install
agents-cli playground         # http://localhost:8080
agents-cli run "Порівняй git merge і git rebase"
agents-cli lint
uv run pytest tests/unit tests/integration   # integration потребує мережі й GEMINI_API_KEY
```
