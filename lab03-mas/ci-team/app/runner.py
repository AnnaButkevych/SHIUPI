"""Запуск системи і збір трасування (спільний для run_cli.py, експерименту і тестів)."""

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from google.adk.runners import InMemoryRunner
from google.genai import types


@dataclass
class RunResult:
    query: str
    trace: list[dict] = field(default_factory=list)
    output: Any = None
    seconds: float = 0.0


async def run_system(root, query: str, verbose: bool = False) -> RunResult:
    """root — Workflow або Agent. Повертає трасування вузлів і останній вихід."""
    runner = (
        InMemoryRunner(node=root, app_name="app")
        if hasattr(root, "edges")
        else InMemoryRunner(agent=root, app_name="app")
    )
    session = await runner.session_service.create_session(app_name="app", user_id="u")
    msg = types.Content(role="user", parts=[types.Part(text=query)])
    res = RunResult(query=query)
    t0 = time.perf_counter()
    async for e in runner.run_async(
        user_id="u", session_id=session.id, new_message=msg
    ):
        if e.output is None and e.content is not None:
            # агент без графа (координатор): фіксуємо виклики експертів і фінальну відповідь
            for fc in e.get_function_calls():
                res.trace.append(
                    {
                        "t": round(time.perf_counter() - t0, 2),
                        "node": e.author,
                        "path": "",
                        "route": None,
                        "output": f"call:{fc.name}",
                    }
                )
            if e.is_final_response():
                text = "".join(part.text or "" for part in (e.content.parts or []))
                if text.strip():
                    res.output = text
                    res.trace.append(
                        {
                            "t": round(time.perf_counter() - t0, 2),
                            "node": e.author,
                            "path": "",
                            "route": None,
                            "output": text[:240],
                        }
                    )
        if e.output is None and not (e.actions and e.actions.route):
            continue
        path = (e.node_info.path if getattr(e, "node_info", None) else "") or ""
        node = (
            path.split("/")[-1].split("@")[0] if path else e.author
        )  # справжня назва вузла графа
        item = {
            "t": round(time.perf_counter() - t0, 2),
            "node": node,
            "path": path,
            "route": e.actions.route if e.actions else None,
            "output": str(e.output)[:240] if e.output is not None else None,
        }
        res.trace.append(item)
        res.output = e.output if e.output is not None else res.output
        if verbose:
            print(
                f"[{item['t']:>6}s] {item['node']:<18} route={item['route']!s:<10} {item['output'] or ''}"[
                    :200
                ]
            )
    res.seconds = round(time.perf_counter() - t0, 2)
    return res


def save_run(res: RunResult, metrics, system: str, directory: str = "runs") -> Path:
    Path(directory).mkdir(exist_ok=True)
    path = Path(directory) / f"run_{system}_{time.strftime('%Y%m%d_%H%M%S')}.json"
    payload = {
        "system": system,
        "query": res.query,
        "seconds": res.seconds,
        "llm_calls": metrics.total_calls,
        "calls_by_agent": dict(metrics.calls),
        "tokens": metrics.tokens,
        "trace": res.trace,
        "output": res.output,
    }
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    return path
