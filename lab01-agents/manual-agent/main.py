import argparse
import json
import sys
import time
from pathlib import Path

from agent.loop import MAX_STEPS, run_agent
from baseline import one_shot_answer
from google.genai.errors import APIError


def save_trace(state, prefix: str = "trace", source: str = "gemini") -> Path:
    Path("traces").mkdir(exist_ok=True)
    path = Path("traces") / f"{prefix}_{time.strftime('%Y%m%d_%H%M%S')}.json"
    payload = {
        "source": source,  # gemini = реальна модель; scripted = сценарій без LLM
        "goal": state.goal,
        "stop_reason": state.stop_reason,
        "steps": state.step,
        "llm_calls": state.llm_calls,
        "actions": state.actions,
        "tokens": state.tokens,
        "final_answer": state.final_answer,
        "trace": state.trace,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Мінімальний AI-агент про команди Git (ЛР 1)")
    parser.add_argument("goal", help="мета агента в лапках")
    parser.add_argument("--mode", choices=["agent", "oneshot"], default="agent")
    parser.add_argument("--max-steps", type=int, default=MAX_STEPS,
                        help=f"ліміт кроків (типово {MAX_STEPS}); для демонстрації відмови")
    args = parser.parse_args()

    started = time.perf_counter()
    if args.mode == "oneshot":
        try:
            answer = one_shot_answer(args.goal)
        except APIError as exc:
            print(f"\n[one-shot] Gemini API error: {exc}", file=sys.stderr)
            raise SystemExit(1) from None
        print(answer)
        print(f"\n[one-shot] LLM calls: 1, time: {time.perf_counter() - started:.2f} s")
        return

    state = run_agent(args.goal, max_steps=args.max_steps)
    print("\nFINAL ANSWER:\n" + (state.final_answer or ""))
    print(f"\n[agent] steps: {state.step}, LLM calls: {state.llm_calls}, "
          f"actions: {state.actions}, tokens: {state.tokens}, "
          f"stop: {state.stop_reason}, time: {time.perf_counter() - started:.2f} s")
    print(f"trace saved: {save_trace(state)}")


if __name__ == "__main__":
    main()
