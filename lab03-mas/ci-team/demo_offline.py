"""Офлайн-демонстрація графа на підмінній моделі (БЕЗ API). Трасування — scripted, не справжні запуски.

PYTHONPATH=. uv run python demo_offline.py
"""

import asyncio
import json
from pathlib import Path

from app.agents import Metrics
from app.runner import run_system
from app.workflow import build_workflow
from tests.unit.role_model import lead, make_model

OUT = Path("docs/demo_traces")


def go(name: str, model, query: str) -> None:
    m = Metrics()
    res = asyncio.run(run_system(build_workflow(model, m), query, verbose=True))
    print(
        f"-> status={res.output['status']} llm_calls={m.total_calls} {dict(m.calls)}\n"
    )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(
        json.dumps(
            {
                "source": "scripted",
                "query": query,
                "llm_calls": dict(m.calls),
                "trace": res.trace,
                "output": res.output,
            },
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    q = "Створи CI для Python-проєкту з pytest і деплоєм на GitHub Pages"
    print("=== 1. щасливий шлях")
    go("happy_path", make_model(), q)
    print("=== 2. цикл доопрацювання")
    go(
        "revision_loop",
        make_model(
            devops_lead=[lead("revise", feedback="Додай кешування pip"), lead()]
        ),
        q,
    )
    print("=== 3. відхилений запит")
    go("rejected", make_model(), "ok")
