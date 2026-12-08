"""Оркестрація: цикл Observe -> Reason -> Validate -> Act -> Update -> Evaluate."""

import time
from collections.abc import Callable

from .environment import lookup_git_command, rewrites_history
from .errors import DecisionError
from .reasoning import get_decision
from .state import AgentState
from .validator import validate_decision

# Обґрунтування: найдовша очікувана траєкторія запиту типу C — 3 lookup + finish
# = 4 кроки; ще 2 кроки лишаємо на виправлення відхилених рішень. 6 лежить у
# дозволеному діапазоні 4-10 і не дає циклу витрачати квоту безкінечно.
MAX_STEPS = 6

# Ліміт звернень до моделі (вартість). У цій реалізації один крок = один виклик,
# тому при типових значеннях першим спрацьовує MAX_STEPS; MAX_LLM_CALLS — окрема
# страховка, що не залежить від структури циклу.
MAX_LLM_CALLS = 8

# Функцію рішень передають параметром: у тестах її замінює сценарій без LLM
DecideFn = Callable[[str, list[str], int, int], dict]


def execute_action(decision: dict, state: AgentState) -> str | None:
    """Dispatcher: перетворює перевірене рішення на виклик Python-функції."""
    action = decision["action"]
    args = decision["arguments"]
    if action == "lookup_git_command":
        return lookup_git_command(args["name"])
    if action == "rewrites_history":
        return rewrites_history(args["command"])
    if action == "finish":
        state.final_answer = args["answer"]
        state.finished = True
        state.stop_reason = "finish"
        return None
    raise DecisionError(f"no handler for action {action!r}")


def print_step(record: dict) -> None:
    print(f"\nSTEP {record['step']}")
    print(f"  ACTION:      {record['action']} {record['arguments'] or ''}")
    if record.get("decision_summary"):
        print(f"  DECISION:    {record['decision_summary']}")
    if record["observation"] is not None:
        print(f"  OBSERVATION: {record['observation']}")


def _stop(state: AgentState, reason: str, message: str) -> None:
    state.finished = True
    state.stop_reason = reason
    state.final_answer = message


def run_agent(
    goal: str,
    decide: DecideFn = get_decision,
    max_steps: int = MAX_STEPS,
    max_llm_calls: int = MAX_LLM_CALLS,
) -> AgentState:
    state = AgentState(goal=goal)

    while not state.finished:
        # EVALUATE (бюджет): ліміти перевіряють до нового виклику LLM
        if state.step >= max_steps:
            _stop(state, "max_steps",
                  f"Агент зупинився: вичерпано ліміт кроків ({max_steps}) "
                  "без фінальної відповіді.")
            break
        if state.llm_calls >= max_llm_calls:
            _stop(state, "max_llm_calls",
                  f"Агент зупинився: вичерпано ліміт викликів LLM ({max_llm_calls}) "
                  "без фінальної відповіді.")
            break

        state.step += 1
        record: dict = {"step": state.step}
        decision: dict | None = None
        started = time.perf_counter()
        try:
            state.llm_calls += 1                       # OBSERVE + REASON
            decision = decide(state.goal, state.observations, state.step, max_steps)
            state.tokens += int(decision.pop("_usage", 0) or 0)
            validate_decision(decision)                # VALIDATE
            observation = execute_action(decision, state)   # ACT
            state.actions += 1
            record.update(action=decision["action"],
                          arguments=decision["arguments"],
                          decision_summary=decision.get("decision_summary", ""))
        except DecisionError as exc:
            # Помилка стає спостереженням, і модель отримує шанс виправитися
            observation = f"ERROR: {exc}"
            record.update(action="rejected", arguments=None,
                          decision_summary="", rejected=decision)
        except Exception as exc:  # noqa: BLE001 — критична помилка (мережа, ключ, квота)
            observation = f"CRITICAL: {type(exc).__name__}: {exc}"
            record.update(action="api_error", arguments=None, decision_summary="")
            _stop(state, "api_error", f"Агент зупинився через помилку виклику моделі: {exc}")

        record["observation"] = observation
        record["seconds"] = round(time.perf_counter() - started, 2)
        state.trace.append(record)
        if observation is not None and state.stop_reason != "api_error":
            state.observations.append(observation)     # UPDATE STATE
        print_step(record)

    return state
