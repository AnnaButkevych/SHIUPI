"""Тести циклу без звернень до API: рішення моделі підміняє сценарій."""

from agent.loop import run_agent


def scripted(decisions):
    queue = iter(decisions)

    def decide(goal, observations, step, max_steps):
        return next(queue)

    return decide


def test_lookup_then_finish():
    decide = scripted([
        {"action": "lookup_git_command", "arguments": {"name": "merge"},
         "decision_summary": "Потрібні дані про merge."},
        {"action": "finish", "arguments": {"answer": "merge об'єднує гілки."},
         "decision_summary": "Даних достатньо."},
    ])
    state = run_agent("Що таке merge?", decide=decide)
    assert state.stop_reason == "finish"
    assert state.llm_calls == 2
    assert state.actions == 2
    assert state.observations[0].startswith("merge:")


def test_stops_at_max_steps():
    def endless(goal, observations, step, max_steps):
        return {"action": "lookup_git_command", "arguments": {"name": "merge"}}

    state = run_agent("Зациклитися", decide=endless, max_steps=3)
    assert state.stop_reason == "max_steps"
    assert state.step == 3


def test_stops_at_max_llm_calls():
    def endless(goal, observations, step, max_steps):
        return {"action": "lookup_git_command", "arguments": {"name": "merge"}}

    state = run_agent("Зациклитися", decide=endless, max_steps=10, max_llm_calls=2)
    assert state.stop_reason == "max_llm_calls"
    assert state.llm_calls == 2


def test_invalid_action_becomes_observation():
    decide = scripted([
        {"action": "rm_rf", "arguments": {}},
        {"action": "finish", "arguments": {"answer": "ok"}},
    ])
    state = run_agent("Тест", decide=decide)
    assert state.observations[0].startswith("ERROR: unknown action")
    assert state.stop_reason == "finish"
    assert state.actions == 1  # відхилене рішення не виконувалося


def test_two_actions_in_one_run():
    decide = scripted([
        {"action": "lookup_git_command", "arguments": {"name": "reset"}},
        {"action": "rewrites_history", "arguments": {"command": "reset"}},
        {"action": "finish", "arguments": {"answer": "reset переписує історію."}},
    ])
    state = run_agent("Чи переписує reset історію?", decide=decide)
    assert state.observations[1].startswith("reset: rewrites_history=yes")
    assert [r["action"] for r in state.trace] == [
        "lookup_git_command", "rewrites_history", "finish"]


def test_not_found_is_observation_not_exception():
    decide = scripted([
        {"action": "lookup_git_command", "arguments": {"name": "stash"}},
        {"action": "finish", "arguments": {"answer": "Даних про stash немає."}},
    ])
    state = run_agent("Опиши git stash", decide=decide)
    assert state.observations[0].startswith("NOT_FOUND")


def test_api_failure_stops_agent_without_crash():
    def broken(goal, observations, step, max_steps):
        raise RuntimeError("429 quota exceeded")

    state = run_agent("Тест", decide=broken)
    assert state.stop_reason == "api_error"
    assert state.step == 1


def test_api_failure_is_recorded_in_trace():
    def broken(goal, observations, step, max_steps):
        raise TimeoutError("request timed out")

    state = run_agent("Тест", decide=broken)
    assert state.trace[0]["action"] == "api_error"
    assert state.trace[0]["observation"].startswith("CRITICAL: TimeoutError")
