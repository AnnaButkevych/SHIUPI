"""Тести агента без API: рішення моделі підміняє сценарій."""

import pytest

from agent.errors import DecisionError
from agent.loop import run_agent
from agent.validator import validate_decision


def scripted(decisions):
    q = iter(decisions)
    return lambda goal, obs, step, max_steps: next(q)


@pytest.mark.parametrize("decision", [
    {"action": "delete_files", "arguments": {}},                                   # немає в білому списку
    {"action": "search_knowledge", "arguments": {}},                               # бракує query
    {"action": "search_knowledge", "arguments": {"query": 7}},                     # хибний тип
    {"action": "search_knowledge", "arguments": {"query": "x", "limit": "5"}},     # зайвий аргумент
    {"action": "read_note", "arguments": {"path": "x"}},                           # хибна назва аргументу
])
def test_validator_rejects(decision):
    with pytest.raises(DecisionError):
        validate_decision(decision)


def test_validator_accepts_optional_tag():
    validate_decision({"action": "search_knowledge", "arguments": {"query": "rebase", "tag": "git"}})


def test_stops_at_max_steps(kb):
    endless = lambda g, o, s, m: {"action": "search_knowledge", "arguments": {"query": "rebase"}}
    state = run_agent("loop", decide=endless, max_steps=3, kb=kb)
    assert state.stop_reason == "max_steps" and state.step == 3


def test_search_then_finish_with_citation(kb):
    decide = scripted([
        {"action": "search_knowledge", "arguments": {"query": "Rebase переносить коміти на нову базу"}},
        {"action": "finish", "arguments": {"answer": "Rebase переносить коміти [[Rebase#Що робить]]."}},
    ])
    state = run_agent("Що робить rebase?", decide=decide, kb=kb)
    assert state.stop_reason == "finish"
    assert state.observations[0].startswith("<fragment")


def test_unknown_action_becomes_observation(kb):
    decide = scripted([{"action": "rm_rf", "arguments": {}},
                       {"action": "finish", "arguments": {"answer": "ok"}}])
    state = run_agent("t", decide=decide, kb=kb)
    assert state.observations[0].startswith("ERROR: unknown action")


def test_read_note_path_traversal_is_an_observation_not_a_file(kb):
    decide = scripted([{"action": "read_note", "arguments": {"note": "../../etc/passwd"}},
                       {"action": "finish", "arguments": {"answer": "ok"}}])
    state = run_agent("t", decide=decide, kb=kb)
    assert state.observations[0].startswith("ERROR")
    assert "root:" not in state.observations[0]
