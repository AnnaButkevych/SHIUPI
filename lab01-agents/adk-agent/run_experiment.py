"""Експеримент (МВ, розділ 8): ADK-агент на запитах A-F.

Запуск (потрібен GEMINI_API_KEY у adk-agent/.env):
    uv run python run_experiment.py --repeats 1
    uv run python run_experiment.py --repeats 3   # просунуто: відтворюваність

Автоматично вимірюються виклики LLM, дії (виклики інструментів), час і
траєкторія. Правильність, обґрунтованість і галюцинації оцінюють вручну.
"""

import argparse
import asyncio
import csv
import json
import time
from pathlib import Path

from dotenv import load_dotenv
from google.adk.agents import BaseAgent
from google.adk.agents.run_config import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

QUERIES = Path(__file__).parent.parent / "experiment" / "queries.json"
OUT = Path(__file__).parent.parent / "experiment" / "results_adk.csv"
MAX_LLM_CALLS = 10  # аналог MAX_LLM_CALLS власного агента: RunConfig.max_llm_calls
FIELDS = [
    "id",
    "type",
    "query",
    "system",
    "repeat",
    "llm_calls",
    "actions",
    "seconds",
    "trajectory",
    "answer",
    "correctness",
    "grounded",
    "hallucination",
]


async def run_query(agent: BaseAgent, query: str) -> dict:
    """Виконує один запит і повертає метрики за подіями сесії ADK."""
    runner = InMemoryRunner(agent=agent, app_name="app")
    session = await runner.session_service.create_session(app_name="app", user_id="u")
    message = types.Content(role="user", parts=[types.Part(text=query)])
    started = time.perf_counter()
    events = [
        e
        async for e in runner.run_async(
            user_id="u",
            session_id=session.id,
            new_message=message,
            run_config=RunConfig(max_llm_calls=MAX_LLM_CALLS),
        )
    ]
    seconds = round(time.perf_counter() - started, 2)
    # Кожна відповідь моделі (текст або виклик інструмента) — один виклик LLM
    llm_calls = sum(
        1
        for e in events
        if e.author == agent.name and e.content and e.content.role == "model"
    )
    calls = [fc for e in events for fc in e.get_function_calls()]
    trajectory = " -> ".join(
        f"{c.name}({next(iter((c.args or {}).values()), '')})" for c in calls
    )
    answer = ""
    for e in events:
        if e.is_final_response() and e.content and e.content.parts:
            answer = "".join(p.text or "" for p in e.content.parts)
    return {
        "llm_calls": llm_calls,
        "actions": len(calls),
        "seconds": seconds,
        "trajectory": trajectory + (" -> answer" if trajectory else "answer"),
        "answer": answer,
    }


def main() -> None:
    load_dotenv()
    from app.agent import root_agent

    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--pause", type=float, default=4.0)
    args = parser.parse_args()

    rows = []
    for q in json.loads(QUERIES.read_text(encoding="utf-8")):
        for rep in range(1, args.repeats + 1):
            result = asyncio.run(run_query(root_agent, q["query"]))
            rows.append(
                {
                    "id": q["id"],
                    "type": q["type"],
                    "query": q["query"],
                    "system": "adk-agent",
                    "repeat": rep,
                    **result,
                }
            )
            print(f"done: query {q['id']} ({q['type']}) repeat {rep}")
            time.sleep(args.pause)

    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"saved: {OUT}")


if __name__ == "__main__":
    main()
